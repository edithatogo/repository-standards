"""Regression contracts for the independently tracked code-scanning alerts."""
from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]


class ManagedRemediationCredentialTests(unittest.TestCase):
    def test_plan_never_mints_an_installation_wide_app_token(self):
        text = (ROOT / '.github/workflows/managed-remediation.yml').read_text()
        self.assertNotIn('actions/create-github-app-token@', text)
        self.assertNotIn('ESTATE_AUTOMATION_APP_PRIVATE_KEY', text)
        self.assertNotIn('zizmor: ignore', text)

    def test_plan_uses_only_the_existing_explicit_audit_credential(self):
        workflow = yaml.safe_load(
            (ROOT / '.github/workflows/managed-remediation.yml').read_text())
        job = workflow['jobs']['plan']
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        self.assertEqual(job['if'], "github.ref == 'refs/heads/main'")
        self.assertNotIn('env', job)
        audit = next(step for step in job['steps']
                     if step.get('name') == 'Audit current estate')
        self.assertEqual(audit['env'], {
            'ESTATE_AUDIT_TOKEN': '${{ secrets.ESTATE_AUDIT_TOKEN }}'})
        self.assertNotIn('--issue-number', audit['run'])
        self.assertNotIn('--issue-repository', audit['run'])


if __name__ == '__main__':
    unittest.main()
