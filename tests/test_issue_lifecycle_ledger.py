"""Durable issue ownership and consume-before-execution failure controls."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

import remediation_ledger as ledger
from remediation_plan_contract import PlanError
from test_recovery_arbitration import snapshot, POLICY, EVIDENCE, NOW as RECOVERY_NOW
from test_remediation_ledger import candidate, NOW as PLAN_NOW


NOW = '2026-12-16T01:00:00Z'
LATER = '2026-12-16T01:01:00Z'


class IssueLifecycleLedgerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / 'ledger.sqlite'

    def reserve(self, **changes):
        return ledger.reserve_issue(self.db, **{
            'repository_id': 12, 'issue_id': 101, 'issue_number': 9,
            'issue_digest': 'a' * 64, 'source_sha': 'b' * 40,
            'policy_digest': 'c' * 64, 'claimant': 'worker-1',
            'work_item': {'track': 'issue_work', 'acceptance': ['verified behavior']},
            'now': NOW, **changes})

    def read(self, **changes):
        return ledger.get_issue(self.db, **{'repository_id': 12, 'issue_id': 101, **changes})

    def step(self, record, new_state, **changes):
        return ledger.transition_issue(self.db, **{
            'repository_id': record['repository_id'], 'issue_id': record['issue_id'],
            'claimant': record['claimant'], 'fence': record['fence'],
            'expected_version': record['version'], 'expected_state': record['state'],
            'new_state': new_state, 'receipt': {'step': new_state}, 'now': LATER,
            'charge_attempt': new_state == 'implementing', **changes})

    def retire(self, record, **changes):
        return ledger.retire_issue(self.db, **{
            'repository_id': record['repository_id'], 'issue_id': record['issue_id'],
            'claimant': record['claimant'], 'fence': record['fence'],
            'expected_version': record['version'], 'reason': 'owner_reconciled',
            'now': LATER, **changes})

    def additive(self):
        p = candidate()
        return ledger.record_plan(self.db, p, repository_id=12,
            repository=p['repository'], source_tree=p['source_tree'],
            target_head=p['target_head'], owner=p['owner'],
            allowed_additions={a['path']: a['blob'] for a in p['additions']},
            existing_paths=[], snapshot_complete=True, now=PLAN_NOW)

    def recovery(self):
        snap = snapshot()
        return ledger.reserve_recovery(self.db, snapshot=snap, fresh=snap,
            policy_digest=POLICY, evidence_digest=EVIDENCE, claimant='primary',
            now=RECOVERY_NOW, scope='synthetic')

    def assert_no_authority(self, report):
        for name in ('execution_authorized', 'inference_authorized',
                     'write_authorized', 'close_authorized', 'evidence_authenticated'):
            self.assertIs(report[name], False)

    def test_reservation_replay_is_exact_and_work_item_is_immutable(self):
        first = self.reserve()
        self.assertEqual(first['outcome'], 'reserved')
        self.assertEqual(first['record']['state'], 'ready')
        self.assertEqual(first['record']['attempts'], 0)
        self.assertEqual(self.reserve()['outcome'], 'idempotent')
        for change in ({'claimant': 'worker-2'}, {'source_sha': 'd' * 40},
                       {'issue_digest': 'd' * 64}, {'policy_digest': 'd' * 64},
                       {'work_item': {'track': 'different'}}, {'max_attempts': 1}):
            with self.subTest(change=change):
                self.assertEqual(self.reserve(**change)['outcome'], 'held')
                self.assertEqual(self.read()['record'], first['record'])
        first['record']['work_item']['track'] = 'caller-mutated'
        self.assertEqual(self.read()['record']['work_item']['track'], 'issue_work')
        self.assert_no_authority(first)

    def test_concurrent_issue_claims_have_one_repository_owner(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda n: self.reserve(issue_id=100+n, issue_number=n), range(1, 5)))
        self.assertEqual(sum(r['outcome'] == 'reserved' for r in results), 1)
        self.assertEqual(sum(r['outcome'] == 'held' for r in results), 3)
        winner = next(r['record'] for r in results if r['outcome'] == 'reserved')
        self.assertEqual(self.reserve(repository_id=13)['outcome'], 'reserved')
        self.assertIsNone(winner['retired_at'])

    def test_concurrent_transition_charges_one_attempt_and_replay_cannot_dispatch(self):
        record = self.reserve()['record']
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.step(record, 'implementing'), range(4)))
        self.assertEqual(sum(r['outcome'] == 'transitioned' for r in results), 1)
        self.assertEqual(sum(r['outcome'] == 'idempotent' for r in results), 3)
        self.assertEqual(self.read()['record']['attempts'], 1)
        self.assertEqual(self.read()['record']['version'], 2)
        for report in results:
            self.assert_no_authority(report)

    def test_attempt_is_durable_before_execution_and_fix_budget_cannot_reset(self):
        record = self.reserve()['record']
        self.assertEqual(self.step(record, 'implementing', charge_attempt=False)['outcome'], 'held')
        record = self.step(record, 'implementing')['record']
        self.assertEqual(record['attempts'], 1)
        self.assertEqual(self.reserve(now=LATER)['record']['attempts'], 1)
        self.assertEqual(self.retire(record)['outcome'], 'held')
        record = self.step(record, 'reviewing')['record']
        record = self.step(record, 'ready')['record']
        record = self.step(record, 'implementing')['record']
        record = self.step(record, 'reviewing')['record']
        before = self.read()['record']
        denied = self.step(record, 'ready')
        self.assertEqual(denied['outcome'], 'held')
        self.assertEqual(denied['reason'], 'issue_attempt_budget')
        self.assertEqual(self.read()['record'], before)
        record = self.step(record, 'held')['record']
        self.assertEqual(self.retire(record)['outcome'], 'retired')
        self.assertEqual(self.reserve(source_sha='d'*40, now=LATER)['outcome'], 'held')

    def test_linear_completion_and_unknown_closure_never_replay_write(self):
        record = self.reserve()['record']
        for state in ('implementing', 'reviewing', 'awaiting_pr', 'awaiting_receiving',
                      'closure_ready', 'closing', 'closure_unknown'):
            result = self.step(record, state)
            self.assertEqual(result['outcome'], 'transitioned', result)
            record = result['record']
        for state in ('closing', 'ready', 'held'):
            self.assertEqual(self.step(record, state)['outcome'], 'held')
        self.assertEqual(self.retire(record)['outcome'], 'held')
        self.assertEqual(self.reserve(issue_id=102, issue_number=10, now=LATER)['outcome'], 'held')
        record = self.step(record, 'closed', receipt={'readback': 'verified_closed'})['record']
        self.assertEqual(record['state'], 'closed')
        retired = self.retire(record)
        self.assertEqual(retired['outcome'], 'retired')
        self.assertEqual(self.retire(record)['outcome'], 'idempotent')
        next_claim = self.reserve(issue_id=102, issue_number=10, now=LATER)
        self.assertEqual(next_claim['outcome'], 'reserved')
        self.assertGreater(next_claim['record']['fence'], record['fence'])

    def test_stale_claim_version_clock_and_receipt_do_not_mutate(self):
        ready = self.reserve()['record']
        for changes in ({'claimant': 'worker-2'}, {'fence': ready['fence']+1},
                        {'expected_version': 9}, {'expected_state': 'reviewing'},
                        {'now': '2026-12-15T01:00:00Z'}, {'receipt': {'large': 'x' * 32768}},
                        {'charge_attempt': 1}):
            with self.subTest(changes=changes):
                self.assertEqual(self.step(ready, 'implementing', **changes)['outcome'], 'held')
                self.assertEqual(self.read()['record'], ready)
        current = self.step(ready, 'implementing')['record']
        self.assertEqual(self.step(ready, 'implementing', receipt={'different': True})['outcome'], 'held')
        current = self.step(current, 'reviewing')['record']
        self.assertEqual(self.step(ready, 'implementing')['outcome'], 'held')
        self.assertEqual(self.read()['record'], current)

    def test_retirement_is_explicit_and_does_not_reset_consumed_budget(self):
        record = self.reserve()['record']
        record = self.step(record, 'implementing')['record']
        record = self.step(record, 'held')['record']
        self.assertEqual(self.retire(record, reason='')['outcome'], 'held')
        self.assertEqual(self.retire(record)['outcome'], 'retired')
        self.assertEqual(self.reserve(now=LATER)['outcome'], 'held')
        fresh = self.reserve(source_sha='d' * 40, now=LATER)
        self.assertEqual(fresh['outcome'], 'reserved')
        self.assertEqual(fresh['record']['attempts'], 1)
        self.assertGreater(fresh['record']['fence'], record['fence'])
        self.assertEqual(self.step(record, 'ready')['outcome'], 'held')

    def test_absent_reads_and_invalid_requests_never_create_database(self):
        self.assertEqual(self.read()['outcome'], 'not_found')
        self.assertFalse(self.db.exists())
        for changes in ({'repository_id': True}, {'issue_id': 0}, {'issue_number': -1},
                        {'issue_digest': 'bad'}, {'source_sha': 'main'}, {'policy_digest': 'bad'},
                        {'claimant': 'with whitespace'}, {'work_item': []},
                        {'work_item': {'large': 'x' * 131072}}, {'work_item': {'nan': float('nan')}},
                        {'work_item': {1: 'nonstring'}}, {'max_attempts': 3}):
            with self.subTest(changes=changes):
                self.assertEqual(self.reserve(**changes)['outcome'], 'held')
                self.assertFalse(self.db.exists())

    def test_issue_and_additive_reservations_exclude_each_other(self):
        self.reserve()
        with self.assertRaisesRegex(PlanError, 'issue_reservation_active'):
            self.additive()
        self.db = self.root / 'additive-first.sqlite'
        self.assertEqual(self.additive()['disposition'], 'recorded')
        self.assertEqual(self.reserve()['reason'], 'additive_reservation_present')
        self.assertEqual(self.read()['outcome'], 'not_found')

    def test_issue_and_recovery_reservations_exclude_each_other(self):
        self.reserve()
        self.assertEqual(self.recovery()['reason'], 'issue_reservation_active')
        self.db = self.root / 'recovery-first.sqlite'
        self.assertEqual(self.recovery()['disposition'], 'reserved')
        self.assertEqual(self.reserve()['reason'], 'recovery_reservation_active')
        self.assertEqual(self.read()['outcome'], 'not_found')

    def test_symlink_database_parent_and_companion_are_refused(self):
        original = self.reserve()['record']
        actual = self.db
        link = self.root / 'linked.sqlite'
        link.symlink_to(actual)
        self.db = link
        self.assertEqual(self.reserve()['outcome'], 'held')
        self.assertEqual(self.read()['outcome'], 'held')
        alias = self.root / 'alias'
        alias.symlink_to(self.root, target_is_directory=True)
        self.db = alias / actual.name
        self.assertEqual(self.reserve()['outcome'], 'held')
        self.db = actual
        companion = self.root / (actual.name + '-journal')
        target = self.root / 'sentinel'
        target.write_text('preserved')
        companion.symlink_to(target)
        self.assertEqual(self.step(original, 'implementing')['outcome'], 'held')
        self.assertEqual(target.read_text(), 'preserved')
        companion.unlink()
        self.assertEqual(self.read()['record'], original)

    def test_busy_database_fails_without_a_transition(self):
        record = self.reserve()['record']
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self.assertEqual(self.step(record, 'implementing')['outcome'], 'held')
        self.assertEqual(self.read()['record'], record)
        self.assertEqual(self.step(record, 'implementing')['outcome'], 'transitioned')

    def test_invalid_stored_work_identity_is_not_reinterpreted(self):
        self.reserve()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE issue_claims SET work_item = ?", ('{"track":"tampered"}',))
        self.assertEqual(self.read()['outcome'], 'held')
        self.assertEqual(self.reserve()['outcome'], 'held')


if __name__ == '__main__':
    unittest.main()
