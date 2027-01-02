"""Static proposal-contract checks; not runtime admission or GitHub authority."""
import copy
import json
from pathlib import Path
import unittest

import fastjsonschema

from _schema_validation import compile_schema

ROOT = Path(__file__).resolve().parents[1]


class LocalAIReviewContractTests(unittest.TestCase):
    def setUp(self):
        self.policy = json.loads((ROOT / 'profiles/local-ai-pr-review.json').read_text())
        schema = json.loads((ROOT / 'schemas/local-ai-pr-review.schema.json').read_text())
        self.schema = schema
        self.validate = compile_schema(schema)
        self.finding = {
            'severity': 'high', 'path': 'src/example.py', 'start_line': 12,
            'end_line': 12, 'impact': 'Missing bounds check',
            'evidence': 'A negative count reaches the allocation',
            'expected_text': 'allocate(count)',
            'replacement_text': 'allocate(max(0, count))',
        }
        self.response = {'schema_version': 1, 'role': 'security',
                         'status': 'reviewed', 'findings': [self.finding]}

    def test_valid_proposal_and_abstention(self):
        self.assertEqual(self.validate(copy.deepcopy(self.response)), self.response)
        self.validate(dict(self.response, status='abstain', findings=[]))

    def test_reject_bad_finding_shape(self):
        for change in ({'severity': 'style'}, {'start_line': 0}, {'path': 'x\n.py'},
                       {'path': 'C:\\x.py'}, {'shell': 'echo unsafe'},
                       {'expected_text': ''}, {'end_line': '12'}):
            with self.subTest(change=change):
                bad = dict(self.response, findings=[dict(self.finding, **change)])
                with self.assertRaises(fastjsonschema.JsonSchemaException):
                    self.validate(bad)

    def test_reject_authority_spam_and_unrecognised_roles(self):
        for change in ({'write_authorized': True}, {'role': 'approver'},
                       {'findings': [self.finding] * 4}, {'status': 'abstain'}):
            with self.subTest(change=change):
                with self.assertRaises(fastjsonschema.JsonSchemaException):
                    self.validate(dict(self.response, **change))

    def test_other_task_contracts(self):
        def validator(name):
            return compile_schema({
                '$schema': self.schema['$schema'],
                '$ref': '#/definitions/' + name,
                'definitions': self.schema['definitions'],
            })
        triage = validator('triage')
        scored = {'schema_version': 1, 'status': 'scored', 'complexity': 2,
                  'reason': 'Crosses a branch', 'evidence_ids': ['hunk-1']}
        triage(scored)
        triage(dict(scored, status='abstain', complexity=None, evidence_ids=[]))
        with self.assertRaises(fastjsonschema.JsonSchemaException):
            triage(dict(scored, complexity=5))
        with self.assertRaises(fastjsonschema.JsonSchemaException):
            triage(dict(scored, evidence_ids=[]))
        with self.assertRaises(fastjsonschema.JsonSchemaException):
            triage(dict(scored, status='abstain'))
        summary = validator('summary')
        summary({'schema_version': 1, 'claims': [{'section': 'checks',
                 'statement': 'Unit check reported success', 'evidence_ids': ['check-1']}]})
        with self.assertRaises(fastjsonschema.JsonSchemaException):
            summary({'schema_version': 1, 'claims': [{'section': 'checks',
                     'statement': 'All tests passed', 'evidence_ids': []}]})
        tool = validator('tool_request')
        tool({'operation': 'run_declared_check', 'check_id': 'unit'})
        tool({'operation': 'read_range', 'path': 'src/example.py',
              'start_line': 12, 'end_line': 13})
        for request in ({'operation': 'shell', 'command': 'true'},
                        {'operation': 'run_declared_check', 'check_id': 'unit', 'command': 'true'}):
            with self.assertRaises(fastjsonschema.JsonSchemaException):
                tool(request)

    def test_policy_has_no_activation_or_cloud_route(self):
        self.assertEqual(self.policy['mode'], 'shadow_only')
        for key in ('inference_authorized', 'write_authorized', 'automerge_authorized'):
            self.assertIs(self.policy[key], False)
        self.assertEqual(self.policy['inference']['cloud_api_calls_allowed'], 0)
        self.assertEqual(self.policy['inference']['max_calls_per_conflict_residual'], 1)
        self.assertIs(self.policy['triage']['model_can_reduce_static_risk'], False)
        self.assertEqual(self.policy['triage']['owner_audit']['sample_probability_percent'], 10)
        self.assertEqual(self.policy['review']['max_inline_comments_per_pr_lifetime'], 5)
        self.assertTrue(self.policy['build_free_scanning']['existing_gates_unchanged'])

    def test_tasks_reuse_canonical_admission_roles(self):
        registry = json.loads((ROOT / 'registry/model-roles.json').read_text())
        self.assertLessEqual(set(self.policy['tasks'].values()), set(registry['roles']))


if __name__ == '__main__':
    unittest.main()
