"""Privacy-safe diagnostic regression for incomplete native PR observations."""

import copy
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from merge_conflict_controller import ControllerError
from merge_conflict_github import discover, main
from test_merge_conflict_controller import fixture
from test_merge_conflict_github import FakeAPI, connection


class MetadataDiagnosticTests(unittest.TestCase):
    def api(self, pr):
        repo, _ = fixture()
        return FakeAPI([{'user': {'repositories': connection([
            dict(repo, pullRequests=connection([pr]))])}}])

    def failure(self, pr, path, kind):
        api = self.api(pr)
        with self.assertRaisesRegex(ControllerError, 'incomplete_provider_metadata'):
            discover(api, owner='owner')
        self.assertEqual(api.discovery_progress['metadata_fault'],
                         {'field': path, 'problem': kind, 'origin': 'nested_pr'})
        self.assertEqual(len(api.calls), 1)
        return api

    def test_null_head_repository_has_specific_diagnostic(self):
        _, pr = fixture()
        pr['headRepository'] = None
        self.failure(pr, 'headRepository', 'null')

    def test_missing_head_ref_has_specific_diagnostic(self):
        _, pr = fixture()
        del pr['headRef']
        self.failure(pr, 'headRef', 'missing')

    def test_null_nested_target_and_wrong_shape_are_distinct(self):
        _, pr = fixture()
        pr['baseRef']['target'] = None
        self.failure(pr, 'baseRef.target', 'null')
        _, pr = fixture()
        pr['headRef']['target'] = ['private-fixture-value']
        self.failure(pr, 'headRef.target', 'wrong_shape')

    def test_invalid_label_node_never_exposes_label_contents(self):
        _, pr = fixture()
        pr['labels']['nodes'] = [{'name': None, 'private': 'never-export-me'}]
        api = self.failure(pr, 'labels.nodes.name', 'null')
        self.assertNotIn('never-export-me', json.dumps(api.discovery_progress))
        self.assertNotIn('owner/project', json.dumps(api.discovery_progress))

    def test_continuation_origin_and_existing_error_preserved(self):
        repo, pr = fixture()
        bad = copy.deepcopy(pr)
        bad['number'] = 2
        del bad['headRepository']['databaseId']
        api = FakeAPI([{'user': {'repositories': connection([
            dict(repo, pullRequests=connection([pr], 'next'))])}},
            {'repository': {'pullRequests': connection([bad])}}])
        with self.assertRaisesRegex(ControllerError, 'incomplete_provider_metadata'):
            discover(api, owner='owner')
        self.assertEqual(api.discovery_progress['metadata_fault'],
                         {'field': 'headRepository.databaseId', 'problem': 'missing',
                          'origin': 'paged_pr'})
        self.assertEqual(api.discovery_progress['responses_received'], 2)
        self.assertEqual(len(api.calls), 2)

    def test_failed_inventory_does_not_prepare_or_publish(self):
        _, pr = fixture()
        pr['headRepository'] = None
        api = self.api(pr)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / 'report'
            # Use the existing controller error handling and report path.
            with patch('merge_conflict_github.API', return_value=api), \
                    patch('merge_conflict_github.prepare') as prepare, \
                    patch('merge_conflict_github.source_identity', return_value='a' * 64), \
                    patch('merge_conflict_github.QueueStore') as store, \
                    redirect_stdout(io.StringIO()):
                store.return_value.load.return_value = {'items': {}}
                result = main(['--public-owner', 'owner', '--persist-public-queue',
                               '--prepare-limit', '0', '--output', str(out)])
            report = json.loads((out / 'summary.json').read_text())
            self.assertEqual(result, 2)
            self.assertIs(report['coverage_complete'], False)
            self.assertEqual(report['results'], [])
            self.assertIsNone(report['queue_commit'])
            self.assertEqual(report['error'], 'incomplete_provider_metadata')
            self.assertEqual(report['discovery_progress']['metadata_fault']['field'],
                             'headRepository')
            prepare.assert_not_called()
            store.return_value.save.assert_not_called()

    def point_recheck(self, direct_change=None, target=None, second_change=None):
        repo, pr = fixture()
        initial = dict(pr, baseRef=None)
        direct = dict(initial, state='OPEN', baseRefName='main')
        direct.update(direct_change or {})
        second = copy.deepcopy(direct)
        second.update(second_change or {})
        api = FakeAPI([
            {'user': {'repositories': connection([
                dict(repo, pullRequests=connection([initial]))])}},
            {'repository': dict(repo, pullRequest=direct)},
            {'repository': dict(repo, pullRequest=second, namedTarget=target)},
        ])
        with self.assertRaisesRegex(ControllerError, 'incomplete_provider_metadata'):
            discover(api, owner='owner')
        fault = api.discovery_progress['metadata_fault']
        self.assertEqual(fault, {'field': 'baseRef', 'problem': 'null', 'origin': 'nested_pr'})
        return api

    def test_null_base_ref_point_read_and_missing_named_target_stay_held(self):
        api = self.point_recheck()
        self.assertEqual(len(api.calls), 3)
        self.assertEqual(api.discovery_progress['base_ref_recheck'],
                         'native_ref_null_named_target_unavailable')
        self.assertEqual(api.calls[1][1], {'owner': 'owner', 'name': 'project', 'number': 1})
        self.assertEqual(api.calls[2][1]['qualifiedName'], 'refs/heads/main')

    def test_named_target_alone_cannot_replace_null_native_ref(self):
        api = self.point_recheck(target={'name': 'main', 'target': {'oid': 'c' * 40}})
        self.assertEqual(api.discovery_progress['base_ref_recheck'],
                         'native_ref_null_named_target_present')
        self.assertEqual(len(api.calls), 3)
        self.assertNotIn('owner/project', json.dumps(api.discovery_progress))
        self.assertNotIn('c' * 40, json.dumps(api.discovery_progress))

    def test_complete_corroborated_point_read_is_diagnostic_not_admission(self):
        _, pr = fixture()
        api = self.point_recheck(direct_change={'baseRef': pr['baseRef']},
                                 target={'name': 'main', 'target': {'oid': 'c' * 40}})
        self.assertEqual(api.discovery_progress['base_ref_recheck'],
                         'native_ref_and_named_target_present')
        self.assertEqual(len(api.calls), 3)

    def test_point_identity_change_stops_without_a_target_read(self):
        api = self.point_recheck(direct_change={'headRefOid': 'd' * 40})
        self.assertEqual(api.discovery_progress['base_ref_recheck'], 'identity_changed')
        self.assertEqual(len(api.calls), 2)

    def test_target_read_drift_never_reports_corroboration(self):
        _, pr = fixture()
        api = self.point_recheck(direct_change={'baseRef': pr['baseRef']},
                                 target={'name': 'main', 'target': {'oid': 'c' * 40}},
                                 second_change={'headRefOid': 'd' * 40})
        self.assertEqual(api.discovery_progress['base_ref_recheck'], 'identity_changed')
        self.assertEqual(len(api.calls), 3)


