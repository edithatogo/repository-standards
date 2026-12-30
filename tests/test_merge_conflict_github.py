"""Provider pagination, visibility and queue concurrency contracts; no network."""

import base64
import copy
import hashlib
import io
import json
import os
import stat
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from merge_conflict_controller import ControllerError, empty_state, normalize, operation_key, reconcile, validate_state
from merge_conflict_github import (API, CENTRAL, MAX_RESPONSE, MutationResponseError, QueueStore, TransportError,
    _connection, canonical, decode, discover, main, observe)
from test_merge_conflict_controller import POLICY, fixture


def connection(nodes, cursor=None):
    return {'nodes': nodes, 'pageInfo': {'hasNextPage': cursor is not None, 'endCursor': cursor}}


class FakeAPI:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def graphql(self, query, variables):
        self.calls.append((query, variables))
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return copy.deepcopy(result)

    def request(self, method, path, payload=None):
        self.calls.append((method, path, payload))
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return copy.deepcopy(result)


class DiscoveryTests(unittest.TestCase):
    def test_timeout_reduces_repository_page_at_same_cursor_without_losing_repositories(self):
        repo, pr = fixture()
        first = dict(repo, pullRequests=connection([pr]))
        second = dict(repo, databaseId=13, nameWithOwner='owner/second', pullRequests=connection([]))
        third = dict(repo, databaseId=14, nameWithOwner='owner/third', pullRequests=connection([]))
        api = FakeAPI([
            {'user': {'repositories': connection([first], 'repo-1')}},
            TransportError('api_unavailable', 502),
            TransportError('api_unavailable', 504),
            {'user': {'repositories': connection([second], 'repo-2')}},
            {'user': {'repositories': connection([third])}},
        ])
        rows = discover(api, owner='owner')
        self.assertEqual({row['databaseId'] for row in rows}, {12, 13, 14})
        self.assertEqual([call[1]['page_size'] for call in api.calls], [5, 5, 2, 1, 5])
        self.assertEqual([call[1]['cursor'] for call in api.calls],
                         [None, 'repo-1', 'repo-1', 'repo-1', 'repo-2'])
        self.assertEqual(api.discovery_progress, {
            'phase': 'repositories', 'page_size': 5, 'initial_pr_size': 25,
            'responses_received': 3, 'page_reductions': 2})

    def test_timeout_in_first_nested_pr_page_reduces_both_fanouts_and_keeps_continuation(self):
        repo, pr = fixture()
        class FirstPageTimeout(FakeAPI):
            def graphql(self, query, variables):
                if 'user(login:' in query and variables.get('initial_pr_size', 25) > 5:
                    self.calls.append((query, variables))
                    raise TransportError('api_unavailable', 502)
                return super().graphql(query, variables)
        api = FirstPageTimeout([
            {'user': {'repositories': connection([
                dict(repo, pullRequests=connection([pr], 'remaining-prs'))])}},
            {'repository': {'pullRequests': connection([dict(pr, number=2)])}},
        ])
        rows = discover(api, owner='owner')
        self.assertEqual([row['number'] for row in rows[0]['observations']], [1, 2])
        self.assertEqual([(call[1]['page_size'], call[1]['initial_pr_size'])
                          for call in api.calls[:2]], [(5, 25), (2, 5)])
        self.assertTrue(all('pullRequests(first:$initial_pr_size' in call[0]
                            for call in api.calls[:2]))
        self.assertEqual(api.calls[2][1]['cursor'], 'remaining-prs')

    def test_timeout_reduces_nested_pr_page_and_resumes_complete_pagination(self):
        repo, pr = fixture()
        first = dict(repo, pullRequests=connection([pr], 'pr-1'))
        api = FakeAPI([
            {'user': {'repositories': connection([first])}},
            TransportError('api_unavailable', 502),
            TransportError('api_unavailable', 503),
            {'repository': {'pullRequests': connection([dict(pr, number=2)], 'pr-2')}},
            {'repository': {'pullRequests': connection([dict(pr, number=3)])}},
        ])
        rows = discover(api, owner='owner')
        self.assertEqual([row['number'] for row in rows[0]['observations']], [1, 2, 3])
        self.assertEqual([call[1]['page_size'] for call in api.calls], [5, 25, 5, 1, 25])
        self.assertEqual([call[1]['cursor'] for call in api.calls[1:]],
                         ['pr-1', 'pr-1', 'pr-1', 'pr-2'])
        self.assertEqual(api.discovery_progress['page_reductions'], 2)

    def test_exhausted_smallest_page_fails_instead_of_reporting_partial_coverage(self):
        api = FakeAPI([TransportError('api_unavailable', 502) for _ in range(3)])
        with self.assertRaises(TransportError) as caught:
            discover(api, owner='owner')
        self.assertEqual(caught.exception.status, 502)
        self.assertEqual([call[1]['page_size'] for call in api.calls], [5, 2, 1])
        self.assertEqual(api.discovery_progress, {
            'phase': 'repositories', 'page_size': 1, 'initial_pr_size': 1,
            'responses_received': 0, 'page_reductions': 2})

    def test_page_reduction_does_not_retry_access_rate_limit_or_invalid_data_errors(self):
        errors = [TransportError('api_unavailable', status) for status in (400, 401, 403, 404, 429)]
        errors += [TransportError(code) for code in ('api_budget', 'api_bytes_budget', 'graphql_incomplete')]
        for error in errors:
            with self.subTest(error=str(error), status=error.status):
                api = FakeAPI([error])
                with self.assertRaises(TransportError):
                    discover(api, owner='owner')
                self.assertEqual(len(api.calls), 1)
                self.assertEqual(api.discovery_progress['page_reductions'], 0)

    def test_page_reduction_shares_transport_request_budget(self):
        class FailingOpener:
            def open(self, request, timeout):
                raise urllib.error.HTTPError(request.full_url, 502, 'fixture', {}, None)
        api = API('test-token', opener=FailingOpener())
        with patch('merge_conflict_github.MAX_REQUESTS', 4), patch('merge_conflict_github.time.sleep'):
            with self.assertRaisesRegex(TransportError, 'api_budget'):
                discover(api, owner='owner')
        self.assertEqual(api.calls, 4)
        self.assertEqual(api.discovery_progress['page_size'], 2)
        self.assertEqual(api.discovery_progress['page_reductions'], 1)

    def test_repository_pagination_and_nested_pr_pagination_both_complete(self):
        repo, pr = fixture()
        first = dict(repo, pullRequests=connection([pr], 'pr-page-2'))
        extra = dict(pr, number=2)
        second = dict(repo, databaseId=13, nameWithOwner='owner/second', pullRequests=connection([]))
        api = FakeAPI([
            {'user': {'repositories': connection([first], 'repo-page-2')}},
            {'repository': {'pullRequests': connection([extra])}},
            {'user': {'repositories': connection([second])}},
        ])
        result = discover(api, owner='owner')
        self.assertEqual([len(x['observations']) for x in result], [2, 0])
        self.assertEqual(api.calls[1][1]['cursor'], 'pr-page-2')
        self.assertEqual(api.calls[2][1]['cursor'], 'repo-page-2')
        self.assertTrue(all('search(' not in call[0] for call in api.calls))

    def test_missing_page_is_failure_not_zero_pr_success(self):
        repo, pr = fixture()
        first = dict(repo, pullRequests=connection([pr], 'more'))
        api = FakeAPI([{'user': {'repositories': connection([first])}}, TransportError('api_unavailable', 404)])
        with self.assertRaises(TransportError):
            discover(api, owner='owner')

    def test_public_discovery_refuses_private_and_nonowner_rows(self):
        repo, _ = fixture()
        for change in ({'isPrivate': True}, {'nameWithOwner': 'other/project'}):
            first = dict(repo, pullRequests=connection([]), **change)
            with self.subTest(change=change), self.assertRaises(ControllerError):
                discover(FakeAPI([{'user': {'repositories': connection([first])}}]), owner='owner')

    def test_single_repository_can_observe_private_data_without_public_queue(self):
        repo, pr = fixture()
        repo['isPrivate'] = True
        api = FakeAPI([{'repository': repo}, {'repository': {'pullRequests': connection([pr])}}])
        rows = discover(api, repository='owner/project')
        self.assertTrue(rows[0]['observations'][0]['private'])

    def test_cursor_cycle_and_duplicate_pr_are_refused(self):
        with self.assertRaises(ControllerError):
            _connection(connection([], 'same'), {'same'})
        repo, pr = fixture()
        api = FakeAPI([{'repository': repo}, {'repository': {'pullRequests': connection([pr, pr])}}])
        with self.assertRaises(ControllerError):
            discover(api, repository='owner/project')

    def test_observation_resolves_new_base_and_closed_pr_is_not_repaired(self):
        repo, pr = fixture()
        snapshot = normalize(repo, pr)
        pr['baseRef']['target']['oid'] = 'f' * 40
        pr['state'] = 'OPEN'
        fresh = observe(FakeAPI([{'repository': dict(repo, pullRequest=pr)}]), snapshot)
        self.assertEqual(fresh['base_sha'], 'f' * 40)
        pr['state'] = 'CLOSED'
        with self.assertRaises(ControllerError):
            observe(FakeAPI([{'repository': dict(repo, pullRequest=pr)}]), snapshot)


