"""Opt-in installed-package checks; scripted actions give no model-run credit.

The ordinary policy suite is stdlib-only. The received contract workflow runs
these checks with the hash-locked Python 3.12.16 executor dependencies installed.
"""
from copy import deepcopy
import importlib.metadata
import json
import os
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

    def execute_script(self, commands):
        from minisweagent.models.litellm_textbased_model import LitellmTextbasedModel

        messages, receipts = [], []
        commands = iter(commands)
        original = maintenance.run_agent

        def scripted(model, history):
            self.fixture.consumed()
            messages.append(deepcopy(history))
            command = next(commands)
            return {'role': 'assistant', 'content': 'scripted contract action',
                    'extra': {'actions': [{'command': command}], 'cost': 0.0}}

        def observed(**kwargs):
            receipt = original(**kwargs)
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
        self.assertEqual(len(receipts), 1)
        self.assertEqual(len(self.fixture.journal.store().read().events), 3)
        self.assertEqual(self.fixture.database().reservation()[0]['state'], 'conflict_finished')
        for flag in executor.execution.AUTHORITY_FLAGS:
            self.assertIs(result[flag], False)
        return result, receipts[0], messages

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
        self.assertTrue(receipt['submission_check_passed'])
        self.assertEqual(receipt['guardrail_block_count'], 0)
        self.assertEqual(len(messages), 3)
        self.assertIn('Task output contract is not satisfied', repr(messages[2]))

    def test_six_premature_submissions_finish_failed_without_seventh_query(self):
        result, receipt, messages = self.execute_script(
            ['echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT'] * 7)
        self.assertEqual((receipt['status'], receipt['steps_used']), ('LimitsExceeded', 6))
        self.assertEqual(receipt['submission_rejection_count'], 6)
        self.assertFalse(receipt['submission_check_passed'])
        self.assertEqual(len(messages), 6)
        self.assertEqual(result['status'], 'failed')
        self.assertFalse(result['receiving_callback_invoked'])
        self.assertEqual(list(self.fixture.candidate.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
