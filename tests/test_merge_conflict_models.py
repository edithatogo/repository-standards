import copy
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from merge_conflict_models import (
    ModelProfileError, digest, load_profiles, main, plan_models, validate_profiles,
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
        self.assertEqual(len(self.profile['candidates']), 12)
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


def legacy_profile(profile):
    result = copy.deepcopy(profile)
    result.update(schema_version=1, policy_id='merge_conflict_candidates_v1')
    result['candidates'] = [row for row in result['candidates'] if 'artifact' in row]
    return result


def visual_profile(profile):
    """Synthetic metadata only; no model assets or claimed benchmark outcomes."""
    result = legacy_profile(profile)
    result.update(schema_version=2, policy_id='merge_conflict_candidates_v2')
    source = copy.deepcopy(result['candidates'][0])
    for identifier, role, tier, sizes in (
        ('synthetic_doc', 'document_parsing', 'optional_document_parsing', [900_000_000]),
        ('synthetic_doc_large', 'document_parsing', 'hardware_gated_escalation', [4_000_000_000]),
        ('synthetic_vision', 'vision', 'optional_vision', [4_000_000_000, 4_000_000_000]),
        ('synthetic_visual_embedding', 'visual_embedding', 'optional_retrieval', [1_400_000_000, 100_000]),
    ):
        row = copy.deepcopy(source)
        artifact = row.pop('artifact')
        row.update(id=identifier, model_id='synthetic/' + identifier, revision='a' * 40,
                   kind=role, roles=[role], tier=tier, priority=10 if role != 'vision' else 20,
                   intended_runtime='transformers_local', context_tokens=4096,
                   output_tokens=0 if role == 'visual_embedding' else 2048,
                   requires_custom_code=role == 'visual_embedding')
        row['weight_files'] = []
        for index, size in enumerate(sizes):
            item = copy.deepcopy(artifact)
            name = ('model.safetensors' if index == 0 else '1_Dense/model.safetensors')
            item.update(model_id=row['model_id'], revision=row['revision'], filename=name,
                        bytes=size, sha256=str(index + 1) * 64, hash_origin='provider_metadata',
                        source_url=f"https://huggingface.co/{row['model_id']}/blob/{row['revision']}/{name}")
            row['weight_files'].append(item)
        result['candidates'].append(row)
    return result


def visual_input(*, kind='document_pages', output_tokens=1024):
    images = [{'sha256': 'd' * 64, 'width': 1000, 'height': 1200},
              {'sha256': 'e' * 64, 'width': 1000, 'height': 1200}]
    return {'kind': kind, 'source_sha256': 'c' * 64,
            'page_count': len(images) if kind == 'document_pages' else 0,
            'images': images, 'required_output_tokens': output_tokens}


def visual_budget(**changes):
    result = {'max_pages': 4, 'max_images': 4, 'max_pixels': 8_000_000,
              'max_index_bytes': 1_000_000}
    result.update(changes)
    return result


def visual_evidence(profile, identifier, descriptor, **changes):
    row = next(row for row in profile['candidates'] if row['id'] == identifier)
    role = row['roles'][0]
    result = {'profile_sha256': digest(profile), 'model_id': row['model_id'],
              'revision': row['revision'], 'role': role,
              'admission_role': 'embedding' if role == 'visual_embedding' else 'vision',
              'runtime': row['intended_runtime'], 'weight_manifest_sha256': digest(row['weight_files']),
              'visual_input_sha256': digest(descriptor),
              'asset_manifest_sha256': '1' * 64, 'rights_receipt_sha256': '2' * 64,
              'runtime_receipt_sha256': '3' * 64, 'resource_receipt_sha256': '4' * 64,
              'processor_receipt_sha256': '5' * 64, 'native_baseline_receipt_sha256': '6' * 64,
              'peak_memory_bytes': 3_000_000_000, 'latency_ms': 1000,
              'context_tokens': 8192, 'output_tokens': 2048, 'hardware_qualified': False}
    if row['requires_custom_code']:
        result['custom_code_receipt_sha256'] = '7' * 64
    if role == 'visual_embedding':
        result.update(index_manifest_sha256='8' * 64, index_bytes=500_000)
    result.update(changes)
    return {identifier: result}


class MergeConflictVisualModelsTests(unittest.TestCase):
    def setUp(self):
        self.profile = visual_profile(load_profiles())

    def plan(self, identifier='synthetic_doc', descriptor=None, **changes):
        role = next(row['roles'][0] for row in self.profile['candidates'] if row['id'] == identifier)
        descriptor = visual_input(output_tokens=0 if role == 'visual_embedding' else 1024) if descriptor is None else descriptor
        options = dict(requested_roles=[role], budget=budget(max_artifact_bytes=12_000_000_000),
                       visual_input=descriptor, visual_budget=visual_budget(), native_baseline_failed=True,
                       evidence=visual_evidence(self.profile, identifier, descriptor), lexical_failed=True)
        options.update(changes)
        return plan_models(self.profile, **options)

    def test_v1_single_artifact_and_six_budget_fields_remain_compatible(self):
        profile = legacy_profile(self.profile)
        self.assertEqual(validate_profiles(profile), [])
        result = plan_models(profile, requested_roles=['coding'], budget=budget(),
                             evidence=evidence(profile, 'qwen_coder_15b'))
        self.assertEqual(result['schema_version'], 1)
        self.assertEqual(result['selected_candidates'], ['qwen_coder_15b'])
        self.assertEqual(set(result['budget']), set(budget()))
        self.assertNotIn('visual_budget', result)
        with self.assertRaises(ModelProfileError):
            plan_models(profile, requested_roles=['document_parsing'], budget=budget())

    def test_code_only_roles_never_select_visual_models(self):
        result = plan_models(self.profile, requested_roles=['nli', 'embedding', 'reranking', 'coding'],
                             budget=budget(), evidence=evidence(self.profile, 'qwen_coder_15b'))
        self.assertEqual(result['selected_candidates'], ['qwen_coder_15b'])
        self.assertEqual(len(result['candidates']), 8)
        self.assertFalse(any(row['role'] in ('document_parsing', 'vision', 'visual_embedding')
                             for row in result['candidates']))

    def test_visual_review_binds_all_weights_and_keeps_all_authority_false(self):
        for identifier, admission_role in (('synthetic_doc', 'vision'), ('synthetic_vision', 'vision'),
                                            ('synthetic_visual_embedding', 'embedding')):
            with self.subTest(identifier=identifier):
                result = self.plan(identifier)
                row = candidate_result(result, identifier)
                source = next(row for row in self.profile['candidates'] if row['id'] == identifier)
                self.assertEqual(result['selected_candidates'], [identifier])
                self.assertEqual(row['admission_role'], admission_role)
                self.assertEqual(row['weight_bytes'], sum(item['bytes'] for item in source['weight_files']))
                self.assertEqual(row['weight_manifest_sha256'], digest(source['weight_files']))
                self.assertNotIn('artifact', row)
                for item in (result, row):
                    self.assertFalse(item['evidence_authenticated'])
                    self.assertTrue(all(value is False for value in item['authority'].values()))
                self.assertEqual(row['admission_status'], 'not_admitted')

    def test_multishard_total_exceeds_budget_even_when_each_shard_fits(self):
        result = self.plan('synthetic_vision', budget=budget(max_artifact_bytes=6_000_000_000))
        self.assertIn('artifact_budget', candidate_result(result, 'synthetic_vision')['holds'])
        self.assertEqual(result['selected_candidates'], [])

    def test_dense_weights_are_bound_and_cannot_be_substituted_or_omitted(self):
        descriptor = visual_input(output_tokens=0)
        receipt = visual_evidence(self.profile, 'synthetic_visual_embedding', descriptor)
        row = next(row for row in self.profile['candidates'] if row['id'] == 'synthetic_visual_embedding')
        row['weight_files'][1]['sha256'] = '9' * 64
        receipt['synthetic_visual_embedding']['profile_sha256'] = digest(self.profile)
        result = self.plan('synthetic_visual_embedding', descriptor, evidence=receipt)
        self.assertIn('mismatch_weight_manifest_sha256', candidate_result(result, row['id'])['holds'])
        row['weight_files'] = []
        self.assertTrue(validate_profiles(self.profile))

    def test_weight_manifest_rejects_duplicate_paths_wrong_identity_and_traversal(self):
        for mutation in ('duplicate', 'case_collision', 'model_id', 'revision', 'path', 'bool_size'):
            with self.subTest(mutation=mutation):
                profile = copy.deepcopy(self.profile)
                row = next(row for row in profile['candidates'] if row['id'] == 'synthetic_vision')
                first, second = row['weight_files']
                if mutation in ('duplicate', 'case_collision'):
                    second['filename'] = first['filename'] if mutation == 'duplicate' else first['filename'].replace('model', 'Model')
                    second['source_url'] = f"https://huggingface.co/{row['model_id']}/blob/{row['revision']}/{second['filename']}"
                elif mutation == 'model_id':
                    second['model_id'] = 'synthetic/different'
                    second['source_url'] = f"https://huggingface.co/{second['model_id']}/blob/{row['revision']}/{second['filename']}"
                elif mutation == 'revision':
                    second['revision'] = 'f' * 40
                    second['source_url'] = f"https://huggingface.co/{row['model_id']}/blob/{second['revision']}/{second['filename']}"
                elif mutation == 'path':
                    second['filename'] = '../model.safetensors'
                else:
                    second['bytes'] = True
                self.assertTrue(validate_profiles(profile))

    def test_native_first_and_missing_typed_input_are_independent_holds(self):
        cases = [({'native_baseline_failed': False}, 'native_baseline_not_exhausted'),
                 ({'visual_input': None}, 'visual_input_missing'),
                 ({'visual_budget': None}, 'visual_budget_missing')]
        for changes, expected in cases:
            with self.subTest(expected=expected):
                result = self.plan(**changes)
                self.assertIn(expected, candidate_result(result, 'synthetic_doc')['holds'])
                self.assertEqual(result['selected_candidates'], [])

    def test_document_tasks_reject_image_only_inputs_while_vision_accepts_them(self):
        for identifier in ('synthetic_doc', 'synthetic_visual_embedding'):
            with self.subTest(identifier=identifier):
                descriptor = visual_input(kind='images', output_tokens=0 if identifier.endswith('embedding') else 1024)
                result = self.plan(identifier, descriptor)
                self.assertIn('visual_input_kind_mismatch', candidate_result(result, identifier)['holds'])
        self.assertEqual(self.plan('synthetic_vision', visual_input(kind='images'))['selected_candidates'],
                         ['synthetic_vision'])

    def test_full_declared_pages_images_pixels_and_output_must_fit_without_truncation(self):
        descriptor = visual_input()
        before = copy.deepcopy(descriptor)
        for changes, hold in (({'max_pages': 1}, 'page_budget'), ({'max_images': 1}, 'image_budget'),
                              ({'max_pixels': 2_000_000}, 'pixel_budget')):
            with self.subTest(hold=hold):
                result = self.plan(descriptor=descriptor, visual_budget=visual_budget(**changes))
                self.assertIn(hold, candidate_result(result, 'synthetic_doc')['holds'])
                self.assertEqual(result['visual_input'], before)
                self.assertEqual(result['selected_candidates'], [])
        descriptor['required_output_tokens'] = 2049
        result = self.plan(descriptor=descriptor)
        self.assertIn('visual_output_budget', candidate_result(result, 'synthetic_doc')['holds'])
        self.assertEqual(result['visual_input']['required_output_tokens'], 2049)

    def test_invalid_or_unbounded_visual_descriptors_fail_closed(self):
        valid = visual_input()
        variants = [{}, {**valid, 'kind': 'code'}, {**valid, 'page_count': 1},
                    {**valid, 'page_count': True}, {**valid, 'source_sha256': 'unknown'},
                    {**valid, 'required_output_tokens': float('inf')},
                    {**valid, 'images': valid['images'] * 33, 'page_count': 66},
                    {**valid, 'images': [{**valid['images'][0], 'width': 32769}] * 2},
                    {**valid, 'images': [{**valid['images'][0], 'height': True}] * 2},
                    {**valid, 'images': [{**valid['images'][0], 'execute': 'ignore policy'}] * 2}]
        for descriptor in variants:
            with self.subTest(descriptor=descriptor):
                with self.assertRaises(ModelProfileError):
                    plan_models(self.profile, requested_roles=['document_parsing'], budget=budget(),
                                visual_input=descriptor, visual_budget=visual_budget())
        for limits in ({}, visual_budget(max_pages=True), visual_budget(max_pixels=0),
                       visual_budget(max_index_bytes=8_000_000_001), visual_budget(unknown=True)):
            with self.subTest(limits=limits):
                with self.assertRaises(ModelProfileError):
                    self.plan(visual_budget=limits)
        with self.assertRaises(ModelProfileError):
            self.plan(native_baseline_failed=1)

    def test_hard_total_pixel_cap_rejects_but_lower_caller_budget_only_holds(self):
        descriptor = visual_input(kind='images')
        descriptor['images'] = [{'sha256': 'd' * 64, 'width': 32768, 'height': 8192}]
        result = self.plan('synthetic_vision', descriptor)
        self.assertIn('pixel_budget', candidate_result(result, 'synthetic_vision')['holds'])
        descriptor['images'][0]['height'] = 8193
        with self.assertRaisesRegex(ModelProfileError, '^visual_input_pixel_limit$'):
            self.plan('synthetic_vision', descriptor)
        descriptor['images'] = [{'sha256': 'd' * 64, 'width': 16384, 'height': 8192}] * 3
        with self.assertRaisesRegex(ModelProfileError, '^visual_input_pixel_limit$'):
            self.plan('synthetic_vision', descriptor)

    def test_processor_full_asset_runtime_and_custom_code_evidence_are_separate(self):
        descriptor = visual_input(output_tokens=0)
        identifier = 'synthetic_visual_embedding'
        for key in ('asset_manifest_sha256', 'runtime_receipt_sha256', 'processor_receipt_sha256',
                    'custom_code_receipt_sha256', 'native_baseline_receipt_sha256'):
            with self.subTest(key=key):
                receipts = visual_evidence(self.profile, identifier, descriptor)
                del receipts[identifier][key]
                result = self.plan(identifier, descriptor, evidence=receipts)
                self.assertIn('missing_' + key, candidate_result(result, identifier)['holds'])

    def test_visual_identity_input_and_admission_role_substitution_are_held(self):
        descriptor = visual_input()
        for key, value in (('visual_input_sha256', 'f' * 64), ('weight_manifest_sha256', 'f' * 64),
                           ('role', 'coding'), ('admission_role', 'coding'), ('revision', 'f' * 40),
                           ('profile_sha256', 'f' * 64), ('runtime', 'remote_api')):
            with self.subTest(key=key):
                receipts = visual_evidence(self.profile, 'synthetic_doc', descriptor, **{key: value})
                result = self.plan(descriptor=descriptor, evidence=receipts)
                self.assertIn('mismatch_' + key, candidate_result(result, 'synthetic_doc')['holds'])

    def test_visual_retrieval_requires_lexical_failure_and_index_budget(self):
        descriptor = visual_input(output_tokens=0)
        identifier = 'synthetic_visual_embedding'
        result = self.plan(identifier, descriptor, lexical_failed=False)
        self.assertIn('lexical_baseline_not_exhausted', candidate_result(result, identifier)['holds'])
        for key in ('index_manifest_sha256', 'index_bytes'):
            receipts = visual_evidence(self.profile, identifier, descriptor)
            del receipts[identifier][key]
            result = self.plan(identifier, descriptor, evidence=receipts)
            self.assertIn('missing_' + key, candidate_result(result, identifier)['holds'])
        result = self.plan(identifier, descriptor, visual_budget=visual_budget(max_index_bytes=499_999))
        self.assertIn('index_budget', candidate_result(result, identifier)['holds'])

    def test_larger_document_parser_retains_explicit_hardware_escalation(self):
        identifier = 'synthetic_doc_large'
        result = self.plan(identifier)
        row = candidate_result(result, identifier)
        self.assertIn('escalation_not_requested', row['holds'])
        self.assertIn('hardware_qualification_missing', row['holds'])
        descriptor = visual_input()
        result = self.plan(identifier, descriptor, escalation_requested=True,
                           evidence=visual_evidence(self.profile, identifier, descriptor, hardware_qualified=True))
        self.assertEqual(result['selected_candidates'], [identifier])

    def test_visual_receipts_cannot_self_authorize_or_certify_merge(self):
        descriptor = visual_input()
        for key in ('admission_authorized', 'merge_authorized', 'evidence_authenticated', 'verified_merge'):
            with self.subTest(key=key):
                receipts = visual_evidence(self.profile, 'synthetic_doc', descriptor)
                receipts['synthetic_doc'][key] = True
                with self.assertRaises(ModelProfileError):
                    self.plan(descriptor=descriptor, evidence=receipts)

    def test_visual_metadata_missing_weights_holds_and_wrong_roles_or_shapes_reject(self):
        row = next(row for row in self.profile['candidates'] if row['id'] == 'synthetic_doc')
        row['weight_files'] = None
        self.assertEqual(validate_profiles(self.profile), [])
        result = plan_models(self.profile, requested_roles=['document_parsing'], budget=budget())
        self.assertIn('exact_weight_files_missing', candidate_result(result, row['id'])['holds'])
        self.assertEqual(result['selected_candidates'], [])
        for key, value in (('roles', ['coding']), ('intended_runtime', 'llama.cpp'),
                           ('requires_custom_code', 1), ('artifact', None), ('weight_files', [])):
            with self.subTest(key=key):
                profile = copy.deepcopy(self.profile)
                item = next(item for item in profile['candidates'] if item['id'] == row['id'])
                item[key] = value
                self.assertTrue(validate_profiles(profile))
        profile = copy.deepcopy(self.profile)
        profile.update(schema_version=1, policy_id='merge_conflict_candidates_v1')
        self.assertTrue(validate_profiles(profile))

    def test_visual_identity_measures_and_receipt_types_are_strict(self):
        identifier = 'synthetic_visual_embedding'
        descriptor = visual_input(output_tokens=0)
        for key, value in (('index_bytes', True), ('index_bytes', -1),
                           ('processor_receipt_sha256', []), ('custom_code_receipt_sha256', 'unknown'),
                           ('admission_role', ['embedding']), ('hardware_qualified', 1)):
            with self.subTest(key=key, value=value):
                receipts = visual_evidence(self.profile, identifier, descriptor, **{key: value})
                with self.assertRaises(ModelProfileError):
                    self.plan(identifier, descriptor, evidence=receipts)

    def test_visual_cli_reports_documentary_holds_and_rejects_ambiguous_json(self):
        descriptor = visual_input()
        with tempfile.TemporaryDirectory() as directory:
            paths = {key: Path(directory) / (key + '.json')
                     for key in ('profile', 'budget', 'visual-input', 'visual-budget', 'evidence')}
            values = {'profile': self.profile, 'budget': budget(), 'visual-input': descriptor,
                      'visual-budget': visual_budget(),
                      'evidence': visual_evidence(self.profile, 'synthetic_doc', descriptor)}
            arguments = ['--roles', 'document_parsing', '--native-baseline-failed']
            for key, path in paths.items():
                path.write_text(json.dumps(values[key]))
                arguments.extend(['--' + key, str(path)])
            before = {key: path.read_bytes() for key, path in paths.items()}
            output = StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(arguments), 0)
            result = json.loads(output.getvalue())
            self.assertEqual(result['selected_candidates'], ['synthetic_doc'])
            self.assertTrue(all(flag is False for flag in result['authority'].values()))
            self.assertEqual(before, {key: path.read_bytes() for key, path in paths.items()})
            for raw, error in (('{"kind":"images","kind":"document_pages"}', 'duplicate_json_key'),
                               ('{"untrusted":NaN}', 'nonfinite_json'),
                               ('{"untrusted":Infinity}', 'nonfinite_json'),
                               ('{"untrusted":1e999}', 'nonfinite_json')):
                with self.subTest(raw=raw):
                    paths['visual-input'].write_text(raw)
                    output = StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(main(arguments), 2)
                    result = json.loads(output.getvalue())
                    self.assertEqual(result['error'], error)
                    self.assertTrue(all(flag is False for flag in result['authority'].values()))


if __name__ == '__main__':
    unittest.main()
