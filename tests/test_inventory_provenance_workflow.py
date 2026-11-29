"""Security boundaries for signed inventory production and read-only verification."""

import hashlib
from pathlib import Path
import re
import unittest

import yaml

import inventory_ingestion


ROOT = Path(__file__).resolve().parents[1]
PRODUCER = '.github/workflows/pr-integration-plan.yml'
CONSUMER = '.github/workflows/inventory-snapshot-canary.yml'
ATTEST_ACTION = 'actions/attest-build-provenance@0f67c3f4856b2e3261c31976d6725780e5e4c373'
MAIN_GUARDS = (
    "github.ref == format('refs/heads/{0}', github.event.repository.default_branch)",
    "github.ref == 'refs/heads/main'",
)


def load_workflow(path):
    # BaseLoader preserves `on` and permission values without YAML 1.1 booleans.
    return yaml.load((ROOT / path).read_text(encoding='utf-8'), Loader=yaml.BaseLoader)


def compact(value):
    return re.sub(r'\s+', '', value)


class InventoryProvenanceWorkflowTests(unittest.TestCase):
    def job(self, workflow, name):
        self.assertIn(name, workflow['jobs'], f'missing required boundary job: {name}')
        return workflow['jobs'][name]

    def main_guard(self, job):
        condition = ' '.join(job.get('if', '').split())
        if condition.startswith('${{') and condition.endswith('}}'):
            condition = condition[3:-2].strip()
        matching = next((guard for guard in MAIN_GUARDS if condition.startswith(guard)), None)
        self.assertIsNotNone(matching, 'the main-branch guard must constrain the entire job')
        suffix = condition[len(matching):].strip()
        if suffix:
            self.assertTrue(suffix.startswith('&& (') and suffix.endswith(')'),
                            'additional event conditions must remain under the main guard')

    def test_inventory_collection_cannot_use_signing_or_repository_write_permissions(self):
        workflow = load_workflow(PRODUCER)
        plan = self.job(workflow, 'plan')
        for permissions in (workflow.get('permissions', {}),
                            plan.get('permissions', workflow.get('permissions', {}))):
            self.assertIsInstance(permissions, dict)
            self.assertTrue(all(value in ('read', 'none') for value in permissions.values()))
            self.assertNotEqual(permissions.get('id-token'), 'write')
            self.assertNotEqual(permissions.get('attestations'), 'write')
        self.assertNotIn(ATTEST_ACTION, [step.get('uses') for step in plan['steps']])
        self.main_guard(plan)

    def test_signed_producer_pin_matches_the_actual_workflow_bytes(self):
        raw = (ROOT / PRODUCER).read_bytes()
        actual = hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest()
        self.assertTrue(hasattr(inventory_ingestion, 'SIGNED_WORKFLOW_SHA'),
                        'signed producer workflow requires an explicit reviewed pin')
        self.assertEqual(inventory_ingestion.SIGNED_WORKFLOW_SHA, actual,
                         'workflow changes require a reviewed verifier pin update')

    def test_signer_uses_the_uploaded_archive_digest_and_exact_run_attempt(self):
        workflow = load_workflow(PRODUCER)
        plan = self.job(workflow, 'plan')
        uploads = [step for step in plan['steps']
                   if step.get('uses', '').startswith('actions/upload-artifact@')]
        self.assertEqual(len(uploads), 1)
        upload = uploads[0]
        self.assertEqual(upload.get('id'), 'inventory_archive')
        self.assertRegex(upload['uses'], r'^actions/upload-artifact@[0-9a-f]{40}$')
        self.assertEqual(compact(plan.get('outputs', {}).get('archive-digest', '')),
                         '${{steps.inventory_archive.outputs.artifact-digest}}')
        signer = self.job(workflow, 'attest')
        self.assertIn(signer.get('needs'), ('plan', ['plan']))
        steps = signer['steps']
        self.assertEqual([step.get('uses') for step in steps], [ATTEST_ACTION])
        inputs = steps[0].get('with', {})
        self.assertEqual(compact(inputs.get('subject-digest', '')),
                         'sha256:${{needs.plan.outputs.archive-digest}}')
        self.assertEqual(compact(inputs.get('subject-name', '')),
                         'pr-integration-plan-${{github.run_id}}-${{github.run_attempt}}.zip')
        self.assertEqual(inputs.get('create-storage-record'), 'false')
        self.assertNotIn('subject-path', inputs)

    def test_signing_capability_is_isolated_from_checkout_and_arbitrary_commands(self):
        workflow = load_workflow(PRODUCER)
        signer = self.job(workflow, 'attest')
        self.assertEqual(set(workflow['jobs']), {'plan', 'attest'})
        self.assertEqual(signer.get('permissions'),
                         {'contents': 'read', 'id-token': 'write', 'attestations': 'write'})
        self.main_guard(signer)
        self.assertNotIn('continue-on-error', signer)
        self.assertNotIn('env', signer)
        self.assertNotIn('container', signer)
        self.assertNotIn('services', signer)
        for step in signer['steps']:
            self.assertEqual(step.get('uses'), ATTEST_ACTION)
            self.assertNotIn('run', step)
            self.assertNotIn('env', step)
            self.assertNotIn('continue-on-error', step)

    def test_verifier_waits_for_completed_main_producer_or_explicit_run_id(self):
        workflow = load_workflow(CONSUMER)
        self.assertEqual(set(workflow['on']), {'workflow_run', 'workflow_dispatch'})
        trigger = workflow['on']['workflow_run']
        self.assertEqual(trigger.get('workflows'), ['Pull request integration plan'])
        self.assertEqual(trigger.get('types'), ['completed'])
        self.assertEqual(trigger.get('branches'), ['main'])
        dispatch = workflow['on']['workflow_dispatch']
        self.assertIsInstance(dispatch, dict)
        run_id = dispatch.get('inputs', {}).get('run-id', {})
        self.assertEqual(run_id.get('required'), 'true')
        self.assertIn(run_id.get('type'), ('string', 'number'))
        self.assertNotIn('default', run_id)

    def test_verifier_executes_trusted_default_branch_with_read_only_token(self):
        workflow = load_workflow(CONSUMER)
        expected = {'contents': 'read', 'actions': 'read', 'attestations': 'read'}
        self.assertEqual(workflow.get('permissions'), expected)
        self.assertEqual(set(workflow['jobs']), {'snapshot-canary'})
        job = self.job(workflow, 'snapshot-canary')
        self.assertEqual(job.get('permissions', expected), expected)
        self.main_guard(job)
        checkouts = [step for step in job['steps']
                     if step.get('uses', '').startswith('actions/checkout@')]
        self.assertEqual(len(checkouts), 1)
        checkout = checkouts[0]
        self.assertRegex(checkout['uses'], r'^actions/checkout@[0-9a-f]{40}$')
        options = checkout.get('with', {})
        self.assertEqual(options.get('persist-credentials'), 'false')
        self.assertIn(options.get('ref'), (None, 'main', 'refs/heads/main',
                      '${{ github.event.repository.default_branch }}', '${{ github.sha }}'))
        self.assertNotIn('repository', options)
        invocations = [step for step in job['steps']
                       if 'scripts/inventory_signed_ingestion.py' in step.get('run', '')]
        self.assertEqual(len(invocations), 1)
        invocation = invocations[0]
        self.assertNotIn('${{', invocation['run'], 'event values must cross the environment boundary')
        environment = invocation.get('env', {})
        expressions = ' '.join(environment.values())
        self.assertIn('github.event.workflow_run.id', expressions)
        self.assertTrue('inputs.run-id' in expressions or "inputs['run-id']" in expressions)
        self.assertIn('github.sha', expressions)
        text = (ROOT / CONSUMER).read_text(encoding='utf-8')
        self.assertNotRegex(text, r'\$\{\{\s*secrets\.')
        self.assertNotIn('actions/create-github-app-token@', text)
        self.assertNotIn('pull_request_target', workflow['on'])

    def test_verifier_publishes_only_the_aggregate_json_report(self):
        workflow = load_workflow(CONSUMER)
        job = self.job(workflow, 'snapshot-canary')
        uploads = [step for step in job['steps']
                   if step.get('uses', '').startswith('actions/upload-artifact@')]
        self.assertEqual(len(uploads), 1)
        upload = uploads[0]
        self.assertRegex(upload['uses'], r'^actions/upload-artifact@[0-9a-f]{40}$')
        paths = upload.get('with', {}).get('path', '').splitlines()
        self.assertEqual(len(paths), 1, 'database, backup and raw payload uploads are forbidden')
        self.assertIn(compact(paths[0]), (
            '${{runner.temp}}/inventory-ingestion.json',
            '${{runner.temp}}/inventory-signed-ingestion.json',
        ))
        self.assertEqual(upload['with'].get('if-no-files-found'), 'error')


if __name__ == '__main__':
    unittest.main()
