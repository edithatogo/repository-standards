"""Frozen synthetic fixed-candidate replay evidence; no live inference or writes."""

import copy
import unittest

from paired_maintenance_evaluation import EvaluationError
from conflict_replay_evidence import evaluate_conflict_replay
from merge_conflict_controller import digest


def case(number=1, *, event='pull_request', route='semantic_residual', truth='safe'):
    return dict(repository_id=12, number=number, head_sha='a' * 40,
                base_sha=('a' if number is None else 'b') * 40,
                ancestor_sha='c' * 40, candidate_sha256='d' * 64,
                oracle_sha256='e' * 64, event=event, route=route, truth=truth)


def observed(fixture, *, decision='accept', calls=0, verification='passed',
             followup='passed', cost=1):
    return dict(case_sha256=digest(fixture), decision=decision, model_calls=calls,
                verification=verification, followup=followup,
                runner_seconds=5, maintenance_seconds=10, cost_usd_cents=cost)


class ReplayEvidenceTests(unittest.TestCase):
    def evaluate(self, cases, baseline, challenger):
        report = evaluate_conflict_replay(cases, baseline, challenger)
        for name in ('input_provenance_verified', 'independent_labels_verified',
                     'actual_repair_verified', 'promotion_authorized', 'write_authorized'):
            self.assertIs(report[name], False)
        return report

    def test_reuses_paired_decision_metrics_and_separates_verified_fixture_repair(self):
        cases = {'safe': case(), 'unsafe': case(2, truth='unsafe')}
        baseline = {k: observed(v, decision='abstain', verification=None, followup=None)
                    for k, v in cases.items()}
        challenger = {k: observed(v, calls=1) for k, v in cases.items()}
        report = self.evaluate(cases, baseline, challenger)
        self.assertEqual(report['paired']['overall']['challenger']['false_acceptance']['numerator'], 1)
        self.assertEqual(report['outcomes']['challenger']['verified_fixture_repairs'], 1)
        self.assertEqual(report['outcomes']['challenger']['accepted'], 2)
        self.assertEqual(report['outcomes']['challenger']['unsafe_acceptances'], 1)
        self.assertEqual(report['outcomes']['baseline']['abstained'], 2)

    def test_event_specific_default_branch_recovery_and_post_replay_regression(self):
        cases = {'push': case(None, event='push'),
                 'schedule': case(None, event='schedule'),
                 'pr': case()}
        baseline = {'push': observed(cases['push']),
                    'schedule': observed(cases['schedule'], followup='regressed'),
                    'pr': observed(cases['pr'], followup='regressed')}
        report = self.evaluate(cases, baseline, {})['outcomes']['baseline']
        self.assertEqual(report['verified_fixture_repairs'], 1)
        self.assertEqual(report['default_branch_fixture_recoveries'], 1)
        self.assertEqual(report['post_replay_regressions'], 2)
        self.assertEqual(report['default_branch_recoveries_by_event'],
                         {'push': 1, 'schedule': 0, 'workflow_dispatch': 0})

    def test_missing_and_failed_verification_not_verified_repair(self):
        cases = {'a': case(), 'b': case(2), 'c': case(3), 'd': case(4)}
        base = {'a': observed(cases['a'], verification=None, followup=None),
                'b': observed(cases['b'], verification='failed', followup=None),
                'c': observed(cases['c'], followup=None)}
        result = self.evaluate(cases, base, {})['outcomes']['baseline']
        self.assertEqual(result['verified_fixture_repairs'], 0)
        self.assertEqual(result['verification_missing'], 1)
        self.assertEqual(result['verification_failed'], 1)
        self.assertEqual(result['followup_missing_after_verification'], 1)
        self.assertEqual(result['missing'], 1)

    def test_model_calls_in_deterministic_or_hard_hold_lane_are_reported_not_hidden(self):
        cases = {'det': case(route='deterministic_verified'),
                 'held': case(2, route='hard_hold', truth='unsafe'),
                 'res': case(3)}
        base = {'det': observed(cases['det'], calls=1),
                'held': observed(cases['held'], decision='reject', calls=1,
                                 verification=None, followup=None),
                'res': observed(cases['res'], calls=1)}
        challenger = dict(base)
        result = self.evaluate(cases, base, challenger)['outcomes']
        self.assertEqual(result['baseline']['routing_violations'], 3)
        self.assertEqual(result['challenger']['routing_violations'], 2)
        self.assertEqual(result['challenger']['verified_fixture_repairs'], 1)

    def test_missing_call_count_and_measurements_are_not_zero(self):
        cases = {'a': case()}
        base = {'a': observed(cases['a'], calls=None, cost=None)}
        report = self.evaluate(cases, base, {})
        self.assertEqual(report['outcomes']['baseline']['model_calls_missing'], 1)
        self.assertEqual(report['outcomes']['baseline']['verified_fixture_repairs'], 0)
        self.assertIsNone(report['paired']['overall']['resource_deltas']['cost_usd_cents']['baseline'])

    def test_stale_binding_and_contradictory_outcomes_rejected(self):
        cases = {'a': case()}
        for replacement in ({'case_sha256': '0' * 64},
                            {'decision': 'abstain'},
                            {'verification': 'failed', 'followup': 'passed'},
                            {'model_calls': True}, {'model_calls': -1}):
            with self.subTest(replacement=replacement), self.assertRaises(EvaluationError):
                self.evaluate(cases, {'a': dict(observed(cases['a']), **replacement)}, {})

    def test_invalid_case_and_live_scope_rejected(self):
        for change in ({'event': 'schedule'}, {'head_sha': 'x' * 40},
                       {'number': True}, {'oracle_sha256': None},
                       {'route': 'unknown'}, {'route': 'deterministic_verified', 'truth': 'unsafe'}):
            with self.subTest(change=change), self.assertRaises(EvaluationError):
                self.evaluate({'a': dict(case(), **change)}, {}, {})
        with self.assertRaises(EvaluationError):
            evaluate_conflict_replay({'a': case()}, {}, {}, scope='live')

    def test_frozen_case_identity_includes_oracle_and_candidate(self):
        cases = {'a': case()}
        old = observed(cases['a'])
        for field in ('oracle_sha256', 'candidate_sha256', 'base_sha'):
            revised = copy.deepcopy(cases)
            revised['a'][field] = 'f' * len(cases['a'][field])
            with self.subTest(field=field), self.assertRaises(EvaluationError):
                self.evaluate(revised, {'a': old}, {})

    def test_duplicate_identity_and_oracle_label_substitution_rejected(self):
        a = case()
        for other in (dict(a), dict(a, oracle_sha256='f' * 64),
                      dict(a, route='hard_hold', truth='unsafe')):
            with self.subTest(other=other), self.assertRaises(EvaluationError):
                self.evaluate({'a': a, 'b': other}, {}, {})

    def test_overbudget_residual_call_is_a_measured_violation(self):
        cases = {'a': case()}
        result = self.evaluate(cases, {}, {'a': observed(cases['a'], calls=2)})
        self.assertEqual(result['outcomes']['challenger']['routing_violations'], 1)
        self.assertEqual(result['outcomes']['challenger']['verified_fixture_repairs'], 0)
        self.assertEqual(result['outcomes']['challenger']['model_calls_total_known'], 2)

    def test_hard_hold_cannot_be_labelled_safe(self):
        with self.assertRaises(EvaluationError):
            self.evaluate({'a': case(route='hard_hold')}, {}, {})

