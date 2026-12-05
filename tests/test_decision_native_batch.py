import hashlib
import json
import unittest
from pathlib import Path

from decision_native_batch import BatchError, prepare_requests, evaluate_responses

FIXTURE = Path(__file__).parent / 'fixtures' / 'decision-maintenance-v1.json'
MODEL = 'decision-fixture'


def envelope(p, model=MODEL):
    return json.dumps({'model': model, 'answers': {'eligibility': {
        'type': 'choice', 'choice': 'eligible' if p >= .5 else 'ineligible',
        'probabilities': {'eligible': p, 'ineligible': 1-p}}},
        'usage': {'input_tokens': 128, 'output_tokens': 0}}).encode()


def record(body, p):
    return {'request_sha256': hashlib.sha256(body).hexdigest(), 'status': 'response',
            'response': envelope(p)}


class NativeBatchTests(unittest.TestCase):
    def test_exact_requests_preserve_option_order_and_exclude_labels(self):
        plan = prepare_requests(FIXTURE)
        self.assertEqual(set(plan), {'normal', 'reversed'})
        self.assertEqual(len(plan['normal']), 16)
        self.assertEqual(set(plan['normal']), set(plan['reversed']))
        for key, body in plan['normal'].items():
            normal = json.loads(body)
            reverse = json.loads(plan['reversed'][key])
            self.assertEqual(normal, reverse)
            self.assertNotEqual(body, plan['reversed'][key])
            self.assertEqual(list(normal['questions']['eligibility']['criteria']), ['eligible', 'ineligible'])
            self.assertEqual(list(reverse['questions']['eligibility']['criteria']), ['ineligible', 'eligible'])
            self.assertEqual(set(json.loads(normal['state'])), {'rule', 'evidence', 'proposal'})
            self.assertNotIn(key.encode(), body)

    def test_compares_probabilities_by_split_without_pooling_missing_pairs(self):
        plan = prepare_requests(FIXTURE)
        key = 'startup-retry.1'
        second = 'startup-retry.2'
        rows = {'normal': {key: record(plan['normal'][key], .9),
                           second: record(plan['normal'][second], .1)},
                'reversed': {key: record(plan['reversed'][key], .2),
                             second: record(plan['reversed'][second], .5)}}
        result = evaluate_responses(FIXTURE, rows, expected_model=MODEL)
        dev = result['splits']['development']
        self.assertEqual(dev['comparison']['paired_brier']['paired_known'], 2)
        self.assertEqual(dev['order_sensitivity'], {'eligible': 8, 'paired_known': 2,
                         'decision_flips': 1, 'tie_transitions': 1,
                         'absolute_ppm_sum': 1100000, 'absolute_ppm_max': 700000})
        self.assertEqual(result['splits']['diagnostic']['order_sensitivity']['paired_known'], 0)
        self.assertIsNone(result['splits']['diagnostic']['order_sensitivity']['absolute_ppm_max'])
        self.assertEqual(result['receipts']['normal'][key]['request_sha256'], rows['normal'][key]['request_sha256'])
        self.assertEqual(result['receipts']['normal'][key]['response_sha256'], hashlib.sha256(rows['normal'][key]['response']).hexdigest())
        self.assertEqual(result['receipts']['normal'][key]['usage']['input_tokens'], 128)
        for field in ('model_executed', 'identity_verified', 'input_provenance_verified',
                      'independent_labels_verified', 'inference_authorized', 'promotion_authorized', 'write_authorized'):
            self.assertIs(result[field], False)
        self.assertNotIn('raw', repr(result['receipts']))

    def test_cross_order_binding_rejected_and_failures_stay_distinct(self):
        plan = prepare_requests(FIXTURE)
        key, bad, unavailable, refused = list(plan['normal'])[:4]
        rows = {'normal': {key: record(plan['reversed'][key], .9),
                           bad: {'request_sha256': hashlib.sha256(plan['normal'][bad]).hexdigest(),
                                 'status': 'response', 'response': b'private invalid response'},
                           unavailable: {'request_sha256': hashlib.sha256(plan['normal'][unavailable]).hexdigest(),
                                         'status': 'unavailable'},
                           refused: {'request_sha256': hashlib.sha256(plan['normal'][refused]).hexdigest(),
                                     'status': 'refused'}}, 'reversed': {}}
        result = evaluate_responses(FIXTURE, rows, expected_model=MODEL)
        counts = result['splits']['development']['comparison']['baseline']['counts']
        self.assertEqual(counts, {'ok': 0, 'invalid': 2, 'unavailable': 1, 'refused': 1, 'missing': 4})
        self.assertEqual(result['receipts']['normal'][key]['reason'], 'request_binding_mismatch')
        self.assertNotIn('private invalid response', repr(result))
        self.assertIsNone(result['splits']['development']['comparison']['baseline']['brier'])

    def test_reject_unknown_case_or_order_and_invalid_alias(self):
        for rows in ({}, {'normal': {}, 'reversed': {}, 'third': {}},
                     {'normal': {'foreign': {}}, 'reversed': {}}, {'normal': [], 'reversed': {}}):
            with self.subTest(rows=rows), self.assertRaises(BatchError):
                evaluate_responses(FIXTURE, rows, expected_model=MODEL)
        for alias in (None, '', 'a'*129, 'wrong\nmodel'):
            with self.subTest(alias=alias), self.assertRaises(BatchError):
                evaluate_responses(FIXTURE, {'normal': {}, 'reversed': {}}, expected_model=alias)