class RepositorySchedulingTests(unittest.TestCase):
    def wakeup(self, *, run_number, event='workflow_run', focus=None, day=10000, held=()):
        repo, pr = fixture()
        snapshots = [normalize(repo, dict(pr, number=number, isDraft=number in held))
                     for number in range(1, 6)]
        repo = dict(repo, observations=snapshots)
        prepared = []
        def candidate(api, snapshot, output):
            prepared.append(snapshot['number'])
            return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'e' * 40}
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'report'
            argv = ['--repository', 'owner/project', '--output', str(output),
                    '--prepare-limit', '2', '--run-number', str(run_number), '--wakeup', event]
            if focus is not None:
                argv += ['--focus-pr', str(focus)]
            with patch('merge_conflict_github.API', return_value=SimpleNamespace(calls=0)), \
                    patch('merge_conflict_github.discover', return_value=[repo]), \
                    patch('merge_conflict_github.observe', side_effect=lambda api, snapshot: snapshot), \
                    patch('merge_conflict_github.prepare', side_effect=candidate), \
                    patch('merge_conflict_github.utc_day', return_value=day, create=True), \
                    redirect_stdout(io.StringIO()):
                code = main(argv)
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE((output / 'summary.json').stat().st_mode), 0o600)
            return prepared, code, json.loads((output / 'summary.json').read_text())

    def test_stateless_wakeups_rotate_beyond_the_first_two_prs(self):
        prepared = []
        for run in (1, 2, 3):
            selected, code, report = self.wakeup(run_number=run)
            self.assertEqual(code, 0)
            self.assertEqual(len(report['results']), 5)
            self.assertEqual(report['preparations'], 2)
            prepared.extend(selected)
        self.assertEqual(prepared, [1, 2, 3, 4, 5, 1])

    def test_daily_rotation_covers_stable_set_despite_skipped_run_number_strides(self):
        prepared = []
        for day, run in zip((10000, 10001, 10002), (1, 6, 11)):
            selected, code, report = self.wakeup(run_number=run, event='schedule', day=day)
            self.assertEqual(code, 0)
            self.assertEqual(report['selection']['mode'], 'daily_rotation')
            prepared.extend(selected)
        self.assertEqual(set(prepared), {1, 2, 3, 4, 5})

    def test_opened_or_updated_pr_is_focused_without_overriding_eligibility(self):
        selected, code, _ = self.wakeup(run_number=1, event='pull_request_target', focus=5)
        self.assertEqual(code, 0)
        self.assertEqual(selected, [5, 1])
        selected, code, report = self.wakeup(run_number=1, event='pull_request_target', focus=5, held=(1, 5))
        self.assertEqual(code, 0)
        self.assertEqual(selected, [2, 3])
        self.assertTrue(all(item['status'] == 'held' for item in report['results'] if item['number'] in (1, 5)))

    def test_invalid_scheduling_inputs_fail_before_provider_or_preparation(self):
        for run, focus in ((0, None), (2**64, None), (1, -2)):
            with self.subTest(run=run, focus=focus):
                selected, code, report = self.wakeup(run_number=run, focus=focus)
                self.assertEqual(code, 2)
                self.assertEqual(selected, [])
                self.assertFalse(report['coverage_complete'])
                self.assertEqual(report['error'], 'invalid_scheduling_context')

    def test_main_restores_umask_after_success_and_handled_error(self):
        original = os.umask(0o022)
        try:
            for inherited in (0o022, 0o027):
                for run, expected_code in ((1, 0), (0, 2)):
                    with self.subTest(umask=oct(inherited), run=run):
                        os.umask(inherited)
                        _, code, _ = self.wakeup(run_number=run)
                        observed = os.umask(inherited)
                        self.assertEqual(code, expected_code)
                        self.assertEqual(observed, inherited)
        finally:
            os.umask(original)

    def test_main_restores_umask_after_unexpected_operation_exception(self):
        original = os.umask(0o027)
        try:
            with tempfile.TemporaryDirectory() as temporary:
                output = Path(temporary) / 'report'
                argv = ['--repository', 'owner/project', '--output', str(output)]
                with patch('merge_conflict_github.API', side_effect=RuntimeError('synthetic failure')), \
                        self.assertRaisesRegex(RuntimeError, 'synthetic failure'):
                    main(argv)
                observed = os.umask(0o027)
                self.assertEqual(observed, 0o027)
                self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o700)
        finally:
            os.umask(original)


