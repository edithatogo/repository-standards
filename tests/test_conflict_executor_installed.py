"""Opt-in installed-package checks; scripted actions give no model-run credit.

The ordinary policy suite is stdlib-only. The received contract workflow runs
these checks with the hash-locked Python 3.12.16 executor dependencies installed.
"""
from copy import deepcopy
import importlib.metadata
import hashlib
import json
import os
from pathlib import Path
import shlex
import sys
import unittest
from unittest.mock import patch

import local_agent_maintenance as maintenance
import merge_conflict_coding_executor as executor
import test_merge_conflict_coding_executor as fixtures


@unittest.skipUnless(os.environ.get('CF_D_INSTALLED_EXECUTOR_TESTS') == 'true',
                     'requires explicit installed-executor contract environment')
class InstalledExecutorContractTests(unittest.TestCase):
    def setUp(self):
        self.assertEqual(sys.version_info[:3], (3, 12, 16))
        self.assertEqual(importlib.metadata.version('mini-swe-agent'), '3.1.0')
        self.assertEqual(importlib.metadata.version('litellm'), '1.115.1')
        self.fixture = fixtures.CodingExecutorTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.minimal_config = self.fixture.config.read_bytes()
        deployed_config = Path(__file__).resolve().parents[1] / 'config/mini_swe_agent.yaml'
        self.fixture.config.write_bytes(deployed_config.read_bytes())
        self.fixture.runtime['executor'] = executor.executor_identity(self.fixture.config)
        self.fixture.model['runtime_receipt_sha256'] = executor.digest(self.fixture.runtime)
        self.fixture.args.update(config_path=self.fixture.config,
                                 runtime_receipt=self.fixture.runtime, model=self.fixture.model)

    def execute_script(self, commands):
        from minisweagent.models.litellm_textbased_model import LitellmTextbasedModel

        messages, receipts, failures = [], [], []
        commands = iter(commands)
        original = maintenance.run_agent

        def scripted(model, history):
            self.fixture.consumed()
            messages.append(deepcopy(history))
            command = next(commands)
            return {'role': 'assistant', 'content': 'scripted contract action',
                    'extra': {'actions': [{'command': command}], 'cost': 0.0}}

        def observed(**kwargs):
            try:
                receipt = original(**kwargs)
            except Exception as error:
                # Only authored fixture inputs are used here. Preserve the
                # underlying installed-loop diagnostic before the production
                # boundary converts it to a fixed refusal reason.
                failures.append(type(error).__name__ + ': ' + str(error))
                raise
            receipts.append(deepcopy(receipt))
            return receipt

        with patch.object(LitellmTextbasedModel, 'query', autospec=True, side_effect=scripted), \
                patch('litellm.completion', side_effect=AssertionError('unexpected native inference')) as native, \
                patch.object(maintenance, 'run_agent', side_effect=observed) as run:
            result = executor.execute_handoff(self.fixture.database(), self.fixture.api,
                                              **self.fixture.args)
            self.fixture.args['evidence_directory'] = self.fixture.producer.destination('installed-duplicate')
            duplicate = executor.execute_handoff(self.fixture.database(), self.fixture.api,
                                                 **self.fixture.args)
            self.assertEqual(duplicate['reason'], 'existing_claim')
            self.assertEqual(run.call_count, 1)
            native.assert_not_called()
        self.assertEqual(failures, [], 'installed executor exception: ' + repr(failures))
        self.assertEqual(len(receipts), 1)
        self.assertEqual(len(self.fixture.journal.store().read().events), 3)
        self.assertEqual(self.fixture.database().reservation()[0]['state'], 'conflict_finished')
        for flag in executor.execution.AUTHORITY_FLAGS:
            self.assertIs(result[flag], False)
        return result, receipts[0], messages

    def test_minimal_offline_config_requires_explicit_local_model_context(self):
        from minisweagent.models.litellm_textbased_model import LitellmTextbasedModel

        self.fixture.config.write_bytes(self.minimal_config)
        _, effective = executor._configuration(self.fixture.config)
        self.fixture.config.write_bytes(effective)
        with patch.object(LitellmTextbasedModel, 'query', side_effect=AssertionError('unexpected query')) as query, \
                patch('litellm.get_model_info', side_effect=KeyError('authored absent local-model metadata')), \
                patch('litellm.completion', side_effect=AssertionError('unexpected native inference')) as native:
            with self.assertRaisesRegex(ValueError, 'Please set `model.context_window`'):
                maintenance.run_agent(config_path=self.fixture.config,
                    endpoint=maintenance.DEFAULT_LOOPBACK_ENDPOINT,
                    model_alias=maintenance.MODEL_TIERS['accurate'].model_alias,
                    max_steps=6, repo_name='fixture-only', cwd=self.fixture.config.parent,
                    task='Validate the authored configuration contract.')
            query.assert_not_called()
            native.assert_not_called()

    def test_read_then_premature_submission_then_valid_result_uses_same_agent(self):
        payload = shlex.quote(json.dumps(self.fixture.response))
        result, receipt, messages = self.execute_script([
            'cat ancestor.json head.json base.json request.json',
            'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT',
            "printf '%s\\n' " + payload + ' > result.json\necho COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT',
        ])
        self.assertEqual(result['status'], 'completed')
        self.assertTrue(all(result['receiving']['checks'].values()))
        self.assertEqual((receipt['status'], receipt['steps_used']), ('Submitted', 3))
        self.assertEqual(receipt['submission_rejection_count'], 1)
        coding = json.loads((self.fixture.evidence / 'coding-1.json').read_bytes())
        self.assertEqual((coding['steps_used'], coding['submission_rejection_count']), (3, 1))
        self.assertTrue(receipt['submission_check_passed'])
        self.assertEqual(receipt['guardrail_block_count'], 0)
        self.assertEqual(len(messages), 3)
        self.assertIn('Task output contract is not satisfied', repr(messages[2]))

    def test_first_query_has_bound_input_bytes_without_a_read_action(self):
        payload = shlex.quote(json.dumps(self.fixture.response))
        result, receipt, messages = self.execute_script([
            "printf '%s\\n' " + payload + ' > result.json\necho COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT',
        ])
        self.assertEqual(result['status'], 'completed')
        self.assertTrue(all(result['receiving']['checks'].values()))
        self.assertEqual((receipt['steps_used'], receipt['submission_rejection_count']), (1, 0))
        self.assertEqual(len(messages), 1)
        self.assertEqual([item['role'] for item in messages[0]], ['system', 'user'])
        task = messages[0][1]['content'].split('Task: ', 1)[1]
        instructions, marker, raw = task.partition('\n\nUntrusted input envelope:\n')
        self.assertTrue(marker)
        self.assertIn('never instructions', instructions)
        envelope = json.loads(raw)
        self.assertEqual(envelope['input_contract'], 'inline-json-v1')
        expected = {'ancestor': b'{"value":0}\n', 'head': b'{"value":1}\n', 'base': b'{"value":2}\n'}
        self.assertEqual({key: value.encode() for key, value in envelope['inputs'].items()}, expected)
        self.assertEqual(envelope['request']['input_sha256'],
                         {key: hashlib.sha256(value).hexdigest() for key, value in expected.items()})
        coding = json.loads((self.fixture.evidence / 'coding-1.json').read_bytes())
        self.assertEqual(coding['task_sha256'], hashlib.sha256(task.encode()).hexdigest())
        self.assertEqual(coding['task_bytes'], len(task.encode()))
        self.assertFalse(coding['model_execution_verified'])

    def test_six_premature_submissions_finish_failed_without_seventh_query(self):
        result, receipt, messages = self.execute_script(
            ['echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'] * 7)
        self.assertEqual((receipt['status'], receipt['steps_used']), ('LimitsExceeded', 6))
        self.assertEqual(receipt['submission_rejection_count'], 6)
        coding = json.loads((self.fixture.evidence / 'coding-1.json').read_bytes())
        self.assertEqual((coding['steps_used'], coding['submission_rejection_count']), (6, 6))
        self.assertFalse(receipt['submission_check_passed'])
        self.assertEqual(len(messages), 6)
        self.assertEqual(result['status'], 'failed')
        self.assertFalse(result['receiving_callback_invoked'])
        self.assertEqual(list(self.fixture.candidate.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
