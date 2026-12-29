"""Residual claims use the existing sealed journal; no model or writer runs."""
from copy import deepcopy
import threading
import unittest

import maintenance_state as state
import merge_conflict_claim as conflict
import remediation_ledger as ledger
from merge_conflict_controller import digest
from test_maintenance_state import Git, NOW, GATES
import test_merge_conflict_retained_inputs as retained_fixture
from test_model_role_admission import candidate


class ConflictClaimTests(unittest.TestCase):
    def setUp(self):
        fixture = retained_fixture.RetainedInputTests()
        fixture.setUp()
        receipt = fixture.replay()
        self.inputs = dict(receipt=receipt, expected_receipt_sha256=digest(receipt),
                           snapshot=fixture.snap, policy_sha256=receipt['policy_sha256'],
                           model=candidate())
        self.binding = conflict.work_binding(**self.inputs)
        self.api = Git(target=self.binding['repository_id'])

    def database(self):
        return state.Hosted(self.api.store())

    def claim(self, **changes):
        result = conflict.claim(self.database(), binding=self.binding, now=NOW, **changes)
        self.assert_no_authority(result)
        return result

    def advance(self, record, new_state, **changes):
        args = dict(state=new_state, evidence_sha256='9' * 64, now=NOW)
        result = conflict.advance(self.database(), record, **{**args, **changes})
        self.assert_no_authority(result)
        return result

    def assert_no_authority(self, result):
        for key in conflict.AUTHORITY_FLAGS:
            self.assertIs(result[key], False)

    def test_exact_replay_and_coding_identity_required(self):
        for changes in (dict(expected_receipt_sha256='f' * 64),
                        dict(snapshot=dict(self.inputs['snapshot'], base_sha='e' * 40)),
                        dict(snapshot=dict(self.inputs['snapshot'], hold_label=True)),
                        dict(model=dict(candidate(), role='nli')),
                        dict(model=dict(candidate(), runtime_receipt_sha256=None))):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                conflict.work_binding(**{**self.inputs, **changes})
        self.assertEqual(self.api.store().read().events, [])

    def test_claim_is_source_free_and_same_operation_deduplicates(self):
        first = self.claim()
        self.assertEqual(first['status'], 'transition_recorded')
        self.assertEqual(first['record']['state'], 'conflict_claimed')
        duplicate = self.claim()
        self.assertEqual(duplicate['status'], 'already_claimed')
        self.assertFalse(duplicate['transition_persisted'])
        self.assertEqual(first['record'], duplicate['record'])
        raw = state.mc.canonical(self.api.store().read().events)
        self.assertNotIn(b'edithatogo/project', raw)
        self.assertNotIn(b'example/coder', raw)
        self.assertNotIn(b'candidate_tree', raw)
        self.assertEqual(len(self.api.store().read().events), 1)

    def test_consumed_attempt_survives_restart_and_no_duplicate_dispatch(self):
        first = self.claim()['record']
        result = self.advance(first, 'conflict_consumed')
        self.assertEqual(result['status'], 'transition_recorded')
        self.assertTrue(result['transition_persisted'])
        self.assertEqual(self.advance(first, 'conflict_consumed')['status'], 'held')
        self.assertEqual(self.claim()['record']['state'], 'conflict_consumed')
        self.assertEqual(len(self.api.store().read().events), 2)

    def test_changed_identity_or_version_cannot_replenish_attempt(self):
        first = self.claim()['record']
        for mutation in (dict(fence=first['fence'] + 1), dict(version=0),
                         dict(claimant='other'),
                         dict(binding=dict(self.binding, model_sha256='f' * 64)),
                         dict(binding=dict(self.binding, replay_sha256='f' * 64))):
            with self.subTest(mutation=mutation):
                self.assertEqual(self.advance(dict(first, **mutation), 'conflict_consumed')['status'], 'held')
        self.assertEqual(len(self.api.store().read().events), 1)

    def test_missing_or_rolled_back_store_never_becomes_empty(self):
        self.api.gates.clear()
        self.assertEqual(self.claim()['status'], 'held')
        self.assertEqual(self.api.head, self.api.genesis)
        self.api.gates = set(GATES)
        self.claim()
        self.api.head = self.api.genesis
        self.assertEqual(self.claim()['status'], 'held')

    def test_lost_ack_after_ref_update_reconciles_without_second_attempt(self):
        first = self.claim()['record']
        self.api.fail = ('after', 'PATCH /git/refs/' + self.api.store().branch)
        self.assertEqual(self.advance(first, 'conflict_consumed')['status'], 'transition_recorded')
        self.api.fail = None
        self.assertEqual(self.advance(first, 'conflict_consumed')['status'], 'held')
        self.assertEqual(len(self.api.store().read().events), 2)

    def test_unsealed_consumption_stays_held_until_existing_recovery(self):
        first = self.claim()['record']
        self.api.fail = ('before', 'POST /git/refs')
        self.assertEqual(self.advance(first, 'conflict_consumed')['status'], 'held')
        self.api.fail = None
        self.assertEqual(self.claim()['status'], 'held')
        self.api.store().reconcile(expected_head=self.api.head)
        self.assertEqual(self.claim()['record']['state'], 'conflict_consumed')
        self.assertEqual(self.advance(first, 'conflict_consumed')['status'], 'held')
        self.assertEqual(len(self.api.store().read().events), 2)

    def test_racing_claims_persist_only_one(self):
        barrier = threading.Barrier(2)
        results = []
        def worker():
            store = self.api.store()
            append = store.append
            def racing_append(*args):
                barrier.wait(timeout=5)
                append(*args)
            store.append = racing_append
            results.append(conflict.claim(state.Hosted(store), binding=self.binding, now=NOW)['status'])
        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertEqual(sorted(results), ['held', 'transition_recorded'])
        self.assertEqual(len(self.api.store().read().events), 1)

    def reserve_issue(self):
        return ledger.reserve_issue(self.database(), repository_id=self.binding['repository_id'],
                                    issue_id=71, issue_number=5, issue_digest='a' * 64,
                                    source_sha='c' * 40, policy_digest='e' * 64,
                                    claimant=state.CLAIMANT, work_item={'synthetic': True}, now=NOW)

    def test_claim_excludes_issue_and_delivery_and_other_conflicts(self):
        first = self.claim()['record']
        self.assertEqual(self.reserve_issue()['outcome'], 'held')
        with self.assertRaises(ValueError):
            ledger.delivery_transition(self.database(), repository_id=self.binding['repository_id'],
                                       operation_key='b' * 64, claimant=state.CLAIMANT,
                                       fence=2, expected_version=0, state='claimed', evidence_digest='e' * 64)
        changed = dict(self.binding, operation_key='b' * 64)
        self.assertEqual(conflict.claim(self.database(), binding=changed, now=NOW)['status'], 'held')
        self.assertEqual(self.claim()['record'], first)

    def test_issue_or_delivery_excludes_conflict_claim(self):
        self.assertEqual(self.reserve_issue()['outcome'], 'reserved')
        self.assertEqual(self.claim()['status'], 'held')
        self.api = Git(target=self.binding['repository_id'])
        ledger.delivery_transition(self.database(), repository_id=self.binding['repository_id'],
                                   operation_key='b' * 64, claimant=state.CLAIMANT,
                                   fence=1, expected_version=0, state='claimed', evidence_digest='e' * 64)
        self.assertEqual(self.claim()['status'], 'held')

    def test_terminal_receipt_and_retirement_do_not_reset_consumed_operation(self):
        record = self.claim()['record']
        self.assertEqual(self.advance(record, 'conflict_retired')['status'], 'held')
        record = self.advance(record, 'conflict_consumed')['record']
        self.assertEqual(self.advance(record, 'conflict_finished', outcome='unknown')['status'], 'held')
        self.assertEqual(self.advance(record, 'conflict_finished', outcome='failed')['status'], 'held')
        record = self.advance(record, 'conflict_finished', outcome='failed', evidence_sha256='8' * 64)['record']
        self.assertEqual(self.advance(record, 'conflict_retired', outcome='failed')['status'], 'held')
        record = self.advance(record, 'conflict_retired', outcome='failed', evidence_sha256='8' * 64)['record']
        self.assertEqual(record['state'], 'conflict_retired')
        self.assertEqual(self.claim()['status'], 'held')
        self.assertEqual(self.reserve_issue()['outcome'], 'reserved')

    def test_not_started_can_close_claim_but_clock_or_record_drift_holds(self):
        record = self.claim()['record']
        self.assertEqual(self.advance(record, 'conflict_finished', outcome='completed')['status'], 'held')
        self.assertEqual(self.advance(record, 'conflict_consumed', now='2026-12-17T00:00:00Z')['status'], 'held')
        changed = deepcopy(record)
        changed['binding']['queue_commit'] = 'f' * 40
        self.assertEqual(self.advance(changed, 'conflict_consumed')['status'], 'held')
        finished = self.advance(record, 'conflict_finished', outcome='not_started')
        self.assertEqual(finished['status'], 'transition_recorded')

    def finish_not_started(self, record):
        finished = self.advance(record, 'conflict_finished', outcome='not_started', evidence_sha256='8' * 64)['record']
        return self.advance(finished, 'conflict_retired', outcome='not_started', evidence_sha256='8' * 64)['record']

    def test_prestart_retry_uses_fresh_binding_and_retained_history_after_restart(self):
        retired = self.finish_not_started(self.claim()['record'])
        self.assertEqual(self.claim()['status'], 'held')
        changed = dict(self.binding, replay_sha256='7' * 64, queue_commit='f' * 40)
        retried = conflict.claim(self.database(), binding=changed, now=NOW, retry_of_sha256=digest(retired))
        self.assertEqual(retried['status'], 'transition_recorded')
        self.assertEqual(retried['record']['fence'], 4)
        self.assertEqual(retried['record']['retry_of_sha256'], digest(retired))
        self.assertEqual(retried['record']['binding'], changed)
        self.assertEqual(self.advance(retried['record'], 'conflict_consumed')['status'], 'transition_recorded')

    def test_prestart_retry_is_capped_and_never_reuses_consumed_or_unknown_attempt(self):
        retired = self.finish_not_started(self.claim()['record'])
        for change in ({'model_sha256': 'f' * 64}, {'residual_sha256': 'f' * 64}):
            self.assertEqual(conflict.claim(self.database(), binding=dict(self.binding, **change),
                                           now=NOW, retry_of_sha256=digest(retired))['status'], 'held')
        second = self.claim(retry_of_sha256=digest(retired))['record']
        final = self.finish_not_started(second)
        self.assertEqual(self.claim(retry_of_sha256=digest(final))['status'], 'held')
        self.api = Git(target=self.binding['repository_id'])
        consumed = self.advance(self.claim()['record'], 'conflict_consumed')['record']
        self.assertEqual(self.claim(retry_of_sha256=digest(consumed))['status'], 'held')
        retired = self.finish_not_started(consumed)
        self.assertEqual(self.claim(retry_of_sha256=digest(retired))['status'], 'held')


if __name__ == '__main__':
    unittest.main()
