"""Persisted FIFO preparation service, without model or consumer write authority."""

import copy
import io
import json
import os
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from merge_conflict_controller import (ControllerError, FAIR_PREPARATION_SCHEMA, MAX_SERVICE_TICKET,
    canonical, empty_state, fair_preparation_plan, normalize, operation_key,
    record_preparation_service, validate_preparation_queue, validate_state)
from merge_conflict_github import CENTRAL, QueueStore, continuation_context, main, source_identity
from test_merge_conflict_controller import POLICY, fixture
from test_queue_continuation_publication import LocalGitAPI, READER_FLOOR
import test_central_ci_continuation as central
import test_public_ci_failure_intake as intake


def repository(identity, numbers=(1,), generation=1):
    repo, pr = fixture()
    repo.update(databaseId=identity, nameWithOwner=f'owner/project-{identity:03d}')
    pr['headRepository']['databaseId'] = identity
    pr['headRefOid'] = f'{generation:040x}'
    pr['headRef']['target']['oid'] = pr['headRefOid']
    pr['baseRefOid'] = pr['baseRef']['target']['oid']
    return dict(repo, observations=[normalize(repo, dict(pr, number=number))
                                   for number in numbers], unavailable_targets=[])


def planned(state, repositories):
    queue, ordered = fair_preparation_plan(repositories, state, POLICY)
    return dict(state, schema_version=FAIR_PREPARATION_SCHEMA, preparation_queue=queue), ordered