class CentralSchedulingTests(unittest.TestCase):
    def repository(self, name, identity, numbers, *, drafts=(), unknown=()):
        repo, pr = fixture()
        repo = dict(repo, databaseId=identity, nameWithOwner='owner/' + name)
        snapshots = []
        for number in numbers:
            item = dict(pr, number=number, isDraft=number in drafts,
                        headRepository={'databaseId': identity})
            if number in unknown:
                item.update(mergeable='UNKNOWN', mergeStateStatus='UNKNOWN')
            snapshots.append(normalize(repo, item))
        return dict(repo, observations=snapshots)

    def sweep(self, repositories, *, limit=4, state=None, observe_current=None, policy=POLICY):
        state = empty_state() if state is None else state
        prepared = []

        def candidate(api, snapshot, output):
            prepared.append((snapshot['repository'], snapshot['number']))
            if snapshot['repository'] == 'owner/archive':
                return {'disposition': 'hold', 'hold_category': 'hard', 'reason': 'tree_budget'}
            return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'e' * 40}

        store = SimpleNamespace(load=lambda: state, save=lambda value: 'f' * 40)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'report'
            argv = ['--public-owner', 'owner', '--persist-public-queue',
                    '--prepare-limit', str(limit), '--output', str(output)]
            with patch('merge_conflict_github.API', return_value=SimpleNamespace(calls=0)), \
                    patch('merge_conflict_github.QueueStore', return_value=store), \
                    patch('merge_conflict_github.source_identity', return_value=policy), \
                    patch('merge_conflict_github.discover', return_value=repositories), \
                    patch('merge_conflict_github.observe',
                          side_effect=observe_current or (lambda api, snapshot: snapshot)), \
                    patch('merge_conflict_github.prepare', side_effect=candidate), \
                    redirect_stdout(io.StringIO()):
                code = main(argv)
            report = json.loads((output / 'summary.json').read_text())
        self.assertEqual(code, 0)
        self.assertTrue(report['coverage_complete'])
        self.assertTrue(all(report[field] is False for field in
                            ('write_authorized', 'merge_authorized', 'model_execution',
                             'private_estate_coverage')))
        validate_state(state)
        return prepared, report, state

    def test_large_first_repository_cannot_spend_the_next_repository_slot(self):
        repositories = [self.repository('archive', 12, range(1, 7)),
                        self.repository('candidate', 13, [1])]
        prepared, report, state = self.sweep(repositories)
        self.assertEqual(prepared, [('owner/archive', 1), ('owner/candidate', 1)])
        self.assertEqual(report['preparations'], 2)
        self.assertEqual(len(report['results']), 7)
        self.assertEqual(report['results'][0]['reason'], 'tree_budget')
        self.assertEqual(report['results'][-1]['status'], 'candidate_ready')
        deferred = [item for item in state['items'].values() if item['status'] == 'deferred']
        self.assertEqual(len(deferred), 5)
        self.assertTrue(all(item['attempts'] == 0 and
                            item['reason'] == 'sweep_preparation_budget' for item in deferred))

    def test_fewer_than_four_eligible_repositories_intentionally_underfill_the_sweep(self):
        prepared, report, _ = self.sweep([self.repository('candidate', 12, [1, 2, 3, 4])])
        self.assertEqual(prepared, [('owner/candidate', 1)])
        self.assertEqual(report['preparations'], 1)
        self.assertEqual([row['status'] for row in report['results']],
                         ['candidate_ready', 'deferred', 'deferred', 'deferred'])

    def test_global_four_budget_and_repository_priority_order_are_preserved(self):
        repositories = [self.repository(name, identity, [1, 2])
                        for identity, name in enumerate(('archive', 'b', 'c', 'd', 'e'), 12)]
        prepared, report, state = self.sweep(repositories)
        self.assertEqual(prepared, [('owner/' + name, 1) for name in ('archive', 'b', 'c', 'd')])
        self.assertEqual(report['preparations'], 4)
        self.assertEqual(len(report['results']), 10)
        self.assertEqual(sum(item['attempts'] for item in state['items'].values()), 4)
        self.assertEqual([row['repository'] for row in report['rollout']],
                         [repo['nameWithOwner'] for repo in repositories])

    def test_terminal_tree_holds_are_not_retried_and_do_not_spend_the_new_slot(self):
        archive = self.repository('archive', 12, range(1, 6))
        state = empty_state()
        for snapshot in archive['observations'][:4]:
            reconcile(snapshot, observe=lambda value: value,
                      prepare=lambda value: {'disposition': 'hold', 'reason': 'tree_budget'},
                      state=state, policy_digest=POLICY)
        old_items = copy.deepcopy(state['items'])
        prepared, report, state = self.sweep(
            [archive, self.repository('candidate', 13, [1])], state=state)
        self.assertEqual(prepared, [('owner/archive', 5), ('owner/candidate', 1)])
        self.assertEqual(report['preparations'], 2)
        self.assertTrue(all(state['items'][key] == item for key, item in old_items.items()))

    def test_next_sweep_advances_without_charging_unexecuted_work(self):
        repositories = [self.repository('archive', 12, [1, 2, 3]),
                        self.repository('candidate', 13, [1, 2, 3])]
        prepared, _, state = self.sweep(repositories)
        self.assertEqual(prepared, [('owner/archive', 1), ('owner/candidate', 1)])
        prepared, report, state = self.sweep(repositories, state=state)
        self.assertEqual(prepared, [('owner/archive', 2), ('owner/candidate', 2)])
        self.assertEqual(report['preparations'], 2)
        untouched = [item for item in state['items'].values() if item['snapshot']['number'] == 3]
        self.assertEqual(len(untouched), 2)
        self.assertTrue(all(item['attempts'] == 0 for item in untouched))

    def test_drafts_and_unknown_metadata_do_not_consume_the_repository_slot(self):
        repositories = [self.repository('archive', 12, [1, 2, 3], drafts=(1,), unknown=(2,)),
                        self.repository('candidate', 13, [1])]
        prepared, report, _ = self.sweep(repositories)
        self.assertEqual(prepared, [('owner/archive', 3), ('owner/candidate', 1)])
        archive = {row['number']: row for row in report['results']
                   if row['repository'] == 'owner/archive'}
        self.assertEqual(archive[1]['reason'], 'draft')
        self.assertEqual(archive[2]['reason'], 'mergeability_unknown')

    def test_changed_head_recheck_keeps_the_new_pair_deferred_without_another_attempt(self):
        repositories = [self.repository('archive', 12, [1]),
                        self.repository('candidate', 13, [1])]

        def refresh(api, snapshot):
            if snapshot['repository'] == 'owner/archive':
                return dict(snapshot, head_sha='d' * 40, head_ref_sha='d' * 40)
            return snapshot

        prepared, report, state = self.sweep(repositories, observe_current=refresh)
        self.assertEqual(prepared, [('owner/archive', 1), ('owner/candidate', 1)])
        self.assertEqual(report['preparations'], 2)
        archive = {item['snapshot']['head_sha']: item for item in state['items'].values()
                   if item['snapshot']['repository'] == 'owner/archive'}
        self.assertEqual(archive['a' * 40]['status'], 'superseded')
        self.assertEqual(archive['a' * 40]['attempts'], 1)
        self.assertEqual(archive['d' * 40]['status'], 'deferred')
        self.assertEqual(archive['d' * 40]['attempts'], 0)
        row = next(row for row in report['results'] if row['repository'] == 'owner/archive')
        self.assertEqual(row['head_sha'], 'd' * 40)
        self.assertEqual(row['initial_head_sha'], 'a' * 40)
        self.assertEqual(row['key'], operation_key(archive['d' * 40]['snapshot'], POLICY))
        self.assertEqual([item['status'] for item in row['history']], ['superseded', 'deferred'])

    def test_changed_base_report_matches_the_fresh_deferred_queue_item(self):
        repository = self.repository('archive', 12, [1])
        initial = repository['observations'][0]
        fresh = dict(initial, base_sha='d' * 40)
        _, report, state = self.sweep([repository], observe_current=lambda api, snapshot: fresh)
        row = report['results'][0]
        self.assertEqual(row['base_sha'], fresh['base_sha'])
        self.assertEqual(row['initial_base_sha'], initial['base_sha'])
        self.assertEqual(row['key'], operation_key(fresh, POLICY))
        self.assertEqual(state['items'][row['key']]['snapshot'], fresh)
        self.assertEqual(state['items'][row['key']]['attempts'], 0)

    def test_complete_discovery_prunes_old_pairs_without_resetting_current_holds(self):
        repository = self.repository('archive', 12, [1, 2])
        current, pending = repository['observations']
        state = empty_state()
        for snapshot, policy in ((current, POLICY), (dict(current, draft=True), '2' * 64),
                                 (dict(current, draft=True, head_sha='d' * 40, head_ref_sha='d' * 40), POLICY),
                                 (dict(current, draft=True, number=99), POLICY)):
            reconcile(snapshot, observe=lambda value: value,
                      prepare=lambda _: {'disposition': 'hold', 'reason': 'tree_budget'},
                      state=state, policy_digest=policy)
        current_key = operation_key(current, POLICY)
        original = copy.deepcopy(state['items'][current_key])
        prepared, report, state = self.sweep([repository], state=state)
        self.assertEqual(prepared, [('owner/archive', 2)])
        self.assertEqual(report['queue_pruned_items'], 3)
        self.assertEqual(set(state['items']), {current_key, operation_key(pending, POLICY)})
        self.assertEqual(state['items'][current_key], original)
        self.assertTrue(report['results'][0]['deduplicated'])

    def test_policy_updates_preserve_spent_history_and_require_fresh_preparation(self):
        repository = self.repository('candidate', 12, [1])
        state = empty_state()
        for revision in range(1, 9):
            policy = f'{revision:064x}'
            prepared, report, state = self.sweep([repository], state=state, policy=policy)
            self.assertEqual(prepared, [('owner/candidate', 1)])
            self.assertEqual(report['queue_pruned_items'], 0)
            self.assertEqual(len(state['items']), revision)
            current_key = operation_key(repository['observations'][0], policy)
            self.assertEqual(state['items'][current_key]['policy_sha256'], policy)

    def test_reappearing_head_pairs_reuse_terminal_holds_without_resetting_attempts(self):
        repository = self.repository('archive', 12, [1])
        original = repository['observations'][0]
        state, calls = empty_state(), []
        for head in ('a', 'd', 'a', 'd', 'a'):
            current = dict(original, head_sha=head * 40, head_ref_sha=head * 40)
            selected, _, state = self.sweep([dict(repository, observations=[current])], state=state)
            calls.extend(selected)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(state['items']), 2)
        self.assertTrue(all(item['attempts'] == 1 and item['reason'] == 'tree_budget'
                            for item in state['items'].values()))

    def test_policy_rollback_reuses_the_original_completed_result(self):
        repository = self.repository('candidate', 12, [1])
        state, calls = empty_state(), []
        for policy in (POLICY, '2' * 64, POLICY):
            selected, report, state = self.sweep([repository], state=state, policy=policy)
            calls.extend(selected)
        self.assertEqual(len(calls), 2)
        self.assertEqual(report['results'][0]['status'], 'candidate_ready')
        self.assertTrue(report['results'][0]['deduplicated'])
        self.assertEqual(len(state['items']), 2)

    def test_close_and_reopen_preserve_completed_work_and_attempt_counters(self):
        repository = self.repository('archive', 12, [1])
        _, _, state = self.sweep([repository])
        original = copy.deepcopy(state)
        selected, _, state = self.sweep([dict(repository, observations=[])], state=state)
        self.assertEqual(selected, [])
        self.assertEqual(state, original)
        selected, report, state = self.sweep([repository], state=state)
        self.assertEqual(selected, [])
        self.assertEqual(state, original)
        self.assertTrue(report['results'][0]['deduplicated'])

    def test_failed_discovery_never_prunes_or_publishes_the_retained_queue(self):
        repository = self.repository('archive', 12, [1])
        _, _, state = self.sweep([repository])
        previous, saved = copy.deepcopy(state), []
        store = SimpleNamespace(load=lambda: state, save=lambda value: saved.append(value))
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'report'
            with patch('merge_conflict_github.API', return_value=SimpleNamespace(calls=0)), \
                    patch('merge_conflict_github.QueueStore', return_value=store), \
                    patch('merge_conflict_github.discover', side_effect=ControllerError('graphql_incomplete')), \
                    redirect_stdout(io.StringIO()):
                code = main(['--public-owner', 'owner', '--persist-public-queue', '--output', str(output)])
            report = json.loads((output / 'summary.json').read_text())
        self.assertEqual(code, 2)
        self.assertFalse(report['coverage_complete'])
        self.assertEqual(report['error'], 'graphql_incomplete')
        self.assertEqual(saved, [])
        self.assertEqual(state, previous)

    def test_zero_or_one_global_budget_never_charges_an_unexecuted_attempt(self):
        repositories = [self.repository('archive', 12, [1, 2]),
                        self.repository('candidate', 13, [1, 2])]
        for limit in (0, 1):
            with self.subTest(limit=limit):
                prepared, report, state = self.sweep(repositories, limit=limit)
                self.assertEqual(len(prepared), limit)
                self.assertEqual(report['preparations'], limit)
                self.assertEqual(sum(item['attempts'] for item in state['items'].values()), limit)
                self.assertEqual(len(report['results']), 4)


