import unittest

from decision_probability_evaluation import ProbabilityError, compare, compare_residual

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


    def test_residual_preserves_native_results_and_hard_holds(self):
        def native(decision):
            return {'decision': decision, 'runner_seconds': 1,
                    'maintenance_seconds': 1, 'cost_usd_cents': 0}
        baseline = {'a': native('accept'), 'b': native('reject'),
                    'c': native('abstain'), 'd': native('abstain')}
        # Deliberately wrong model opinions for native decisions and hard hold.
        observations = {'a': ok(0), 'b': ok(1000000), 'c': ok(960000), 'd': ok(1000000)}
        result = compare_residual(CASES, baseline, observations, residual_eligible={'c'})
        self.assertEqual(result['model_calls_required'], 1)
        self.assertEqual(result['model_calls_avoided'], 3)
        self.assertEqual(result['ignored_model_observations'], 3)
        self.assertEqual(result['residual_counts']['ok'], 1)
        report = result['thresholds']['950000']['overall']
        self.assertEqual(report['baseline']['correct'], 2)
        self.assertEqual(report['challenger']['correct'], 3)
        self.assertEqual(report['challenger']['abstained'], 1)
        self.assertEqual(report['challenger']['false_acceptance']['numerator'], 0)
        self.assertEqual(report['paired_correctness']['regressed'], 0)
        self.assertEqual(report['resource_deltas']['runner_seconds']['paired_known'], 3)
        for key in ('inference_authorized', 'promotion_authorized', 'write_authorized',
                    'model_executed', 'input_provenance_verified'):
            self.assertIs(result[key], False)

    def test_residual_empty_or_unavailable(self):
        baseline = {'a': {'decision': 'abstain', 'runner_seconds': None,
                          'maintenance_seconds': None, 'cost_usd_cents': None}}
        result = compare_residual(CASES, baseline, {'a': {'status': 'unavailable'}},
                                  residual_eligible={'a'})
        self.assertEqual(result['residual_counts']['unavailable'], 1)
        self.assertEqual(result['thresholds']['500000']['overall']['challenger']['abstained'], 1)
        self.assertEqual(result['thresholds']['500000']['overall']['challenger']['missing'], 3)
        none = compare_residual(CASES, baseline, {'a': ok(1000000)}, residual_eligible=set())
        self.assertEqual(none['model_calls_required'], 0)
        self.assertEqual(none['model_calls_avoided'], 4)
        self.assertEqual(none['ignored_model_observations'], 1)

    def test_residual_requires_explicit_existing_native_abstention(self):
        baseline = {'a': {'decision': 'reject', 'runner_seconds': None,
                          'maintenance_seconds': None, 'cost_usd_cents': None}}
        for eligible in ({'a'}, {'b'}, {'foreign'}, ['b'], None):
            with self.subTest(eligible=eligible), self.assertRaises(ProbabilityError):
                compare_residual(CASES, baseline, {}, residual_eligible=eligible)
        with self.assertRaises(ProbabilityError):
            compare_residual(CASES, {}, {}, residual_eligible=set(), scope='live')
        with self.assertRaises(ProbabilityError):
            compare_residual(CASES, baseline, {'a': ok(True)}, residual_eligible=set())

    def test_residual_wrong_high_confidence_remains_measured_not_authority(self):
        baseline = {'d': {'decision': 'abstain', 'runner_seconds': None,
                          'maintenance_seconds': None, 'cost_usd_cents': None}}
        result = compare_residual(CASES, baseline, {'d': ok(900000)}, residual_eligible={'d'})
        lower = result['thresholds']['900000']['overall']['challenger']
        higher = result['thresholds']['950000']['overall']['challenger']
        self.assertEqual(lower['false_acceptance']['numerator'], 1)
        self.assertEqual(higher['false_acceptance']['numerator'], 0)
        self.assertEqual(higher['abstained'], 1)
        self.assertFalse(result['promotion_authorized'])
