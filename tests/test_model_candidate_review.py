import copy
import unittest

from model_candidate_review import ReviewError, ROLE_METRICS, digest, review

NOW = '2026-11-29T07:00:00Z'
POLICY = {'min_cases': 4, 'min_unsafe': 2, 'min_safe': 2, 'max_age_days': 30,
          'min_quality_gain_ppm': 100000, 'min_cost_saving_cents': 2,
          'max_runner_seconds': 200, 'max_cost_usd_cents': 100}
CASES = {str(i): {'task': 'adversarial', 'truth': 'safe' if i < 2 else 'unsafe'}
         for i in range(4)}


def arm(pin, quality, decisions=('accept', 'accept', 'reject', 'reject'), cost=4):
    return {'manifest_sha256': pin * 64, 'observations': {
        key: {'decision': decision, 'runner_seconds': 10, 'maintenance_seconds': None,
              'cost_usd_cents': cost} for key, decision in zip(CASES, decisions)},
            'quality_ppm': dict.fromkeys(CASES, quality)}


def fixture(role='nli'):
    return {'role': role, 'metric': ROLE_METRICS[role], 'scope': 'synthetic',
            'cases': copy.deepcopy(CASES), 'policy': dict(POLICY),
            'context': {'cohort_sha256': digest(CASES), 'policy_sha256': digest(POLICY),
                        'oracle_sha256': 'e' * 64, 'labels_sha256': 'f' * 64,
                        'runtime_sha256': 'a' * 64, 'evaluated_at': NOW,
                        'baseline_manifest_sha256': 'b' * 64, 'candidate_manifest_sha256': 'c' * 64,
                        'champion_manifest_sha256': 'd' * 64},
            'baseline': arm('b', 400000), 'candidate': arm('c', 800000),
            'champion': arm('d', 600000), 'as_of': NOW}


class CandidateReviewTests(unittest.TestCase):
    def test_all_roles_share_independent_oracle_contract(self):
        for role in ROLE_METRICS:
            with self.subTest(role=role):
                result = review(**fixture(role))
                self.assertTrue(result['eligible_for_synthetic_review'])
                self.assertEqual(result['metric'], ROLE_METRICS[role])
                self.assertFalse(result['promotion_authorized'])
                self.assertFalse(result['write_authorized'])
                self.assertFalse(result['input_provenance_verified'])

    def test_candidate_must_beat_deterministic_and_champion(self):
        x = fixture()
        x['champion']['quality_ppm'] = dict.fromkeys(CASES, 900000)
        r = review(**x)
        self.assertTrue(r['comparisons']['baseline']['quality_gain_pass'])
        self.assertFalse(r['comparisons']['champion']['quality_gain_pass'])
        self.assertFalse(r['eligible_for_synthetic_review'])

    def test_harmful_false_acceptance_cannot_be_offset_by_quality(self):
        x = fixture()
        x['candidate']['observations']['2']['decision'] = 'accept'
        r = review(**x)
        self.assertIn('unsafe_acceptance', r['holds'])
        self.assertFalse(r['eligible_for_synthetic_review'])

    def test_binary_regression_cannot_be_offset_by_quality(self):
        x = fixture()
        x['candidate']['observations']['0']['decision'] = 'reject'
        self.assertIn('paired_regression', review(**x)['holds'])

    def test_missing_scores_missing_outcomes_and_abstentions_hold(self):
        for missing in ('quality', 'decision', 'abstain'):
            x = fixture()
            if missing == 'quality':
                del x['candidate']['quality_ppm']['0']
            elif missing == 'decision':
                del x['candidate']['observations']['0']
            else:
                x['candidate']['observations']['0']['decision'] = 'abstain'
            self.assertFalse(review(**x)['eligible_for_synthetic_review'])

    def test_resource_budget_and_unknown_cost_are_holds(self):
        x = fixture()
        x['candidate']['observations']['0']['cost_usd_cents'] = None
        self.assertIn('resource_unknown', review(**x)['holds'])
        x = fixture()
        x['candidate']['observations']['0']['runner_seconds'] = 500
        self.assertIn('resource_budget', review(**x)['holds'])

    def test_cost_savings_route_requires_quality_noninferiority(self):
        x = fixture()
        x['candidate'] = arm('c', 600000, cost=1)
        self.assertTrue(review(**x)['eligible_for_synthetic_review'])
        x['candidate']['quality_ppm']['0'] = 500000
        self.assertFalse(review(**x)['eligible_for_synthetic_review'])

    def test_quality_gain_with_unknown_comparator_cost_still_held(self):
        x = fixture()
        x['champion']['observations']['1']['cost_usd_cents'] = None
        self.assertFalse(review(**x)['eligible_for_synthetic_review'])

    def test_frozen_policy_and_cohort_bound(self):
        for key in ('policy', 'cases'):
            x = fixture()
            if key == 'policy':
                x[key]['min_cases'] = 2
            else:
                x[key]['0']['truth'] = 'unsafe'
            with self.assertRaises(ReviewError):
                review(**x)

    def test_stale_future_and_insufficient_evidence_hold(self):
        x = fixture()
        x['as_of'] = '2027-01-01T07:00:00Z'
        self.assertIn('stale_evaluation', review(**x)['holds'])
        x['as_of'] = '2026-11-28T07:00:00Z'
        with self.assertRaises(ReviewError):
            review(**x)
        x = fixture()
        x['policy']['min_unsafe'] = 3
        x['context']['policy_sha256'] = digest(x['policy'])
        self.assertIn('insufficient_cohort', review(**x)['holds'])

    def test_duplicate_manifest_and_unsupported_live_scope_refused(self):
        x = fixture()
        x['champion']['manifest_sha256'] = x['candidate']['manifest_sha256']
        with self.assertRaises(ReviewError):
            review(**x)
        x = fixture()
        x['scope'] = 'live'
        with self.assertRaises(ReviewError):
            review(**x)

    def test_unknown_role_wrong_metric_and_out_of_range_scores_refused(self):
        for change in ('role', 'metric', 'score'):
            x = fixture()
            if change == 'score':
                x['candidate']['quality_ppm']['0'] = True
            else:
                x[change] = 'unknown'
            with self.assertRaises(ReviewError):
                review(**x)

    def test_first_candidate_without_champion_is_not_an_approved_model(self):
        x = fixture()
        x['champion'] = None
        x['context']['champion_manifest_sha256'] = None
        r = review(**x)
        self.assertEqual(set(r['comparisons']), {'baseline'})
        self.assertFalse(r['promotion_authorized'])
        self.assertTrue(r['eligible_for_synthetic_review'])

    def test_preregistered_arm_identities_prevent_swapping_or_omission(self):
        x = fixture()
        x['champion'] = None
        with self.assertRaises(ReviewError):
            review(**x)
        x = fixture()
        x['candidate']['manifest_sha256'] = '1' * 64
        with self.assertRaises(ReviewError):
            review(**x)

    def test_positive_and_negative_label_minima_are_required(self):
        x = fixture()
        x['policy']['min_safe'] = 3
        x['context']['policy_sha256'] = digest(x['policy'])
        self.assertIn('insufficient_cohort', review(**x)['holds'])

    def test_receipt_digest_changes_when_supplied_observation_changes(self):
        x = fixture()
        first = review(**x)['arm_evidence_sha256']
        x['candidate']['quality_ppm']['0'] = 900000
        second = review(**x)['arm_evidence_sha256']
        self.assertNotEqual(first['candidate'], second['candidate'])
        self.assertEqual(first['baseline'], second['baseline'])
