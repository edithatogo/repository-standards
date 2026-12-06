"""Synthetic, writer-disabled replay controls; no model runtime or credentials."""

import unittest

from merge_conflict_controller import normalize, operation_key, replay_model_route
from test_merge_conflict_controller import POLICY, fixture


class ReplayRouteTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = normalize(*fixture())
        self.fresh = dict(self.snapshot)
        self.replay = dict(disposition='hold', hold_category='semantic',
                           reason='json_array_conflict', head_sha=self.snapshot['head_sha'],
                           base_sha=self.snapshot['base_sha'])
        self.evidence = dict(operation_key=operation_key(self.snapshot, POLICY),
                             evidence='pass', mandatory_checks='pass', paths='pass',
                             policy='pass', permission='pass',
                             verification='not_applicable', verified_tree_sha=None,
                             admission='fixture_admitted',
                             calls_used=0)

    def evaluate(self, **overrides):
        args = dict(snapshot=self.snapshot, fresh=self.fresh, policy_digest=POLICY,
                    replay=self.replay, evidence=self.evidence, scope='synthetic')
        args.update(overrides)
        return replay_model_route(**args)

    def stub_calls(self, **overrides):
        calls = []
        result = self.evaluate(**overrides)
        # Deliberately test-only proposal adapter: no inference or patch execution.
        if result['max_model_calls'] == 1:
            calls.append('fixture_proposal')
        self.assertLessEqual(len(calls), 1)
        for authority in ('inference_authorized', 'write_authorized', 'merge_authorized',
                          'acceptance_authorized'):
            self.assertIs(result[authority], False)
        return result, len(calls)

    def test_verified_deterministic_candidate_never_calls_model(self):
        result, count = self.stub_calls(
            replay=dict(self.replay, disposition='candidate_tree', hold_category=None,
                        reason=None, candidate_tree_sha='d' * 40),
            evidence=dict(self.evidence, verification='verified', verified_tree_sha='d' * 40))
        self.assertEqual(result['disposition'], 'deterministic_verified')
        self.assertEqual(count, 0)

    def test_unverified_or_failed_candidate_holds_without_model(self):
        for verification in ('missing', 'failed', 'not_applicable'):
            with self.subTest(verification=verification):
                result, count = self.stub_calls(
                    replay=dict(self.replay, disposition='candidate_tree', hold_category=None,
                                reason=None, candidate_tree_sha='d' * 40),
                    evidence=dict(self.evidence, verification=verification))
                self.assertEqual((result['disposition'], count), ('hold', 0))

    def test_eligible_residual_gets_one_fixture_call_budget(self):
        for reason in ('semantic_conflict', 'json_value_conflict', 'json_array_conflict'):
            with self.subTest(reason=reason):
                result, count = self.stub_calls(replay=dict(self.replay, reason=reason))
                self.assertEqual((result['disposition'], count), ('fixture_proposal', 1))
        result, count = self.stub_calls(evidence=dict(self.evidence, calls_used=1))
        self.assertEqual((result['disposition'], count), ('hold', 0))

    def test_independent_gate_failure_or_unknown_never_calls_model(self):
        for field in ('evidence', 'mandatory_checks', 'paths', 'policy', 'permission'):
            for value in ('fail', 'unknown', None, True):
                with self.subTest(field=field, value=value):
                    result, count = self.stub_calls(evidence=dict(self.evidence, **{field: value}))
                    self.assertEqual((result['disposition'], count), ('hold', 0))
            missing = dict(self.evidence)
            del missing[field]
            self.assertEqual(self.stub_calls(evidence=missing)[1], 0)

    def test_hard_refusals_cannot_be_relabelled_semantic(self):
        for reason in ('protected_path', 'path_not_allowed', 'ambiguous_merge_base',
                       'content_budget', 'duplicate_json_key', 'git_timeout', None):
            with self.subTest(reason=reason):
                result, count = self.stub_calls(replay=dict(self.replay, reason=reason))
                self.assertEqual((result['disposition'], count), ('hold', 0))
        self.assertEqual(self.stub_calls(replay=dict(self.replay, hold_category='hard'))[1], 0)

    def test_freshness_binding_and_new_holds(self):
        for field, value in (('head_sha', 'e' * 40), ('base_sha', 'f' * 40),
                             ('head_ref_sha', 'e' * 40), ('draft', True),
                             ('hold_label', True), ('review_decision', 'CHANGES_REQUESTED')):
            with self.subTest(field=field):
                self.assertEqual(self.stub_calls(fresh=dict(self.fresh, **{field: value}))[1], 0)
        for field in ('head_sha', 'base_sha'):
            self.assertEqual(self.stub_calls(replay=dict(self.replay, **{field: 'f' * 40}))[1], 0)
        self.assertEqual(self.stub_calls(evidence=dict(self.evidence, operation_key='0' * 64))[1], 0)

    def test_no_admission_or_live_scope_or_invalid_budget(self):
        for admission in ('missing', 'denied', True, None):
            self.assertEqual(self.stub_calls(evidence=dict(self.evidence, admission=admission))[1], 0)
        for used in (-1, 2, False, '0'):
            self.assertEqual(self.stub_calls(evidence=dict(self.evidence, calls_used=used))[1], 0)
        self.assertEqual(self.stub_calls(scope='live')[1], 0)
        self.assertEqual(self.stub_calls(scope=None)[1], 0)

    def test_deterministic_verification_is_bound_to_the_exact_tree(self):
        replay = dict(self.replay, disposition='candidate_tree', hold_category=None,
                      reason=None, candidate_tree_sha='d' * 40)
        for tree in (None, 'f' * 40):
            result, count = self.stub_calls(
                replay=replay,
                evidence=dict(self.evidence, verification='verified', verified_tree_sha=tree))
            self.assertEqual((result['disposition'], count), ('hold', 0))
        result, count = self.stub_calls(
            replay=replay, evidence=dict(self.evidence, verification='verified',
                                         verified_tree_sha='d' * 40', admission='missing'))
        self.assertEqual((result['disposition'], count), ('deterministic_verified', 0))

    def test_protected_path_or_contradictory_residual_holds(self):
        for change in ({'protected_changed_paths': ['.github/workflows/ci.yml']},
                       {'requires_protected_path_review': True},
                       {'candidate_tree_sha': 'd' * 40},
                       {'reason': []}):
            with self.subTest(change=change):
                self.assertEqual(self.stub_calls(replay=dict(self.replay, **change))[1], 0)
        self.assertEqual(self.stub_calls(evidence=dict(self.evidence, verification='failed'))[1], 0)
        self.assertEqual(self.stub_calls(evidence=dict(self.evidence, verified_tree_sha='d' * 40))[1], 0)


if __name__ == '__main__':
    unittest.main()