class FairPreparationTests(unittest.TestCase):
    def sweep(self, repositories, *, state=None, limit=4, fair=True, save_error=None,
              observe_current=None, preparation_error=None):
        state = empty_state() if state is None else state
        prepared, saves = [], []

        def prepare(api, snapshot, output):
            prepared.append(copy.deepcopy(snapshot))
            if preparation_error:
                raise preparation_error
            return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'e' * 40}

        def save(value, **options):
            if save_error:
                raise save_error
            saves.append((copy.deepcopy(value), options))
            return 'f' * 40

        store = SimpleNamespace(load=lambda: state, save=save)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'report'
            argv = ['--public-owner', 'owner', '--persist-public-queue',
                    '--prepare-limit', str(limit), '--output', str(output)]
            if fair:
                argv.append('--fair-preparation')
            with patch('merge_conflict_github.API', return_value=SimpleNamespace(calls=0)), \
                    patch('merge_conflict_github.source_identity', return_value=POLICY), \
                    patch('merge_conflict_github.discover', return_value=repositories), \
                    patch('merge_conflict_github.QueueStore', return_value=store), \
                    patch('merge_conflict_github.prepare', side_effect=prepare), \
                    patch('merge_conflict_github.observe',
                          side_effect=observe_current or (lambda api, snapshot: snapshot)), \
                    redirect_stdout(io.StringIO()):
                code = main(argv)
            report = json.loads((output / 'summary.json').read_text())
        return SimpleNamespace(code=code, report=report, state=state,
                               prepared=prepared, saves=saves)

    def test_planner_is_deterministic_without_mutating_inputs(self):
        repos = [repository(3, (3, 1, 2)), repository(1), repository(2)]
        state = empty_state()
        before = copy.deepcopy((repos, state))
        queue, ordered = fair_preparation_plan(repos, state, POLICY)
        self.assertEqual([row['databaseId'] for row in ordered], [1, 2, 3])
        self.assertEqual([row['number'] for row in ordered[2]['observations']], [1, 2, 3])
        self.assertEqual((repos, state), before)
        self.assertEqual((queue, ordered), fair_preparation_plan(list(reversed(repos)), state, POLICY))

    def test_changing_heads_cannot_monopolise_repository_slots_after_restart(self):
        state, counts = empty_state(), Counter()
        for generation in range(1, 7):
            result = self.sweep([repository(identity, generation=generation)
                                 for identity in range(1, 7)], state=state)
            self.assertEqual(result.code, 0)
            self.assertEqual(result.report['preparations'], 4)
            self.assertEqual(len({row['repository_id'] for row in result.prepared}), 4)
            counts.update(row['repository_id'] for row in result.prepared)
            self.assertLessEqual(max(counts.get(i, 0) for i in range(1, 7))
                                 - min(counts.get(i, 0) for i in range(1, 7)), 1)
            state = json.loads(canonical(result.saves[0][0]))
            validate_state(state)
        self.assertEqual(dict(counts), {identity: 4 for identity in range(1, 7)})

    def test_repository_and_subject_service_under_sustained_new_revisions(self):
        state, counts = empty_state(), Counter()
        for generation in range(1, 10):
            result = self.sweep([repository(identity, (1, 2, 3), generation)
                                 for identity in range(1, 7)], state=state)
            self.assertEqual(result.report['preparations'], 4)
            counts.update((row['repository_id'], row['number']) for row in result.prepared)
            state = json.loads(canonical(result.saves[0][0]))
        self.assertEqual(len(counts), 18)
        self.assertEqual(set(counts.values()), {2})

    def test_continual_repository_arrivals_join_behind_existing_waiters(self):
        state, service = empty_state(), []
        for generation in range(1, 9):
            # More new work arrives than a one-slot sweep can service.
            repos = [repository(identity, generation=generation)
                     for identity in range(1, 5 + generation * 2)]
            result = self.sweep(repos, state=state, limit=1)
            service.append(result.prepared[0]['repository_id'])
            state = json.loads(canonical(result.saves[0][0]))
        self.assertEqual(service[:6], list(range(1, 7)))
        self.assertIn(7, service)

    def test_continual_pr_arrivals_do_not_postpone_waiting_prs_or_reset_heads(self):
        state, service = empty_state(), []
        for generation in range(1, 8):
            result = self.sweep([repository(1, range(1, 5 + generation * 2), generation)],
                                state=state, limit=1)
            service.append(result.prepared[0]['number'])
            state = json.loads(canonical(result.saves[0][0]))
        self.assertEqual(service[:6], list(range(1, 7)))

    def test_stable_terminal_work_deduplicates_and_backlog_drains(self):
        state, service = empty_state(), []
        repos = [repository(identity, (1, 2)) for identity in range(1, 7)]
        for _ in range(3):
            result = self.sweep(repos, state=state)
            service.extend((row['repository_id'], row['number']) for row in result.prepared)
            state = json.loads(canonical(result.saves[0][0]))
        self.assertEqual(len(service), 12)
        self.assertEqual(len(set(service)), 12)
        final = self.sweep(repos, state=state)
        self.assertEqual(final.report['preparations'], 0)
        self.assertTrue(all(row['deduplicated'] for row in final.report['results']))
        self.assertEqual(final.state['preparation_queue']['repositories'], [])

    def test_zero_capacity_and_refusal_do_not_advance_service_tickets(self):
        repos = [repository(identity) for identity in range(1, 4)]
        state, _ = planned(empty_state(), repos)
        before = copy.deepcopy(state['preparation_queue'])
        result = self.sweep(repos, state=state, limit=0)
        self.assertEqual(result.report['preparations'], 0)
        self.assertEqual(result.state['preparation_queue'], before)
        self.assertTrue(all(item['attempts'] == 0 for item in result.state['items'].values()))

    def test_actual_failed_preparation_counts_but_failed_save_is_not_persistence(self):
        repos = [repository(identity) for identity in range(1, 3)]
        state, _ = planned(empty_state(), repos)
        before = copy.deepcopy(state['preparation_queue'])
        result = self.sweep(repos, state=state, limit=1,
                            preparation_error=ControllerError('git_timeout'),
                            save_error=ControllerError('queue_concurrent_update'))
        self.assertEqual(len(result.prepared), 1)
        self.assertNotEqual(result.state['preparation_queue'], before)
        self.assertEqual(result.code, 2)
        self.assertEqual(result.report['queue_status'], 'save_failed')
        self.assertIs(result.report['selection']['cursor_persistence_observed'], False)
        self.assertEqual(result.saves, [])

    def test_unknown_and_holds_do_not_consume_slots_or_become_clear(self):
        repo = repository(1, (1, 2, 3, 4))
        repo['observations'][0]['draft'] = True
        repo['observations'][1].update(mergeable='MERGEABLE', merge_state='CLEAN')
        repo['observations'][2].update(mergeable='UNKNOWN', merge_state='UNKNOWN')
        result = self.sweep([repo])
        self.assertEqual([row['number'] for row in result.prepared], [4])
        statuses = {row['number']: row['status'] for row in result.report['results']}
        self.assertEqual(statuses, {1: 'held', 2: 'clear', 3: 'deferred', 4: 'candidate_ready'})

    def test_unknown_refresh_can_enter_existing_scheduled_subject(self):
        repo = repository(1)
        repo['observations'][0].update(mergeable='UNKNOWN', merge_state='UNKNOWN')
        result = self.sweep([repo], observe_current=lambda api, snapshot:
                            dict(snapshot, mergeable='CONFLICTING', merge_state='DIRTY'))
        self.assertEqual(result.report['preparations'], 1)
        self.assertEqual(result.report['results'][0]['status'], 'candidate_ready')

    def test_incomplete_detection_leaves_prior_state_and_cursor_unchanged(self):
        repo = repository(1)
        state, _ = planned(empty_state(), [repo])
        before = copy.deepcopy(state)
        repo['unavailable_targets'] = [{'repository_id': 1, 'number': 2}]
        result = self.sweep([repo], state=state)
        self.assertEqual(result.code, 2)
        self.assertEqual(result.prepared, [])
        self.assertEqual(result.saves, [])
        self.assertEqual(result.state, before)

    def test_absent_flag_keeps_schema_one(self):
        result = self.sweep([repository(1)], fair=False)
        self.assertEqual(result.code, 0)
        self.assertEqual(result.state['schema_version'], 1)
        self.assertEqual(result.saves[0][1], {})
        self.assertNotIn('selection', result.report)

    def test_option_rejects_repository_ephemeral_and_isolated_scopes(self):
        scopes = [(['--repository', 'owner/project'], []),
                  (['--public-owner', 'owner'], []),
                  (['--public-owner', 'owner', '--persist-public-queue'],
                   ['--isolate-complete-targets', '--prepare-limit', '0'])]
        for scope, extra in scopes:
            with self.subTest(scope=scope, extra=extra), tempfile.TemporaryDirectory() as temporary:
                output = Path(temporary) / 'report'
                with patch('merge_conflict_github.API') as api, redirect_stdout(io.StringIO()) as printed:
                    code = main(scope + extra + ['--fair-preparation', '--output', str(output)])
                self.assertEqual(code, 2)
                self.assertEqual(json.loads(printed.getvalue())['error'], 'invalid_fair_preparation_scope')
                api.assert_not_called()

    def test_closed_and_held_subjects_leave_the_roster_without_erasing_attempt_history(self):
        first = self.sweep([repository(1, (1, 2)), repository(2)], limit=1)
        history = copy.deepcopy(first.state['items'])
        remaining = repository(1, (1, 2), generation=2)
        remaining['observations'][0]['draft'] = True
        state, _ = planned(first.state, [remaining])
        self.assertEqual([row['repository_id'] for row in state['preparation_queue']['repositories']], [1])
        self.assertEqual([row['number'] for row in state['preparation_queue']['repositories'][0]['subjects']], [2])
        self.assertEqual(state['items'], history)

    def test_exhausted_ticket_capacity_stops_before_charging_any_attempt(self):
        repos = [repository(1)]
        state, _ = planned(empty_state(), repos)
        state['preparation_queue']['next_ticket'] = MAX_SERVICE_TICKET - 1
        before = copy.deepcopy(state)
        result = self.sweep(repos, state=state)
        self.assertEqual(result.code, 2)
        self.assertEqual(result.report['error'], 'preparation_ticket_budget')
        self.assertEqual(result.report['preparations'], 0)
        self.assertEqual(result.prepared, [])
        self.assertEqual(result.saves, [])
        self.assertEqual(state, before)

    def test_queue_rejects_duplicate_tickets_and_counter_exhaustion_without_mutation(self):
        state, _ = planned(empty_state(), [repository(1)])
        queue = state['preparation_queue']
        bad = copy.deepcopy(queue)
        bad['repositories'][0]['subjects'][0]['ticket'] = bad['repositories'][0]['ticket']
        with self.assertRaises(ControllerError):
            validate_preparation_queue(bad)
        queue['next_ticket'] = MAX_SERVICE_TICKET - 1
        before = copy.deepcopy(queue)
        with self.assertRaisesRegex(ControllerError, 'preparation_ticket_budget'):
            record_preparation_service(queue, repository(1)['observations'][0])
        self.assertEqual(queue, before)


class FairQueuePublicationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)

    def local_store(self, state):
        api = LocalGitAPI(Path(self.temporary.name) / 'metadata.git', state)
        store = QueueStore(api, CENTRAL)
        loaded = store.load()
        return api, store, loaded

    def test_explicit_schema_one_migration_reloads_native_child_and_retains_items(self):
        initial = FairPreparationTests().sweep([repository(1)], fair=False).state
        api, store, loaded = self.local_store(initial)
        old_head = store.head
        candidate, _ = planned(loaded, [repository(2)])
        calls = len(api.calls)
        with self.assertRaisesRegex(ControllerError, 'queue_schema_migration_refused'):
            store.save(candidate)
        self.assertEqual(len(api.calls), calls)
        head = store.save(candidate, fair_preparation=True)
        received = QueueStore(api, CENTRAL)
        self.assertEqual(received.load(), candidate)
        self.assertEqual(candidate['items'], initial['items'])
        self.assertEqual(received.head, head)
        self.assertEqual(api.git('rev-parse', head + '^').stdout.decode().strip(), old_head)
        self.assertTrue(all(call[2]['force'] is False for call in api.calls if call[0] == 'PATCH'))
        self.assertEqual(store.save(candidate), head)

    def test_schema_two_continuation_survives_migration_and_later_publication(self):
        observation, _ = intake.IntakeTests().check(
            branches=[{'name': 'main', 'commit': {'sha': intake.BASE}}],
            checkpoint_at='2026-12-29T00:00:00Z')
        checkpoint = observation['continuation_proposal']
        initial = dict(empty_state(), schema_version=2, continuation=checkpoint)
        api, store, loaded = self.local_store(initial)
        candidate, _ = planned(loaded, [repository(2)])
        store.save(candidate, fair_preparation=True)
        self.assertEqual(canonical(api.state()['continuation']), canonical(checkpoint))
        queue = copy.deepcopy(candidate['preparation_queue'])
        observation, _ = intake.IntakeTests().check(
            branches=[{'name': 'main', 'commit': {'sha': intake.BASE}}],
            continuation=checkpoint, checkpoint_at='2026-12-29T00:01:00Z')
        capability = {'required_reader_revision': 'a' * 40, 'required_reader_schema': 3,
                      'required_reader_source_sha256': source_identity()}
        # Fixed hosted-context fixture: this does not qualify the live runner.
        with patch('merge_conflict_github.continuation_context', return_value=capability):
            calls = len(api.calls)
            with self.assertRaisesRegex(ControllerError, 'continuation_reader_floor_unqualified'):
                store.publish_continuation(observation, expected_head=store.head,
                                           reader_revision=READER_FLOOR, enabled=True)
            self.assertEqual(len(api.calls), calls)
            receipt = store.publish_continuation(observation, expected_head=store.head,
                                                reader_revision='a' * 40, enabled=True)
        self.assertTrue(receipt['metadata_persistence_verified'])
        for key, value in capability.items():
            self.assertEqual(receipt[key], value)
        message = api.request('GET', '/repos/' + CENTRAL + '/git/commits/' + store.head)['message']
        self.assertIn('Required reader schema: 3', message)
        self.assertIn('a' * 40, message)
        self.assertNotIn(READER_FLOOR, message)
        self.assertEqual(api.state()['schema_version'], 3)
        self.assertEqual(api.state()['preparation_queue'], queue)
        self.assertEqual(api.state()['items'], initial['items'])

    def test_schema_three_capability_binds_actual_checked_source_not_old_floor(self):
        revision = 'a' * 40
        environment = {'GITHUB_REPOSITORY': CENTRAL, 'GITHUB_REPOSITORY_ID': '1318044577',
                       'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
                       'GITHUB_RUN_ATTEMPT': '1', 'GITHUB_SHA': revision, 'GITHUB_RUN_ID': '19',
                       'GITHUB_WORKFLOW_REF': CENTRAL
                       + '/.github/workflows/estate-merge-conflicts.yml@refs/heads/main'}
        result = SimpleNamespace(returncode=0, stdout=(revision + '\n').encode())
        with patch.dict(os.environ, environment, clear=True), \
                patch('merge_conflict_github.subprocess.run', return_value=result) as git:
            context = continuation_context(reader_schema=3)
        self.assertEqual(git.call_count, 3)
        self.assertEqual(context['source_revision'], revision)
        self.assertEqual(context['required_reader_revision'], revision)
        self.assertEqual(context['required_reader_schema'], 3)
        self.assertEqual(context['required_reader_source_sha256'], source_identity())

    def test_existing_continuation_wrapper_and_readback_preserve_schema_three(self):
        fixture = central.CentralContinuationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        state, _ = planned(fixture.initial, [repository(1)])
        fixture.local.seed(state)
        context = {**central.CONTEXT, 'required_reader_schema': 3,
                   'required_reader_revision': central.REVISION,
                   'required_reader_source_sha256': source_identity()}
        code, receipt = fixture.run_pilot(context=context)
        self.assertEqual(code, 0)
        self.assertEqual(receipt['required_reader_revision'], central.REVISION)
        self.assertEqual(receipt['publication']['required_reader_schema'], 3)
        self.assertEqual(fixture.local.state()['preparation_queue'], state['preparation_queue'])
        with patch('merge_conflict_github.continuation_context', return_value=context):
            readback = central.runtime.verify_continuation_receipt(receipt, central.QueueAPI(fixture.local))
            self.assertTrue(readback['metadata_readback_verified'])
            altered = copy.deepcopy(receipt)
            altered['publication']['required_reader_revision'] = READER_FLOOR
            with self.assertRaisesRegex(ControllerError, 'continuation_readback_mismatch'):
                central.runtime.verify_continuation_receipt(altered, central.QueueAPI(fixture.local))

    def test_fresh_store_retains_waiting_order_after_native_save_and_head_changes(self):
        api, store, loaded = self.local_store(empty_state())
        candidate, ordered = planned(loaded, [repository(identity) for identity in range(1, 7)])
        record_preparation_service(candidate['preparation_queue'], ordered[0]['observations'][0])
        store.save(candidate, fair_preparation=True)
        reloaded = QueueStore(api, CENTRAL).load()
        _, next_order = fair_preparation_plan(
            [repository(identity, generation=2) for identity in range(1, 9)], reloaded, POLICY)
        self.assertEqual([row['databaseId'] for row in next_order], [2, 3, 4, 5, 6, 1, 7, 8])

    def test_cursor_change_requires_option_and_continuation_cannot_change_via_save(self):
        initial, _ = planned(empty_state(), [repository(1)])
        api, store, loaded = self.local_store(initial)
        record_preparation_service(loaded['preparation_queue'], repository(1)['observations'][0])
        with self.assertRaisesRegex(ControllerError, 'queue_schema_migration_refused'):
            store.save(loaded)
        self.assertEqual(api.state(), initial)
        downgraded = {'schema_version': 1, 'items': loaded['items']}
        with self.assertRaisesRegex(ControllerError, 'queue_schema_migration_refused'):
            store.save(downgraded, fair_preparation=True)

    def test_competing_queue_child_is_never_overwritten_by_fairness_migration(self):
        initial = empty_state()
        api, store, loaded = self.local_store(initial)
        candidate, _ = planned(loaded, [repository(1)])
        competitor = FairPreparationTests().sweep([repository(2)], fair=False).state
        api.race_state = competitor
        with self.assertRaisesRegex(ControllerError, 'fixture_non_fast_forward'):
            store.save(candidate, fair_preparation=True)
        self.assertEqual(api.state(), competitor)


if __name__ == '__main__':
    unittest.main()
