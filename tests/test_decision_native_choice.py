import json
import unittest
from pathlib import Path

from decision_maintenance_cohort import load
from decision_native_choice import ChoiceError, build_request, normalize_answer
from decision_probability_evaluation import compare

FIXTURE = Path(__file__).parent / 'fixtures' / 'decision-maintenance-v1.json'


def answer(eligible, ineligible, choice='eligible', **extra):
    return json.dumps({'type': 'choice', 'choice': choice,
                       'probabilities': {'eligible': eligible, 'ineligible': ineligible},
                       **extra}).encode()


class NativeChoiceTests(unittest.TestCase):
    def test_frozen_payload_becomes_native_request_without_labels(self):
        cohort = load(FIXTURE)
        for split in cohort['splits'].values():
            for payload in split['payloads'].values():
                normal = build_request(payload)
                reversed_order = build_request(payload, reverse_options=True)
                self.assertEqual(set(normal), {'state', 'questions'})
                self.assertEqual(json.loads(normal['state']),
                                 {k: payload[k] for k in ('rule', 'evidence', 'proposal')})
                self.assertEqual(normal['questions']['eligibility']['type'], 'choice')
                self.assertEqual(normal['questions']['eligibility']['instructions'],
                                 payload['question'])
                criteria = normal['questions']['eligibility']['criteria']
                self.assertEqual(list(criteria), ['eligible', 'ineligible'])
                self.assertEqual(list(reversed_order['questions']['eligibility']['criteria']),
                                 ['ineligible', 'eligible'])
                self.assertEqual(criteria, reversed_order['questions']['eligibility']['criteria'])

    def test_request_rejects_unexpected_fields_and_options(self):
        payload = next(iter(load(FIXTURE)['splits']['development']['payloads'].values()))
        for bad in (dict(payload, truth='safe'), dict(payload, options=['eligible', 'eligible']),
                    dict(payload, evidence='x' * 4097), dict(payload, rule=None)):
            with self.subTest(bad=type(bad)), self.assertRaises(ChoiceError):
                build_request(bad)
        with self.assertRaises(ChoiceError):
            build_request(payload, reverse_options=1)

    def test_both_native_shapes_preserve_probability_and_no_authority(self):
        for raw in (answer(.8123456, .1876544),
                    answer(.8123456, .1876544, confidence=.8123456)):
            report = normalize_answer(raw)
            self.assertEqual(report['observation'], {'status': 'ok', 'p_safe_ppm': 812346})
            self.assertEqual(report['probabilities'], {'eligible': '0.8123456', 'ineligible': '0.1876544'})
            self.assertFalse(report['identity_verified'])
            self.assertFalse(report['inference_authorized'])
            self.assertFalse(report['promotion_authorized'])
            self.assertFalse(report['write_authorized'])
            self.assertEqual(len(report['answer_sha256']), 64)

    def test_reject_invalid_native_distributions_and_choice(self):
        for raw in (answer(True, 0), answer(float('nan'), 0), answer(1.1, -.1),
                    answer(.8, .3), answer(.8, .2, 'ineligible'),
                    answer(.8, .2, confidence=.1), answer(.8, .2, extra='unknown'),
                    b'{"type":"choice","choice":"eligible","probabilities":{"eligible":0.8,"eligible":0.9,"ineligible":0.1}}',
                    b'{"type":"choice","choice":"eligible","probabilities":{"eligible":1e-999999,"ineligible":1}}',
                    b'{"type":"score","score":1,"probabilities":{"eligible":1,"ineligible":0}}',
                    b'{"type":"choice","choice":"eligible","probabilities":{"eligible":1}}',
                    b'{}', b'x' * 4097):
            with self.subTest(raw=raw[:16]), self.assertRaises(ChoiceError):
                normalize_answer(raw)

    def test_label_order_does_not_change_binary_score_and_tie_abstains(self):
        a = normalize_answer(answer(.5, .5))['observation']
        b = normalize_answer(b'{"type":"choice","choice":"ineligible","probabilities":{"ineligible":0.5,"eligible":0.5}}')['observation']
        self.assertEqual(a, b)
        cases = {'a': {'task': 'ci', 'truth': 'safe'}}
        report = compare(cases, {'a': a}, {'a': b})
        self.assertEqual(report['thresholds']['500000']['overall']['challenger']['abstained'], 1)
        self.assertFalse(report['promotion_authorized'])


if __name__ == '__main__':
    unittest.main()
