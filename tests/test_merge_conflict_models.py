import copy
import json
import tempfile
import unittest
from pathlib import Path

from merge_conflict_models import (
    ModelProfileError, digest, load_profiles, plan_models, validate_profiles,
)


def budget(**changes):
    result = {'max_artifact_bytes': 6_000_000_000, 'max_memory_bytes': 12_000_000_000,
              'max_context_tokens': 4096, 'max_output_tokens': 1024,
              'max_latency_ms': 120_000, 'max_candidates': 4}
    result.update(changes)
    return result


def evidence(profile, candidate_id, **changes):
    row = next(row for row in profile['candidates'] if row['id'] == candidate_id)
    result = {'profile_sha256': digest(profile), 'model_id': row['model_id'],
              'revision': row['revision'], 'role': row['roles'][0],
              'runtime': row['intended_runtime'], 'artifact_sha256': row['artifact']['sha256'],
              'asset_manifest_sha256': '1' * 64, 'rights_receipt_sha256': '2' * 64,
              'runtime_receipt_sha256': '3' * 64, 'resource_receipt_sha256': '4' * 64,
              'peak_memory_bytes': 3_000_000_000, 'latency_ms': 1000,
              'context_tokens': 8192, 'output_tokens': 2048, 'hardware_qualified': False}
    result.update(changes)
    return {candidate_id: result}


def candidate_result(plan, candidate_id):
    return next(row for row in plan['candidates'] if row['id'] == candidate_id)


