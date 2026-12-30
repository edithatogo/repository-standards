"""Behavioral checks for advisory, partition-isolated calibration."""
import copy
import math
import unittest

import issue_prompt_calibration as calibration


def rows(count=120, partition='calibration'):
    result = []
    for i in range(count):
        positive = i % 4 != 0
        probability = .60 if i % 2 else .90
        result.append({'case_id': f'case-{i}', 'family_id': f'family-{i}',
                       'partition': partition, 'input_sha256': f'{i:064x}',
                       'label': 'yes' if positive else 'no', 'status': 'ok',
                       'probabilities': {'no': 1 - probability, 'yes': probability}})
    return result


IDENTITY = {'model': 'synthetic-fixture', 'checkpoint': 'a' * 40,
            'runtime': 'inert-test', 'prompt_sha256': 'b' * 64,
            'task': 'fixture-binary', 'score_kind': 'native_binary_probability'}


class CalibrationTests(unittest.TestCase):
    def test_fit_refuses_development_and_holdout(self):
        for partition in ('development', 'holdout'):
            with self.subTest(partition=partition), self.assertRaisesRegex(ValueError, 'calibration_partition'):
                calibration.fit(rows(partition=partition), 'temperature', IDENTITY)

    def test_group_and_text_leakage_rejected_before_scoring(self):
        trained = calibration.fit(rows(), 'temperature', IDENTITY)
        evaluation = rows(5, 'holdout')
        with self.assertRaisesRegex(ValueError, 'fit_evaluation_overlap'):
            calibration.evaluate(evaluation, trained, thresholds=[.9])
        for row in evaluation:
            row['case_id'] = 'new-' + row['case_id']
            row['family_id'] = 'new-' + row['family_id']
        with self.assertRaisesRegex(ValueError, 'fit_evaluation_overlap'):
            calibration.evaluate(evaluation, trained, thresholds=[.9])

    def test_native_score_semantics_are_not_interchangeable(self):
        for score_kind in ('reranker_yes_minus_no_logit', 'jev_confidence', 'generated_confidence'):
            identity = {**IDENTITY, 'score_kind': score_kind}
            with self.subTest(score_kind=score_kind), self.assertRaisesRegex(ValueError, 'native_probability_required'):
                calibration.fit(rows(), 'temperature', identity)

    def test_temperature_reduces_fixture_log_loss_and_is_deterministic(self):
        sample = rows()
        artifact = calibration.fit(sample, 'temperature', IDENTITY)
        self.assertEqual(artifact, calibration.fit(sample, 'temperature', IDENTITY))
        self.assertLessEqual(artifact['calibration_loss_after'], artifact['calibration_loss_before'] + 1e-12)
        self.assertFalse(artifact['operational_policy_change_authorized'])
        self.assertEqual(artifact['effective_groups'], 120)

    def test_replication_does_not_create_independent_groups_or_change_fit(self):
        sample = rows()
        repeated = copy.deepcopy(sample)
        for row in repeated:
            row['case_id'] += '-paraphrase'
        first = calibration.fit(sample, 'temperature', IDENTITY)
        second = calibration.fit(sample + repeated, 'temperature', IDENTITY)
        self.assertEqual(first['effective_groups'], second['effective_groups'])
        self.assertAlmostEqual(first['parameters']['temperature'], second['parameters']['temperature'], places=7)
        tiny = rows(10)
        amplified = [dict(row, case_id=f'{row["case_id"]}-{j}') for row in tiny for j in range(20)]
        with self.assertRaisesRegex(ValueError, 'insufficient_calibration_groups'):
            calibration.fit(amplified, 'isotonic', IDENTITY)

    def test_logistic_and_isotonic_are_monotone(self):
        for method in ('logistic', 'isotonic'):
            artifact = calibration.fit(rows(), method, IDENTITY)
            scores = [calibration.apply({'no': 1 - p, 'yes': p}, artifact)['yes']
                      for p in (.01, .2, .4, .6, .8, .99)]
            self.assertEqual(scores, sorted(scores))
            self.assertLessEqual(artifact['calibration_loss_after'], artifact['calibration_loss_before'] + 1e-8)

    def test_invalid_probabilities_and_duplicate_cases_fail_closed(self):
        for bad in (float('nan'), float('inf'), -1, True):
            sample = rows()
            sample[0]['probabilities']['yes'] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                calibration.fit(sample, 'temperature', IDENTITY)
        with self.assertRaisesRegex(ValueError, 'duplicate_case'):
            calibration.fit(rows() + rows()[:1], 'temperature', IDENTITY)

    def test_logistic_boundary_optimizes_free_intercept(self):
        artifact = calibration.fit(rows(), 'logistic', IDENTITY)
        self.assertAlmostEqual(artifact['parameters']['slope'], 0, places=9)
        self.assertAlmostEqual(artifact['parameters']['intercept'], math.log(3), places=8)
        self.assertAlmostEqual(artifact['calibration_loss_after'], .5623351446188083, places=9)
        self.assertLessEqual(artifact['parameters']['kkt_residual'], 1e-8)

    def test_logistic_interior_recovers_known_two_bin_solution(self):
        sample = rows()
        for i, row in enumerate(sample):
            probability = .2 if i < 60 else .8
            positives = 15 if i < 60 else 45
            row.update(label='yes' if i % 60 < positives else 'no',
                       probabilities={'no': 1 - probability, 'yes': probability})
        artifact = calibration.fit(sample, 'logistic', IDENTITY)
        self.assertAlmostEqual(artifact['parameters']['slope'], math.log(3) / math.log(4), places=7)
        self.assertAlmostEqual(artifact['parameters']['intercept'], 0, places=7)

    def test_missing_reference_cannot_be_invented_as_success_or_error(self):
        sample = rows()
        sample[0]['label'] = None
        artifact = calibration.fit(sample, 'temperature', IDENTITY)
        with self.assertRaisesRegex(ValueError, 'risk_reference_required'):
            calibration.select_threshold(sample, artifact, wrong_accept_cost=25, review_cost=1, max_risk=.1)
        evaluation = rows(1, 'holdout')
        evaluation[0].update(case_id='held', family_id='held', input_sha256='c' * 64, label=None)
        with self.assertRaisesRegex(ValueError, 'risk_reference_required'):
            calibration.evaluate(evaluation, artifact, thresholds=[0])

    def test_evaluation_partitions_cannot_be_pooled(self):
        artifact = calibration.fit(rows(), 'temperature', IDENTITY)
        evaluation = rows(2, 'holdout')
        for i, row in enumerate(evaluation):
            row.update(case_id=f'held-{i}', family_id=f'held-{i}', input_sha256=f'{2000+i:064x}')
        report = calibration.evaluate(evaluation, artifact, thresholds=[.9])
        self.assertEqual(report['partition'], 'holdout')
        evaluation[0]['partition'] = 'development'
        with self.assertRaisesRegex(ValueError, 'mixed_evaluation_partitions'):
            calibration.evaluate(evaluation, artifact, thresholds=[.9])

    def test_self_consistent_malformed_artifacts_have_bounded_errors(self):
        artifact = calibration.fit(rows(), 'temperature', IDENTITY)
        for change in ('missing_labels', 'identity_type', 'label_domain', 'unsupported_authority'):
            malformed = copy.deepcopy(artifact)
            if change == 'missing_labels':
                del malformed['labels']
            elif change == 'identity_type':
                malformed['identity'] = []
            elif change == 'label_domain':
                malformed['labels'] = ['no', 'no']
            else:
                malformed['provenance_authenticated'] = True
            malformed['artifact_sha256'] = calibration._digest(
                {k: v for k, v in malformed.items() if k != 'artifact_sha256'})
            with self.subTest(change=change), self.assertRaises(ValueError):
                calibration.apply({'no': .2, 'yes': .8}, malformed)

    def test_missing_invalid_and_abstained_remain_in_denominator(self):
        artifact = calibration.fit(rows(), 'temperature', IDENTITY)
        evaluation = rows(8, 'holdout')
        for i, row in enumerate(evaluation):
            row.update(case_id=f'hold-{i}', family_id=f'hold-{i}', input_sha256=f'{1000+i:064x}')
        for row, status in zip(evaluation, ('missing', 'invalid', 'abstain')):
            row.update(status=status, probabilities=None)
        report = calibration.evaluate(evaluation, artifact, thresholds=[0, 1.01])
        self.assertEqual(report['planned_cases'], 8)
        self.assertEqual(report['counts']['ok'], 5)
        self.assertEqual(report['risk_coverage'][0]['coverage'], 5 / 8)
        zero = report['risk_coverage'][1]
        self.assertEqual(zero['coverage'], 0)
        self.assertIsNone(zero['selective_risk'])
        self.assertIsNone(zero['risk_interval_95'])
        self.assertEqual(zero['review_cases'], 8)

    def test_threshold_selection_cannot_use_holdout_or_override_hold(self):
        sample = rows()
        artifact = calibration.fit(sample, 'temperature', IDENTITY)
        with self.assertRaisesRegex(ValueError, 'calibration_partition'):
            calibration.select_threshold(rows(partition='holdout'), artifact,
                                         wrong_accept_cost=25, review_cost=1, max_risk=.1)
        selection = calibration.select_threshold(sample, artifact,
                                                  wrong_accept_cost=25, review_cost=1, max_risk=.1)
        self.assertEqual(selection['selected_threshold'], 1.01)
        self.assertFalse(selection['operational_policy_change_authorized'])

    def test_artifact_tampering_and_changed_fit_population_are_rejected(self):
        sample = rows()
        artifact = calibration.fit(sample, 'temperature', IDENTITY)
        changed = copy.deepcopy(artifact)
        changed['parameters']['temperature'] *= 2
        with self.assertRaisesRegex(ValueError, 'artifact_identity'):
            calibration.apply(sample[0]['probabilities'], changed)
        changed_rows = copy.deepcopy(sample)
        changed_rows[0]['label'] = 'yes'
        with self.assertRaisesRegex(ValueError, 'calibration_binding'):
            calibration.select_threshold(changed_rows, artifact,
                                         wrong_accept_cost=25, review_cost=1, max_risk=.1)

    def test_empty_and_sparse_classes_are_not_fitted(self):
        with self.assertRaises(ValueError):
            calibration.fit([], 'temperature', IDENTITY)
        sample = rows()
        for row in sample:
            row['label'] = 'yes'
        with self.assertRaisesRegex(ValueError, 'calibration_class_support'):
            calibration.fit(sample, 'logistic', IDENTITY)

    def test_exact_duplicates_cannot_inflate_family_support(self):
        sample = rows()
        sample[1]['input_sha256'] = sample[0]['input_sha256']
        with self.assertRaisesRegex(ValueError, 'duplicate_input_family'):
            calibration.fit(sample, 'temperature', IDENTITY)

    def test_existing_holds_and_ties_always_require_review(self):
        artifact = calibration.fit(rows(), 'temperature', IDENTITY)
        evaluation = rows(2, 'holdout')
        for i, row in enumerate(evaluation):
            row.update(case_id=f'hold-{i}', family_id=f'hold-{i}', input_sha256=f'{1000+i:064x}')
        evaluation[0]['policy_eligible'] = False
        evaluation[1]['probabilities'] = {'no': .5, 'yes': .5}
        report = calibration.evaluate(evaluation, artifact, thresholds=[0])
        self.assertEqual(report['risk_coverage'][0]['coverage'], 0)

    def test_categorical_temperature_preserves_label_identity(self):
        sample = rows(90)
        for i, row in enumerate(sample):
            label = ('alpha', 'beta', 'gamma')[i % 3]
            row.update(label=label, probabilities={k: .6 if k == label else .2
                                                   for k in ('alpha', 'beta', 'gamma')})
        identity = {**IDENTITY, 'score_kind': 'native_categorical_probability'}
        artifact = calibration.fit(sample, 'temperature', identity)
        predicted = calibration.apply(sample[0]['probabilities'], artifact)
        self.assertEqual(max(predicted, key=predicted.get), 'alpha')
        self.assertAlmostEqual(sum(predicted.values()), 1)
        with self.assertRaisesRegex(ValueError, 'binary_calibration_required'):
            calibration.fit(sample, 'logistic', identity)


if __name__ == '__main__':
    unittest.main()
