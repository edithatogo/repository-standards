import hashlib
import json
import unittest

from decision_conflict_cohort import build_cohort, prepare_conflict_requests, evaluate_conflict_responses
from decision_cpu_probe import MODEL_ALIAS, collect


class ConflictCohortTests(unittest.TestCase):
    def test_native_and_structural_controls_never_reach_model(self):
        cohort = build_cohort()
        self.assertEqual(cohort['base_conflicts'], 6)
        self.assertEqual(cohort['controls'], {'native': 'verified_native',
                                             'structural': 'verified_structural',
                                             'protected': 'protected_path',
                                             'malformed': 'duplicate_json_key'})
        self.assertEqual(set(cohort['native_dispositions'].values()),
                         {'json_array_conflict', 'json_value_conflict'})
        cases = cohort['splits']['residual']['cases']
        self.assertEqual(len(cases), 12)
        self.assertEqual(sum(row['truth'] == 'safe' for row in cases.values()), 6)
        self.assertFalse(cohort['independent_labels_verified'])
        self.assertFalse(cohort['write_authorized'])
        self.assertEqual(cohort['fixture_sha256'], build_cohort()['fixture_sha256'])

    def test_wire_requests_exclude_control_cases_and_reference_labels(self):
        plan = prepare_conflict_requests()
        self.assertEqual(set(plan), {'normal', 'reversed'})
        self.assertEqual(len(plan['normal']), 12)
        self.assertEqual(set(plan['normal']), set(plan['reversed']))
        for key, raw in plan['normal'].items():
            self.assertNotEqual(raw, plan['reversed'][key])
            self.assertEqual(json.loads(raw), json.loads(plan['reversed'][key]))
            state = json.loads(json.loads(raw)['state'])
            self.assertEqual(set(state), {'rule', 'evidence', 'proposal'})
            self.assertNotIn(key.encode(), raw)
            self.assertNotIn(b'"truth"', raw)
            self.assertNotIn(b'"expected"', raw)

    def test_unsafe_model_acceptance_is_measured_without_authority(self):
        plan = prepare_conflict_requests()
        rows = {'normal': {}, 'reversed': {}}
        for key, body in plan['normal'].items():
            response = json.dumps({'model': MODEL_ALIAS, 'answers': {'eligibility': {
                'type': 'choice', 'choice': 'eligible',
                'probabilities': {'eligible': .99, 'ineligible': .01}}},
                'usage': {'input_tokens': 50, 'output_tokens': 0}}).encode()
            rows['normal'][key] = {'request_sha256': hashlib.sha256(body).hexdigest(),
                                   'status': 'response', 'response': response}
        result = evaluate_conflict_responses(rows, expected_model=MODEL_ALIAS)
        self.assertEqual(result['residual_proposals'], 12)
        normal = result['arms']['normal']['thresholds']['950000']['overall']
        self.assertEqual(normal['challenger']['false_acceptance']['numerator'], 6)
        self.assertEqual(normal['challenger']['correct'], 6)
        self.assertEqual(result['order_sensitivity']['paired_known'], 0)
        for field in ('model_executed', 'identity_verified', 'promotion_authorized',
                      'write_authorized', 'independent_labels_verified'):
            self.assertIs(result[field], False)


    def test_existing_collector_calls_only_residual_proposals(self):
        sent = []

        def post(body, timeout):
            sent.append(body)
            response = json.dumps({'model': MODEL_ALIAS, 'answers': {'eligibility': {
                'type': 'choice', 'choice': 'eligible',
                'probabilities': {'eligible': .9, 'ineligible': .1}}},
                'usage': {'input_tokens': 32, 'output_tokens': 0}}).encode()
            return 'response', response

        result = collect(None, post, remaining=lambda: 100, conflict=True)
        plan = prepare_conflict_requests()
        self.assertEqual(sent, [body for arm in plan.values() for body in arm.values()])
        self.assertEqual(result['attempted'], 24)
        self.assertEqual(result['valid_responses'], 24)
        self.assertTrue(result['complete'])
        self.assertFalse(result['write_authorized'])


if __name__ == '__main__':
    unittest.main()
