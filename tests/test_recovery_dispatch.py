"""Consume-before-dispatch accounting on the existing recovery reservation."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from remediation_ledger import (reserve_recovery, consume_recovery_dispatch,
                                record_recovery_dispatch_outcome, retire_recovery,
                                record_plan)
from remediation_plan_contract import PlanError
from test_recovery_arbitration import snapshot, POLICY, EVIDENCE, NOW
from test_remediation_ledger import candidate, NOW as PLAN_NOW

ATTEMPT = '2026-12-06T02:01:00Z'
FINISH = '2026-12-06T02:02:00Z'
OUTCOME = 'f' * 64


class RecoveryDispatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / 'ledger.sqlite'
        self.snap = snapshot()

    def reserve(self, **changes):
        return reserve_recovery(self.db, **{
            'snapshot': self.snap, 'fresh': self.snap, 'policy_digest': POLICY,
            'evidence_digest': EVIDENCE, 'claimant': 'primary', 'now': NOW,
            'scope': 'synthetic', **changes})

    def consume(self, claim, **changes):
        return consume_recovery_dispatch(self.db, **{
            'snapshot': self.snap, 'fresh': self.snap, 'policy_digest': POLICY,
            'claimant': 'primary', 'fence': claim['fence'], 'candidate_tree': 'd' * 40,
            'profile_digest': '1' * 64, 'now': ATTEMPT, 'scope': 'synthetic', **changes})

    def finish(self, claim, dispatch, **changes):
        return record_recovery_dispatch_outcome(self.db, **{
            'snapshot': self.snap, 'policy_digest': POLICY, 'claimant': 'primary',
            'fence': claim['fence'], 'dispatch_digest': dispatch['dispatch_digest'],
            'outcome_digest': OUTCOME, 'outcome_kind': 'completed',
            'closure_verified': True, 'closure_observer': 'independent-verifier',
            'now': FINISH, 'scope': 'synthetic', **changes})

    def retire(self, claim, **changes):
        return retire_recovery(self.db, **{
            'snapshot': self.snap, 'policy_digest': POLICY, 'claimant': 'primary',
            'fence': claim['fence'], 'closure_digest': OUTCOME, 'closure_verified': True,
            'closure_observer': 'independent-verifier', 'now': FINISH,
            'scope': 'synthetic', **changes})

    def assert_advisory(self, report):
        for field in ('execution_authorized', 'inference_authorized', 'write_authorized',
                      'merge_authorized', 'evidence_authenticated', 'retry_authorized'):
            self.assertIs(report[field], False)

    def test_consume_once_across_concurrent_workers_and_reopen(self):
        claim = self.reserve()
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(lambda _: self.consume(claim), range(8)))
        self.assertEqual(sum(row['disposition'] == 'dispatch_consumed_fixture' for row in rows), 1)
        self.assertEqual(sum(row['dispatch_consumed'] for row in rows), 1)
        for row in rows:
            self.assert_advisory(row)
        self.assertEqual(self.reserve()['disposition'], 'already_reserved')
        for changes in ({}, {'candidate_tree': 'e' * 40}, {'profile_digest': '2' * 64}):
            self.assertEqual(self.consume(claim, **changes)['disposition'], 'held')

    def test_fresh_identity_exact_fence_and_context_before_consume(self):
        claim = self.reserve()
        for changes in ({'fresh': snapshot(base_sha='1' * 40)},
                        {'claimant': 'standby'}, {'fence': claim['fence'] + 1},
                        {'candidate_tree': '0' * 40}, {'profile_digest': 'bad'},
                        {'now': '2026-12-06T01:59:00Z'}, {'scope': 'live'}):
            with self.subTest(changes=changes):
                report = self.consume(claim, **changes)
                self.assertEqual(report['disposition'], 'held')
                self.assertFalse(report['dispatch_consumed'])
                self.assert_advisory(report)
        self.assertEqual(self.consume(claim)['disposition'], 'dispatch_consumed_fixture')

    def test_missing_or_unknown_outcome_blocks_retirement_and_other_work(self):
        claim = self.reserve()
        dispatch = self.consume(claim)
        self.assertEqual(dispatch['disposition'], 'dispatch_consumed_fixture')
        for changes in ({'outcome_kind': 'unknown'}, {'closure_verified': False},
                        {'closure_observer': 'primary'}, {'outcome_digest': EVIDENCE},
                        {'outcome_digest': dispatch['dispatch_digest']},
                        {'dispatch_digest': '0' * 64}, {'now': NOW}):
            with self.subTest(changes=changes):
                self.assertEqual(self.finish(claim, dispatch, **changes)['disposition'], 'held')
        self.assertEqual(self.retire(claim)['disposition'], 'held')
        new = snapshot(base_sha='1' * 40)
        self.assertEqual(self.reserve(snapshot=new, fresh=new, claimant='standby')['disposition'], 'held')
        p = candidate()
        with self.assertRaisesRegex(PlanError, 'recovery_reservation_active'):
            record_plan(self.db, p, repository_id=12, repository=p['repository'],
                        source_tree=p['source_tree'], target_head=p['target_head'],
                        owner=p['owner'], allowed_additions={a['path']: a['blob'] for a in p['additions']},
                        existing_paths=[], snapshot_complete=True, now=PLAN_NOW)
        self.assertEqual(self.consume(claim)['disposition'], 'held')

    def test_terminal_receipt_exactly_bound_and_never_releases_automatically(self):
        claim = self.reserve()
        dispatch = self.consume(claim)
        outcome = self.finish(claim, dispatch)
        self.assertEqual(outcome['disposition'], 'dispatch_outcome_recorded')
        self.assert_advisory(outcome)
        self.assertEqual(self.finish(claim, dispatch)['disposition'], 'dispatch_outcome_already_recorded')
        self.assertEqual(self.finish(claim, dispatch, outcome_digest='1' * 64)['disposition'], 'held')
        self.assertEqual(self.retire(claim, closure_digest='1' * 64)['disposition'], 'held')
        self.assertEqual(self.retire(claim, now=ATTEMPT)['disposition'], 'held')
        new = snapshot(base_sha='1' * 40)
        self.assertEqual(self.reserve(snapshot=new, fresh=new)['disposition'], 'held')
        self.assertEqual(self.retire(claim)['disposition'], 'retired')
        self.assertEqual(self.retire(claim)['disposition'], 'already_retired')
        self.assertEqual(self.consume(claim)['disposition'], 'held')
        next_claim = self.reserve(snapshot=new, fresh=new, now=FINISH)
        self.assertEqual(next_claim['disposition'], 'reserved')
        self.assertGreater(next_claim['fence'], claim['fence'])

    def test_legacy_non_dispatch_retirement_stays_compatible(self):
        claim = self.reserve()
        self.assertEqual(self.retire(claim)['disposition'], 'retired')
        self.assertEqual(self.consume(claim)['disposition'], 'held')

    def test_missing_or_locked_database_does_not_create_or_consume(self):
        self.assertEqual(self.consume({'fence': 1})['disposition'], 'held')
        self.assertFalse(self.db.exists())
        claim = self.reserve()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self.assertEqual(self.consume(claim)['disposition'], 'held')
        self.assertEqual(self.consume(claim)['disposition'], 'dispatch_consumed_fixture')

    def test_corrupted_dispatch_record_cannot_close_or_replay(self):
        claim = self.reserve()
        dispatch = self.consume(claim)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('UPDATE recovery_dispatches SET profile_digest = ? WHERE fence = ?',
                       ('2' * 64, claim['fence']))
        self.assertEqual(self.finish(claim, dispatch)['disposition'], 'held')
        self.assertEqual(self.retire(claim)['disposition'], 'held')
        self.assertEqual(self.consume(claim)['disposition'], 'held')


if __name__ == '__main__':
    unittest.main()