class MergeConflictModelsTests(unittest.TestCase):
    def setUp(self):
        self.profile = load_profiles()

    def test_default_profile_has_pinned_candidates_and_no_admitted_model(self):
        self.assertEqual(validate_profiles(self.profile), [])
        self.assertEqual(len(self.profile['candidates']), 8)
        self.assertTrue(all(row['status'] == 'candidate' and row['admission_status'] == 'not_admitted'
                            for row in self.profile['candidates']))
        self.assertEqual([row['id'] for row in self.profile['baselines']],
                         ['git_three_way', 'structured_json', 'lexical_symbol_search'])

    def test_mutable_model_and_quantization_revisions_are_rejected(self):
        for value in ('main', 'latest', 'v1', 'abcdef1', 'a' * 39, 'G' * 40):
            for location in ('model', 'artifact'):
                with self.subTest(value=value, location=location):
                    profile = copy.deepcopy(self.profile)
                    row = next(row for row in profile['candidates'] if row['id'] == 'qwen_coder_15b')
                    (row if location == 'model' else row['artifact'])['revision'] = value
                    self.assertTrue(validate_profiles(profile))
                    with self.assertRaises(ModelProfileError):
                        plan_models(profile, requested_roles=['coding'], budget=budget())

    def test_missing_exact_artifact_is_an_explicit_hold(self):
        profile = copy.deepcopy(self.profile)
        row = next(row for row in profile['candidates'] if row['id'] == 'qwen_coder_15b')
        row['artifact'] = None
        self.assertEqual(validate_profiles(profile), [])
        plan = plan_models(profile, requested_roles=['coding'], budget=budget())
        self.assertIn('exact_artifact_missing', candidate_result(plan, row['id'])['holds'])

    def test_incomplete_or_traversing_artifact_pin_is_invalid(self):
        for key, value in (('sha256', 'unknown'), ('filename', '../model.gguf'),
                           ('bytes', True), ('model_id', 'https://example.test/model')):
            with self.subTest(key=key):
                profile = copy.deepcopy(self.profile)
                row = next(row for row in profile['candidates'] if row['id'] == 'qwen_coder_15b')
                row['artifact'][key] = value
                self.assertTrue(validate_profiles(profile))

    def test_nli_cannot_be_relabelled_as_coding_or_verification(self):
        for role in ('coding', 'verification'):
            with self.subTest(role=role):
                profile = copy.deepcopy(self.profile)
                profile['candidates'][0]['roles'] = [role]
                self.assertTrue(validate_profiles(profile))
        with self.assertRaises(ModelProfileError):
            plan_models(self.profile, requested_roles=['verification'], budget=budget())

    def test_profile_cannot_grant_model_authority(self):
        for key in self.profile['authority']:
            with self.subTest(key=key):
                profile = copy.deepcopy(self.profile)
                profile['authority'][key] = True
                self.assertTrue(validate_profiles(profile))
        profile = copy.deepcopy(self.profile)
        profile['candidates'][0]['admission_status'] = 'admitted'
        self.assertTrue(validate_profiles(profile))

    def test_invalid_and_unbounded_budgets_are_rejected(self):
        invalid = [budget(max_memory_bytes=True), budget(max_latency_ms=0),
                   budget(max_candidates=-1), budget(max_context_tokens=1_000_000),
                   budget(max_output_tokens=float('nan')), budget(extra=True), {}]
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(ModelProfileError):
                    plan_models(self.profile, requested_roles=['coding'], budget=value)

    def test_no_evidence_never_makes_a_candidate_ready(self):
        plan = plan_models(self.profile, requested_roles=['coding'], budget=budget())
        self.assertEqual(plan['selected_candidates'], [])
        row = candidate_result(plan, 'qwen_coder_15b')
        for key in ('asset_manifest_sha256', 'rights_receipt_sha256',
                    'runtime_receipt_sha256', 'resource_receipt_sha256'):
            self.assertIn('missing_' + key, row['holds'])

    def test_identity_role_runtime_and_profile_substitution_are_held(self):
        for key, value in (('model_id', 'example/other'), ('revision', 'b' * 40),
                           ('role', 'nli'), ('runtime', 'remote_api'),
                           ('artifact_sha256', 'b' * 64), ('profile_sha256', 'c' * 64)):
            with self.subTest(key=key):
                receipts = evidence(self.profile, 'qwen_coder_15b', **{key: value})
                plan = plan_models(self.profile, requested_roles=['coding'], budget=budget(), evidence=receipts)
                self.assertIn('mismatch_' + key, candidate_result(plan, 'qwen_coder_15b')['holds'])

    def test_each_evidence_gate_is_required_even_when_other_receipts_exist(self):
        for key in ('asset_manifest_sha256', 'rights_receipt_sha256',
                    'runtime_receipt_sha256', 'resource_receipt_sha256',
                    'peak_memory_bytes', 'latency_ms', 'context_tokens', 'output_tokens'):
            with self.subTest(key=key):
                receipts = evidence(self.profile, 'qwen_coder_15b')
                del receipts['qwen_coder_15b'][key]
                plan = plan_models(self.profile, requested_roles=['coding'], budget=budget(), evidence=receipts)
                self.assertIn('missing_' + key, candidate_result(plan, 'qwen_coder_15b')['holds'])

    def test_weight_ram_latency_and_context_caps_hold_independently(self):
        checks = [({'max_artifact_bytes': 1_000_000_000}, {}, 'artifact_budget'),
                  ({'max_memory_bytes': 2_000_000_000}, {}, 'memory_budget'),
                  ({'max_latency_ms': 500}, {}, 'latency_budget'),
                  ({}, {'context_tokens': 512}, 'context_evidence_insufficient'),
                  ({}, {'output_tokens': 128}, 'output_evidence_insufficient')]
        for limits, measures, hold in checks:
            with self.subTest(hold=hold):
                plan = plan_models(self.profile, requested_roles=['coding'], budget=budget(**limits),
                                   evidence=evidence(self.profile, 'qwen_coder_15b', **measures))
                self.assertIn(hold, candidate_result(plan, 'qwen_coder_15b')['holds'])

    def test_complete_documentary_evidence_still_has_no_execution_or_acceptance_authority(self):
        plan = plan_models(self.profile, requested_roles=['coding'], budget=budget(),
                           evidence=evidence(self.profile, 'qwen_coder_15b'))
        row = candidate_result(plan, 'qwen_coder_15b')
        self.assertEqual(row['status'], 'candidate_for_independent_review')
        self.assertEqual(plan['selected_candidates'], ['qwen_coder_15b'])
        self.assertFalse(plan['evidence_authenticated'])
        for item in (plan, row):
            self.assertTrue(all(value is False for value in item['authority'].values()))

    def test_retrieval_and_escalation_are_explicit_optional_stages(self):
        plan = plan_models(self.profile, requested_roles=['embedding', 'reranking', 'coding'], budget=budget())
        self.assertIn('lexical_baseline_not_exhausted', candidate_result(plan, 'qwen_embedding_06b')['holds'])
        self.assertIn('lexical_baseline_not_exhausted', candidate_result(plan, 'qwen_reranker_06b')['holds'])
        self.assertIn('escalation_not_requested', candidate_result(plan, 'qwen3_coder_30b')['holds'])
        requested = plan_models(self.profile, requested_roles=['embedding', 'coding'], budget=budget(),
                                lexical_failed=True, escalation_requested=True)
        self.assertNotIn('lexical_baseline_not_exhausted', candidate_result(requested, 'qwen_embedding_06b')['holds'])
        self.assertIn('hardware_qualification_missing', candidate_result(requested, 'qwen3_coder_30b')['holds'])

    def test_candidate_limit_does_not_drop_the_explanation(self):
        receipts = evidence(self.profile, 'qwen_coder_15b')
        receipts.update(evidence(self.profile, 'qwen_coder_7b', peak_memory_bytes=8_000_000_000))
        plan = plan_models(self.profile, requested_roles=['coding'], budget=budget(max_candidates=1), evidence=receipts)
        self.assertEqual(plan['selected_candidates'], ['qwen_coder_15b'])
        self.assertIn('candidate_count_budget', candidate_result(plan, 'qwen_coder_7b')['holds'])

    def test_surveillance_models_cannot_enter_the_candidate_plan(self):
        plan = plan_models(self.profile, requested_roles=['coding', 'nli'], budget=budget())
        self.assertTrue(any(row['model_id'].startswith('LiquidAI/') for row in self.profile['surveillance']))
        self.assertFalse(any(row['model_id'].startswith('LiquidAI/') for row in plan['candidates']))

    def test_planning_is_deterministic_and_does_not_mutate_inputs(self):
        before = copy.deepcopy(self.profile)
        first = plan_models(self.profile, requested_roles=['coding'], budget=budget())
        self.assertEqual(first, plan_models(self.profile, requested_roles=['coding'], budget=budget()))
        self.assertEqual(before, self.profile)

    def test_loader_rejects_duplicate_keys_and_nonfinite_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'profile.json'
            for content in ('{"schema_version":1,"schema_version":2}', '{"schema_version":NaN}'):
                with self.subTest(content=content):
                    path.write_text(content)
                    with self.assertRaises(ModelProfileError):
                        load_profiles(path)

    def test_documentary_evidence_cannot_smuggle_authorization(self):
        receipts = evidence(self.profile, 'qwen_coder_15b')
        receipts['qwen_coder_15b']['inference_authorized'] = True
        with self.assertRaises(ModelProfileError):
            plan_models(self.profile, requested_roles=['coding'], budget=budget(), evidence=receipts)


if __name__ == '__main__':
    unittest.main()
