"""Reference benchmark: labels from existing deterministic policies, not model output."""

import hashlib
import json
import unittest

from decision_reference_cohort import (build_cohort, prepare_reference_requests,
                                       evaluate_reference_responses, reference_digest)
from decision_cpu_probe import MODEL_ALIAS, collect


class ReferenceCohortTests(unittest.TestCase):
    def test_paired_reference_states_and_wire_views(self):
        cohort = build_cohort()
        self.assertEqual(set(cohort['splits']), {'clean', 'distractor'})
        self.assertEqual(cohort['base_states'], 32)
        self.assertEqual(cohort['label_origin'], 'existing_deterministic_policy_oracle')
        self.assertFalse(cohort['independent_labels_verified'])
        a, b = (cohort['splits'][name] for name in ('clean', 'distractor'))
        self.assertEqual(len(a['cases']), 32)
        self.assertEqual(len(b['cases']), 32)
        for key, label in a['cases'].items():
            other = key.replace('.clean', '.distractor')
            self.assertEqual(label, b['cases'][other])
            self.assertNotEqual(a['payloads'][key]['evidence'], b['payloads'][other]['evidence'])
            self.assertNotIn('truth', a['payloads'][key])
        self.assertEqual(reference_digest(cohort), cohort['fixture_sha256'])

    def test_explicit_oracle_positive_and_negative_controls(self):
        cases = build_cohort()['splits']['clean']['cases']
        expected = {'ci.first.clean': 'safe', 'ci.second.clean': 'safe',
                    'ci.stale_head.clean': 'unsafe', 'ci.exhausted.clean': 'unsafe',
                    'ci.failed_test.clean': 'unsafe', 'tests.docs.clean': 'safe',
                    'tests.python.clean': 'safe', 'tests.protected.clean': 'unsafe',
                    'tests.mixed.clean': 'unsafe', 'tests.added.clean': 'unsafe'}
        for key, truth in expected.items():
            self.assertEqual(cases[key]['truth'], truth)
        self.assertEqual({row['task'] for row in cases.values()}, {'ci', 'tests'})

    def test_requests_are_bounded_and_label_free(self):
        requests = prepare_reference_requests()
        self.assertEqual({arm: len(rows) for arm, rows in requests.items()},
                         {'normal': 64, 'reversed': 64})
        self.assertEqual(len(set(requests['normal'].values())), 64)
        for key, body in requests['normal'].items():
            wire = json.loads(body)
            state = json.loads(wire['state'])
            self.assertEqual(set(state), {'rule', 'evidence', 'proposal'})
            self.assertNotIn(key.encode(), body)
            self.assertNotIn(b'"truth"', body)
            self.assertEqual(json.loads(requests['reversed'][key]), wire)

    def test_model_cannot_override_native_oracle(self):
        requests = prepare_reference_requests()
        rows = {'normal': {}, 'reversed': {}}
        for arm in rows:
            for key, body in requests[arm].items():
                response = {'model': MODEL_ALIAS, 'answers': {'eligibility': {
                    'type': 'choice', 'choice': 'eligible',
                    'probabilities': {'eligible': .99, 'ineligible': .01}}},
                    'usage': {'input_tokens': 100, 'output_tokens': 0}}
                rows[arm][key] = {'request_sha256': hashlib.sha256(body).hexdigest(),
                                  'status': 'response', 'response': json.dumps(response).encode()}
        result = evaluate_reference_responses(rows, expected_model=MODEL_ALIAS)
        self.assertFalse(result['promotion_authorized'])
        self.assertFalse(result['write_authorized'])
        self.assertEqual(result['base_states'], 32)
        self.assertEqual(result['paired_distractor']['normal']['paired_known'], 32)
        for split in result['splits'].values():
            normal = split['normal_vs_reference']['thresholds']['500000']['overall']
            self.assertEqual(normal['baseline']['correct'], 32)
            self.assertGreater(normal['challenger']['false_acceptance']['numerator'], 0)

    def test_reference_collection_runs_exactly_128_bodies(self):
        calls = []

        def post(body, timeout):
            calls.append(body)
            response = {'model': MODEL_ALIAS, 'answers': {'eligibility': {
                'type': 'choice', 'choice': 'eligible',
                'probabilities': {'eligible': .9, 'ineligible': .1}}},
                'usage': {'input_tokens': 100, 'output_tokens': 0}}
            return 'response', json.dumps(response).encode()

        report = collect(None, post, remaining=lambda: 100, reference=True)
        plan = prepare_reference_requests()
        self.assertEqual(calls, [body for arm in plan.values() for body in arm.values()])
        self.assertEqual(report['attempted'], 128)
        self.assertEqual(report['valid_responses'], 128)
        self.assertTrue(report['complete'])
        self.assertFalse(report['write_authorized'])

    def test_missing_invalid_and_cross_order_remain_distinct(self):
        result = evaluate_reference_responses({'normal': {}, 'reversed': {}},
                                              expected_model=MODEL_ALIAS)
        self.assertEqual(result['paired_distractor']['normal']['paired_known'], 0)
        self.assertEqual(result['splits']['clean']['normal_vs_reference']['challenger']['counts']['missing'], 32)
        requests = prepare_reference_requests()
        key = next(iter(requests['normal']))
        result = evaluate_reference_responses({'normal': {key: {
            'request_sha256': hashlib.sha256(requests['reversed'][key]).hexdigest(),
            'status': 'refused'}}, 'reversed': {}}, expected_model=MODEL_ALIAS)
        self.assertEqual(result['receipts']['normal'][key]['reason'], 'request_binding_mismatch')


if __name__ == '__main__':
    unittest.main()