class QueueTests(unittest.TestCase):
    def state(self, private=False):
        repo, pr = fixture()
        snap = normalize(dict(repo, isPrivate=private), pr)
        state = empty_state()
        reconcile(snap, observe=lambda _: snap, prepare=lambda _: {'disposition': 'hold', 'reason': 'protected_path'},
                  state=state, policy_digest=POLICY)
        return state

    def load_responses(self, state=None, raw=None):
        raw = canonical(self.state() if state is None else state) if raw is None else raw
        blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw,
                            usedforsecurity=False).hexdigest()
        tree_raw = b'100644 queue.json\0' + bytes.fromhex(blob)
        tree = hashlib.sha1(b'tree ' + str(len(tree_raw)).encode() + b'\0' + tree_raw,
                            usedforsecurity=False).hexdigest()
        return [{'private': False}, {'object': {'type': 'commit', 'sha': 'a' * 40}},
                {'sha': 'a' * 40, 'tree': {'sha': tree}},
                {'sha': tree, 'truncated': False, 'tree': [
                    {'path': 'queue.json', 'mode': '100644', 'type': 'blob',
                     'sha': blob, 'size': len(raw)}]},
                {'sha': blob, 'size': len(raw), 'encoding': 'base64',
                 'content': base64.encodebytes(raw).decode('ascii')}]

    def test_large_valid_queue_loads_by_immutable_blob_and_keeps_charged_history(self):
        template = next(iter(self.state()['items'].values()))
        state = empty_state()
        for number in range(1, 1801):
            item = copy.deepcopy(template)
            item['snapshot']['number'] = number
            state['items'][operation_key(item['snapshot'], POLICY)] = item
        raw = canonical(state)
        self.assertGreater(len(raw), 1024 * 1024)
        self.assertLess(len(raw), 2 * 1024 * 1024)
        responses = self.load_responses(raw=raw)
        api = FakeAPI(responses)
        store = QueueStore(api, CENTRAL)
        self.assertEqual(store.load(), state)
        self.assertEqual(store.save(state), 'a' * 40)
        self.assertEqual(len(api.calls), 5)
        self.assertTrue(all(call[0] == 'GET' for call in api.calls))
        self.assertEqual(api.calls[2][1], '/repos/' + CENTRAL + '/git/commits/' + 'a' * 40)
        self.assertEqual(api.calls[3][1], '/repos/' + CENTRAL + '/git/trees/' + responses[3]['sha'])
        self.assertEqual(api.calls[4][1], '/repos/' + CENTRAL + '/git/blobs/' + responses[4]['sha'])
        self.assertFalse(any('/contents/' in call[1] for call in api.calls))
        self.assertEqual(sum(item['attempts'] for item in state['items'].values()), 1800)

    def test_queue_decoded_byte_limit_is_inclusive_and_checked_before_blob_download(self):
        raw = canonical(empty_state())
        raw += b' ' * (2 * 1024 * 1024 - len(raw))
        self.assertEqual(QueueStore(FakeAPI(self.load_responses(raw=raw)), CENTRAL).load(), empty_state())
        responses = self.load_responses()
        responses[3]['tree'][0]['size'] = 2 * 1024 * 1024 + 1
        api = FakeAPI(responses)
        with self.assertRaisesRegex(ControllerError, 'queue_bytes_budget'):
            QueueStore(api, CENTRAL).load()
        self.assertEqual(len(api.calls), 4)
        self.assertTrue(all(call[0] == 'GET' for call in api.calls))

    def test_queue_ref_commit_and_root_tree_must_match_the_exact_regular_leaf(self):
        mutations = [
            ('ref_type', lambda r: r[1]['object'].update(type='tag')),
            ('commit_sha', lambda r: r[2].update(sha='b' * 40)),
            ('tree_sha', lambda r: r[3].update(sha='b' * 40)),
            ('truncated', lambda r: r[3].update(truncated=True)),
            ('missing_truncation', lambda r: r[3].pop('truncated')),
            ('extra_leaf', lambda r: r[3]['tree'].append(dict(r[3]['tree'][0], path='extra.json'))),
            ('wrong_path', lambda r: r[3]['tree'][0].update(path='other.json')),
            ('symlink', lambda r: r[3]['tree'][0].update(mode='120000')),
            ('executable', lambda r: r[3]['tree'][0].update(mode='100755')),
            ('subtree', lambda r: r[3]['tree'][0].update(type='tree', mode='040000')),
            ('boolean_size', lambda r: r[3]['tree'][0].update(size=True)),
            ('negative_size', lambda r: r[3]['tree'][0].update(size=-1)),
            ('tree_hash', lambda r: (r[2]['tree'].update(sha='b' * 40), r[3].update(sha='b' * 40))),
        ]
        for name, mutate in mutations:
            with self.subTest(name=name):
                responses = self.load_responses()
                mutate(responses)
                api = FakeAPI(responses)
                store = QueueStore(api, CENTRAL)
                with self.assertRaises(ControllerError):
                    store.load()
                self.assertLessEqual(len(api.calls), 4)
                self.assertTrue(all(call[0] == 'GET' for call in api.calls))
                self.assertIsNone(store.head)
                self.assertIsNone(store.loaded_digest)

    def test_queue_blob_identity_size_encoding_and_content_are_all_bound(self):
        mutations = [
            ('blob_sha', lambda r: r[4].update(sha='b' * 40)),
            ('blob_size', lambda r: r[4].update(size=r[4]['size'] + 1)),
            ('size_type', lambda r: r[4].update(size=True)),
            ('encoding_none', lambda r: r[4].update(encoding='none', content='')),
            ('invalid_base64', lambda r: r[4].update(content='not-base64!')),
            ('content_type', lambda r: r[4].update(content=[])),
            ('decoded_size', lambda r: r[4].update(content=base64.b64encode(b'{}').decode())),
            ('blob_hash', lambda r: r[4].update(content=base64.b64encode(
                canonical(self.state()).replace(b'owner/project', b'owner/projecx')).decode())),
        ]
        for name, mutate in mutations:
            with self.subTest(name=name):
                responses = self.load_responses()
                mutate(responses)
                api = FakeAPI(responses)
                store = QueueStore(api, CENTRAL)
                with self.assertRaisesRegex(ControllerError, 'invalid_queue_content'):
                    store.load()
                self.assertTrue(all(call[0] == 'GET' for call in api.calls))
                self.assertIsNone(store.head)
                self.assertIsNone(store.loaded_digest)

    def test_oversized_encoded_queue_is_refused_before_decode(self):
        responses = self.load_responses()
        responses[4]['content'] = base64.b64encode(b'x' * (2 * 1024 * 1024 + 3)).decode()
        with self.assertRaisesRegex(ControllerError, 'queue_bytes_budget'):
            QueueStore(FakeAPI(responses), CENTRAL).load()

    def test_blob_identity_does_not_replace_strict_json_and_state_validation(self):
        for raw in (b'{"schema_version":1,"schema_version":1,"items":{}}',
                    b'{"schema_version":1,"items":[]}', b'{"schema_version":NaN,"items":{}}'):
            with self.subTest(raw=raw):
                api = FakeAPI(self.load_responses(raw=raw))
                store = QueueStore(api, CENTRAL)
                with self.assertRaises(ControllerError):
                    store.load()
                self.assertTrue(all(call[0] == 'GET' for call in api.calls))
                self.assertIsNone(store.loaded_digest)

    def test_only_an_absent_state_ref_means_an_empty_queue(self):
        api = FakeAPI([{'private': False}, TransportError('api_unavailable', 404)])
        store = QueueStore(api, CENTRAL)
        self.assertEqual(store.load(), empty_state())
        self.assertEqual(len(api.calls), 2)
        self.assertIsNone(store.head)
        for stage in range(2, 5):
            with self.subTest(stage=stage):
                responses = self.load_responses()
                responses[stage] = TransportError('api_unavailable', 404)
                api = FakeAPI(responses)
                with self.assertRaises(TransportError):
                    QueueStore(api, CENTRAL).load()
                self.assertTrue(all(call[0] == 'GET' for call in api.calls))

    def test_private_queue_fails_before_any_remote_write(self):
        api = FakeAPI([])
        with self.assertRaises(ControllerError):
            QueueStore(api, CENTRAL).save(self.state(private=True))
        self.assertEqual(api.calls, [])

    def test_cannot_select_default_or_other_repository_for_queue(self):
        with self.assertRaises(ControllerError):
            QueueStore(FakeAPI([]), 'owner/project')

    def test_changed_queue_ref_is_not_overwritten_or_blindly_retried(self):
        api = FakeAPI([{'sha': 'a' * 40}, {'sha': 'b' * 40}, {'object': {'sha': 'd' * 40}}])
        store = QueueStore(api, CENTRAL)
        store.head = 'c' * 40
        with self.assertRaisesRegex(ControllerError, 'queue_concurrent_update'):
            store.save(self.state())
        self.assertFalse(any(call[0] == 'PATCH' for call in api.calls))
        self.assertEqual(api.calls[1][2]['parents'], ['c' * 40])

    def test_same_loaded_queue_avoids_empty_progress_commits(self):
        state = self.state()
        api = FakeAPI(self.load_responses(state))
        store = QueueStore(api, CENTRAL)
        loaded = store.load()
        self.assertEqual(store.save(loaded), 'a' * 40)
        self.assertEqual(len(api.calls), 5)

    def publication_responses(self, observed):
        return [{'sha': 'b' * 40}, {'sha': 'c' * 40},
                {'object': {'type': 'commit', 'sha': 'a' * 40}}, {},
                *[{'object': {'type': 'commit', 'sha': sha}} for sha in observed]]

    def test_candidate_sha_without_a_commit_object_cannot_receive_identity_credit(self):
        state = self.state()
        for malformed in ({'object': {'type': 'tag', 'sha': 'c' * 40}},
                          {'object': {'sha': 'c' * 40}},
                          {'object': None}):
            with self.subTest(malformed=malformed):
                responses = self.publication_responses(['c' * 40])
                responses[-1] = malformed
                api = FakeAPI(self.load_responses(state) + responses)
                store = QueueStore(api, CENTRAL)
                current = store.load()
                current['items'].clear()
                with patch('merge_conflict_github.time.sleep') as sleep:
                    with self.assertRaisesRegex(ControllerError, 'queue_receiving_identity_mismatch'):
                        store.save(current)
                sleep.assert_not_called()
                self.assertEqual(store.publication['observed_heads'], [None])
                self.assertEqual(store.publication['status'], 'unverified')
                self.assertEqual(sum(call[0] == 'PATCH' for call in api.calls), 1)
                self.assertIsNone(store.head)

    def test_old_parent_readback_can_converge_without_another_mutation(self):
        state = self.state()
        api = FakeAPI(self.load_responses(state) + self.publication_responses(
            ['a' * 40, 'a' * 40, 'c' * 40]))
        store = QueueStore(api, CENTRAL)
        current = store.load()
        current['items'].clear()
        with patch('merge_conflict_github.time.sleep') as sleep:
            self.assertEqual(store.save(current), 'c' * 40)
        self.assertEqual([call.args for call in sleep.call_args_list], [(1,), (2,)])
        self.assertEqual(sum(call[0] == 'PATCH' for call in api.calls), 1)
        self.assertEqual(store.publication['observed_heads'], ['a' * 40, 'a' * 40, 'c' * 40])
        self.assertEqual(store.publication['parent_queue_commit'], 'a' * 40)
        self.assertEqual(store.publication['candidate_queue_commit'], 'c' * 40)
        self.assertEqual(store.publication['candidate_queue_tree'], 'b' * 40)
        self.assertEqual(store.publication['status'], 'identity_verified')

    def test_unconfirmed_publication_is_bounded_and_requires_a_fresh_load(self):
        state = self.state()
        api = FakeAPI(self.load_responses(state) + self.publication_responses(['a' * 40] * 3))
        store = QueueStore(api, CENTRAL)
        current = store.load()
        current['items'].clear()
        with patch('merge_conflict_github.time.sleep') as sleep:
            with self.assertRaisesRegex(ControllerError, 'queue_receiving_identity_mismatch'):
                store.save(current)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(sum(call[0] == 'PATCH' for call in api.calls), 1)
        self.assertEqual(store.publication['status'], 'unverified')
        self.assertEqual(store.publication['observed_heads'], ['a' * 40] * 3)
        self.assertIsNone(store.head)
        self.assertIsNone(store.loaded_digest)
        self.assertIsNone(store._loaded_state)
        self.assertIsNone(store._loaded_commit)
        requests = len(api.calls)
        with self.assertRaisesRegex(ControllerError, 'queue_reload_required'):
            store.save(current)
        self.assertEqual(len(api.calls), requests)
        received = self.load_responses(current)
        received[1]['object']['sha'] = received[2]['sha'] = 'c' * 40
        api.responses.extend(received)
        self.assertEqual(store.load(), current)
        self.assertEqual(store.save(current), 'c' * 40)
        self.assertEqual(sum(call[0] == 'PATCH' for call in api.calls), 1)

    def test_unexpected_receiving_ref_is_not_polled_or_adopted(self):
        state = self.state()
        for observed in ('d' * 40, 'not-a-sha'):
            with self.subTest(observed=observed):
                api = FakeAPI(self.load_responses(state) + self.publication_responses([observed]))
                store = QueueStore(api, CENTRAL)
                current = store.load()
                current['items'].clear()
                with patch('merge_conflict_github.time.sleep') as sleep:
                    with self.assertRaisesRegex(ControllerError, 'queue_receiving_identity_mismatch'):
                        store.save(current)
                sleep.assert_not_called()
                self.assertEqual(sum(call[0] == 'PATCH' for call in api.calls), 1)
                self.assertEqual(store.publication['observed_heads'],
                                 [observed if observed == 'd' * 40 else None])
                self.assertIsNone(store.head)

    def test_ambiguous_patch_response_keeps_candidate_identity_without_retry(self):
        state = self.state()
        responses = self.publication_responses([])
        responses[-1] = TransportError('api_transport_unavailable')
        api = FakeAPI(self.load_responses(state) + responses)
        store = QueueStore(api, CENTRAL)
        current = store.load()
        current['items'].clear()
        with self.assertRaisesRegex(TransportError, 'api_transport_unavailable'):
            store.save(current)
        self.assertEqual(sum(call[0] == 'PATCH' for call in api.calls), 1)
        self.assertEqual(store.publication['candidate_queue_commit'], 'c' * 40)
        self.assertEqual(store.publication['observed_heads'], [])
        self.assertEqual(store.publication['status'], 'unverified')
        self.assertIsNone(store.head)

    def test_failed_receiving_report_retains_identity_without_persistence_credit(self):
        publication = {'parent_queue_commit': 'a' * 40, 'candidate_queue_commit': 'c' * 40,
                       'candidate_queue_tree': 'b' * 40, 'observed_heads': ['a' * 40] * 3,
                       'status': 'unverified', 'scope': 'queue_ref_identity_only'}

        def save(state):
            raise ControllerError('queue_receiving_identity_mismatch')

        store = SimpleNamespace(load=empty_state, save=save, publication=publication)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'report'
            with patch('merge_conflict_github.API', return_value=SimpleNamespace(calls=9)), \
                    patch('merge_conflict_github.QueueStore', return_value=store), \
                    patch('merge_conflict_github.source_identity', return_value=POLICY), \
                    patch('merge_conflict_github.discover', return_value=[]), \
                    redirect_stdout(io.StringIO()):
                code = main(['--public-owner', 'owner', '--persist-public-queue', '--output', str(output)])
            report = json.loads((output / 'summary.json').read_text())
        self.assertEqual(code, 2)
        self.assertEqual(report['queue_status'], 'save_failed')
        self.assertEqual(report['queue_publication'], publication)
        self.assertIsNone(report['queue_commit'])
        self.assertFalse(report['agent_handoffs']['queue_persistence_observed'])
        self.assertFalse(report['coverage_complete'])
        self.assertFalse(report['model_execution'])
        self.assertFalse(report['write_authorized'])
        self.assertFalse(report['merge_authorized'])


    def test_retained_active_queue_keeps_the_complete_previous_commit_as_parent(self):
        original = self.state()
        current_key = next(iter(original['items']))
        old = dict(original['items'][current_key]['snapshot'], number=99, draft=True)
        reconcile(old, observe=lambda value: value,
                  prepare=lambda _: {'disposition': 'hold', 'reason': 'protected_path'},
                  state=original, policy_digest=POLICY)
        api = FakeAPI(self.load_responses(original) + [
            {'sha': 'b' * 40}, {'sha': 'c' * 40}, {'object': {'sha': 'a' * 40}},
            {}, {'object': {'type': 'commit', 'sha': 'c' * 40}}])
        store = QueueStore(api, CENTRAL)
        active = store.load()
        active['items'] = {current_key: active['items'][current_key]}
        self.assertEqual(store.save(active), 'c' * 40)
        self.assertEqual(api.calls[6][2]['parents'], ['a' * 40])
        self.assertEqual(api.calls[8][2], {'sha': 'c' * 40, 'force': False})
        uploaded = json.loads(api.calls[5][2]['tree'][0]['content'])
        self.assertEqual(uploaded, active)
        self.assertEqual(len(original['items']), 2)

    def test_retained_charged_history_exceeding_byte_limit_refuses_all_remote_writes(self):
        template = next(iter(self.state()['items'].values()))
        state = empty_state()
        for number in range(1, 4001):
            item = copy.deepcopy(template)
            item['snapshot']['number'] = number
            state['items'][operation_key(item['snapshot'], POLICY)] = item
        validate_state(state)
        self.assertGreater(len(canonical(state)), 2 * 1024 * 1024)
        api = FakeAPI([])
        store = QueueStore(api, CENTRAL)
        store.head = 'a' * 40
        before = copy.deepcopy(state)
        with self.assertRaisesRegex(ControllerError, 'queue_bytes_budget'):
            store.save(state)
        self.assertEqual(api.calls, [])
        self.assertEqual(store.head, 'a' * 40)
        self.assertEqual(state, before)

    def test_nonfastforward_server_rejection_has_no_force_fallback(self):
        api = FakeAPI([{'sha': 'a' * 40}, {'sha': 'b' * 40}, {'object': {'sha': 'c' * 40}},
                       TransportError('api_unavailable', 422)])
        store = QueueStore(api, CENTRAL)
        store.head = 'c' * 40
        with self.assertRaises(TransportError):
            store.save(self.state())
        self.assertEqual(api.calls[-1][2], {'sha': 'b' * 40, 'force': False})
        self.assertTrue(api.calls[-1][1].endswith('/git/refs/heads/automation/merge-conflicts-state'))


