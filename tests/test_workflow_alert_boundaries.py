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
        self.assertEqual(
            job['if'],
            "github.ref == 'refs/heads/main' && inputs.mode != 'canary_apply' && inputs.mode != 'canary_rollback'",
        )
        self.assertNotIn('env', job)
        audit = next(step for step in job['steps']
                     if step.get('name') == 'Audit current estate')
        self.assertEqual(audit['env'], {
            'ESTATE_AUDIT_TOKEN': '${{ secrets.ESTATE_AUDIT_TOKEN }}'})
        self.assertNotIn('--issue-number', audit['run'])
        self.assertNotIn('--issue-repository', audit['run'])


class SecurityObservationWorkflowTests(unittest.TestCase):
    def test_security_mode_is_read_only_and_excludes_other_writers(self):
        workflow = yaml.safe_load((ROOT / '.github/workflows/estate-merge-conflicts.yml').read_text())
        job = workflow['jobs']['security-observe']
        self.assertEqual(job['permissions'], {'contents': 'read'})
        self.assertIn("github.ref == 'refs/heads/main'", job['if'])
        self.assertIn("inputs.mode == 'security_observe'", job['if'])
        self.assertIn("vars.SECURITY_ALERT_OBSERVATION_ENABLED == 'true'", job['if'])
        for name in ('public-estate', 'completion', 'completion-publish'):
            self.assertIn("inputs.mode != 'security_observe'", workflow['jobs'][name]['if'])
        run = '\n'.join(step.get('run', '') for step in job['steps'])
        self.assertIn('python -I scripts/estate_audit_credential.py security-observe', run)
        self.assertNotIn('--include-records', run)
        self.assertNotIn('--apply', run)
        self.assertNotIn('prepare-handoff', run)
        observation = next(step for step in job['steps']
                           if 'estate_audit_credential.py security-observe' in step.get('run', ''))
        self.assertEqual(observation['env'], {
            'ESTATE_AUDIT_TOKEN': '${{ secrets.ESTATE_AUDIT_TOKEN }}',
            'ESTATE_AUDIT_AUTH_MODE': '${{ vars.ESTATE_AUDIT_AUTH_MODE }}',
            'ESTATE_AUDIT_APP_ID': '${{ vars.ESTATE_AUDIT_APP_ID }}',
            'ESTATE_AUDIT_INSTALLATION_ID': '${{ vars.ESTATE_AUDIT_INSTALLATION_ID }}',
            'ESTATE_AUDIT_INSTALLATION_SELECTION': '${{ vars.ESTATE_AUDIT_INSTALLATION_SELECTION }}',
            'ESTATE_AUDIT_OWNER': '${{ github.repository_owner }}',
            'ESTATE_AUDIT_APP_PRIVATE_KEY': '${{ secrets.ESTATE_AUDIT_APP_PRIVATE_KEY }}',
            'ESTATE_AUDIT_REPOSITORY_IDS': '${{ secrets.ESTATE_AUDIT_REPOSITORY_IDS }}',
        })
        self.assertNotIn('env', job)
        self.assertNotIn('github.token', str(observation))
        checkout = next(step for step in job['steps'] if 'actions/checkout@' in step.get('uses', ''))
        self.assertEqual(checkout['with']['ref'], '${{ github.sha }}')
        self.assertFalse(checkout['with']['persist-credentials'])
        artifact = next(step for step in job['steps'] if 'actions/upload-artifact@' in step.get('uses', ''))
        self.assertEqual(artifact['with']['path'], '${{ runner.temp }}/security-observation.json')


if __name__ == '__main__':
    unittest.main()
