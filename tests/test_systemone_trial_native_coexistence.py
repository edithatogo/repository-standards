"""Coexistence qualification using the real F03 ledger API, not copied DDL."""

import tempfile
import unittest
from pathlib import Path

from remediation_ledger import reserve_recovery, check_recovery, retire_recovery, record_plan
from systemone_probe_campaign import plan_campaign
from systemone_trial_ledger import reserve_campaign, consume_once, record_outcome
from test_recovery_arbitration import snapshot, POLICY, EVIDENCE, NOW as RECOVERY_NOW
from test_remediation_ledger import candidate, NOW as PLAN_NOW
from test_systemone_hosted_probe import NOW, evidence, observation


class TrialNativeCoexistenceTests(unittest.TestCase):
    def test_native_initialization_recovery_and_additive_plan_survive_trial(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'existing.sqlite'
            snap = snapshot()
            claim_args = dict(snapshot=snap, fresh=snap, policy_digest=POLICY,
                              evidence_digest=EVIDENCE, claimant='primary',
                              now=RECOVERY_NOW, scope='synthetic')
            claim = reserve_recovery(db, **claim_args)
            self.assertEqual(claim['disposition'], 'reserved')
            model = 'd1.3-ultra'
            cfg = dict(campaign_id='a' * 64, evidence_by_model={model: evidence()},
                       approved_cap_microusd=173, now=NOW)
            manifest = plan_campaign(**cfg)
            args = dict(expected_manifest_sha256=manifest['manifest_sha256'], **cfg)
            operation = dict(model=model, operation_key=manifest['models'][model]['operation_key'],
                             observed_now=NOW, **args)
            self.assertEqual(reserve_campaign(db, **args)['disposition'], 'reserved_fixture')
            self.assertEqual(consume_once(db, **operation)['disposition'], 'consumed_fixture')
            result = record_outcome(db, observation=observation(), **operation)
            self.assertEqual(result['disposition'], 'fixture_valid')
            self.assertFalse(result['inference_authorized'])
            self.assertFalse(result['reservation_released'])
            check_args = dict(snapshot=snap, fresh=snap, policy_digest=POLICY,
                              claimant='primary', fence=claim['fence'],
                              now=NOW, scope='synthetic')
            self.assertEqual(check_recovery(db, **check_args)['disposition'], 'current_advisory_claim')
            self.assertEqual(reserve_recovery(db, **{**claim_args, 'claimant': 'standby',
                                                   'now': NOW})['disposition'], 'held')
            retirement = retire_recovery(db, snapshot=snap, policy_digest=POLICY,
                                         claimant='primary', fence=claim['fence'],
                                         closure_digest='f' * 64, closure_verified=True,
                                         closure_observer='independent-verifier',
                                         now=NOW, scope='synthetic')
            self.assertEqual(retirement['disposition'], 'retired')
            plan = candidate()
            # The additive-plan fixture is independently timed; use its own
            # frozen clock and a different repo so recovery history is intact.
            receipt = record_plan(db, plan, repository_id=13,
                                  repository=plan['repository'], source_tree=plan['source_tree'],
                                  target_head=plan['target_head'], owner=plan['owner'],
                                  allowed_additions={a['path']: a['blob'] for a in plan['additions']},
                                  existing_paths=[], snapshot_complete=True, now=PLAN_NOW)
            self.assertEqual(receipt['disposition'], 'recorded')
            self.assertFalse(receipt['write_authorized'])
            self.assertEqual(reserve_campaign(db, **args)['disposition'], 'already_reserved')
            self.assertEqual(consume_once(db, **operation)['disposition'], 'hold')


if __name__ == '__main__':
    unittest.main()
