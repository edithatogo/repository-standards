"""Atomic synthetic checkpoint-bound consumption and outcome transitions."""

import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from systemone_probe_campaign import plan_campaign
from systemone_trial_ledger import (reserve_campaign, consume_anchored_once,
                                   record_anchored_outcome)
from systemone_trial_checkpoint import build_checkpoint, compare_checkpoint
from test_systemone_trial_checkpoint import LEDGER, sha, backup
from test_systemone_trial_ledger import ledger_fixture, PREFERRED
from test_systemone_hosted_probe import NOW, evidence, observation

ATTEMPT = '2026-12-06T05:01:00Z'
FINISH = '2026-12-06T05:02:00Z'


class AnchoredTransitionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / 'ledger.sqlite'
        ledger_fixture(self.db)
        cfg = dict(campaign_id='a' * 64, evidence_by_model={PREFERRED: evidence()},
                   approved_cap_microusd=173, now=NOW)
        manifest = plan_campaign(**cfg)
        self.args = dict(expected_manifest_sha256=manifest['manifest_sha256'], **cfg)
        self.operation = dict(model=PREFERRED, operation_key=manifest['models'][PREFERRED]['operation_key'],
                              **self.args)
        self.assertEqual(reserve_campaign(self.db, **self.args)['disposition'], 'reserved_fixture')
        self.context = dict(ledger_id=LEDGER, sequence=1, predecessor_sha256=None, captured_at=NOW)
        self.anchor = build_checkpoint(self.db, **self.context)

    def consume(self, db=None, raw=None, context=None, **overrides):
        raw = self.anchor if raw is None else raw
        return consume_anchored_once(self.db if db is None else db,
                                     **{**self.operation, 'observed_now': ATTEMPT,
                                        'anchor_raw': raw, 'expected_checkpoint_sha256': sha(raw),
                                        'anchor_context': self.context if context is None else context,
                                        **overrides})

    def successor(self, result, sequence, predecessor, captured_at):
        raw = result['next_checkpoint_json'].encode('ascii')
        context = dict(ledger_id=LEDGER, sequence=sequence, predecessor_sha256=predecessor,
                       captured_at=captured_at)
        self.assertEqual(sha(raw), result['next_checkpoint_sha256'])
        self.assertEqual(json.loads(raw)['sequence'], sequence)
        self.assertEqual(compare_checkpoint(self.db, raw, expected_checkpoint_sha256=sha(raw),
                                            **context)['disposition'], 'checkpoint_matches')
        self.assertFalse(result['latest_anchor_verified'])
        self.assertFalse(result['storage_identity_verified'])
        self.assertFalse(result['inference_authorized'])
        self.assertTrue(result['external_anchor_update_required'])
        return raw, context

    def test_consume_and_outcome_produce_bound_successor_checkpoints(self):
        first = self.consume()
        self.assertEqual(first['disposition'], 'consumed_fixture')
        raw, context = self.successor(first, 2, sha(self.anchor), ATTEMPT)
        terminal = record_anchored_outcome(self.db, **self.operation, observed_now=FINISH,
                                          observation=observation(), anchor_raw=raw,
                                          expected_checkpoint_sha256=sha(raw), anchor_context=context)
        self.assertEqual(terminal['disposition'], 'fixture_valid')
        self.successor(terminal, 3, sha(raw), FINISH)
        self.assertFalse(terminal['reservation_released'])

    def test_stale_anchor_and_wrong_digest_hold_without_mutation(self):
        for changes in ({'expected_checkpoint_sha256': '0' * 64},
                        {'anchor_context': {**self.context, 'ledger_id': 'd' * 64}},
                        {'observed_now': '2026-12-06T04:59:00Z'}):
            self.assertEqual(self.consume(**changes)['disposition'], 'hold')
            self.assertEqual(build_checkpoint(self.db, **self.context), self.anchor)
        self.assertEqual(self.consume()['disposition'], 'consumed_fixture')
        self.assertEqual(self.consume()['disposition'], 'hold')

    def test_concurrent_consumers_with_same_anchor_cannot_both_win(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.consume(), range(8)))
        self.assertEqual(sum(r['disposition'] == 'consumed_fixture' for r in results), 1)
        self.assertTrue(all(not r['inference_authorized'] for r in results))

    def test_restored_preconsume_database_fails_current_external_anchor(self):
        restored = self.db.with_name('backup.sqlite')
        backup(self.db, restored)
        first = self.consume()
        raw, context = self.successor(first, 2, sha(self.anchor), ATTEMPT)
        self.assertEqual(self.consume(db=restored, raw=raw, context=context)['disposition'], 'hold')
        self.assertEqual(build_checkpoint(restored, **self.context), self.anchor)

    def test_successor_overflow_rolls_back_transition(self):
        context = {**self.context, 'sequence': 2**63 - 1, 'predecessor_sha256': 'e' * 64}
        raw = build_checkpoint(self.db, **context)
        self.assertEqual(self.consume(raw=raw, context=context)['disposition'], 'hold')
        self.assertEqual(build_checkpoint(self.db, **context), raw)
        self.assertEqual(self.consume()['disposition'], 'consumed_fixture')

    def test_unknown_terminal_is_anchored_without_retry_or_refund(self):
        raw, context = self.successor(self.consume(), 2, sha(self.anchor), ATTEMPT)
        result = record_anchored_outcome(self.db, **self.operation, observed_now=FINISH,
                                         observation=observation(status='unavailable'), anchor_raw=raw,
                                         expected_checkpoint_sha256=sha(raw), anchor_context=context)
        self.assertEqual(result['disposition'], 'fixture_held')
        self.successor(result, 3, sha(raw), FINISH)
        self.assertFalse(result['retry_authorized'])
        self.assertFalse(result['reservation_released'])
        self.assertEqual(record_anchored_outcome(self.db, **self.operation, observed_now=FINISH,
                         observation=observation(), anchor_raw=raw, expected_checkpoint_sha256=sha(raw),
                         anchor_context=context)['disposition'], 'hold')


if __name__ == '__main__':
    unittest.main()
