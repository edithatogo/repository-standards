"""Credential boundary regression checks for the F01 hosted collector."""
from __future__ import annotations

import unittest
from pathlib import Path

import yaml


class EstateWorkflowTests(unittest.TestCase):
    def test_live_collector_never_mints_implicitly_installation_wide_app_token(self):
        workflow = (Path(__file__).resolve().parents[1] / '.github/workflows/estate-conformance.yml').read_text()
        self.assertNotIn('actions/create-github-app-token@', workflow)
        self.assertNotIn('ESTATE_AUTOMATION_APP_PRIVATE_KEY', workflow)
        self.assertNotIn('zizmor: ignore', workflow)
        self.assertIn('ESTATE_AUDIT_TOKEN: ${{ secrets.ESTATE_AUDIT_TOKEN }}', workflow)

    def test_live_collector_keeps_main_only_and_no_default_token_fallback(self):
        workflow = (Path(__file__).resolve().parents[1] / '.github/workflows/estate-conformance.yml').read_text()
        collection = workflow.split('  reconcile-estate:', 1)[1].split('  publish-aggregate:', 1)[0]
        self.assertIn("if: github.event_name != 'pull_request' && github.ref == 'refs/heads/main'", collection)
        self.assertNotIn('${{ github.token }}', collection)
        self.assertNotIn('issues: write', collection)
        self.assertNotIn('||', collection)
        self.assertIn('if: always()', collection)
        self.assertIn('f01-private/estate-evidence.json', collection)

    def test_app_configuration_is_confined_to_the_existing_collection_step(self):
        workflow = yaml.safe_load((Path(__file__).resolve().parents[1] /
                                   '.github/workflows/estate-conformance.yml').read_text())
        collection = workflow['jobs']['reconcile-estate']
        credential_steps = [step for job in workflow['jobs'].values() for step in job['steps']
                            if 'ESTATE_AUDIT_APP_PRIVATE_KEY' in step.get('env', {})]
        self.assertEqual(len(credential_steps), 1)
        step = credential_steps[0]
        self.assertIn(step, collection['steps'])
        self.assertEqual(step['env'], {
            'ESTATE_AUDIT_TOKEN': '${{ secrets.ESTATE_AUDIT_TOKEN }}',
            'ESTATE_AUDIT_AUTH_MODE': '${{ vars.ESTATE_AUDIT_AUTH_MODE }}',
            'ESTATE_AUDIT_APP_ID': '${{ vars.ESTATE_AUDIT_APP_ID }}',
            'ESTATE_AUDIT_INSTALLATION_ID': '${{ vars.ESTATE_AUDIT_INSTALLATION_ID }}',
            'ESTATE_AUDIT_OWNER': '${{ github.repository_owner }}',
            'ESTATE_AUDIT_APP_PRIVATE_KEY': '${{ secrets.ESTATE_AUDIT_APP_PRIVATE_KEY }}',
            'ESTATE_AUDIT_REPOSITORY_IDS': '${{ secrets.ESTATE_AUDIT_REPOSITORY_IDS }}',
        })
        self.assertIn('python -I scripts/estate_audit_credential.py', step['run'])
        self.assertNotIn('${{', step['run'])


if __name__ == '__main__':
    unittest.main()
