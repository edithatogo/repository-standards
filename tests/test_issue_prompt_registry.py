"""Prompt identities and logical rendering; no native calls or result scoring."""

import copy
import hashlib
import json
import os
from pathlib import Path
import unittest

import issue_prompt_panels as historical
import issue_prompt_registry as prompts


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'profiles/issue-prompt-registry-v2.json'


def request():
    return {'model': 'authored-test-model',
            'state': json.dumps({'title': 'Document export defaults',
                                 'body': 'The export guide omits the current table default. State it in the guide.',
                                 'candidates': [{'title': 'Explain current export defaults',
                                                 'body': 'State the table default in the export guide.'}]}),
            'questions': {'category': {'type': 'choice', 'instructions': 'Classify substantive issue intent.',
                                       'criteria': dict(historical.CATEGORIES)},
                          **{'complete_' + key: {'type': 'noul', 'instructions': text}
                             for key, text in historical.COMPLETENESS.items()},
                          'duplicate_0': {'type': 'noul', 'instructions': 'Does this candidate duplicate the issue?'}}}


class PromptRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = prompts.load_registry(MANIFEST)
        # Deliberate whitespace: P00 must preserve bytes, not reserialize JSON.
        self.raw = json.dumps(request(), ensure_ascii=False, indent=2).encode()

    def render(self, panel, **kwargs):
        return prompts.render_variant(self.registry, panel, self.raw, **kwargs)

    def test_manifest_has_all_requested_panels_and_immutable_versions(self):
        self.assertEqual(set(self.registry['variants']), {f'P{i:02}' for i in range(16)})
        for key, variant in self.registry['variants'].items():
            with self.subTest(panel=key):
                self.assertEqual(variant['id'], 'maintenance-prompts-v2/' + key)
                self.assertEqual(variant['version'], '2.0.0')
                self.assertEqual(variant['sha256'], prompts.variant_digest(self.registry, key))
                self.assertTrue(variant['hypothesis'])
                self.assertTrue(variant['provenance'])
                self.assertEqual(variant['qualification_status'], 'unqualified')
        self.assertFalse(self.registry['execution_enabled'])

    def test_semantic_closure_changes_invalidate_identity(self):
        for section, key, field in [('tasks', 'triage', 'definition'),
                                    ('wording', 'definitions', 'bug'),
                                    ('renderers', 'liquid_native', 'score_kind'),
                                    ('policies', 'historical_triage', 'source_sha256'),
                                    ('calibrations', 'none', 'description')]:
            changed = copy.deepcopy(self.registry)
            changed[section][key][field] = 'changed'
            with self.subTest(section=section), self.assertRaises(prompts.PromptRegistryError):
                prompts.validate_registry(changed)

    def test_evidence_status_does_not_redefine_prompt_bytes_or_digest(self):
        changed = copy.deepcopy(self.registry)
        changed['variants']['P01']['evidence'].append({'kind': 'offline_test', 'reference': 'authored-test'})
        self.assertEqual(prompts.variant_digest(changed, 'P01'), self.registry['variants']['P01']['sha256'])
        prompts.validate_registry(changed)

    def test_historical_identifiers_keep_their_original_meanings(self):
        mapping = self.registry['variants']
        self.assertEqual(mapping['P02']['historical_panels'], ['P07'])
        self.assertEqual(mapping['P07']['historical_panels'], ['P08'])
        self.assertEqual(mapping['P12']['historical_panels'], ['P09'])
        self.assertEqual(mapping['P08']['historical_panels'], ['R00', 'R01', 'R02', 'R03'])
        self.assertEqual(hashlib.sha256((ROOT / 'scripts/issue_prompt_panels.py').read_bytes()).hexdigest(),
                         self.registry['historical_source']['compiler_sha256'])

    def test_p00_preserves_exact_input_and_never_authenticates_an_arbitrary_case(self):
        result = self.render('P00')
        self.assertEqual(result['rows'][0]['logical_input_utf8'].encode(), self.raw)
        self.assertEqual(result['source_request_sha256'], hashlib.sha256(self.raw).hexdigest())
        self.assertFalse(result['historical_request_match'])
        self.assertFalse(result['model_executed'])
        self.assertFalse(result['execution_authorized'])
        self.assertFalse(result['promotion_authorized'])
        self.assertIsNone(result['rows'][0]['input_tokens'])

    @unittest.skipUnless(os.environ.get('PROMPT_PANEL_COLLECTION'), 'exact original collection required')
    def test_every_historical_p00_request_is_byte_identical(self):
        raw = Path(os.environ['PROMPT_PANEL_COLLECTION']).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), historical.COLLECTION_SHA256)
        for source in json.loads(raw)['requests'].values():
            result = prompts.render_variant(self.registry, 'P00', source['request_utf8'].encode())
            self.assertTrue(result['historical_request_match'])
            self.assertEqual(result['rows'][0]['logical_input_sha256'], source['request_sha256'])

    def test_instruction_definition_ablation_matches_received_compiler(self):
        original = request()
        for condition, identifier in [('instructions', 'P01'), ('definitions', 'P02')]:
            old = next(changed for panel, _, changed in historical.variants(original) if panel == identifier)
            result = self.render('P01', condition=condition)
            self.assertEqual(json.loads(result['rows'][0]['logical_input_utf8']), old)
        combined = json.loads(self.render('P01', condition='combined')['rows'][0]['logical_input_utf8'])
        self.assertEqual(combined['questions']['category']['instructions'], historical.CATEGORY_QUESTION)
        self.assertEqual(combined['questions']['category']['criteria'], historical.CATEGORIES)

    def test_applicability_retains_a_real_indeterminate_path(self):
        result = self.render('P02')
        questions = json.loads(result['rows'][0]['logical_input_utf8'])['questions']
        self.assertEqual(set(questions), {'category_applicable', 'category'})
        self.assertNotIn('unknown', questions['category']['criteria'])
        self.assertEqual(result['abstention_contract'], 'separate_applicability_with_unqualified_policy')
        self.assertFalse(result['policy_applied'])

    def test_completeness_components_ask_about_present_evidence_only(self):
        result = self.render('P03', condition='components')
        questions = json.loads(result['rows'][0]['logical_input_utf8'])['questions']
        self.assertNotIn('complete_bug', questions)
        self.assertEqual(len([key for key in questions if key.startswith('evidence_bug_')]), 5)
        for key, question in questions.items():
            if key.startswith('evidence_'):
                self.assertEqual(question['type'], 'noul')
                self.assertIn('explicitly present', question['instructions'])
                self.assertIn('implementation', question['instructions'])

    def test_completeness_experiments_reject_absent_applicable_questions(self):
        source = request()
        source['questions'] = {'category': source['questions']['category']}
        raw = json.dumps(source).encode()
        for panel, condition in (('P03', 'holistic'), ('P03', 'components'), ('P13', 'present_absent')):
            with self.subTest(panel=panel, condition=condition), self.assertRaisesRegex(
                    prompts.PromptRegistryError, 'completeness_questions_missing'):
                prompts.render_variant(self.registry, panel, raw, condition=condition)

    def test_completeness_experiments_reject_a_different_native_primitive(self):
        source = request()
        source['questions']['complete_bug'] = {'type': 'choice', 'instructions': 'Choose a label.',
                                                'criteria': {'complete': 'Complete', 'incomplete': 'Incomplete'}}
        raw = json.dumps(source).encode()
        for panel, condition in (('P03', 'holistic'), ('P03', 'components'), ('P13', 'present_absent'),
                                 ('P15', 'full_rubric'), ('P15', 'concise_rubric')):
            with self.subTest(panel=panel, condition=condition), self.assertRaisesRegex(
                    prompts.PromptRegistryError, 'completeness_primitive'):
                prompts.render_variant(self.registry, panel, raw, condition=condition)

    def test_completeness_only_changes_known_applicable_questions(self):
        source = request()
        source['questions'] = {'complete_documentation': source['questions']['complete_documentation'],
                               'complete_custom': {'type': 'noul', 'instructions': 'Unrelated custom task.'}}
        raw = json.dumps(source).encode()
        for panel, condition in (('P03', 'holistic'), ('P13', 'present_absent')):
            result = prompts.render_variant(self.registry, panel, raw, condition=condition)
            questions = json.loads(result['rows'][0]['logical_input_utf8'])['questions']
            self.assertNotEqual(questions['complete_documentation']['instructions'],
                                source['questions']['complete_custom']['instructions'])
            self.assertEqual(questions['complete_custom'], source['questions']['complete_custom'])

    def test_plain_and_structured_state_preserve_current_issue_and_candidates(self):
        old = json.loads(request()['state'])
        for condition in ('compact_json', 'pretty_json', 'plain_text'):
            state = json.loads(self.render('P04', condition=condition)['rows'][0]['logical_input_utf8'])['state']
            self.assertIn(old['title'], state)
            self.assertIn(old['candidates'][0]['title'], state)
        plain = json.loads(self.render('P04', condition='plain_text')['rows'][0]['logical_input_utf8'])['state']
        self.assertTrue(plain.startswith('Current issue title:\n'))

    def test_seeded_order_is_deterministic_and_retains_every_option_description(self):
        first = self.render('P05', seed=20261230)
        self.assertEqual(first, self.render('P05', seed=20261230))
        second = self.render('P05', seed=20261231)
        a = json.loads(first['rows'][0]['logical_input_utf8'])['questions']['category']['criteria']
        b = json.loads(second['rows'][0]['logical_input_utf8'])['questions']['category']['criteria']
        self.assertEqual(a, request()['questions']['category']['criteria'])
        self.assertNotEqual(list(a), list(b))
        self.assertNotEqual(first['rows'][0]['logical_input_sha256'], second['rows'][0]['logical_input_sha256'])

    def test_isolation_and_candidate_context_use_matched_questions(self):
        bundled = self.render('P06', condition='bundled')['rows']
        isolated = self.render('P06', condition='isolated')['rows']
        self.assertEqual(len(bundled), 1)
        self.assertEqual(len(isolated), len(request()['questions']))
        for with_context, without in zip(self.render('P12', condition='with_candidates')['rows'],
                                          self.render('P12', condition='current_only')['rows'], strict=True):
            old = json.loads(with_context['logical_input_utf8'])
            new = json.loads(without['logical_input_utf8'])
            self.assertEqual(old['questions'], new['questions'])
            name = next(iter(old['questions']))
            self.assertEqual(json.loads(new['state'])['candidates'],
                             json.loads(old['state'])['candidates'] if name.startswith('duplicate_') else [])

    def test_reranker_body_reuses_existing_instruction_without_probability_claim(self):
        result = self.render('P08', model_family='qwen3_reranker', condition='R02')
        self.assertEqual(len(result['rows']), 1)
        self.assertIn(historical.RERANKER['R02'], result['rows'][0]['logical_input_utf8'])
        self.assertEqual(result['score_kind'], 'yes_minus_no_logit_margin')
        self.assertFalse(result['native_tokens_verified'])
        with self.assertRaisesRegex(prompts.PromptRegistryError, 'model_family_incompatible'):
            self.render('P08', model_family='liquid_decision')

    def test_generative_output_has_discrete_null_contract_and_no_probability_metric(self):
        result = self.render('P01', model_family='generative_classifier')
        self.assertEqual(result['score_kind'], 'discrete_or_null_no_native_probability')
        self.assertIn(historical.GENERATIVE['G01'], result['rows'][0]['logical_input_utf8'])
        self.assertFalse(self.render('P00', model_family='generative_classifier')['historical_wire_reproduced'])
        for family in ('jev_decision', 'nemotron_decision'):
            with self.assertRaisesRegex(prompts.PromptRegistryError, 'renderer_not_qualified'):
                self.render('P01', model_family=family)

    def test_new_evidence_paraphrase_and_length_variants_are_actual_logical_changes(self):
        evidence = self.render('P13')['rows'][0]['logical_input_utf8']
        self.assertIn('absent', evidence)
        paraphrase = self.render('P14', condition='instruction_paraphrase')['rows'][0]['logical_input_utf8']
        self.assertNotEqual(json.loads(paraphrase)['questions']['category']['instructions'],
                            request()['questions']['category']['instructions'])
        full = self.render('P15', condition='full_rubric')['rows'][0]
        short = self.render('P15', condition='concise_rubric')['rows'][0]
        self.assertLess(short['input_bytes'], full['input_bytes'])
        self.assertIsNone(short['input_tokens'])

    def test_unsupported_experiments_cannot_silently_render_a_baseline(self):
        for panel in ('P07', 'P09', 'P10', 'P11'):
            with self.subTest(panel=panel), self.assertRaisesRegex(prompts.PromptRegistryError, 'panel_deferred'):
                self.render(panel)
        with self.assertRaisesRegex(prompts.PromptRegistryError, 'condition_unknown'):
            self.render('P01', condition='not-implemented')

    def test_invalid_or_oversized_input_fails_before_rendering(self):
        for raw in (b'{}', b'{"model":"x","model":"y"}', b'\xff', b' ' * 65537):
            with self.subTest(raw=raw[:30]), self.assertRaises(prompts.PromptRegistryError):
                prompts.render_variant(self.registry, 'P00', raw)
        with self.assertRaises(prompts.PromptRegistryError):
            self.render('P05', seed=True)

    def test_authority_and_unknown_manifest_fields_are_rejected(self):
        changed = copy.deepcopy(self.registry)
        changed['execution_enabled'] = True
        with self.assertRaisesRegex(prompts.PromptRegistryError, 'registry_authority'):
            prompts.validate_registry(changed)
        changed = copy.deepcopy(self.registry)
        changed['variants']['P01']['undeclared'] = True
        with self.assertRaisesRegex(prompts.PromptRegistryError, 'variant_fields'):
            prompts.validate_registry(changed)

    def test_malformed_selector_and_manifest_lists_have_bounded_errors(self):
        for kwargs in ({'panel': []}, {'panel': 'P01', 'condition': []},
                       {'panel': 'P01', 'model_family': []}):
            with self.subTest(kwargs=kwargs), self.assertRaises(prompts.PromptRegistryError):
                prompts.render_variant(self.registry, source_request_utf8=self.raw, **kwargs)
        for value in ([{}], [None], ['instructions', 'instructions']):
            changed = copy.deepcopy(self.registry)
            changed['variants']['P01']['conditions'] = value
            with self.subTest(value=value), self.assertRaises(prompts.PromptRegistryError):
                prompts.validate_registry(changed)


if __name__ == '__main__':
    unittest.main()