class TransportTests(unittest.TestCase):
    def test_mutation_error_keeps_only_one_bounded_native_request_id(self):
        native_id = '1C73:26D4:E2E500:1EF78F4:62EC2479'
        cases = [([native_id], native_id), ([native_id.lower()], native_id.lower()),
                 ([], None), ([''], None), (['private-secret'], None),
                 ([native_id + '\r\nprivate-secret'], None), ([native_id + ' '], None),
                 ([native_id, native_id], None), (['A' * 17 + ':B:C:D:E'], None),
                 ([':'.join(['A' * 16] * 5)], ':'.join(['A' * 16] * 5)),
                 ([':'.join(['A' * 16] * 6)], None), ([123], None)]
        for request_ids, expected in cases:
            with self.subTest(request_id_count=len(request_ids), accepted=expected is not None):
                response = io.BytesIO(b'{"errors":[{"message":"private-provider-detail"}]}')
                response.status, response.headers = 201, Message()
                response.headers['X-Unrelated'] = 'private-secret'
                for request_id in request_ids:
                    response.headers['X-GitHub-Request-Id'] = request_id
                opener = SimpleNamespace(open=lambda *args, **kwargs: response)
                api = API('invented-fixture-token', opener=opener)
                with self.assertRaises(MutationResponseError) as caught:
                    api.graphql_mutation('mutation{updateRefs{clientMutationId}}', {})
                self.assertEqual(caught.exception.observed_http_status, 201)
                self.assertEqual(caught.exception.status, 201)
                self.assertEqual(caught.exception.github_request_id, expected)
                self.assertEqual(str(caught.exception), 'graphql_incomplete')
                self.assertEqual(api.calls, 1)

    def test_missing_or_invalid_native_status_is_unknown(self):
        for status in (None, True, '200', 99, 600):
            with self.subTest(status=status):
                response = io.BytesIO(b'{"errors":[{"message":"untyped"}]}')
                if status is not None:
                    response.status = status
                api = API('invented-fixture-token', opener=SimpleNamespace(open=lambda *args, **kwargs: response))
                with self.assertRaises(MutationResponseError) as caught:
                    api.graphql_mutation('mutation{updateRefs{clientMutationId}}', {})
                self.assertIsNone(caught.exception.status)
                self.assertIsNone(caught.exception.observed_http_status)
                self.assertIsNone(caught.exception.github_request_id)
                self.assertEqual(api.calls, 1)

    def test_http_mutation_failure_keeps_trace_without_retry(self):
        headers = Message()
        headers['X-GitHub-Request-Id'] = '1C73:26D4:E2E500:1EF78F4:62EC2479'
        class Opener:
            def open(self, request, timeout):
                raise urllib.error.HTTPError(request.full_url, 502, 'private-provider-detail', headers, None)
        api = API('invented-fixture-token', opener=Opener())
        with patch('merge_conflict_github.time.sleep') as sleep:
            with self.assertRaises(TransportError) as caught:
                api.graphql_mutation('mutation{updateRefs{clientMutationId}}', {})
        self.assertEqual(caught.exception.status, 502)
        self.assertEqual(caught.exception.observed_http_status, 502)
        self.assertEqual(caught.exception.github_request_id, headers['X-GitHub-Request-Id'])
        self.assertEqual(str(caught.exception), 'api_unavailable')
        self.assertEqual(api.calls, 1)
        sleep.assert_not_called()

    def test_invalid_or_unreadable_mutation_body_preserves_response_trace(self):
        class Unreadable(io.BytesIO):
            def read(self, *args):
                raise OSError('private-read-failure')
        for response, code in [(io.BytesIO(b'{'), 'invalid_json'),
                               (io.BytesIO(b'{"data":{},"data":{}}'), 'invalid_json'),
                               (io.BytesIO(b'x' * (MAX_RESPONSE + 1)), 'api_bytes_budget'),
                               (Unreadable(), 'api_transport_unavailable')]:
            with self.subTest(code=code):
                response.status, response.headers = 200, Message()
                response.headers['X-GitHub-Request-Id'] = '1C73:26D4:E2E500:1EF78F4:62EC2479'
                api = API('invented-fixture-token', opener=SimpleNamespace(open=lambda *args, **kwargs: response))
                with self.assertRaisesRegex(TransportError, code) as caught:
                    api.graphql_mutation('mutation{updateRefs{clientMutationId}}', {})
                self.assertEqual(caught.exception.observed_http_status, 200)
                self.assertEqual(caught.exception.github_request_id, response.headers['X-GitHub-Request-Id'])
                self.assertIsNone(caught.exception.status)
                self.assertEqual(api.calls, 1)

    def test_trace_response_option_is_restricted_to_single_attempt_graphql(self):
        api = API('invented-fixture-token')
        for method, path, read_only, include_link in [
                ('GET', '/graphql', False, False), ('POST', '/repos/owner/project', False, False),
                ('POST', '/graphql', True, False), ('POST', '/graphql', False, True)]:
            with self.subTest(method=method, path=path, read_only=read_only, include_link=include_link):
                with self.assertRaisesRegex(TransportError, 'invalid_api_request'):
                    api.request(method, path, {'query': 'query{viewer{login}}', 'variables': {}},
                                include_trace=True, read_only_graphql=read_only, include_link=include_link)
        self.assertEqual(api.calls, 0)

    def test_gateway_failure_retries_only_read_operations_with_finite_budget(self):
        class Opener:
            def __init__(self):
                self.calls = 0
            def open(self, *args, **kwargs):
                self.calls += 1
                if self.calls < 3:
                    raise urllib.error.HTTPError('https://api.github.com/graphql', 502, 'fixture', {}, None)
                return io.BytesIO(b'{"data":{"user":{}}}')
        opener = Opener()
        with patch('merge_conflict_github.time.sleep') as sleep:
            api = API('invented-fixture-token', opener=opener)
            self.assertEqual(api.graphql('query{viewer{login}}', {}), {'user': {}})
            self.assertEqual(api.calls, 3)
            self.assertEqual([x.args[0] for x in sleep.call_args_list], [1, 2])
        opener = Opener()
        with patch('merge_conflict_github.time.sleep') as sleep:
            api = API('invented-fixture-token', opener=opener)
            with self.assertRaises(TransportError) as caught:
                api.request('POST', '/repos/owner/project/git/commits', {'tree': 'a' * 40})
            self.assertEqual(caught.exception.status, 502)
            self.assertEqual(api.calls, 1)
            sleep.assert_not_called()

    def test_json_duplicates_and_nonfinite_values_fail(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}'):
            with self.assertRaises(ControllerError):
                decode(raw)

    def test_response_budget_is_enforced_during_read(self):
        class Opener:
            def open(self, *args, **kwargs):
                return io.BytesIO(b'x' * (MAX_RESPONSE + 10))
        with self.assertRaisesRegex(TransportError, 'api_bytes_budget'):
            API('invented-fixture-token', opener=Opener()).request('GET', '/repos/owner/project')

    def test_graphql_partial_errors_fail_closed(self):
        api = API('invented-fixture-token')
        with patch.object(api, 'request', return_value={'data': {'user': {}}, 'errors': [{'message': 'private'}]}):
            with self.assertRaisesRegex(TransportError, 'graphql_incomplete'):
                api.graphql('query{viewer{login}}', {})


if __name__ == '__main__':
    unittest.main()
