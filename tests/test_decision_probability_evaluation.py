import unittest

from decision_probability_evaluation import ProbabilityError, compare

CASES = {'a': {'task': 'ci', 'truth': 'safe'},
         'b': {'task': 'ci', 'truth': 'unsafe'},
         'c': {'task': 'review', 'truth': 'safe'},
         'd': {'task': 'review', 'truth': 'unsafe'}}


def ok(p):
    return {'status': 'ok', 'p_safe_ppm': p}


class DecisionProbabilityTests(unittest.TestCase):
    def test_paired_brier_and_denominators(self):
        baseline = {'a': ok(800000), 'b': ok(300000), 'c': ok(1000000)}
        challenger = {'a': ok(900000), 'b': ok(100000), 'd': ok(1000000)}
        result = compare(CASES, baseline, challenger)
        self.assertEqual(result['paired_brier']['paired_known'], 2)
        self.assertEqual(result['paired_brier']['eligible'], 4)
        self.assertAlmostEqual(result['paired_brier']['baseline'], .065)
        self.assertAlmostEqual(result['paired_brier']['challenger'], .01)
        self.assertAlmostEqual(result['baseline']['brier'], .13 / 3)
        self.assertAlmostEqual(result['challenger']['brier'], 1.02 / 3)
        self.assertFalse(result['promotion_authorized'])
        self.assertFalse(result['write_authorized'])
        self.assertFalse(result['input_provenance_verified'])

    def test_uncertainty_and_unsafe_acceptance_are_separate(self):
        result = compare(CASES, {}, {'a': ok(500000), 'b': ok(900000),
                                     'c': ok(750000), 'd': ok(100000)})
        low = result['thresholds']['750000']['overall']['challenger']
        high = result['thresholds']['950000']['overall']['challenger']
        self.assertEqual(low['abstained'], 1)
        self.assertEqual(low['false_acceptance']['numerator'], 1)
        self.assertEqual(low['decision_coverage']['numerator'], 3)
        self.assertEqual(high['abstained'], 4)
        self.assertEqual(high['false_acceptance']['numerator'], 0)
        self.assertEqual(high['decision_coverage']['numerator'], 0)
        self.assertIsNone(high['false_acceptance']['rate'])

    def test_errors_and_missing_are_not_probabilities(self):
        arm = {'a': {'status': 'invalid'}, 'b': {'status': 'unavailable'},
               'c': {'status': 'refused'}}
        result = compare(CASES, {}, arm)
        self.assertEqual(result['challenger']['counts'],
                         {'ok': 0, 'invalid': 1, 'unavailable': 1, 'refused': 1, 'missing': 1})
        self.assertIsNone(result['challenger']['brier'])
        self.assertIsNone(result['paired_brier']['challenger'])
        self.assertEqual(result['thresholds']['500000']['overall']['challenger']['missing'], 4)

    def test_fixed_calibration_bins_include_endpoints(self):
        result = compare(CASES, {}, {'a': ok(1000000), 'b': ok(0),
                                     'c': ok(200000), 'd': ok(800000)})
        bins = result['challenger']['reliability']
        self.assertEqual([b['count'] for b in bins], [1, 1, 0, 0, 2])
        self.assertEqual(bins[-1]['observed_safe'], 1)
        self.assertEqual(bins[-1]['mean_p_safe'], .9)
        self.assertIsNone(bins[2]['mean_p_safe'])

    def test_untrusted_probability_shapes_fail_closed(self):
        for bad in (ok(True), ok(-1), ok(1000001), ok(float('nan')), ok(.5),
                    {'status': 'ok'}, {'status': 'unknown'},
                    {'status': 'invalid', 'p_safe_ppm': 0},
                    {'status': 'ok', 'p_safe_ppm': 0, 'raw': 'untrusted'}):
            with self.subTest(bad=bad), self.assertRaises(ProbabilityError):
                compare(CASES, {}, {'a': bad})
        with self.assertRaises(ProbabilityError):
            compare(CASES, {}, {'foreign': ok(0)})
        with self.assertRaises(ProbabilityError):
            compare(CASES, {}, {}, scope='live')
