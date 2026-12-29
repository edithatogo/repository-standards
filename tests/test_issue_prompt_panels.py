"""Offline prompt-panel invariants; no model, transport or live issue data."""
import json
from pathlib import Path
import unittest
import os

import issue_prompt_panels as panels


class PromptPanelTests(unittest.TestCase):
    def test_scope_and_role_contracts(self):
        design = panels.design()
        self.assertFalse(design['execution_enabled'])
        self.assertFalse(design['policy_changes_authorized'])
        self.assertTrue({'decision', 'embedding', 'reranking', 'nli', 'coding', 'language',
                         'reasoning', 'graph', 'world', 'vision', 'verification', 'ci_diagnosis',
                         'privacy_detection', 'security_review', 'document_parsing',
                         'visual_embedding', 'speculative_drafter', 'clinical', 'audio'} <= set(design['roles']))
        self.assertEqual(len(design['reranker_instructions']), 4)

    def test_unrecognized_collection_refused(self):
        with self.assertRaisesRegex(ValueError, 'frozen_collection_identity'):
            panels.compile_collection(b'{}')

    def test_rotations_balance_all_category_positions(self):
        criteria = dict.fromkeys(panels.CATEGORIES, 'description')
        orders = [list(panels.rotate(criteria, i)) for i in range(len(criteria))]
        for pos in range(len(criteria)):
            self.assertEqual({order[pos] for order in orders}, set(criteria))
        self.assertEqual(orders[0], list(criteria))

    def test_generative_adapter_has_discrete_answers_not_invented_confidence(self):
        request = {'model': 'synthetic', 'state': '{"title":"An ordinary question"}',
                   'questions': {'a': {'type': 'choice', 'instructions': 'Select category',
                                       'criteria': {'x': 'X', 'y': 'Y'}},
                                 'b': {'type': 'noul', 'instructions': 'Is it clear?'},
                                 'c': {'type': 'score', 'instructions': 'Rate clarity',
                                       'criteria': ['low', 'high']}}}
        result = panels.generative(request, 'G01')
        self.assertEqual(result['answer_domains'], {'a': ['x', 'y'], 'b': [False, True], 'c': [0, 1]})
        self.assertFalse(result['probability_comparable'])
        self.assertIn(request['state'], result['prompt'])
        self.assertFalse(result['execution_enabled'])

    @unittest.skipUnless(os.environ.get('PROMPT_PANEL_COLLECTION'), 'exact historical collection needed')
    def test_frozen_collection_and_all_compiled_arms(self):
        raw = Path(os.environ['PROMPT_PANEL_COLLECTION']).read_bytes()
        result = panels.compile_collection(raw)
        collection = json.loads(raw)
        arms = result['native_arms']
        self.assertEqual(len(arms['P00']['rows']), 10)
        self.assertEqual(arms['P00']['planned_answers'], 111)
        self.assertEqual(set(result['excluded_controls']), set(collection['controls']))
        for row in arms['P00']['rows']:
            self.assertEqual(row['request_utf8'], collection['requests'][row['case_id']]['request_utf8'])
            self.assertEqual(row['request_sha256'], collection['requests'][row['case_id']]['request_sha256'])
        for arm in arms.values():
            self.assertFalse(arm['execution_enabled'])
            self.assertEqual({row['case_id'] for row in arm['rows']}, set(collection['requests']))
            self.assertEqual(len({row['unit_id'] for row in arm['rows']}), len(arm['rows']))
            for row in arm['rows']:
                self.assertEqual(panels.sha(row['request_utf8'].encode()), row['request_sha256'])
        self.assertEqual(arms['P06']['planned_requests'], 111)
        self.assertEqual(arms['P06']['planned_answers'], 111)
        self.assertEqual(arms['P07']['planned_answers'], 20)
        self.assertEqual(arms['P09']['planned_requests'], 111)
        for a, b in zip(arms['P06']['rows'], arms['P09']['rows'], strict=True):
            self.assertEqual(a['unit_id'], b['unit_id'])
            old, new = json.loads(a['request_utf8']), json.loads(b['request_utf8'])
            self.assertEqual(old['questions'], new['questions'])
            name = next(iter(old['questions']))
            if name.startswith('duplicate_') or not json.loads(old['state'])['candidates']:
                self.assertEqual(old['state'], new['state'])
            else:
                self.assertEqual(json.loads(new['state'])['candidates'], [])
        for rows in result['generative_arms'].values():
            self.assertEqual(len(rows), sum(a['planned_requests'] for a in arms.values()))
            self.assertEqual({(r['native_panel'], r['unit_id'], r['native_request_sha256']) for r in rows},
                             {(panel, row['unit_id'], row['request_sha256'])
                              for panel, arm in arms.items() for row in arm['rows']})
        shadow = result['reranker_shadow']
        self.assertFalse(shadow['execution_enabled'])
        self.assertFalse(shadow['conditional_eligibility_changed'])
        self.assertEqual(shadow['unique_candidate_pairs'], 1)
        self.assertEqual(len(shadow['rows']), 4)
        self.assertEqual({r['panel'] for r in shadow['rows']}, set(panels.RERANKER))
        self.assertEqual(result, panels.compile_collection(raw))
        self.assertFalse(result['held_out_evaluation'])
        self.assertEqual(result['model_calls'], 0)
        self.assertFalse(result['reranker_eligibility_changed'])


if __name__ == '__main__':
    unittest.main()
