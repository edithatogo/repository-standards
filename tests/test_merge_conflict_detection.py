"""Detection-first orchestration and non-executing residual handoff contracts."""

import copy
import io
import json
import stat
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from merge_conflict_controller import ControllerError, digest, empty_state, normalize, operation_key
from merge_conflict_github import main
from test_merge_conflict_controller import POLICY, fixture


QUEUE_COMMIT = 'f' * 40


class DetectionFirstTests(unittest.TestCase):
    def repository(self, numbers=(1,), **changes):
        repo, pr = fixture()
        pr['baseRefOid'] = pr['baseRef']['target']['oid']
        snapshots = [dict(normalize(repo, dict(pr, number=number)), **changes)
                     for number in numbers]
        return dict(repo, observations=snapshots, unavailable_targets=[])

    def sweep(self, repositories, *, public=True, limit=4, state=None,
              load_error=None, save_error=None, discovery_error=None,
              observe_current=None, prepare_result=None, reconcile_result=None):
        state = empty_state() if state is None else state
        events, prepared = [], []

        def discover(*args, **kwargs):
            events.append('discover')
            if discovery_error:
                raise discovery_error
            return repositories

        def load():
            events.append('load')
            if load_error:
                raise load_error
            return state

        def save(value):
            events.append('save')
            if save_error:
                raise save_error
            return QUEUE_COMMIT

        store = SimpleNamespace(load=Mock(side_effect=load), save=Mock(side_effect=save))

        def queue(*args):
            events.append('queue')
            return store

        def prepare(api, snapshot, output):
            events.append('prepare')
            prepared.append(copy.deepcopy(snapshot))
            if prepare_result is not None:
                return copy.deepcopy(prepare_result)
            return {'disposition': 'hold', 'hold_category': 'semantic',
                    'reason': 'semantic_conflict', 'head_sha': snapshot['head_sha'],
                    'base_sha': snapshot['base_sha'], 'candidate_tree_sha': None,
                    'protected_changed_paths': [], 'requires_protected_path_review': False}

        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'report'
            argv = ['--output', str(output), '--prepare-limit', str(limit)]
            argv += (['--public-owner', 'owner', '--persist-public-queue'] if public else
                     ['--repository', 'owner/project'])
            stream = io.StringIO()
            with patch('merge_conflict_github.API', return_value=SimpleNamespace(calls=0)), \
                    patch('merge_conflict_github.source_identity', return_value=POLICY), \
                    patch('merge_conflict_github.discover', side_effect=discover), \
                    patch('merge_conflict_github.QueueStore', side_effect=queue) as queue_factory, \
                    patch('merge_conflict_github.empty_state', return_value=state), \
                    patch('merge_conflict_github.prepare', side_effect=prepare) as preparer, \
                    patch('merge_conflict_github.observe',
                          side_effect=observe_current or (lambda api, snapshot: snapshot)), \
                    redirect_stdout(stream):
                if reconcile_result is None:
                    code = main(argv)
                else:
                    with patch('merge_conflict_github.reconcile', return_value=reconcile_result):
                        code = main(argv)
            report = json.loads((output / 'summary.json').read_text())
            handoffs_path = output / 'agent-handoffs.json'
            handoffs = json.loads(handoffs_path.read_text()) if handoffs_path.exists() else None
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE((output / 'summary.json').stat().st_mode), 0o600)
            if handoffs_path.exists():
                self.assertEqual(stat.S_IMODE(handoffs_path.stat().st_mode), 0o600)
        return SimpleNamespace(code=code, report=report, handoffs=handoffs,
                               stdout=json.loads(stream.getvalue()), events=events,
                               prepared=prepared, preparer=preparer, store=store,
                               queue_factory=queue_factory, state=state)

    def assert_pending(self, handoffs):
        self.assertEqual(handoffs['status'], 'pending_admission')
        for field in ('execution_claimed', 'inference_authorized', 'write_authorized', 'merge_authorized'):
            self.assertIs(handoffs[field], False)
        for item in handoffs['items']:
            self.assertEqual(item['status'], 'pending_admission')
            self.assertIs(item['evidence_reacquisition_required'], True)
            for field in ('execution_claimed', 'inference_authorized', 'write_authorized', 'merge_authorized'):
                self.assertIs(item[field], False)

    def test_discovery_precedes_queue_construction_and_load(self):
        result = self.sweep([self.repository()])
        self.assertEqual(result.code, 0)
        self.assertEqual(result.events, ['discover', 'queue', 'load', 'prepare', 'save'])
        self.assertIs(result.report['detection_complete'], True)
        self.assertEqual(result.report['detection_counts']['conflict'], 1)
        self.assertEqual(result.report['queue_status'], 'persisted')

    def test_queue_load_failure_retains_detection_without_preparation_or_save(self):
        result = self.sweep([self.repository()], load_error=ControllerError('invalid_queue'))
        self.assertEqual(result.code, 2)
        self.assertIs(result.report['enumeration_complete'], True)
        self.assertIs(result.report['detection_complete'], True)
        self.assertIs(result.report['coverage_complete'], False)
        self.assertEqual(result.report['detections'][0]['classification'], 'conflict')
        self.assertEqual(result.report['queue_status'], 'load_failed')
        self.assertEqual(result.report['preparations'], 0)
        self.assertEqual(result.report['results'], [])
        self.assertEqual(result.report['error'], 'invalid_queue')
        result.preparer.assert_not_called()
        result.store.save.assert_not_called()
        self.assertEqual(result.handoffs, result.report['agent_handoffs'])
        self.assertEqual(result.handoffs['items'], [])
        self.assertIs(result.handoffs['queue_persistence_observed'], False)
        self.assertIs(result.stdout['detection_complete'], True)
        self.assertEqual(result.stdout['detection_counts']['conflict'], 1)
        self.assertNotIn('detections', result.stdout)

    def test_current_clear_pairs_prepare_nothing_and_emit_empty_handoff_artifact(self):
        result = self.sweep([self.repository(mergeable='MERGEABLE', merge_state='CLEAN')])
        self.assertEqual(result.code, 0)
        self.assertEqual(result.report['detection_counts']['clear'], 1)
        self.assertEqual(result.report['preparations'], 0)
        self.assertEqual(result.report['results'][0]['next_action'], 'none')
        result.preparer.assert_not_called()
        self.assertEqual(result.handoffs, result.report['agent_handoffs'])
        self.assertEqual(result.handoffs['items'], [])

    def test_held_conflict_keeps_classification_separate_from_repair_eligibility(self):
        result = self.sweep([self.repository(draft=True)])
        detection = result.report['detections'][0]
        self.assertEqual(detection['classification'], 'conflict')
        self.assertEqual((detection['repair_disposition'], detection['repair_reason']), ('held', 'draft'))
        self.assertEqual(result.report['results'][0]['next_action'], 'hold')
        result.preparer.assert_not_called()

    def test_unknown_and_stale_base_remain_visible_when_budget_is_zero(self):
        repository = self.repository(numbers=(1, 2))
        repository['observations'][0].update(mergeable='UNKNOWN', merge_state='UNKNOWN')
        repository['observations'][1]['pr_base_sha'] = 'b' * 40
        result = self.sweep([repository], limit=0)
        self.assertIs(result.report['detection_complete'], True)
        self.assertEqual(result.report['detection_counts']['unknown'], 1)
        self.assertEqual(result.report['detection_counts']['current_base_check_required'], 1)
        rows = {row['number']: row for row in result.report['results']}
        self.assertEqual(rows[1]['next_action'], 'refresh_metadata')
        self.assertEqual(rows[2]['next_action'], 'retry_reconciliation')
        self.assertTrue(all(item['attempts'] == 0 for item in result.state['items'].values()))
        self.assertEqual(result.handoffs['items'], [])
        result.preparer.assert_not_called()

    def test_unavailable_target_holds_the_whole_scope_before_queue_access(self):
        repository = self.repository()
        repository['unavailable_targets'] = [{'repository': 'owner/project', 'repository_id': 12,
                                               'number': 2, 'reason': 'base_ref_unavailable'}]
        result = self.sweep([repository])
        self.assertEqual(result.code, 2)
        self.assertIs(result.report['enumeration_complete'], True)
        self.assertIs(result.report['detection_complete'], False)
        self.assertEqual(result.report['detection_counts']['conflict'], 1)
        self.assertEqual(result.report['unavailable_target_count'], 1)
        self.assertEqual(result.report['error'], 'repair_snapshot_coverage_incomplete')
        self.assertEqual(result.report['queue_status'], 'blocked')
        self.assertEqual(result.report['preparations'], 0)
        result.queue_factory.assert_not_called()
        result.preparer.assert_not_called()
        self.assertEqual(result.handoffs['items'], [])

    def test_discovery_failure_never_opens_the_queue_or_claims_detection_coverage(self):
        result = self.sweep([], discovery_error=ControllerError('graphql_incomplete'))
        self.assertEqual(result.code, 2)
        self.assertIs(result.report['detection_complete'], False)
        self.assertEqual(result.report['detections'], [])
        self.assertEqual(sum(result.report['detection_counts'].values()), 0)
        self.assertEqual(result.report['queue_status'], 'blocked')
        result.queue_factory.assert_not_called()
        result.preparer.assert_not_called()
        self.assertEqual(result.handoffs, result.report['agent_handoffs'])

    def test_semantic_handoff_binds_current_operation_and_observed_queue_persistence(self):
        repository = self.repository()
        result = self.sweep([repository])
        snapshot = repository['observations'][0]
        self.assert_pending(result.handoffs)
        self.assertEqual(result.handoffs, result.report['agent_handoffs'])
        self.assertEqual(len(result.handoffs['items']), 1)
        handoff = result.handoffs['items'][0]
        self.assertEqual(handoff['operation_key'], operation_key(snapshot, POLICY))
        self.assertEqual(handoff['snapshot'], snapshot)
        self.assertEqual(handoff['policy_sha256'], POLICY)
        self.assertEqual(handoff['reason'], 'qualified_agent_required')
        self.assertEqual(result.report['results'][0]['next_action'], 'agent_admission')
        self.assertIs(result.handoffs['queue_persistence_observed'], True)
        self.assertEqual(result.handoffs['queue_commit'], QUEUE_COMMIT)
        self.assertEqual(result.handoffs['state_sha256'], digest(result.state))

    def test_duplicate_handoff_reuses_operation_without_preparation_or_new_authority(self):
        repository = self.repository()
        first = self.sweep([repository])
        second = self.sweep([repository], state=first.state)
        self.assertEqual(first.handoffs['items'], second.handoffs['items'])
        self.assertTrue(second.report['results'][0]['deduplicated'])
        self.assertEqual(second.report['preparations'], 0)
        second.preparer.assert_not_called()
        self.assert_pending(second.handoffs)

    def test_changed_inputs_only_handoff_the_final_current_operation(self):
        repository = self.repository()
        snapshot = repository['observations'][0]
        fresh = dict(snapshot, head_sha='d' * 40, head_ref_sha='d' * 40)
        result = self.sweep([repository], public=False, limit=2,
                            observe_current=lambda api, current: fresh)
        self.assertEqual(result.report['preparations'], 2)
        self.assertEqual(len(result.handoffs['items']), 1)
        handoff = result.handoffs['items'][0]
        self.assertEqual(handoff['operation_key'], operation_key(fresh, POLICY))
        self.assertEqual(handoff['snapshot'], fresh)
        self.assertNotEqual(handoff['operation_key'], operation_key(snapshot, POLICY))
        self.assertEqual(result.state['items'][operation_key(snapshot, POLICY)]['status'], 'superseded')

    def test_new_hold_after_preparation_suppresses_agent_handoff(self):
        repository = self.repository()
        result = self.sweep([repository], observe_current=lambda api, current: dict(current, hold_label=True))
        self.assertEqual(result.report['results'][0]['status'], 'held')
        self.assertEqual(result.report['results'][0]['next_action'], 'hold')
        self.assertEqual(result.handoffs['items'], [])

    def test_unmatched_agent_result_cannot_create_a_handoff(self):
        repository = self.repository()
        result = self.sweep([repository], reconcile_result={
            'status': 'agent_required', 'reason': 'qualified_agent_required',
            'key': operation_key(repository['observations'][0], POLICY)})
        self.assertEqual(result.handoffs['items'], [])

    def test_changed_inputs_deferred_by_budget_do_not_handoff_the_superseded_pair(self):
        repository = self.repository()
        snapshot = repository['observations'][0]
        fresh = dict(snapshot, base_sha='d' * 40)
        result = self.sweep([repository], observe_current=lambda api, current: fresh)
        self.assertEqual(result.report['preparations'], 1)
        self.assertEqual(result.report['results'][0]['status'], 'deferred')
        self.assertEqual(result.report['results'][0]['next_action'], 'retry_reconciliation')
        self.assertEqual(result.handoffs['items'], [])
        self.assertEqual(result.state['items'][operation_key(fresh, POLICY)]['attempts'], 0)

    def test_save_failure_retains_nonpersistent_pending_handoff_and_completed_detection(self):
        result = self.sweep([self.repository()], save_error=ControllerError('queue_concurrent_update'))
        self.assertEqual(result.code, 2)
        self.assertIs(result.report['detection_complete'], True)
        self.assertIs(result.report['coverage_complete'], False)
        self.assertEqual(result.report['queue_status'], 'save_failed')
        self.assertEqual(result.report['preparations'], 1)
        self.assertEqual(len(result.handoffs['items']), 1)
        self.assert_pending(result.handoffs)
        self.assertIs(result.handoffs['queue_persistence_observed'], False)
        self.assertIsNone(result.handoffs['queue_commit'])
        self.assertIsNone(result.handoffs['state_sha256'])
        self.assertIsNone(result.report['queue_commit'])

    def test_repository_handoff_has_only_ephemeral_state(self):
        result = self.sweep([self.repository()], public=False)
        self.assertEqual(result.code, 0)
        self.assertEqual(result.report['queue_status'], 'ephemeral')
        self.assertEqual(len(result.handoffs['items']), 1)
        self.assert_pending(result.handoffs)
        self.assertIs(result.handoffs['queue_persistence_observed'], False)
        self.assertIsNone(result.handoffs['queue_commit'])
        self.assertIsNone(result.handoffs['state_sha256'])
        result.queue_factory.assert_not_called()


if __name__ == '__main__':
    unittest.main()
