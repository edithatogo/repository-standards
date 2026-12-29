"""Read-only conflict handoff evidence matching; no execution admission."""
import copy
import unittest

from merge_conflict_controller import digest, operation_key
from merge_conflict_handoff_check import HandoffError, check_public_handoff


class HandoffEvidenceTests(unittest.TestCase):
    def setUp(self):
        policy = 'a' * 64
        snap = dict(repository='owner/project', repository_id=42, private=False,
                    archived=False, number=7, head_sha='b' * 40, head_ref_sha='b' * 40,
                    head_repository_id=42, pr_base_sha='c' * 40, base_sha='c' * 40,
                    base_ref='release/1', draft=False, hold_label=False,
                    labels_incomplete=False, mergeable='CONFLICTING', merge_state='DIRTY',
                    review_decision=None)
        key = operation_key(snap, policy)
        flags = dict(execution_claimed=False, inference_authorized=False,
                     write_authorized=False, merge_authorized=False)
        state = dict(schema_version=1, items={key: dict(
            snapshot=copy.deepcopy(snap), policy_sha256=policy, status='agent_required',
            reason='qualified_agent_required', attempts=1, fingerprints=[],
            prepared_result=dict(status='agent_required', reason='qualified_agent_required'))})
        item = dict(operation_key=key, policy_sha256=policy, snapshot=copy.deepcopy(snap),
                    status='pending_admission', reason='qualified_agent_required',
                    next_action='agent_admission', evidence_reacquisition_required=True,
                    admission_holds=['conflict_consumer_unqualified', 'model_admission_required',
                                     'isolated_runtime_required', 'durable_execution_claim_required'], **flags)
        envelope = dict(schema_version=1, status='pending_admission',
                        queue_persistence_observed=True, queue_commit='d' * 40,
                        state_sha256=digest(state), items=[item], **flags)
        residual = dict(schema_version=1, mode='offline_tree_proposal', disposition='hold',
                        method=None, reason='semantic_conflict', hold_category='semantic',
                        head_sha=snap['head_sha'], base_sha=snap['base_sha'], ancestor_sha='e' * 40,
                        candidate_tree_sha=None, conflicted_tree_sha=None, candidate_files=[],
                        diff_against_head=[], diff_against_base=[], protected_changed_paths=[],
                        requires_protected_path_review=False, requires_independent_verification=True,
                        consumer_verification_passed=False, remote_freshness_verified=False,
                        model_inference_executed=False, write_authorized=False, merge_authorized=False)
        self.args = dict(envelope=envelope, state=state, expected_queue_commit='d' * 40,
                         expected_policy_sha256=policy, expected_operation_key=key,
                         expected_repository_id=42, fresh_snapshot=snap, residual=residual)

    def test_matching_readback_is_non_authorizing(self):
        result = check_public_handoff(**self.args)
        self.assertEqual(result['status'], 'evidence_matched')
        self.assertEqual(result['operation_key'], self.args['expected_operation_key'])
        self.assertEqual(result['residual_sha256'], digest(self.args['residual']))
        for field in ('execution_claimed', 'inference_authorized', 'write_authorized', 'merge_authorized'):
            self.assertIs(result[field], False)

    def test_changed_or_unpersisted_queue_is_rejected(self):
        for field, value in [('queue_commit', 'f' * 40), ('state_sha256', 'f' * 64),
                             ('queue_persistence_observed', False)]:
            with self.subTest(field=field):
                args = copy.deepcopy(self.args)
                args['envelope'][field] = value
                with self.assertRaises(HandoffError):
                    check_public_handoff(**args)

    def test_rehashed_queue_without_current_semantic_item_is_rejected(self):
        args = copy.deepcopy(self.args)
        args['state']['items'].clear()
        args['envelope']['state_sha256'] = digest(args['state'])
        with self.assertRaises(HandoffError):
            check_public_handoff(**args)

    def test_queue_prepared_result_cannot_contradict_current_status(self):
        args = copy.deepcopy(self.args)
        row = args['state']['items'][args['expected_operation_key']]
        row['fingerprints'] = ['f' * 64]
        row['prepared_result'] = dict(status='candidate_ready', reason='consumer_verification_required')
        args['envelope']['state_sha256'] = digest(args['state'])
        with self.assertRaises(HandoffError):
            check_public_handoff(**args)

    def test_current_base_reconfirmation_allows_changed_provider_metadata(self):
        self.args['fresh_snapshot']['pr_base_sha'] = 'f' * 40
        self.assertEqual(check_public_handoff(**self.args)['status'], 'evidence_matched')

    def test_duplicate_handoffs_are_rejected(self):
        self.args['envelope']['items'] *= 2
        with self.assertRaises(HandoffError):
            check_public_handoff(**self.args)

    def test_stale_or_newly_held_observation_is_rejected(self):
        for field, value in [('head_sha', 'f' * 40), ('base_sha', 'f' * 40),
                             ('base_ref', 'main'), ('hold_label', True), ('draft', True),
                             ('review_decision', 'CHANGES_REQUESTED'), ('private', True),
                             ('mergeable', 'UNKNOWN'), ('hold_label', 0)]:
            with self.subTest(field=field):
                args = copy.deepcopy(self.args)
                args['fresh_snapshot'][field] = value
                with self.assertRaises(HandoffError):
                    check_public_handoff(**args)

    def test_nonsemantic_or_malformed_residual_is_rejected(self):
        for field, value in [('reason', 'protected_path'), ('hold_category', 'hard'),
                             ('head_sha', 'f' * 40), ('base_sha', 'f' * 40),
                             ('candidate_tree_sha', 'f' * 40), ('ancestor_sha', None),
                             ('protected_changed_paths', ['policy']), ('consumer_verification_passed', True),
                             ('model_inference_executed', True), ('write_authorized', True)]:
            with self.subTest(field=field):
                args = copy.deepcopy(self.args)
                args['residual'][field] = value
                with self.assertRaises(HandoffError):
                    check_public_handoff(**args)

    def test_inconsistent_scope_or_policy_is_rejected(self):
        for field, value in [('expected_repository_id', 43), ('expected_policy_sha256', 'f' * 64),
                             ('expected_operation_key', 'f' * 64)]:
            with self.subTest(field=field):
                args = copy.deepcopy(self.args)
                args[field] = value
                with self.assertRaises(HandoffError):
                    check_public_handoff(**args)

    def test_forged_admission_flags_and_missing_fields_are_rejected(self):
        for field in ('execution_claimed', 'inference_authorized', 'write_authorized', 'merge_authorized'):
            for location in ('envelope', 'item'):
                with self.subTest(field=field, location=location):
                    args = copy.deepcopy(self.args)
                    target = args['envelope'] if location == 'envelope' else args['envelope']['items'][0]
                    target[field] = True
                    with self.assertRaises(HandoffError):
                        check_public_handoff(**args)
        del self.args['residual']['requires_protected_path_review']
        with self.assertRaises(HandoffError):
            check_public_handoff(**self.args)


if __name__ == '__main__':
    unittest.main()
