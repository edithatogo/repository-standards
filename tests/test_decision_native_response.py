"""Synthetic full-envelope validation for the native d1 decision boundary."""

import hashlib
import json
import unittest

from decision_native_choice import ChoiceError, normalize_response


def response(**changes):
    payload = {
        'model': 'decision-fixture',
        'answers': {'eligibility': {
            'type': 'choice', 'choice': 'eligible',
            'probabilities': {'eligible': 0.8123456, 'ineligible': 0.1876544},
            'confidence': 0.8123456,
        }},
        'usage': {'input_tokens': 256, 'output_tokens': 0},
    }
    payload.update(changes)
    return json.dumps(payload).encode()


class NativeResponseTests(unittest.TestCase):
    def test_valid_response_binds_raw_envelope_and_preserves_usage(self):
        raw = response()
        report = normalize_response(raw, expected_model='decision-fixture')
        self.assertEqual(report['observation'], {'status': 'ok', 'p_safe_ppm': 812346})
        self.assertEqual(report['probabilities'], {'eligible': '0.8123456', 'ineligible': '0.1876544'})
        self.assertEqual(report['response_sha256'], hashlib.sha256(raw).hexdigest())
        self.assertEqual(report['usage'], {'input_tokens': 256, 'output_tokens': 0})
        self.assertEqual(report['model'], 'decision-fixture')
        self.assertNotIn('answer_sha256', report)
        for field in ('identity_verified', 'inference_authorized', 'promotion_authorized', 'write_authorized'):
            self.assertIs(report[field], False)

    def test_reject_wrong_model_or_unsupported_envelope(self):
        for raw in (response(model='other'), response(error='failed'),
                    response(answers={}), response(answers={'other': {}}),
                    response(answers={'eligibility': {}, 'unexpected': {}}),
                    response(model=None), b'{}', b'[]', b'x' * 8193):
            with self.subTest(raw=raw[:48]), self.assertRaises(ChoiceError):
                normalize_response(raw, expected_model='decision-fixture')
        for alias in ('', None, 'a' * 129):
            with self.subTest(alias=alias), self.assertRaises(ChoiceError):
                normalize_response(response(), expected_model=alias)

    def test_reject_unbounded_or_unexpected_usage(self):
        for usage in ({}, {'input_tokens': True, 'output_tokens': 0},
                      {'input_tokens': 0, 'output_tokens': 0},
                      {'input_tokens': 1.25, 'output_tokens': 0},
                      {'input_tokens': 8193, 'output_tokens': 0},
                      {'input_tokens': 256, 'output_tokens': 1},
                      {'input_tokens': 256, 'output_tokens': False},
                      {'input_tokens': 256, 'output_tokens': 0, 'other': 1}):
            with self.subTest(usage=usage), self.assertRaises(ChoiceError):
                normalize_response(response(usage=usage), expected_model='decision-fixture')

    def test_no_duplicate_keys_or_invalid_answer_can_escape(self):
        raw = response()
        for bad in (raw.replace(b'"model": "decision-fixture"', b'"model": "decision-fixture", "model": "decision-fixture"'),
                    raw.replace(b'"output_tokens": 0', b'"output_tokens": 0, "output_tokens": 0'),
                    raw.replace(b'0.8123456', b'NaN'),
                    raw.replace(b'"confidence": 0.8123456', b'"confidence": 0.1'),
                    raw.replace(b'"choice": "eligible"', b'"choice": "ineligible"')):
            with self.subTest(raw=bad[:48]), self.assertRaises(ChoiceError):
                normalize_response(bad, expected_model='decision-fixture')


if __name__ == '__main__':
    unittest.main()
