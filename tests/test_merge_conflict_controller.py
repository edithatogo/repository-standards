"""Behavioral reconciliation tests: stale inputs, cycles and durable deduplication."""

import copy
import unittest

from merge_conflict_controller import (ControllerError, detection, disposition, empty_state,
    normalize, operation_key, reconcile, rollout_priority, validate_state)


POLICY = '1' * 64


def fixture(number=1):
    repo = {'databaseId': 12, 'nameWithOwner': 'owner/project', 'isPrivate': False, 'isArchived': False}
    pr = {'number': number, 'isDraft': False, 'headRefOid': 'a' * 40, 'baseRefOid': 'b' * 40,
          'mergeable': 'CONFLICTING', 'mergeStateStatus': 'DIRTY', 'reviewDecision': None,
          'headRepository': {'databaseId': 12}, 'headRef': {'target': {'oid': 'a' * 40}},
          'baseRef': {'name': 'main', 'target': {'oid': 'c' * 40}},
          'labels': {'nodes': [], 'pageInfo': {'hasNextPage': False}}}
    return repo, pr


class ReconciliationTests(unittest.TestCase):
    def snapshot(self):
        return normalize(*fixture())

    def test_detection_separates_current_conflicts_from_repair_holds(self):
        snap = self.snapshot()
        snap['pr_base_sha'] = snap['base_sha']
        for change, reason in (({'draft': True}, 'draft'),
                               ({'hold_label': True}, 'explicit_hold'),
                               ({'archived': True}, 'archived'),
                               ({'head_repository_id': 99}, 'fork_requires_owner_route'),
                               ({'review_decision': 'CHANGES_REQUESTED'}, 'changes_requested')):
            with self.subTest(reason=reason):
                row = detection(dict(snap, **change), POLICY)
                self.assertEqual(row['classification'], 'conflict')
                self.assertEqual((row['repair_disposition'], row['repair_reason']), ('held', reason))
                self.assertEqual(row['next_action'], 'hold')

    def test_detection_does_not_treat_stale_or_unknown_metadata_as_current(self):
        snap = self.snapshot()
        for mergeable, state in (('MERGEABLE', 'CLEAN'), ('CONFLICTING', 'DIRTY')):
            with self.subTest(mergeable=mergeable):
                row = detection(dict(snap, mergeable=mergeable, merge_state=state), POLICY)
                self.assertEqual(row['classification'], 'current_base_check_required')
                self.assertEqual(row['next_action'], 'confirm_current_base')
        for change in ({'mergeable': 'UNKNOWN'}, {'merge_state': 'UNKNOWN'},
                       {'mergeable': 'MERGEABLE', 'merge_state': 'DIRTY'},
                       {'mergeable': 'MERGEABLE', 'merge_state': 'UNRECOGNIZED'},
                       {'head_ref_sha': 'd' * 40}):
            with self.subTest(change=change):
                self.assertEqual(detection(dict(snap, **change), POLICY)['classification'], 'unknown')

    def test_detection_binds_exact_inputs_and_clear_is_a_noop(self):
        snap = dict(self.snapshot(), mergeable='MERGEABLE', merge_state='CLEAN')
        snap['pr_base_sha'] = snap['base_sha']
        row = detection(snap, POLICY)
        self.assertEqual(row['operation_key'], operation_key(snap, POLICY))
        for field in ('repository', 'repository_id', 'number', 'head_repository_id',
                      'head_sha', 'base_sha', 'base_ref', 'pr_base_sha'):
            self.assertEqual(row[field], snap[field])
        self.assertEqual((row['classification'], row['next_action']), ('clear', 'none'))

    def test_semantic_routing_requires_the_canonical_residual_contract(self):
        good = {'disposition': 'hold', 'hold_category': 'semantic', 'reason': 'semantic_conflict'}
        for change in ({'reason': 'protected_path'}, {'reason': 'git_timeout'},
                       {'reason': 'candidate_validation_failed'}, {'reason': None},
                       {'reason': []}, {'hold_category': 'hard'}, {'disposition': 'unexpected'},
                       {'candidate_tree_sha': 'e' * 40},
                       {'protected_changed_paths': ['.github/workflows/ci.yml']},
                       {'requires_protected_path_review': True}):
            with self.subTest(change=change):
                snap, state = self.snapshot(), empty_state()
                result = reconcile(snap, observe=lambda _: snap, prepare=lambda _: good | change,
                                   state=state, policy_digest=POLICY)
                self.assertEqual(result['status'], 'held')
                validate_state(state)

    def test_each_canonical_residual_routes_once_at_the_current_pair(self):
        for reason in ('semantic_conflict', 'json_value_conflict', 'json_array_conflict'):
            with self.subTest(reason=reason):
                snap, state, calls = self.snapshot(), empty_state(), []
                def prepare(value):
                    calls.append(value)
                    return {'disposition': 'hold', 'hold_category': 'semantic', 'reason': reason}
                for _ in range(2):
                    result = reconcile(snap, observe=lambda _: snap, prepare=prepare,
                                       state=state, policy_digest=POLICY)
                    self.assertEqual(result['status'], 'agent_required')
                self.assertEqual(len(calls), 1)
                validate_state(state)

    def test_live_base_tip_is_distinct_from_pr_base_and_enters_operation_identity(self):
        snap = self.snapshot()
        self.assertEqual(snap['pr_base_sha'], 'b' * 40)
        self.assertEqual(snap['base_sha'], 'c' * 40)
        changed = dict(snap, base_sha='d' * 40)
        self.assertNotEqual(operation_key(snap, POLICY), operation_key(changed, POLICY))
        self.assertEqual(operation_key(snap, POLICY), operation_key(dict(snap, pr_base_sha='d' * 40), POLICY))

    def test_mergeable_against_older_base_requires_native_inspection_not_clear(self):
        snap = dict(self.snapshot(), mergeable='MERGEABLE', merge_state='CLEAN')
        self.assertEqual(disposition(snap), ('prepare', 'live_base_requires_native_check'))
        self.assertEqual(disposition(dict(snap, pr_base_sha=snap['base_sha'])), ('clear', None))

    def test_transient_failure_retries_next_wakeup_with_a_finite_pair_budget(self):
        snap, state, calls = self.snapshot(), empty_state(), []
        def prepare(value):
            calls.append(value)
            return {'disposition': 'deferred', 'reason': 'acquisition_timeout'}
        outcomes = [reconcile(snap, observe=lambda _: snap, prepare=prepare, state=state,
                              policy_digest=POLICY) for _ in range(3)]
        self.assertEqual([x['status'] for x in outcomes], ['deferred', 'deferred', 'held'])
        self.assertEqual(outcomes[-1]['reason'], 'attempt_budget')
        self.assertEqual(len(calls), 2)

    def test_attempt_budget_survives_failed_freshness_read(self):
        snap, state, calls = self.snapshot(), empty_state(), []
        def prepare(value):
            calls.append(value)
            return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'e' * 40}
        def unavailable(_):
            raise ControllerError('api_unavailable')
        for _ in range(2):
            with self.assertRaises(ControllerError):
                reconcile(snap, observe=unavailable, prepare=prepare, state=state, policy_digest=POLICY)
            self.assertEqual(state['items'][operation_key(snap, POLICY)]['status'], 'deferred')
        outcome = reconcile(snap, observe=unavailable, prepare=prepare, state=state, policy_digest=POLICY)
        self.assertEqual(outcome['reason'], 'attempt_budget')
        self.assertEqual(len(calls), 2)
        validate_state(state)

    def test_sweep_capacity_does_not_charge_an_unexecuted_attempt(self):
        snap, state = self.snapshot(), empty_state()
        def exhausted(_):
            raise ControllerError('sweep_preparation_budget')
        for _ in range(3):
            outcome = reconcile(snap, observe=lambda _: self.fail('unprepared'), prepare=exhausted,
                                state=state, policy_digest=POLICY)
            self.assertEqual(outcome['status'], 'deferred')
            self.assertEqual(outcome['reason'], 'sweep_preparation_budget')
            self.assertEqual(outcome['snapshot'], snap)
            self.assertEqual(outcome['key'], operation_key(snap, POLICY))
        self.assertEqual(state['items'][operation_key(snap, POLICY)]['attempts'], 0)

    def test_capacity_after_base_change_returns_fresh_identity_and_recursive_history(self):
        snap, state = self.snapshot(), empty_state()
        fresh = dict(snap, base_sha='d' * 40)
        def prepare(value):
            if value['base_sha'] == fresh['base_sha']:
                raise ControllerError('sweep_preparation_budget')
            return {'disposition': 'hold', 'reason': 'tree_budget'}
        outcome = reconcile(snap, observe=lambda _: fresh, prepare=prepare,
                            state=state, policy_digest=POLICY)
        self.assertEqual(outcome['snapshot'], fresh)
        self.assertEqual(outcome['key'], operation_key(fresh, POLICY))
        self.assertEqual(outcome['history'], [
            {'key': operation_key(snap, POLICY), 'status': 'superseded'},
            {'key': operation_key(fresh, POLICY), 'status': 'deferred'}])
        self.assertEqual(state['items'][outcome['key']]['attempts'], 0)
        self.assertEqual(state['items'][operation_key(snap, POLICY)]['attempts'], 1)

    def test_removing_draft_hold_allows_preparation_at_unchanged_pair(self):
        snap, state, calls = self.snapshot(), empty_state(), []
        reconcile(dict(snap, draft=True), observe=lambda _: self.fail('observe'),
                  prepare=lambda _: self.fail('prepare'), state=state, policy_digest=POLICY)
        outcome = reconcile(snap, observe=lambda _: snap,
                            prepare=lambda value: calls.append(value) or
                            {'disposition': 'candidate_tree', 'candidate_tree_sha': 'f' * 40},
                            state=state, policy_digest=POLICY)
        self.assertEqual(outcome['status'], 'candidate_ready')
        self.assertEqual(len(calls), 1)

    def test_duplicate_terminal_proposal_does_not_reinvoke_preparer(self):
        snap, state, calls = self.snapshot(), empty_state(), []
        def prepare(value):
            calls.append(value)
            return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'd' * 40}
        first = reconcile(snap, observe=lambda _: snap, prepare=prepare, state=state, policy_digest=POLICY)
        again = reconcile(snap, observe=lambda _: snap, prepare=prepare, state=state, policy_digest=POLICY)
        self.assertEqual(first['status'], 'candidate_ready')
        self.assertTrue(again['deduplicated'])
        self.assertEqual(len(calls), 1)
        validate_state(state)

    def test_stale_result_recurses_against_fresh_base_then_stops(self):
        snap, state, calls = self.snapshot(), empty_state(), []
        fresh = dict(snap, base_sha='d' * 40)
        def prepare(value):
            calls.append(value['base_sha'])
            return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'e' * 40}
        result = reconcile(snap, observe=lambda _: fresh, prepare=prepare, state=state, policy_digest=POLICY)
        self.assertEqual(calls, ['c' * 40, 'd' * 40])
        self.assertEqual([x['status'] for x in result['history']], ['superseded', 'candidate_ready'])
        self.assertEqual(state['items'][operation_key(snap, POLICY)]['status'], 'superseded')
        self.assertEqual(result['snapshot']['base_sha'], fresh['base_sha'])
        self.assertEqual(operation_key(result['snapshot'], POLICY), result['key'])

    def test_returning_to_prior_pair_is_cycle_and_never_third_prepare(self):
        snap, state, calls = self.snapshot(), empty_state(), []
        other = dict(snap, base_sha='d' * 40)
        def prepare(value):
            calls.append(value)
            return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'e' * 40}
        result = reconcile(snap, observe=lambda row: other if row['base_sha'] == snap['base_sha'] else snap,
                           prepare=prepare, state=state, policy_digest=POLICY)
        self.assertEqual(result['reason'], 'state_cycle')
        self.assertEqual(len(calls), 2)

    def test_unknown_gets_one_refresh_but_never_becomes_clean_by_default(self):
        snap, state, calls = dict(self.snapshot(), mergeable='UNKNOWN', merge_state='UNKNOWN'), empty_state(), []
        result = reconcile(snap, observe=lambda value: calls.append(value) or value,
                           prepare=lambda _: self.fail('unknown must not prepare'), state=state, policy_digest=POLICY)
        self.assertEqual(result['status'], 'deferred')
        self.assertEqual(result['reason'], 'mergeability_unknown')
        self.assertEqual(len(calls), 1)

    def test_unknown_to_conflicting_at_same_pair_is_progress(self):
        snap, state = self.snapshot(), empty_state()
        result = reconcile(dict(snap, mergeable='UNKNOWN'), observe=lambda _: snap,
                           prepare=lambda _: {'disposition': 'hold', 'hold_category': 'semantic',
                                              'reason': 'semantic_conflict'},
                           state=state, policy_digest=POLICY)
        self.assertEqual(result['status'], 'agent_required')

    def test_new_hold_overrides_prepared_candidate_at_same_pair(self):
        snap, state = self.snapshot(), empty_state()
        def prepare(_):
            return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'd' * 40}
        reconcile(snap, observe=lambda _: snap, prepare=prepare, state=state, policy_digest=POLICY)
        held = dict(snap, hold_label=True)
        result = reconcile(held, observe=lambda _: held, prepare=lambda _: self.fail('held'),
                           state=state, policy_digest=POLICY)
        self.assertEqual(result['reason'], 'explicit_hold')

    def test_completed_candidate_recovers_after_repeated_temporary_holds(self):
        for change in ({'hold_label': True}, {'draft': True}):
            with self.subTest(change=change):
                snap, state, calls = self.snapshot(), empty_state(), []
                def prepare(value):
                    calls.append(value)
                    return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'd' * 40}
                first = reconcile(snap, observe=lambda _: snap, prepare=prepare,
                                  state=state, policy_digest=POLICY)
                self.assertEqual(first['status'], 'candidate_ready')
                key = operation_key(snap, POLICY)
                # Existing schema-1 queues need no migration to retain a
                # completed result when their next observation adds a hold.
                state['items'][key].pop('prepared_result')
                fingerprints = list(state['items'][key]['fingerprints'])
                for _ in range(3):
                    held = dict(snap, **change)
                    outcome = reconcile(held, observe=lambda _: held, prepare=prepare,
                                        state=state, policy_digest=POLICY)
                    self.assertEqual(outcome['status'], 'held')
                    restored = reconcile(snap, observe=lambda _: snap, prepare=prepare,
                                         state=state, policy_digest=POLICY)
                    self.assertEqual((restored['status'], restored['reason']),
                                     ('candidate_ready', 'consumer_verification_required'))
                    self.assertEqual(state['items'][key]['attempts'], 1)
                    self.assertEqual(state['items'][key]['fingerprints'], fingerprints)
                self.assertEqual(len(calls), 1)
                validate_state(state)

    def test_temporary_hold_does_not_erase_a_completed_hard_refusal(self):
        snap, state, calls = self.snapshot(), empty_state(), []
        def prepare(value):
            calls.append(value)
            return {'disposition': 'hold', 'hold_category': 'hard', 'reason': 'protected_path'}
        reconcile(snap, observe=lambda _: snap, prepare=prepare, state=state, policy_digest=POLICY)
        held = dict(snap, hold_label=True)
        reconcile(held, observe=lambda _: held, prepare=prepare, state=state, policy_digest=POLICY)
        restored = reconcile(snap, observe=lambda _: snap, prepare=prepare, state=state, policy_digest=POLICY)
        self.assertEqual((restored['status'], restored['reason']), ('held', 'protected_path'))
        self.assertEqual(len(calls), 1)
        self.assertEqual(state['items'][operation_key(snap, POLICY)]['attempts'], 1)
        validate_state(state)

    def test_hold_discovered_after_preparation_can_release_the_same_candidate(self):
        snap, state, calls = self.snapshot(), empty_state(), []
        held = dict(snap, draft=True)
        def prepare(value):
            calls.append(value)
            return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'd' * 40}
        result = reconcile(snap, observe=lambda _: held, prepare=prepare,
                           state=state, policy_digest=POLICY)
        self.assertEqual(result['reason'], 'draft')
        restored = reconcile(snap, observe=lambda _: snap, prepare=prepare,
                             state=state, policy_digest=POLICY)
        self.assertEqual((restored['status'], restored['reason']),
                         ('candidate_ready', 'consumer_verification_required'))
        self.assertEqual(len(calls), 1)
        validate_state(state)

    def test_released_proposal_does_not_cross_revision_or_policy_identities(self):
        for change, policy in (({'base_sha': 'e' * 40}, POLICY),
                               ({'head_sha': 'e' * 40, 'head_ref_sha': 'e' * 40}, POLICY),
                               ({}, '2' * 64)):
            with self.subTest(change=change, policy=policy):
                snap, state, calls = self.snapshot(), empty_state(), []
                def prepare(value):
                    calls.append(value)
                    return {'disposition': 'candidate_tree', 'candidate_tree_sha': 'd' * 40}
                reconcile(snap, observe=lambda _: snap, prepare=prepare,
                          state=state, policy_digest=POLICY)
                held = dict(snap, draft=True)
                reconcile(held, observe=lambda _: held, prepare=prepare,
                          state=state, policy_digest=POLICY)
                fresh = dict(snap, **change)
                restored = reconcile(fresh, observe=lambda _: fresh, prepare=prepare,
                                     state=state, policy_digest=policy)
                self.assertEqual(restored['status'], 'candidate_ready')
                self.assertFalse(restored['deduplicated'])
                self.assertEqual(len(calls), 2)
                validate_state(state)

    def test_malformed_completed_results_cannot_upgrade_queue_items(self):
        snap, state = self.snapshot(), empty_state()
        reconcile(snap, observe=lambda _: snap,
                  prepare=lambda _: {'disposition': 'candidate_tree', 'candidate_tree_sha': 'd' * 40},
                  state=state, policy_digest=POLICY)
        key = operation_key(snap, POLICY)
        invalid = (None, {'status': [], 'reason': 'consumer_verification_required'},
                   {'status': 'candidate_ready', 'reason': 'approved'},
                   {'status': 'clear', 'reason': 'consumer_verification_required'},
                   {'status': 'candidate_ready', 'reason': 'consumer_verification_required',
                    'write_authorized': True})
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ControllerError):
                malformed = copy.deepcopy(state)
                malformed['items'][key]['prepared_result'] = value
                validate_state(malformed)
        for field, value in (('fingerprints', []), ('attempts', 0)):
            with self.subTest(field=field), self.assertRaises(ControllerError):
                malformed = copy.deepcopy(state)
                malformed['items'][key][field] = value
                validate_state(malformed)

    def test_draft_fork_archived_incomplete_labels_and_stale_head_do_not_prepare(self):
        for change in ({'draft': True}, {'archived': True}, {'labels_incomplete': True},
                       {'head_repository_id': 14}, {'head_ref_sha': 'f' * 40}):
            with self.subTest(change=change):
                result = reconcile(dict(self.snapshot(), **change), observe=lambda _: self.fail('observe'),
                                   prepare=lambda _: self.fail('prepare'), state=empty_state(), policy_digest=POLICY)
                self.assertEqual(result['status'], 'held')

    def test_hard_refusal_does_not_request_agent(self):
        snap = self.snapshot()
        for code in ('protected_path', 'hold_attributes', 'ambiguous_merge_base', 'content_budget'):
            result = reconcile(snap, observe=lambda _: snap,
                               prepare=lambda _: {'disposition': 'hold', 'hold_category': 'hard', 'reason': code},
                               state=empty_state(), policy_digest=POLICY)
            self.assertEqual((result['status'], result['reason']), ('held', code))

    def test_rollout_prioritizes_conflicts_even_when_draft(self):
        repo, _ = fixture()
        conflict = dict(repo, observations=[dict(self.snapshot(), draft=True)])
        open_only = dict(repo, observations=[dict(self.snapshot(), mergeable='MERGEABLE', merge_state='CLEAN')])
        self.assertLess(rollout_priority(conflict), rollout_priority(open_only))
        self.assertLess(rollout_priority(open_only), rollout_priority(dict(repo, observations=[])))

    def test_queue_identity_tampering_is_rejected(self):
        snap, state = self.snapshot(), empty_state()
        reconcile(snap, observe=lambda _: snap, prepare=lambda _: {'disposition': 'hold', 'reason': 'x'},
                  state=state, policy_digest=POLICY)
        tampered = copy.deepcopy(state)
        next(iter(tampered['items'].values()))['snapshot']['base_sha'] = 'f' * 40
        with self.assertRaises(ControllerError):
            validate_state(tampered)


if __name__ == '__main__':
    unittest.main()
