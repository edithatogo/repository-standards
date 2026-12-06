import unittest

from systemone_probe_campaign import CampaignError, plan_campaign, reconcile_campaign
from test_systemone_hosted_probe import NOW, evidence, observation

CAMPAIGN = 'a' * 64
PREFERRED = 'd1.3-ultra'


def options(*, cap=1000, comparators=(), models=(PREFERRED,)):
    return {'campaign_id': CAMPAIGN, 'evidence_by_model': {m: evidence(m) for m in models},
            'comparators': comparators, 'approved_cap_microusd': cap, 'now': NOW}


def record(plan, model, billed=22, billing='b' * 64, obs=None):
    return {'operation_key': plan['models'][model]['operation_key'],
            'observation': observation(model=model) if obs is None else obs,
            'reported_billed_microusd': billed, 'billing_receipt_sha256': billing}


class CampaignTests(unittest.TestCase):
    def test_preferred_only_default_and_zero_budget(self):
        held = plan_campaign(campaign_id=CAMPAIGN, now=NOW)
        self.assertEqual(list(held['models']), [PREFERRED])
        self.assertEqual(held['max_candidate_requests'], 0)
        self.assertEqual(held['approved_cap_microusd'], 0)
        self.assertFalse(held['inference_authorized'])
        plan = plan_campaign(**options())
        self.assertEqual(plan['max_candidate_requests'], 1)
        self.assertEqual(plan['candidate_reserved_microusd'], 173)
        self.assertFalse(plan['reservation_recorded'])

    def test_comparators_explicit_and_aggregate_budget_prevents_overrun(self):
        cfg = options(cap=346, comparators=('d1.1', 'd1.2'),
                      models=(PREFERRED, 'd1.1', 'd1.2'))
        plan = plan_campaign(**cfg)
        self.assertEqual(list(plan['models']), [PREFERRED, 'd1.2', 'd1.1'])
        self.assertEqual(plan['max_candidate_requests'], 2)
        self.assertEqual(plan['candidate_reserved_microusd'], 346)
        self.assertEqual(plan['models']['d1.1']['disposition'], 'hold_budget')
        self.assertIsNone(plan['models']['d1.1']['operation_key'])
        self.assertNotEqual(plan['models'][PREFERRED]['operation_key'],
                            plan['models']['d1.2']['operation_key'])

    def test_no_comparator_substitutes_for_held_preferred_model(self):
        plan = plan_campaign(**options(comparators=('d1.2',), models=('d1.2',)))
        self.assertEqual(plan['models'][PREFERRED]['disposition'], 'hold_missing_evidence')
        self.assertEqual(plan['models']['d1.2']['disposition'], 'hold_preferred_not_ready')
        self.assertEqual(plan['max_candidate_requests'], 0)

    def test_manifest_replay_exact_and_foreign_or_ambiguous_inventory_refused(self):
        cfg = options()
        plan = plan_campaign(**cfg)
        self.assertEqual(plan, plan_campaign(**cfg))
        for args in ({**cfg, 'comparators': ('d1.2', 'd1.2')},
                     {**cfg, 'comparators': ('d1:3b',)},
                     {**cfg, 'evidence_by_model': {'d1.2': evidence('d1.2')}},
                     {**cfg, 'campaign_id': 'latest'}):
            with self.subTest(args=args), self.assertRaises(CampaignError):
                plan_campaign(**args)
        with self.assertRaises(CampaignError):
            reconcile_campaign({}, expected_manifest_sha256='0' * 64, **cfg)
        with self.assertRaises(CampaignError):
            reconcile_campaign({'d1.1': {}}, expected_manifest_sha256=plan['manifest_sha256'], **cfg)

    def test_missing_or_unknown_billing_is_not_zero_spend(self):
        cfg = options()
        plan = plan_campaign(**cfg)
        summary = reconcile_campaign({}, expected_manifest_sha256=plan['manifest_sha256'], **cfg)
        self.assertIsNone(summary['reported_total_billed_microusd'])
        self.assertEqual(summary['unreconciled_ceiling_microusd'], 173)
        self.assertFalse(summary['billing_authenticated'])
        unknown = record(plan, PREFERRED, billed=None, billing=None)
        summary = reconcile_campaign({PREFERRED: unknown}, expected_manifest_sha256=plan['manifest_sha256'], **cfg)
        self.assertEqual(summary['models'][PREFERRED]['observation_status'], 'valid_contract_observation')
        self.assertIsNone(summary['reported_total_billed_microusd'])
        self.assertEqual(summary['unreconciled_ceiling_microusd'], 173)
        self.assertFalse(summary['retry_authorized'])

    def test_accounting_claims_bind_operation_and_do_not_establish_actual_cost(self):
        cfg = options()
        plan = plan_campaign(**cfg)
        row = record(plan, PREFERRED)
        report = reconcile_campaign({PREFERRED: row}, expected_manifest_sha256=plan['manifest_sha256'], **cfg)
        self.assertEqual(report['reported_total_billed_microusd'], 22)
        self.assertEqual(report['unreconciled_ceiling_microusd'], 0)
        self.assertEqual(report['disposition'], 'claims_complete_unverified')
        self.assertIsNone(report['verified_actual_billed_microusd'])
        for change in ({'operation_key': '0' * 64}, {'billing_receipt_sha256': None},
                       {'reported_billed_microusd': True}):
            result = reconcile_campaign({PREFERRED: {**row, **change}},
                                        expected_manifest_sha256=plan['manifest_sha256'], **cfg)
            self.assertEqual(result['disposition'], 'hold_accounting_incomplete')
            self.assertEqual(result['unreconciled_ceiling_microusd'], 173)

    def test_over_reservation_and_duplicate_receipts_hold(self):
        cfg = options(comparators=('d1.2',), models=(PREFERRED, 'd1.2'))
        plan = plan_campaign(**cfg)
        first = record(plan, PREFERRED, billed=174)
        second = record(plan, 'd1.2', billed=22, billing='c' * 64)
        report = reconcile_campaign({PREFERRED: first, 'd1.2': second},
                                    expected_manifest_sha256=plan['manifest_sha256'], **cfg)
        self.assertEqual(report['disposition'], 'hold_reported_over_reservation')
        self.assertEqual(report['reported_total_billed_microusd'], 196)
        report = reconcile_campaign({PREFERRED: first, 'd1.2': {**second, 'billing_receipt_sha256': 'b' * 64}},
                                    expected_manifest_sha256=plan['manifest_sha256'], **cfg)
        self.assertEqual(report['disposition'], 'hold_accounting_incomplete')
        self.assertEqual(report['unreconciled_ceiling_microusd'], 346)
        self.assertIsNone(report['reported_total_billed_microusd'])
        self.assertFalse(report['retry_authorized'])


if __name__ == '__main__':
    unittest.main()
