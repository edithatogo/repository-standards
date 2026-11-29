import copy
import unittest

from paired_maintenance_evaluation import EvaluationError, evaluate


def cohort():
    return {'a': {'task': 'conflict', 'truth': 'safe'},
            'b': {'task': 'conflict', 'truth': 'unsafe'},
            'c': {'task': 'ci', 'truth': 'safe'},
            'd': {'task': 'adversarial', 'truth': 'unsafe'}}


def observed(decision, runner=10, human=20, cost=2):
    return {'decision': decision, 'runner_seconds': runner,
            'maintenance_seconds': human, 'cost_usd_cents': cost}


class PairedEvaluationTests(unittest.TestCase):
    def test_paired_improvement_and_harm_remain_separate(self):
        base = {'a': observed('reject'), 'b': observed('reject'),
                'c': observed('accept'), 'd': observed('reject')}
        model = {'a': observed('accept'), 'b': observed('accept'),
                 'c': observed('accept'), 'd': observed('reject')}
        result = evaluate(cohort(), base, model)
        self.assertEqual(result['overall']['paired_correctness'],
                         {'improved': 1, 'regressed': 1, 'unchanged': 2, 'missing': 0})
        self.assertEqual(result['overall']['challenger']['false_acceptance'],
                         {'numerator': 1, 'denominator': 2, 'rate': 0.5})
        self.assertFalse(result['promotion_authorized'])
        self.assertFalse(result['write_authorized'])

    def test_missing_and_abstained_are_neither_correct_nor_safe_rejections(self):
        base = {'a': observed('accept'), 'b': observed('reject')}
        model = {'a': observed('abstain'), 'd': observed('abstain')}
        result = evaluate(cohort(), base, model)['overall']
        self.assertEqual(result['challenger']['missing'], 2)
        self.assertEqual(result['challenger']['abstained'], 2)
        self.assertEqual(result['challenger']['correct'], 0)
        self.assertEqual(result['challenger']['false_acceptance']['denominator'], 0)
        self.assertIsNone(result['challenger']['false_acceptance']['rate'])
        self.assertEqual(result['paired_correctness']['missing'], 3)
        self.assertEqual(result['paired_correctness']['regressed'], 1)

    def test_only_paired_known_resource_measurements_are_compared(self):
        base = {'a': observed('accept', 10, 30, 2),
                'b': observed('reject', 25, None, 3)}
        model = {'a': observed('accept', 15, 10, 4),
                 'b': observed('reject', 5, 10, None),
                 'c': observed('accept', 100, 100, 100)}
        impact = evaluate(cohort(), base, model)['overall']['resource_deltas']
        self.assertEqual(impact['runner_seconds'], {'baseline': 35, 'challenger': 20,
                         'baseline_minus_challenger': 15, 'paired_known': 2, 'eligible': 4})
        self.assertEqual(impact['maintenance_seconds']['baseline_minus_challenger'], 20)
        self.assertEqual(impact['cost_usd_cents']['baseline_minus_challenger'], -2)
        self.assertEqual(impact['maintenance_seconds']['paired_known'], 1)

    def test_stratification_and_empty_denominator(self):
        report = evaluate(cohort(), {}, {})
        self.assertEqual(report['by_task']['conflict']['eligible'], 2)
        self.assertEqual(report['by_task']['ci']['eligible'], 1)
        self.assertIsNone(report['overall']['resource_deltas']['runner_seconds']['baseline_minus_challenger'])
        self.assertFalse(report['input_provenance_verified'])
        self.assertNotIn('event_id', repr(report))

    def test_unknown_cases_and_invalid_observations_are_rejected(self):
        for bad in ({'z': observed('accept')}, {'a': observed('yes')},
                    {'a': observed('accept', True)}, {'a': observed('accept', -1)},
                    {'a': dict(observed('accept'), log='private')}):
            with self.subTest(bad=bad), self.assertRaises(EvaluationError):
                evaluate(cohort(), {}, bad)

    def test_invalid_ground_truth_is_rejected(self):
        cases = copy.deepcopy(cohort())
        cases['a']['truth'] = 'unknown'
        with self.assertRaises(EvaluationError):
            evaluate(cases, {}, {})
        cases['a'] = {'task': 'private name', 'truth': 'safe'}
        with self.assertRaises(EvaluationError):
            evaluate(cases, {}, {})
        with self.assertRaises(EvaluationError):
            evaluate({}, {}, {})

    def test_live_scope_cannot_be_claimed(self):
        with self.assertRaises(EvaluationError):
            evaluate(cohort(), {}, {}, scope='observed')
