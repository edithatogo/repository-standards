"""Rehearse restoration against an independently retained synthetic checkpoint."""
import hashlib
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from systemone_probe_campaign import plan_campaign
from systemone_trial_ledger import reserve_campaign, consume_once, record_outcome
from systemone_trial_checkpoint import CheckpointHold, build_checkpoint, compare_checkpoint
from test_systemone_hosted_probe import NOW, evidence, observation
from test_systemone_trial_ledger import ledger_fixture, PREFERRED, LATER

LEDGER = 'c' * 64
CAPTURED = '2026-12-06T05:02:00Z'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def backup(source, destination):
    with closing(sqlite3.connect(source)) as origin, closing(sqlite3.connect(destination)) as target:
        origin.backup(target)


class TrialCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / 'ledger.sqlite'
        ledger_fixture(self.db)
        self.cfg = dict(campaign_id='a' * 64, evidence_by_model={PREFERRED: evidence()},
                        approved_cap_microusd=173, now=NOW)
        self.plan = plan_campaign(**self.cfg)
        self.args = dict(expected_manifest_sha256=self.plan['manifest_sha256'], **self.cfg)
        self.op = dict(model=PREFERRED, operation_key=self.plan['models'][PREFERRED]['operation_key'],
                       observed_now=LATER, **self.args)
        self.assertEqual(reserve_campaign(self.db, **self.args)['disposition'], 'reserved_fixture')

    def checkpoint(self, db=None, *, sequence=1, predecessor=None, captured_at=CAPTURED):
        return build_checkpoint(self.db if db is None else db, ledger_id=LEDGER,
                                sequence=sequence, predecessor_sha256=predecessor, captured_at=captured_at)

    def compare(self, raw, db=None, **changes):
        context = dict(expected_checkpoint_sha256=sha(raw), ledger_id=LEDGER,
                       sequence=1, predecessor_sha256=None, captured_at=CAPTURED)
        return compare_checkpoint(self.db if db is None else db, raw, **{**context, **changes})

    def test_read_only_match_has_no_authority_and_is_deterministic(self):
        before = self.db.read_bytes()
        raw = self.checkpoint()
        self.assertEqual(raw, self.checkpoint())
        result = self.compare(raw)
        self.assertEqual(result['disposition'], 'checkpoint_matches')
        for key in ('latest_anchor_verified', 'storage_identity_verified', 'inference_authorized',
                    'write_authorized', 'retry_authorized', 'reservation_released'):
            self.assertFalse(result[key])
        self.assertEqual(before, self.db.read_bytes())

    def test_restored_preconsume_database_fails_latest_attempted_checkpoint(self):
        old = self.db.with_name('preconsume.sqlite')
        backup(self.db, old)
        original = self.checkpoint()
        self.assertEqual(consume_once(self.db, **self.op)['disposition'], 'consumed_fixture')
        latest = self.checkpoint(sequence=2, predecessor=sha(original))
        self.assertNotEqual(original, latest)
        self.assertEqual(self.compare(latest, sequence=2, predecessor_sha256=sha(original))['disposition'],
                         'checkpoint_matches')
        result = self.compare(latest, old, sequence=2, predecessor_sha256=sha(original))
        self.assertEqual(result['disposition'], 'hold')
        self.assertEqual(result['reason'], 'ledger_checkpoint_mismatch')

    def test_terminal_observation_and_removed_campaign_are_detected(self):
        consume_once(self.db, **self.op)
        older = self.db.with_name('attempted.sqlite')
        backup(self.db, older)
        self.assertEqual(record_outcome(self.db, observation=observation(), **self.op)['disposition'],
                         'fixture_valid')
        latest = self.checkpoint()
        self.assertEqual(self.compare(latest, older)['disposition'], 'hold')
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('DELETE FROM systemone_trial_operations')
            db.execute('DELETE FROM systemone_trial_campaigns')
        self.assertEqual(self.compare(latest)['disposition'], 'hold')

    def test_missing_database_and_corrupt_inventory_hold_without_initialization(self):
        raw = self.checkpoint()
        missing = self.db.with_name('missing.sqlite')
        self.assertEqual(self.compare(raw, missing)['disposition'], 'hold')
        self.assertFalse(missing.exists())
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('DELETE FROM systemone_trial_operations')
        with self.assertRaises(CheckpointHold):
            self.checkpoint()
        self.assertEqual(self.compare(raw)['disposition'], 'hold')

    def test_anchor_identity_sequence_and_digest_must_match_external_context(self):
        raw = self.checkpoint()
        for change in ({'ledger_id': 'b' * 64}, {'expected_checkpoint_sha256': '0' * 64},
                       {'sequence': 2, 'predecessor_sha256': sha(raw)},
                       {'captured_at': '2026-12-06T05:03:00Z'}):
            self.assertEqual(self.compare(raw, **change)['disposition'], 'hold')
        with self.assertRaises(CheckpointHold):
            self.checkpoint(sequence=2)
        with self.assertRaises(CheckpointHold):
            self.checkpoint(captured_at='2026-12-06T04:00:00Z')

    def test_full_namespace_detects_other_campaign_removal(self):
        second = evidence()
        second['receipt_digests']['spend'] = 'd' * 64
        cfg = {**self.cfg, 'campaign_id': 'b' * 64, 'evidence_by_model': {PREFERRED: second}}
        plan = plan_campaign(**cfg)
        self.assertEqual(reserve_campaign(self.db, expected_manifest_sha256=plan['manifest_sha256'],
                                          **cfg)['disposition'], 'reserved_fixture')
        raw = self.checkpoint()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute('DELETE FROM systemone_trial_operations WHERE campaign_id = ?', (cfg['campaign_id'],))
            db.execute('DELETE FROM systemone_trial_campaigns WHERE campaign_id = ?', (cfg['campaign_id'],))
        self.assertEqual(self.compare(raw)['disposition'], 'hold')


if __name__ == '__main__':
    unittest.main()
