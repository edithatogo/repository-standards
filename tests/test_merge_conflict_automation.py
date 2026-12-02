"""Credential and event boundaries of the live orchestration, not PR code tests."""

import re
import unittest
from pathlib import Path

import yaml

from merge_conflict_controller import ControllerError
from merge_conflict_enroll import render


ROOT = Path(__file__).resolve().parents[1]


class AutomationTests(unittest.TestCase):
    def load(self, name):
        return yaml.load((ROOT / '.github/workflows' / name).read_text(), Loader=yaml.BaseLoader)

    def test_consumer_pin_binds_workflow_and_source_without_secrets_or_pr_checkout(self):
        content = render('a' * 40, 'main')
        workflow = yaml.load(content, Loader=yaml.BaseLoader)
        job = workflow['jobs']['reconcile']
        self.assertTrue(job['uses'].endswith('@' + job['with']['standards_revision']))
        self.assertEqual(workflow['permissions'], {'contents': 'read', 'pull-requests': 'read'})
        self.assertNotIn('secrets:', content)
        self.assertNotIn('checkout', content)
        self.assertEqual(workflow['on']['pull_request_target']['types'].count('closed'), 1)
        self.assertIn('push', workflow['on'])
        self.assertIn('schedule', workflow['on'])
        self.assertEqual(workflow['on']['workflow_run']['types'], ['requested', 'completed'])
        self.assertIn("!= 'Merge conflict reconciliation'", job['if'])

    def test_consumer_rejects_mutable_pin_and_yaml_branch_injection(self):
        for revision, branch in (('main', 'main'), ('a' * 40, "main']\npermissions: write-all")):
            with self.assertRaises(ControllerError):
                render(revision, branch)

    def test_reusable_source_checkout_is_central_and_token_is_read_only(self):
        workflow = self.load('reusable-merge-conflict-reconcile.yml')
        self.assertEqual(workflow['permissions'], {'contents': 'read', 'pull-requests': 'read'})
        steps = workflow['jobs']['reconcile']['steps']
        checkouts = [step for step in steps if step.get('uses', '').startswith('actions/checkout@')]
        self.assertEqual(len(checkouts), 1)
        self.assertEqual(checkouts[0]['with']['repository'], 'edithatogo/repository-standards')
        self.assertEqual(checkouts[0]['with']['ref'], '${{ inputs.standards_revision }}')
        self.assertEqual(checkouts[0]['with']['persist-credentials'], 'false')
        for step in steps:
            if 'uses' in step:
                self.assertRegex(step['uses'], r'@[0-9a-f]{40}$')
            self.assertNotIn('github.event.pull_request.head', str(step))
            self.assertNotIn('${{', step.get('run', ''))
            self.assertNotIn('secrets.', str(step))

    def test_public_queue_writer_only_runs_trusted_main_and_never_pr_context(self):
        workflow = self.load('estate-merge-conflicts.yml')
        self.assertEqual(set(workflow['on']), {'schedule', 'workflow_dispatch', 'push'})
        self.assertEqual(workflow['on']['push']['branches'], ['main'])
        self.assertIn("github.ref == 'refs/heads/main'", workflow['jobs']['public-estate']['if'])
        self.assertEqual(workflow['permissions'], {'contents': 'write', 'pull-requests': 'read'})
        text = (ROOT / '.github/workflows/estate-merge-conflicts.yml').read_text()
        self.assertIn('--public-owner edithatogo', text)
        self.assertNotIn('secrets.', text)
        self.assertNotIn('head.ref', text)
        self.assertNotIn('pull_request_target', text)


if __name__ == '__main__':
    unittest.main()
