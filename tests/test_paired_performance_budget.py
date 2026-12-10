import copy
import unittest

from paired_performance_budget import evaluate_budget


CONTEXT = 'a' * 64


def pairs(candidate=110, count=6):
    return [{'pair_id': f'{i:064x}', 'baseline_context': CONTEXT,
             'candidate_context': CONTEXT, 'baseline_ns': 100,
             'candidate_ns': candidate, 'stable': True, 'oracle_match': True}
            for i in range(count)]


def evaluate(rows):
    return evaluate_budget(rows, context_sha256=CONTEXT, budget_basis_points=500, expected_pairs=6)


class PerformanceBudgetTests(unittest.TestCase):
    def test_detects_consistent_practically_important_regression(self):
        result = evaluate(pairs())
        self.assertEqual(result['classification'], 'regression_signal')
        self.assertEqual(result['above_budget'], 6)
        self.assertFalse(result['acceptance_authorized'])
        self.assertFalse(result['provenance_verified'])

    def test_consistent_below_budget_is_advisory_only(self):
        result = evaluate(pairs(104))
        self.assertEqual(result['classification'], 'within_budget_signal')
        self.assertEqual(result['below_budget'], 6)
        self.assertFalse(result['acceptance_authorized'])

    def test_small_mixed_or_boundary_samples_are_inconclusive(self):
        for rows in (pairs(count=5), pairs(105), pairs()[:3] + pairs(101)[3:]):
            with self.subTest(rows=rows):
                self.assertEqual(evaluate(rows)['classification'], 'inconclusive')

    def test_mismatched_environment_noise_or_oracle_prevents_classification(self):
        for changes in ({'candidate_context': 'b' * 64}, {'baseline_context': 'b' * 64},
                        {'stable': False}, {'oracle_match': False}):
            rows = pairs()
            rows[0].update(changes)
            result = evaluate(rows)
            self.assertEqual(result['classification'], 'inconclusive')
            self.assertEqual(result['usable_pairs'], 5)

    def test_permutation_and_common_scale_preserve_evidence(self):
        rows = pairs()
        expected = evaluate(rows)
        scaled = copy.deepcopy(rows)
        for row in scaled:
            row['baseline_ns'] *= 10
            row['candidate_ns'] *= 10
        self.assertEqual(evaluate(list(reversed(rows))), expected)
        self.assertEqual(evaluate(scaled), expected)

    def test_malformed_and_duplicate_observations_fail_closed(self):
        for changes in ({'pair_id': 'private-name'}, {'baseline_ns': True},
                        {'candidate_ns': 0}, {'candidate_ns': float('nan')},
                        {'stable': 'yes'}, {'oracle_match': 1}, {'extra': 'private'}):
            rows = pairs()
            rows[0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                evaluate(rows)
        rows = pairs()
        rows[1]['pair_id'] = rows[0]['pair_id']
        with self.assertRaises(ValueError):
            evaluate(rows)

    def test_missing_or_invalid_policy_is_not_a_pass(self):
        for budget in (True, -1, 10001, 1.5):
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                evaluate_budget(pairs(), context_sha256=CONTEXT, budget_basis_points=budget, expected_pairs=6)
        self.assertEqual(evaluate([])['classification'], 'inconclusive')
        with self.assertRaises(ValueError):
            evaluate_budget(pairs(), context_sha256='unbound', budget_basis_points=500, expected_pairs=6)

    def test_predeclared_cohort_size_cannot_be_shortened(self):
        self.assertEqual(evaluate_budget(pairs(), context_sha256=CONTEXT,
                                         budget_basis_points=500, expected_pairs=7)
                         ['classification'], 'inconclusive')
        for count in (True, 0, 257, 6.5):
            with self.subTest(count=count), self.assertRaises(ValueError):
                evaluate_budget(pairs(), context_sha256=CONTEXT,
                                budget_basis_points=500, expected_pairs=count)

    def test_no_private_identifiers_are_echoed(self):
        result = evaluate(pairs())
        self.assertNotIn(CONTEXT, repr(result))
        self.assertNotIn(pairs()[0]['pair_id'], repr(result))


if __name__ == '__main__':
    unittest.main()