class UnavailableTargetInventoryTests(unittest.TestCase):
    def responses(self, *, change=None, target=None, second_change=None, tail=None):
        repo, pr = fixture()
        missing = dict(pr, baseRef=None)
        if change:
            missing.update(change)
        direct = dict(missing, state='OPEN', baseRefName='missing-target')
        confirmed = copy.deepcopy(direct)
        confirmed.update(second_change or {})
        later = dict(repo, databaseId=13, nameWithOwner='owner/later',
                     pullRequests=connection([dict(pr, number=2,
                                                   headRepository={'databaseId': 13})]))
        return [
            {'user': {'repositories': connection([
                dict(repo, pullRequests=connection([missing], 'more-prs'))], 'more-repos')}},
            {'repository': dict(repo, pullRequest=direct)},
            {'repository': dict(repo, pullRequest=confirmed, namedTarget=target)},
            {'repository': {'pullRequests': connection(
                [dict(pr, number=3)] if tail is None else tail)}},
            {'user': {'repositories': connection([later])}},
        ]

    def test_verified_unavailable_is_separate_from_repair_snapshot(self):
        api = FakeAPI(self.responses())
        rows = discover(api, owner='owner', account_unavailable=True)
        by_id = {row['databaseId']: row for row in rows}
        self.assertEqual(set(by_id), {12, 13})
        self.assertEqual([row['number'] for row in by_id[12]['observations']], [3])
        self.assertEqual([row['number'] for row in by_id[13]['observations']], [2])
        self.assertEqual(by_id[12]['unavailable_targets'], [
            {'repository': 'owner/project', 'repository_id': 12, 'number': 1,
             'status': 'held', 'reason': 'base_reference_unavailable',
             'reference_evidence': 'native_ref_null_named_target_unavailable'}])
        self.assertEqual(by_id[13]['unavailable_targets'], [])
        self.assertEqual(len(api.calls), 5)
        self.assertNotIn('owner/project', json.dumps(api.discovery_progress))

    def test_strict_caller_still_refuses_before_enumerating_later_pages(self):
        api = FakeAPI(self.responses())
        with self.assertRaisesRegex(ControllerError, 'incomplete_provider_metadata'):
            discover(api, owner='owner')
        self.assertEqual(len(api.calls), 3)

    def test_corroboration_does_not_admit_other_malformed_metadata(self):
        for change in ({'number': True}, {'mergeable': 'bogus'}, {'mergeable': None},
                       {'isDraft': None}, {'headRepository': {'databaseId': True}},
                       {'headRef': {'target': {'oid': 'd' * 40}}},
                       {'labels': {'nodes': [], 'pageInfo': {'hasNextPage': True}}},
                       {'reviewDecision': 7}, {'baseRefOid': 'invalid'}):
            with self.subTest(change=change), self.assertRaises(ControllerError):
                discover(FakeAPI(self.responses(change=change)), owner='owner',
                         account_unavailable=True)

    def test_unknown_or_inconsistent_recheck_still_fails_whole_inventory(self):
        for responses in (self.responses(target={'name': 'missing-target',
                                                 'target': {'oid': 'c' * 40}}),
                          self.responses(second_change={'headRefOid': 'f' * 40})):
            with self.subTest(responses=responses), self.assertRaises(ControllerError):
                discover(FakeAPI(responses), owner='owner', account_unavailable=True)

    def test_duplicates_and_budget_include_non_actionable_rows(self):
        _, pr = fixture()
        with self.assertRaisesRegex(ControllerError, 'duplicate_pull_request'):
            discover(FakeAPI(self.responses(tail=[pr])), owner='owner',
                     account_unavailable=True)
        with patch('merge_conflict_github.MAX_PRS', 2):
            with self.assertRaisesRegex(ControllerError, 'discovery_budget'):
                discover(FakeAPI(self.responses()), owner='owner', account_unavailable=True)

    def run_report(self, responses):
        api = FakeAPI(responses)
        state = {'items': {'preserve-me': {'attempts': 0}}}
        before = copy.deepcopy(state)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'report'
            with patch('merge_conflict_github.API', return_value=api), \
                    patch('merge_conflict_github.source_identity', return_value='a' * 64), \
                    patch('merge_conflict_github.QueueStore') as store, \
                    patch('merge_conflict_github.prepare') as prepare, \
                    patch('merge_conflict_github.reconcile') as reconcile, \
                    redirect_stdout(io.StringIO()):
                store.return_value.load.return_value = state
                result = main(['--public-owner', 'owner', '--persist-public-queue',
                               '--prepare-limit', '4', '--output', str(output)])
            report = json.loads((output / 'summary.json').read_text())
        self.assertEqual(result, 2)
        self.assertIs(report['coverage_complete'], False)
        self.assertIsNone(report['queue_commit'])
        self.assertEqual(report['results'], [])
        self.assertEqual(report['rollout'], [])
        self.assertEqual(state, before)
        self.assertNotIn('queue_pruned_items', report)
        prepare.assert_not_called()
        reconcile.assert_not_called()
        store.return_value.save.assert_not_called()
        return report

    def test_census_completes_but_existing_preparation_publication_gate_holds(self):
        report = self.run_report(self.responses())
        self.assertIs(report['enumeration_complete'], True)
        self.assertEqual(report['repositories_observed'], 2)
        self.assertEqual(report['open_prs_observed'], 3)
        self.assertEqual(report['repair_snapshots_observed'], 2)
        self.assertEqual(report['unavailable_target_count'], 1)
        self.assertEqual(report['unavailable_targets'][0]['number'], 1)
        self.assertEqual(report['error'], 'repair_snapshot_coverage_incomplete')

    def test_later_unknown_response_cannot_report_complete_enumeration(self):
        _, pr = fixture()
        bad = dict(pr, number=3, headRepository=None)
        report = self.run_report(self.responses(tail=[bad]))
        self.assertIs(report['enumeration_complete'], False)
        self.assertEqual(report['unavailable_targets'], [])
        self.assertNotIn('open_prs_observed', report)

    def test_single_repository_census_reports_unavailable_target(self):
        repo, pr = fixture()
        missing = dict(pr, baseRef=None)
        direct = dict(missing, state='OPEN', baseRefName='missing-target')
        api = FakeAPI([{'repository': repo},
                       {'repository': {'pullRequests': connection([missing])}},
                       {'repository': dict(repo, pullRequest=direct)},
                       {'repository': dict(repo, pullRequest=direct, namedTarget=None)}])
        rows = discover(api, repository='owner/project', account_unavailable=True)
        self.assertEqual(rows[0]['observations'], [])
        self.assertEqual(rows[0]['unavailable_targets'][0]['number'], 1)
        self.assertEqual(len(api.calls), 4)


