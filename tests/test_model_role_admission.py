import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from model_candidate_review import ROLE_METRICS
from model_role_admission import ROLES, review_candidate, reassessment_plan, validate_registry


REGISTRY = Path(__file__).resolve().parents[1] / 'registry' / 'model-roles.json'
NOW = '2026-11-29T00:00:00Z'


def candidate():
    return {'role': 'coding', 'model_id': 'example/coder', 'revision': 'a' * 40,
            'asset_manifest_sha256': '1' * 64, 'rights_receipt_sha256': '2' * 64,
            'runtime_receipt_sha256': '3' * 64, 'resource_receipt_sha256': '4' * 64,
            'policy_sha256': '5' * 64, 'benchmark_spec_sha256': '6' * 64,
            'context_sha256': '7' * 64}


class RoleAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.registry = json.loads(REGISTRY.read_text())

    def test_registry_covers_all_roles_without_active_model(self):
        self.assertEqual(set(validate_registry(self.registry)), set(ROLES))
        self.assertEqual(len(ROLES), 14)
        self.assertTrue(all(x['champion'] is None for x in self.registry['roles'].values()))

    def test_registry_and_plan_use_canonical_evaluator_roles_and_metrics(self):
        self.assertEqual(set(ROLES), set(ROLE_METRICS))
        self.assertEqual(set(validate_registry(self.registry)), set(ROLE_METRICS))
        result = reassessment_plan(self.registry, {}, {}, as_of=NOW)
        self.assertEqual({role: state['quality_metric'] for role, state in result['roles'].items()}, ROLE_METRICS)

    def test_evaluator_metric_drift_requires_review(self):
        c = candidate()
        current = {'coding': {'candidate': c, 'expected': c}}
        state = reassessment_plan(self.registry, current, {}, as_of=NOW)['roles']['coding']
        prior = {'coding': {'binding_sha256': state['binding_sha256'], 'role_policy_sha256': state['role_policy_sha256'],
                            'evaluation_receipt_sha256': '8' * 64, 'evaluated_at': '2026-11-28T00:00:00Z'}}
        with patch.dict(ROLE_METRICS, {'coding': 'new_repair_metric_ppm'}):
            self.assertEqual(reassessment_plan(self.registry, current, prior, as_of=NOW)['roles']['coding']['status'], 'due_role_policy_changed')

    def test_registry_rejects_missing_role_or_unqualified_champion(self):
        for kind in ('missing', 'champion', 'cadence'):
            with self.subTest(kind=kind):
                reg = copy.deepcopy(self.registry)
                if kind == 'missing':
                    del reg['roles']['world']
                elif kind == 'champion':
                    reg['roles']['coding']['champion'] = 'example/coder'
                else:
                    reg['roles']['coding']['review_days'] = True
                with self.assertRaises(ValueError):
                    validate_registry(reg)

    def test_complete_identity_is_only_consistent_for_review(self):
        c = candidate()
        result = review_candidate(c, copy.deepcopy(c))
        self.assertEqual(result['status'], 'consistent_for_independent_review')
        self.assertFalse(result['evidence_authenticated'])
        self.assertFalse(result['admission_authorized'])
        self.assertFalse(result['promotion_authorized'])

    def test_missing_evidence_holds(self):
        c = candidate()
        c['rights_receipt_sha256'] = None
        result = review_candidate(c, candidate())
        self.assertEqual(result['status'], 'hold_missing_evidence')
        self.assertIn('rights_receipt_sha256', result['missing'])
        self.assertIsNone(result['binding_sha256'])

    def test_role_revision_and_receipt_substitution_holds(self):
        for key, value in (('role', 'nli'), ('revision', 'b' * 40),
                           ('runtime_receipt_sha256', '9' * 64)):
            with self.subTest(key=key):
                c = candidate()
                c[key] = value
                self.assertEqual(review_candidate(c, candidate())['status'], 'hold_identity_mismatch')

    def test_no_live_scope_or_invalid_digest(self):
        with self.assertRaises(ValueError):
            review_candidate(candidate(), candidate(), scope='live')
        c = candidate()
        c['asset_manifest_sha256'] = 'latest'
        with self.assertRaises(ValueError):
            review_candidate(c, candidate())

    def test_missing_role_observations_are_due_not_healthy(self):
        plan = reassessment_plan(self.registry, {}, {}, as_of=NOW)
        self.assertEqual(set(plan['roles']), set(ROLES))
        self.assertTrue(all(x['status'] == 'hold_no_candidate_evidence' for x in plan['roles'].values()))
        self.assertFalse(plan['evaluation_authorized'])

    def test_new_or_changed_binding_requires_review(self):
        c = candidate()
        current = {'coding': {'candidate': c, 'expected': copy.deepcopy(c)}}
        state = reassessment_plan(self.registry, current, {}, as_of=NOW)['roles']['coding']
        prior = {'coding': {'binding_sha256': state['binding_sha256'], 'role_policy_sha256': state['role_policy_sha256'],
                            'evaluation_receipt_sha256': '8' * 64, 'evaluated_at': '2026-11-20T00:00:00Z'}}
        self.assertEqual(reassessment_plan(self.registry, current, {}, as_of=NOW)['roles']['coding']['status'], 'due_no_prior_evaluation')
        self.assertEqual(reassessment_plan(self.registry, current, prior, as_of=NOW)['roles']['coding']['status'], 'reported_recent_not_verified')
        c['revision'] = 'b' * 40
        current['coding']['expected'] = copy.deepcopy(c)
        self.assertEqual(reassessment_plan(self.registry, current, prior, as_of=NOW)['roles']['coding']['status'], 'due_binding_changed')

    def test_expiry_boundary_and_future_observations(self):
        c = candidate()
        current = {'coding': {'candidate': c, 'expected': c}}
        state = reassessment_plan(self.registry, current, {}, as_of=NOW)['roles']['coding']
        for date, status in (('2026-10-30T00:00:00Z', 'due_expired'),
                             ('2026-11-30T00:00:00Z', 'hold_future_evaluation')):
            with self.subTest(date=date):
                prior = {'coding': {'binding_sha256': state['binding_sha256'], 'role_policy_sha256': state['role_policy_sha256'],
                                    'evaluation_receipt_sha256': '8' * 64, 'evaluated_at': date}}
                self.assertEqual(reassessment_plan(self.registry, current, prior, as_of=NOW)['roles']['coding']['status'], status)

    def test_role_policy_drift_requires_review(self):
        c = candidate()
        current = {'coding': {'candidate': c, 'expected': c}}
        state = reassessment_plan(self.registry, current, {}, as_of=NOW)['roles']['coding']
        prior = {'coding': {'binding_sha256': state['binding_sha256'], 'role_policy_sha256': state['role_policy_sha256'],
                            'evaluation_receipt_sha256': '8' * 64, 'evaluated_at': '2026-11-28T00:00:00Z'}}
        self.registry['roles']['coding']['review_days'] = 20
        self.assertEqual(reassessment_plan(self.registry, current, prior, as_of=NOW)['roles']['coding']['status'], 'due_role_policy_changed')

    def test_mismatched_role_cannot_enter_another_queue(self):
        c = candidate()
        with self.assertRaises(ValueError):
            reassessment_plan(self.registry, {'nli': {'candidate': c, 'expected': c}}, {}, as_of=NOW)


if __name__ == '__main__':
    unittest.main()
