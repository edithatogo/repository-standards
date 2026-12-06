"""Durable local advisory arbitration; no source, network or writer."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
import sqlite3
import tempfile
import unittest

from merge_conflict_controller import operation_key
from remediation_ledger import reserve_recovery, retire_recovery, check_recovery, record_plan
from remediation_plan_contract import PlanError
from test_remediation_ledger import candidate, NOW as PLAN_NOW

POLICY = 'a' * 64
EVIDENCE = 'e' * 64
NOW = '2026-12-06T02:00:00Z'


def snapshot(**kw):
    value = dict(repository_id=12, head_repository_id=12, number=34,
                 head_sha='b' * 40, base_sha='c' * 40, base_ref='main')
    value.update(kw)
    return value


class ArbitrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.database = Path(tmp.name) / 'reservations.sqlite'

    def reserve(self, **kw):
        snap = snapshot()
        args = dict(snapshot=snap, fresh=snap, policy_digest=POLICY,
                    evidence_digest=EVIDENCE, claimant='primary',
                    now=NOW, scope='synthetic')
        args.update(kw)
        r = reserve_recovery(self.database, **args)
        self.assertIs(r['write_authorized'], False)
        self.assertIs(r['execution_authorized'], False)
        self.assertIs(r['evidence_authenticated'], False)
        return r

    def retire(self, claim, **kw):
        args = dict(snapshot=snapshot(), policy_digest=POLICY,
                    claimant=claim['claimant'], fence=claim['fence'],
                    closure_digest='f' * 64, closure_verified=True,
                    closure_observer='independent-verifier',
                    now=NOW, scope='synthetic')
        args.update(kw)
        return retire_recovery(self.database, **args)

    def check(self, claim, **kw):
        args = dict(snapshot=snapshot(), fresh=snapshot(), policy_digest=POLICY,
                    claimant=claim['claimant'], fence=claim['fence'],
                    now=NOW, scope='synthetic')
        args.update(kw)
        return check_recovery(self.database, **args)

    def plan(self):
        p = candidate()
        return record_plan(self.database, p, repository_id=12,
                           repository=p['repository'], source_tree=p['source_tree'],
                           target_head=p['target_head'], owner=p['owner'],
                           allowed_additions={a['path']: a['blob'] for a in p['additions']},
                           existing_paths=[], snapshot_complete=True, now=PLAN_NOW)

    def test_durable_single_claim_and_repeat_not_new_claim(self):
        a = self.reserve()
        self.assertEqual(a['disposition'], 'reserved')
        self.assertEqual(a['operation_key'], operation_key(snapshot(), POLICY))
        b = self.reserve()
        self.assertEqual(b['disposition'], 'already_reserved')
        self.assertEqual(b['fence'], a['fence'])
        self.assertEqual(self.reserve(claimant='standby')['disposition'], 'held')
        self.assertEqual(self.check(a)['disposition'], 'current_advisory_claim')

    def test_concurrent_primary_and_standby_cannot_both_win(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda actor: self.reserve(claimant=actor),
                                    ['primary', 'standby']))
        self.assertEqual(sorted(x['disposition'] for x in results), ['held', 'reserved'])

    def test_no_timeout_takeover_or_evidence_replacement(self):
        a = self.reserve()
        self.assertEqual(self.reserve(claimant='standby',
                         now='2026-12-07T02:00:00Z')['disposition'], 'held')
        self.assertEqual(self.reserve(evidence_digest='d' * 64)['disposition'], 'held')
        self.assertEqual(self.check(a)['disposition'], 'current_advisory_claim')

    def test_retirement_requires_exact_claim_and_independent_fixture_evidence(self):
        a = self.reserve()
        for change in ({'claimant': 'standby'}, {'fence': a['fence'] + 1},
                       {'closure_observer': 'primary'}, {'closure_digest': EVIDENCE},
                       {'closure_verified': False}, {'closure_digest': None}):
            with self.subTest(change=change):
                self.assertEqual(self.retire(a, **change)['disposition'], 'held')
        self.assertEqual(self.retire(a)['disposition'], 'retired')
        self.assertEqual(self.check(a)['disposition'], 'held')
        self.assertEqual(self.retire(a)['disposition'], 'already_retired')
        self.assertEqual(self.reserve()['disposition'], 'held')
        self.assertEqual(self.reserve(claimant='standby')['disposition'], 'held')

    def test_new_revision_after_retirement_gets_higher_fence(self):
        a = self.reserve()
        self.assertEqual(self.retire(a)['disposition'], 'retired')
        new = snapshot(base_sha='d' * 40)
        b = self.reserve(snapshot=new, fresh=new, claimant='standby')
        self.assertEqual(b['disposition'], 'reserved')
        self.assertGreater(b['fence'], a['fence'])
        self.assertEqual(self.check(a, snapshot=new, fresh=new,
                                    claimant='standby')['disposition'], 'held')
        self.assertEqual(self.check(b, snapshot=new, fresh=new)['disposition'],
                         'current_advisory_claim')

    def test_active_claim_excludes_other_pr_and_default_branch(self):
        self.reserve()
        for snap in (snapshot(number=35), snapshot(number=None, head_sha='c' * 40)):
            self.assertEqual(self.reserve(snapshot=snap, fresh=snap)['disposition'], 'held')

    def test_same_repository_additive_plan_and_recovery_are_mutually_exclusive(self):
        self.assertEqual(self.plan()['disposition'], 'recorded')
        self.assertEqual(self.reserve()['disposition'], 'held')
        other = self.database.with_name('other.sqlite')
        self.database = other
        a = self.reserve()
        with self.assertRaisesRegex(PlanError, 'recovery_reservation_active'):
            self.plan()
        self.retire(a)
        self.assertEqual(self.plan()['disposition'], 'recorded')

    def test_invalid_or_stale_context_never_creates_database(self):
        for kw in ({'scope': 'live'}, {'fresh': snapshot(head_sha='f' * 40)},
                   {'snapshot': snapshot(repository_id=True)}, {'claimant': 'arbitrary'},
                   {'evidence_digest': 'bad'}, {'now': 'invalid'}):
            self.assertEqual(self.reserve(**kw)['disposition'], 'held')
            self.assertFalse(self.database.exists())

    def test_locked_database_fails_closed(self):
        a = self.reserve()
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self.assertEqual(self.reserve()['disposition'], 'held')
        self.assertEqual(self.check(a)['disposition'], 'current_advisory_claim')

    def test_check_requires_fresh_exact_identity(self):
        a = self.reserve()
        self.assertEqual(self.check(a, fresh=snapshot(base_sha='f' * 40))['disposition'], 'held')
        self.assertEqual(self.check(a, claimant='standby')['disposition'], 'held')

    def test_clock_regression_and_unknown_database_do_not_authorize_claim(self):
        absent = dict(claimant='primary', fence=1)
        self.assertEqual(self.check(absent)['disposition'], 'held')
        self.assertFalse(self.database.exists())
        a = self.reserve()
        earlier = '2026-12-06T01:59:59Z'
        self.assertEqual(self.check(a, now=earlier)['disposition'], 'held')
        self.assertEqual(self.retire(a, now=earlier)['disposition'], 'held')
        self.assertEqual(self.reserve(now=earlier)['disposition'], 'held')

    def test_retired_operation_remains_blocked_after_new_generation(self):
        a = self.reserve()
        self.retire(a)
        new = snapshot(base_sha='d' * 40)
        b = self.reserve(snapshot=new, fresh=new, claimant='standby')
        self.assertEqual(b['disposition'], 'reserved')
        self.assertEqual(self.reserve()['disposition'], 'held')
        self.assertEqual(self.retire(a, closure_digest='1' * 64)['disposition'], 'held')
        self.assertEqual(self.check(b, snapshot=new, fresh=new)['disposition'],
                         'current_advisory_claim')