class IsolatedRepositoryPlanTests(unittest.TestCase):
    def repository(self, number, name, *, unavailable=False, draft=False, count=1):
        from merge_conflict_controller import normalize
        repo, pr = fixture()
        repo.update(databaseId=number, nameWithOwner='owner/' + name)
        rows = [normalize(repo, dict(pr, number=i + 1, isDraft=draft,
                                    headRepository={'databaseId': number}))
                for i in range(count)]
        held = [{'repository': repo['nameWithOwner'], 'repository_id': number,
                 'number': count + 1, 'status': 'held',
                 'reason': 'base_reference_unavailable',
                 'reference_evidence': 'native_ref_null_named_target_unavailable'}] if unavailable else []
        return dict(repo, observations=rows, unavailable_targets=held)

    def run_plan(self, repositories, *, changes=None, flags=None, discovery_error=None):
        calls = []
        changes = {} if changes is None else changes
        api = FakeAPI([])

        def discovery(_api, *, repository=None, owner=None, account_unavailable=False):
            calls.append((repository, owner, account_unavailable))
            if owner is not None:
                if discovery_error:
                    raise discovery_error
                return copy.deepcopy(repositories)
            if repository in changes:
                value = changes[repository]
                if isinstance(value, Exception):
                    raise value
                return copy.deepcopy(value)
            row = next(r for r in repositories if r['nameWithOwner'] == repository)
            return [copy.deepcopy(row)]

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'report'
            argv = ['--public-owner', 'owner', '--isolate-complete-targets',
                    '--prepare-limit', '0', '--output', str(output)]
            argv += flags or []
            with (patch('merge_conflict_github.API', return_value=api),
                  patch('merge_conflict_github.discover', side_effect=discovery),
                  patch('merge_conflict_github.source_identity', return_value='a' * 64),
                  patch('merge_conflict_github.QueueStore') as store,
                  patch('merge_conflict_github.prepare') as prepare,
                  patch('merge_conflict_github.reconcile') as reconcile,
                  redirect_stdout(io.StringIO())):
                result = main(argv)
            report = json.loads((output / 'summary.json').read_text()) if output.exists() else None
            store.assert_not_called()
            prepare.assert_not_called()
            reconcile.assert_not_called()
        return result, report, calls

    def test_isolates_entire_affected_repo_and_rechecks_unaffected_repos(self):
        repos = [self.repository(12, 'affected', unavailable=True),
                 self.repository(13, 'healthy', count=2),
                 self.repository(14, 'draft', draft=True)]
        code, report, calls = self.run_plan(repos)
        self.assertEqual(code, 2)
        self.assertIs(report['enumeration_complete'], True)
        self.assertIs(report['coverage_complete'], False)
        self.assertEqual(report['error'], 'repair_snapshot_coverage_incomplete')
        self.assertEqual(report['results'], [])
        self.assertIsNone(report['queue_commit'])
        self.assertNotIn('queue_pruned_items', report)
        self.assertEqual(calls, [(None, 'owner', True), ('owner/healthy', None, False)])
        rows = {row['repository']: row for row in report['isolated_targets']}
        self.assertEqual(rows['owner/affected']['status'], 'held')
        self.assertEqual(rows['owner/affected']['reason'], 'repository_has_unavailable_target')
        self.assertEqual(rows['owner/healthy']['status'], 'scoped_recheck_passed')
        self.assertEqual(rows['owner/healthy']['candidate_number'], 1)
        self.assertEqual(rows['owner/draft']['reason'], 'no_eligible_target')
        for flag in ('write_authorized', 'merge_authorized', 'model_execution'):
            self.assertIs(report[flag], False)
        self.assertIs(report['isolated_execution_authorized'], False)

    def test_changed_pair_or_inventory_cannot_be_scoped_candidate(self):
        good = self.repository(13, 'healthy', count=2)
        for change in ('head', 'base', 'new_pr', 'draft', 'private', 'id'):
            with self.subTest(change=change):
                fresh = copy.deepcopy(good)
                if change == 'head':
                    fresh['observations'][0]['head_sha'] = 'd' * 40
                elif change == 'base':
                    fresh['observations'][0]['base_sha'] = 'd' * 40
                elif change == 'new_pr':
                    fresh['observations'].pop()
                elif change == 'draft':
                    fresh['observations'][0]['draft'] = True
                elif change == 'private':
                    fresh['isPrivate'] = True
                    fresh['nameWithOwner'] = 'owner/private-fixture-secret'
                else:
                    fresh['databaseId'] = 99
                code, report, _ = self.run_plan(
                    [self.repository(12, 'affected', unavailable=True), good],
                    changes={'owner/healthy': [fresh]})
                self.assertEqual(code, 2)
                row = report['isolated_targets'][1]
                self.assertEqual(row['status'], 'held')
                self.assertIsNone(row['candidate_number'])
                self.assertNotIn('private-fixture-secret', json.dumps(report))

    def test_unknown_recheck_is_local_hold_and_later_repo_is_checked(self):
        from merge_conflict_github import TransportError
        repos = [self.repository(12, 'affected', unavailable=True),
                 self.repository(13, 'broken'), self.repository(14, 'healthy')]
        code, report, calls = self.run_plan(
            repos, changes={'owner/broken': TransportError('api_unavailable', 404)})
        self.assertEqual(code, 2)
        self.assertEqual([r['status'] for r in report['isolated_targets']],
                         ['held', 'held', 'scoped_recheck_passed'])
        self.assertEqual(calls[-1], ('owner/healthy', None, False))

    def test_rate_limit_or_global_budget_stops_further_rechecks(self):
        from merge_conflict_github import TransportError
        repos = [self.repository(12, 'affected', unavailable=True),
                 self.repository(13, 'a'), self.repository(14, 'b')]
        for error in (TransportError('api_rate_limited', 429), TransportError('api_budget')):
            with self.subTest(error=str(error)):
                _, report, calls = self.run_plan(repos, changes={'owner/a': error})
                self.assertEqual(len(calls), 2)
                self.assertEqual(report['isolated_targets'][-1]['status'], 'held')

    def test_recheck_budget_is_four_repositories_not_four_prs_each(self):
        repos = [self.repository(12, 'affected', unavailable=True)] + [
            self.repository(n, 'r' + str(n), count=3) for n in range(13, 19)]
        _, report, calls = self.run_plan(repos)
        self.assertEqual(len(calls), 5)
        self.assertEqual(sum(r['status'] == 'scoped_recheck_passed'
                             for r in report['isolated_targets']), 4)

    def test_incomplete_census_never_reaches_isolation(self):
        code, report, calls = self.run_plan([], discovery_error=ControllerError('graphql_incomplete'))
        self.assertEqual(code, 2)
        self.assertIs(report['enumeration_complete'], False)
        self.assertEqual(report['isolated_targets'], [])
        self.assertEqual(len(calls), 1)

    def test_isolation_never_combines_with_prepare_or_persistence(self):
        for flags in (['--persist-public-queue'], ['--prepare-limit', '1']):
            with self.subTest(flags=flags):
                code, report, calls = self.run_plan([], flags=flags)
                self.assertEqual(code, 2)
                self.assertEqual(calls, [])

    def test_full_census_does_not_implicitly_execute_any_candidate(self):
        code, report, calls = self.run_plan([self.repository(13, 'healthy')])
        self.assertEqual(code, 0)
        self.assertIs(report['coverage_complete'], True)
        self.assertEqual(report['results'], [])
        self.assertEqual(report['isolated_targets'][0]['status'], 'scoped_recheck_passed')
        self.assertEqual(len(calls), 2)

    def test_malformed_initial_inventory_prevents_all_scoped_rechecks(self):
        invalid = self.repository(13, 'invalid')
        invalid['observations'][0]['review_decision'] = 7
        code, report, calls = self.run_plan([self.repository(12, 'healthy'), invalid])
        self.assertEqual(code, 2)
        self.assertEqual(report['isolated_targets'], [])
        self.assertIs(report['coverage_complete'], False)
        self.assertEqual(len(calls), 1)

    def test_duplicate_repo_identity_prevents_all_scoped_rechecks(self):
        code, report, calls = self.run_plan(
            [self.repository(12, 'healthy'), self.repository(12, 'duplicate')])
        self.assertEqual(code, 2)
        self.assertEqual(report['isolated_targets'], [])
        self.assertEqual(len(calls), 1)

    def test_recheck_plan_does_not_choose_an_ineligible_pr(self):
        repo = self.repository(13, 'healthy', count=3)
        repo['observations'][0]['hold_label'] = True
        repo['observations'][1]['labels_incomplete'] = True
        code, report, _ = self.run_plan([repo])
        self.assertEqual(code, 0)
        row = report['isolated_targets'][0]
        self.assertEqual(row['candidate_number'], 3)
        self.assertEqual(row['head_sha'], repo['observations'][2]['head_sha'])
        self.assertEqual(row['base_sha'], repo['observations'][2]['base_sha'])
        self.assertEqual(report['preparations'], 0)
