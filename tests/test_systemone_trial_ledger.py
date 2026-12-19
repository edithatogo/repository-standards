import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from systemone_probe_campaign import plan_campaign
from systemone_trial_ledger import reserve_campaign, consume_once, record_outcome
from test_systemone_hosted_probe import NOW, evidence, observation

PREFERRED = 'd1.3-ultra'
LATER = '2026-12-06T05:01:00Z'


def ledger_fixture(path):
    # Existing F03 schema, not a second runtime database.
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE reservations (repository_id INTEGER NOT NULL, '
                   'path TEXT NOT NULL COLLATE NOCASE, blob TEXT NOT NULL, '
                   'plan_digest TEXT NOT NULL, PRIMARY KEY (repository_id, path))')
        db.execute('CREATE TABLE recovery_claims (fence INTEGER PRIMARY KEY AUTOINCREMENT, '
                   'repository_id INTEGER NOT NULL, operation_key TEXT NOT NULL UNIQUE, '
                   'claimant TEXT NOT NULL, evidence_digest TEXT NOT NULL, created_at TEXT NOT NULL, '
                   'retired_at TEXT, closure_digest TEXT UNIQUE, closure_observer TEXT)')
        db.execute('INSERT INTO reservations VALUES (1, ?, ?, ?)', ('docs/fixture.md', 'a' * 40, 'b' * 64))


class TrialLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / 'existing.sqlite'
        ledger_fixture(self.db)
        self.cfg = {'campaign_id': 'a' * 64, 'evidence_by_model': {
            PREFERRED: evidence(), 'd1.2': evidence('d1.2')},
            'comparators': ('d1.2',), 'approved_cap_microusd': 346, 'now': NOW}
        self.plan = plan_campaign(**self.cfg)
        self.args = {**self.cfg, 'expected_manifest_sha256': self.plan['manifest_sha256']}

    def claim(self, model=PREFERRED, clock=LATER, **overrides):
        return consume_once(self.db, model=model, operation_key=self.plan['models'][model]['operation_key'],
                            observed_now=clock, **{**self.args, **overrides})

    def finish(self, model=PREFERRED, *, record=None, clock=LATER):
        return record_outcome(self.db, model=model, operation_key=self.plan['models'][model]['operation_key'],
                              observed_now=clock, observation=observation(model=model) if record is None else record,
                              **self.args)

    def test_reserve_existing_ledger_only_and_preserve_native_reservations(self):
        missing = self.db.with_name('missing.sqlite')
        self.assertEqual(reserve_campaign(missing, **self.args)['disposition'], 'hold')
        self.assertFalse(missing.exists())
        self.assertEqual(reserve_campaign(self.db, **self.args)['disposition'], 'reserved_fixture')
        self.assertEqual(reserve_campaign(self.db, **self.args)['disposition'], 'already_reserved')
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute('SELECT path FROM reservations').fetchall(), [('docs/fixture.md',)])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM recovery_claims').fetchone()[0], 0)

    def test_zero_budget_and_wrong_manifest_hold(self):
        zero = {**self.cfg, 'approved_cap_microusd': 0}
        zero['expected_manifest_sha256'] = plan_campaign(**zero)['manifest_sha256']
        self.assertEqual(reserve_campaign(self.db, **zero)['disposition'], 'hold')
        self.assertEqual(reserve_campaign(self.db, **{**self.args, 'expected_manifest_sha256': '0' * 64})['disposition'], 'hold')

    def test_allocation_cannot_be_replayed_under_new_campaign_or_cap(self):
        reserve_campaign(self.db, **self.args)
        for change in ({'campaign_id': 'c' * 64}, {'approved_cap_microusd': 1000}):
            cfg = {**self.cfg, **change}
            other = {**cfg, 'expected_manifest_sha256': plan_campaign(**cfg)['manifest_sha256']}
            self.assertEqual(reserve_campaign(self.db, **other)['disposition'], 'hold')

    def test_atomic_consume_once_across_threads_and_restart(self):
        reserve_campaign(self.db, **self.args)
        with ThreadPoolExecutor(max_workers=4) as pool:
            outcomes = list(pool.map(lambda _: self.claim(), range(8)))
        self.assertEqual(sum(row['disposition'] == 'consumed_fixture' for row in outcomes), 1)
        self.assertEqual(self.claim()['disposition'], 'hold')
        self.assertTrue(all(not row['inference_authorized'] and not row['retry_authorized'] for row in outcomes))
        self.assertEqual(reserve_campaign(self.db, **self.args)['disposition'], 'already_reserved')
        self.assertEqual(self.claim()['disposition'], 'hold')

    def test_comparator_waits_for_valid_preferred_fixture(self):
        reserve_campaign(self.db, **self.args)
        self.assertEqual(self.claim('d1.2')['disposition'], 'hold')
        self.assertEqual(self.claim()['disposition'], 'consumed_fixture')
        self.assertEqual(self.claim('d1.2')['disposition'], 'hold')
        done = self.finish()
        self.assertEqual(done['disposition'], 'fixture_valid')
        self.assertFalse(done['reservation_released'])
        self.assertIsNone(done['verified_actual_billed_microusd'])
        self.assertEqual(self.claim('d1.2')['disposition'], 'consumed_fixture')
        self.assertEqual(self.finish('d1.2')['disposition'], 'fixture_valid')
        self.assertEqual(self.claim()['disposition'], 'hold')

    def test_unknown_outcome_irreversible_no_refund_or_fallback(self):
        reserve_campaign(self.db, **self.args)
        self.claim()
        result = self.finish(record=observation(status='unavailable'))
        self.assertEqual(result['disposition'], 'fixture_held')
        self.assertFalse(result['reservation_released'])
        self.assertEqual(result['reserved_microusd'], 173)
        self.assertEqual(self.finish()['disposition'], 'hold')
        self.assertEqual(self.claim()['disposition'], 'hold')
        self.assertEqual(self.claim('d1.2')['disposition'], 'hold')

    def test_stale_clock_and_wrong_operation_and_unclaimed_finish_hold(self):
        reserve_campaign(self.db, **self.args)
        self.assertEqual(self.finish()['disposition'], 'hold')
        self.assertEqual(self.claim(clock='2026-12-07T05:00:00Z')['disposition'], 'hold')
        self.assertEqual(self.claim(clock='2026-12-06T04:59:00Z')['disposition'], 'hold')
        self.assertEqual(consume_once(self.db, model=PREFERRED, operation_key='0' * 64,
                                     observed_now=LATER, **self.args)['disposition'], 'hold')
        self.assertEqual(self.claim()['disposition'], 'consumed_fixture')

    def test_partial_or_malformed_ledger_inventory_never_recreated(self):
        reserve_campaign(self.db, **self.args)
        with sqlite3.connect(self.db) as db:
            db.execute('DELETE FROM systemone_trial_operations WHERE model = ?', ('d1.2',))
        self.assertEqual(self.claim()['disposition'], 'hold')
        self.assertEqual(reserve_campaign(self.db, **self.args)['disposition'], 'hold')


if __name__ == '__main__':
    unittest.main()
