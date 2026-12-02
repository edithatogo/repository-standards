"""Regression controls for the acquisition/signer credential separation."""

from copy import deepcopy
from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = '.github/workflows/nli-asset-preflight.yml'


class AssetWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflow = yaml.safe_load((ROOT / WORKFLOW).read_text(encoding='utf-8'))

    def check_boundaries(self, workflow):
        events = workflow.get('on', workflow.get(True))
        self.assertEqual(set(events), {'pull_request', 'push', 'workflow_dispatch'})
        self.assertIsNone(events['workflow_dispatch'])
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        jobs = workflow['jobs']
        self.assertEqual(set(jobs), {'preflight', 'attest', 'verify'})
        producer, signer, verifier = (jobs[name] for name in ('preflight', 'attest', 'verify'))
        self.assertEqual(producer['if'].split(), (
            "(github.event_name == 'pull_request' && github.event.pull_request.head.repo.full_name == github.repository) "
            "|| (github.event_name != 'pull_request' && github.ref == 'refs/heads/main')"
        ).split())
        self.assertEqual(producer.get('permissions', workflow['permissions']), {'contents': 'read'})
        for job in (signer, verifier):
            self.assertEqual(job['if'], "github.ref == 'refs/heads/main'")
        self.assertEqual(signer['needs'], 'preflight')
        self.assertEqual(set(verifier['needs']), {'preflight', 'attest'})
        self.assertEqual(signer['permissions'], {
            'contents': 'read', 'id-token': 'write', 'attestations': 'write',
        })
        self.assertEqual(verifier['permissions'], {
            'contents': 'read', 'actions': 'read', 'attestations': 'read',
        })
        # The OIDC-capable job contains no checkout, shell, model bytes or code import.
        self.assertEqual(len(signer['steps']), 1)
        step = signer['steps'][0]
        self.assertEqual(set(step), {'uses', 'with'})
        self.assertTrue(step['uses'].startswith('actions/attest-build-provenance@'))
        self.assertEqual(step['with']['subject-digest'],
                         'sha256:${{ needs.preflight.outputs.archive-digest }}')
        self.assertFalse(step['with']['create-storage-record'])
        for job in jobs.values():
            self.assertNotIn('continue-on-error', job)
            for item in job['steps']:
                self.assertNotIn('continue-on-error', item)
                if item.get('uses', '').startswith('actions/checkout@'):
                    self.assertIs(item['with']['persist-credentials'], False)
        archive = next(step for step in producer['steps'] if step.get('id') == 'asset_archive')
        self.assertEqual(archive['with']['path'], '${{ runner.temp }}/nli-evidence/')
        self.assertNotIn('overwrite', archive['with'])

    def test_current_workflow_separates_model_bytes_and_signer_credentials(self):
        self.check_boundaries(self.workflow)

    def test_fork_target_and_dispatch_bypasses_are_rejected(self):
        for change in ('target', 'fork', 'dispatch'):
            workflow = deepcopy(self.workflow)
            events = workflow.get('on', workflow.get(True))
            if change == 'target':
                events['pull_request_target'] = events.pop('pull_request')
            elif change == 'fork':
                workflow['jobs']['preflight']['if'] = "github.event_name == 'pull_request'"
            else:
                events['workflow_dispatch'] = {'inputs': {'model': {'type': 'string'}}}
            with self.subTest(change=change), self.assertRaises(AssertionError):
                self.check_boundaries(workflow)

    def test_acquisition_cannot_gain_writer_or_oidc_permissions(self):
        for permission in ('contents', 'id-token', 'attestations'):
            workflow = deepcopy(self.workflow)
            workflow['jobs']['preflight']['permissions'] = {'contents': 'read', permission: 'write'}
            with self.subTest(permission=permission), self.assertRaises(AssertionError):
                self.check_boundaries(workflow)

    def test_signer_cannot_execute_repository_code_or_sign_prs(self):
        for change in ('checkout', 'shell', 'pr', 'failed-producer'):
            workflow = deepcopy(self.workflow)
            signer = workflow['jobs']['attest']
            if change == 'checkout':
                signer['steps'].insert(0, {'uses': 'actions/checkout@untrusted'})
            elif change == 'shell':
                signer['steps'][0]['run'] = 'python model.py'
            elif change == 'pr':
                signer['if'] = 'always()'
            else:
                signer['needs'] = []
            with self.subTest(change=change), self.assertRaises(AssertionError):
                self.check_boundaries(workflow)

    def test_verifier_cannot_precede_signing_or_ignore_failure(self):
        for change in ('ordering', 'permission', 'failure', 'asset-upload'):
            workflow = deepcopy(self.workflow)
            verifier = workflow['jobs']['verify']
            if change == 'ordering':
                verifier['needs'] = ['preflight']
            elif change == 'permission':
                verifier['permissions']['id-token'] = 'write'
            elif change == 'failure':
                verifier['continue-on-error'] = True
            else:
                archive = next(step for step in workflow['jobs']['preflight']['steps']
                               if step.get('id') == 'asset_archive')
                archive['with']['path'] = '${{ runner.temp }}/'
            with self.subTest(change=change), self.assertRaises(AssertionError):
                self.check_boundaries(workflow)

    def test_source_closure_changes_trigger_fresh_acquisition_and_verification(self):
        events = self.workflow.get('on', self.workflow.get(True))
        required = {
            WORKFLOW, 'scripts/nli_asset_preflight.py', 'scripts/nli_asset_snapshot.py',
            'scripts/nli_asset_evidence.py', 'scripts/integration_model_benchmark.py',
            'scripts/attested_evidence.py', 'scripts/inventory_coverage.py',
            'scripts/bounded_process.py', 'tests/test_nli_asset_workflow.py',
            'tooling/nli-asset-pointers.sha256', 'tooling/integration-model.sha256',
        }
        for event in ('pull_request', 'push'):
            with self.subTest(event=event):
                self.assertTrue(required.issubset(events[event]['paths']))
        held = yaml.safe_load((ROOT / '.github/workflows/local-integration-model-benchmark.yml').read_text())
        self.assertIs(held['jobs']['cpu-benchmark']['if'], False)


if __name__ == '__main__':
    unittest.main()
