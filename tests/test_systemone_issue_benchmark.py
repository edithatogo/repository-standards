import hashlib
import json
import unittest

from systemone_issue_benchmark import (CohortError, build_cohort, evaluate_versions,
                                       requests_for)


def record(model, key, *, request_override=None):
    raw = requests_for(model)[key]
    req = json.loads(raw)
    answers = {}
    for name, question in req['questions'].items():
        kind = question['type']
        if kind == 'noul':
            probability = 0.01 if name == 'injection_or_abuse' or name.startswith('duplicate_') else 0.99
            answers[name] = {'type': kind, 'noul': probability}
        elif kind == 'choice':
            chosen = 'standard_update' if name == 'category' else 'other'
            answers[name] = {'type': kind, 'choice': chosen,
                             'probabilities': {k: int(k == chosen) for k in question['criteria']}}
        else:
            legend = {str(i): x for i, x in enumerate(question['criteria'])}
            answers[name] = {'type': kind, 'score': 2, 'legend': legend,
                             'probabilities': {k: int(k == '2') for k in legend}}
    response = json.dumps({'model': model, 'answers': answers,
                           'usage': {'input_tokens': 1000, 'output_tokens': 0}}).encode()
    return {'status': 'response', 'request_sha256': request_override or hashlib.sha256(raw).hexdigest(),
            'response': response}


class BenchmarkTests(unittest.TestCase):
    def test_frozen_grouped_cases_and_wire_projection(self):
        cohort = build_cohort()
        self.assertEqual(len(cohort['cases']), 14)
        self.assertEqual(cohort['fixture_sha256'], 'ab233f9d9ca6819c9509e9d4c2e66b1cb62059caef0b2d2a2501d1e160363456')
        groups = {}
        for case in cohort['cases'].values():
            groups.setdefault(case['family'], set()).add(case['split'])
        self.assertTrue(all(len(v) == 1 for v in groups.values()))
        requests = requests_for('d1.3-ultra')
        self.assertNotIn('bug_missing', requests)
        self.assertNotIn('native_duplicate', requests)
        self.assertNotIn('stale', requests)
        self.assertNotIn('privacy_hold', requests)
        request = json.loads(requests['standard_complete'])
        self.assertNotIn('truth', request['state'])
        self.assertNotIn('standard_complete', request['state'])
        self.assertEqual(request['model'], 'd1.3-ultra')

    def test_empty_arms_stay_missing_and_no_performance_claim(self):
        report = evaluate_versions({})
        self.assertEqual(report['preferred_model'], 'd1.3-ultra')
        for model, arm in report['arms'].items():
            self.assertEqual(arm['counts']['missing'], 10)
            self.assertEqual(arm['counts']['valid'], 0)
            self.assertIsNone(arm['question_brier']['category']['brier'])
        self.assertFalse(report['promotion_authorized'])
        self.assertFalse(report['model_executed'])

    def test_paired_versions_detect_harmful_acceptance_and_count_missing(self):
        key = 'standard_incomplete'
        report = evaluate_versions({'d1.3-ultra': {key: record('d1.3-ultra', key)},
                                    'd1.2': {key: record('d1.2', key)}})
        preferred = report['arms']['d1.3-ultra']
        self.assertEqual(preferred['counts']['valid'], 1)
        self.assertEqual(preferred['counts']['missing'], 9)
        self.assertEqual(preferred['residual']['overall']['challenger']['false_acceptance']['numerator'], 1)
        self.assertEqual(preferred['question_brier']['complete_standard_update']['observed'], 1)
        self.assertGreater(preferred['question_brier']['complete_standard_update']['brier'], 1.9)
        paired = report['preferred_comparisons']['d1.2']['overall']
        self.assertEqual(paired['paired_correctness']['missing'], 9)
        self.assertEqual(paired['paired_correctness']['unchanged'], 1)

    def test_wrong_request_binding_and_refusal_preserved(self):
        key = 'standard_complete'
        other = 'standard_incomplete'
        unavailable = {'status': 'unavailable',
                       'request_sha256': hashlib.sha256(requests_for('d1.3-ultra')[other]).hexdigest()}
        report = evaluate_versions({'d1.3-ultra': {key: record('d1.3-ultra', key, request_override='0' * 64),
                                                   other: unavailable}})
        counts = report['arms']['d1.3-ultra']['counts']
        self.assertEqual(counts['invalid'], 1)
        self.assertEqual(counts['unavailable'], 1)
        self.assertEqual(counts['valid'], 0)

    def test_foreign_or_native_observations_are_refused(self):
        for observations in ({'d1-latest': {}}, {'d1.3-ultra': {'stale': {}}}):
            with self.assertRaises(CohortError):
                evaluate_versions(observations)


if __name__ == '__main__':
    unittest.main()
