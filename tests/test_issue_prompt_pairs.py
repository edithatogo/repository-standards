"""Paired logical inputs only; no labels, observations or model calls."""

import json
import unittest
from unittest.mock import patch

import issue_prompt_pairs as example
from issue_prompt_panels import CATEGORIES, CATEGORY_QUESTION, RERANKER, sha, wire
import issue_triage
import issue_triage_rerank
from systemone_issue_benchmark import build_cohort
from test_issue_triage import response


class PromptPairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = example.render_pairs()
        cls.families = json.loads(example.INPUTS.read_bytes())['families']

    def test_frozen_inputs_and_logical_pairs(self):
        self.assertEqual(sha(wire(self.pairs).encode()),
                         '8210e9349b4bd57d5d969ed6b50d42ba6bff2f9de5a0d44ae88a169f959d0368')
        with patch.object(example, 'INPUTS_SHA256', '0' * 64), self.assertRaisesRegex(
                ValueError, 'development_fixture_identity'):
            example.render_pairs()

    def test_one_intent_question_only_candidate_context_changes(self):
        for family, pair in zip(self.families, self.pairs, strict=True):
            self.assertEqual(pair['family_id'], family['family_id'])
            control = json.loads(pair['intent']['with_candidates'])
            isolated = json.loads(pair['intent']['current_only'])
            documents = [{k: c[k] for k in ('title', 'body')} for c in family['candidates']]
            self.assertEqual(control['state'], wire({**family['query'], 'candidates': documents}))
            self.assertEqual(control['questions'], {'category': {
                'type': 'choice', 'instructions': CATEGORY_QUESTION, 'criteria': CATEGORIES}})
            self.assertIn('unknown', control['questions']['category']['criteria'])
            self.assertEqual(isolated, {**control, 'state': wire({**family['query'], 'candidates': []})})

    def test_fixed_candidate_ids_order_and_evidence_in_both_arms(self):
        for family, pair in zip(self.families, self.pairs, strict=True):
            for candidate, row in zip(family['candidates'], pair['ranking'], strict=True):
                self.assertEqual(row['candidate_id'], candidate['candidate_id'])
                instruction, query, document = row['R03'].splitlines()
                self.assertEqual(instruction, '<Instruct>: ' + RERANKER['R03'])
                self.assertEqual(json.loads(query.removeprefix('<Query>: ')), family['query'])
                self.assertEqual(json.loads(document.removeprefix('<Document>: ')),
                                 {k: candidate[k] for k in ('title', 'body')})
                self.assertEqual(row['local_word_overlap'].splitlines(),
                                 ['<Instruct>: ' + example.WORD_OVERLAP, query, document])

    def test_lexical_controls_use_the_same_pool_without_scoring_no_matches(self):
        results = example.lexical_controls()
        self.assertEqual(set(results), {'title', 'title_body'})
        for key, hits in [('title', 6), ('title_body', 11)]:
            row = results[key]
            self.assertEqual(row['no_match'], 4)
            self.assertEqual(row['top_tied'], int(key == 'title'))
            self.assertEqual(row['metrics']['rank_one']['observed'], 12)
            self.assertEqual(row['metrics']['rank_one']['observed_mean'], hits / 12)
            self.assertEqual(set(row['metrics']), {'rank_one', 'mrr', 'ndcg'})

    def test_native_controls_and_abstention_never_trigger_ranking(self):
        cases = build_cohort()['cases']
        for key in example.CONTROLS:
            prepared = issue_triage.prepare(cases[key]['snapshot'])
            self.assertEqual(prepared['max_fixture_requests'], 0)
            self.assertNotIn('request', prepared)
        state = cases['semantic_duplicate']['snapshot']
        unknown = response(issue_triage.prepare(state), category='unknown')
        result = issue_triage_rerank.prepare(state, state, unknown)
        self.assertEqual(result['decision']['reason'], 'uncertain_or_sensitive_category')
        self.assertEqual(result['disposition'], 'not_applicable')
        self.assertEqual(result['model_calls'], 0)
        self.assertNotIn('request', result)


if __name__ == '__main__':
    unittest.main()
