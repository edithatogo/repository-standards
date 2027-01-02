"""Credential boundary regression checks for the F01 hosted collector."""
from __future__ import annotations

import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

import yaml


class EstateWorkflowTests(unittest.TestCase):
    def test_native_rollout_preview_is_explicit_received_main_and_read_only(self):
        workflow = yaml.load((Path(__file__).resolve().parents[1] /
                              '.github/workflows/estate-conformance.yml').read_text(), Loader=yaml.BaseLoader)
        dispatch = workflow['on']['workflow_dispatch']['inputs']
        self.assertEqual(set(dispatch), {'native_rollout_preview'})
        self.assertEqual(dispatch['native_rollout_preview']['type'], 'boolean')
        self.assertEqual(dispatch['native_rollout_preview']['default'], 'false')
        job = workflow['jobs']['native-rollout-preview']
        for gate in ("github.event_name == 'workflow_dispatch'", 'inputs.native_rollout_preview == true',
                     "github.ref == 'refs/heads/main'", "github.repository_id == '1318044577'",
                     'github.event.repository.private == false'):
            self.assertIn(gate, job['if'])
        self.assertEqual(job['permissions'], {'contents': 'read', 'pull-requests': 'read'})
        self.assertEqual(job['needs'], 'validate-policy')
        self.assertEqual(job['runs-on'], 'ubuntu-24.04')
        self.assertEqual(job['timeout-minutes'], '20')
        self.assertNotIn('secrets.', yaml.dump(job))
        self.assertNotIn('continue-on-error', yaml.dump(job))
        for name in ('reconcile-estate', 'maintenance-inventory', 'publish-aggregate'):
            self.assertIn("!(github.event_name == 'workflow_dispatch' && inputs.native_rollout_preview)",
                          workflow['jobs'][name]['if'])

    def test_native_rollout_preview_verifies_release_and_calls_full_wrapper_without_apply(self):
        workflow = yaml.load((Path(__file__).resolve().parents[1] /
                              '.github/workflows/estate-conformance.yml').read_text(), Loader=yaml.BaseLoader)
        steps = workflow['jobs']['native-rollout-preview']['steps']
        install = next(step['run'] for step in steps if 'multi-gitter.tar.gz' in step.get('run', ''))
        self.assertIn('/v0.64.0/multi-gitter_0.64.0_Linux_x86_64.tar.gz', install)
        self.assertIn('462c6bd7dc87596d5814ef6a933fd23eb7c7d0faa2ca002872ef8014cb941e1f', install)
        self.assertLess(install.index('sha256sum --check'), install.index('tar --extract'))
        self.assertLess(install.index('tar --extract'), install.index('multi-gitter" version'))
        step = next(step for step in steps if 'scripts/fleet_rollout.py' in step.get('run', ''))
        self.assertEqual(step['env'], {'GITHUB_TOKEN': '${{ github.token }}'})
        command = shlex.split(step['run'][step['run'].index('python -B'):].replace('\\\n', ' '))
        self.assertEqual(command[:3], ['python', '-B', 'scripts/fleet_rollout.py'])
        self.assertEqual(command.count('--repo'), 1)
        for flag, expected in (('--repo', 'edithatogo/physiology-medallion'),
                               ('--branch', 'qualify/native-preview-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT'),
                               ('--concurrency', '1'), ('--timeout', '900'),
                               ('--script', '$GITHUB_WORKSPACE/tests/fixtures/fleet_rollout_preview.sh'),
                               ('--receipt', '$RUNNER_TEMP/fleet-native-preview.json')):
            self.assertEqual(command[command.index(flag) + 1], expected)
        self.assertNotIn('--apply', command)
        self.assertNotIn('--observe', command)
        self.assertNotIn('${{', step['run'])
        upload = steps[-1]
        self.assertEqual(upload['if'], 'always()')
        self.assertEqual(upload['with']['path'].splitlines(), ['${{ runner.temp }}/fleet-native-preview.json',
                                                              '${{ runner.temp }}/fleet-native-version.txt'])

    def test_native_rollout_fixture_refuses_non_preview_and_symlink_writes(self):
        fixture = Path(__file__).resolve().parent / 'fixtures/fleet_rollout_preview.sh'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            readme = root / 'README.md'
            readme.write_text('Original consumer text\n')
            for environment in ({}, {'DRY_RUN': 'false'}):
                result = subprocess.run([str(fixture)], cwd=root, env=environment, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(readme.read_text(), 'Original consumer text\n')
            result = subprocess.run([str(fixture)], cwd=root, env={'DRY_RUN': 'true'}, capture_output=True)
            self.assertEqual(result.returncode, 0)
            self.assertTrue(readme.read_text().startswith('Original consumer text\n'))
            self.assertIn('native dry-run qualification', readme.read_text())
            original = root / 'original.md'
            readme.rename(original)
            readme.symlink_to(original)
            previous = original.read_bytes()
            result = subprocess.run([str(fixture)], cwd=root, env={'DRY_RUN': 'true'}, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(original.read_bytes(), previous)
        self.assertTrue(os.access(fixture, os.X_OK))

    def test_issue_intake_reuses_the_public_read_only_rotation(self):
        workflow = yaml.load((Path(__file__).resolve().parents[1] /
                              '.github/workflows/estate-conformance.yml').read_text(), Loader=yaml.BaseLoader)
        job = workflow['jobs']['maintenance-inventory']
        self.assertEqual(job['permissions'], {'contents': 'read', 'issues': 'read',
                                             'pull-requests': 'read'})
        self.assertIn("github.event_name != 'pull_request'", job['if'])
        self.assertIn("github.ref == 'refs/heads/main'", job['if'])
        steps = job['steps']
        intake, = [s for s in steps if 'maintenance_intake.py' in s.get('run', '')]
        self.assertIn('< "$RUNNER_TEMP/maintenance-inventory.json"', intake['run'])
        self.assertEqual(intake['env'], {'GH_TOKEN': '${{ github.token }}'})
        observer, = [s for s in steps if 'plan --component pr-observer --target configured' in s.get('run', '')]
        self.assertEqual(observer['env'], intake['env'])
        for step in (observer, intake):
            self.assertIn("!cancelled()", step["if"])
            self.assertIn("steps.preview_setup.outcome == 'success'", step["if"])
        for report in ('maintenance-intake.json', 'maintenance-observers.json'):
            self.assertIn(report, steps[-1]['with']['path'])

    def test_full_policy_suite_receives_the_pinned_native_contract_without_package_execution(self):
        workflow = yaml.load((Path(__file__).resolve().parents[1] /
                              '.github/workflows/estate-conformance.yml').read_text(), Loader=yaml.BaseLoader)
        steps = workflow['jobs']['validate-policy']['steps']
        checkout = next(step for step in steps if step.get('with', {}).get('repository') == 'edithatogo/models_lang')
        self.assertEqual(checkout['with'], {
            'repository': 'edithatogo/models_lang',
            'ref': '195c374eb6cdc585dcfae538a4bd41f3bc308fe8',
            'path': '.generated/native-decision-runtime',
            'persist-credentials': 'false',
            'submodules': 'false',
        })
        install = next(step for step in steps if 'install_verified_local_package.py' in step.get('run', ''))
        run = install['run']
        self.assertIn('python -I -B scripts/install_verified_local_package.py', run)
        self.assertIn('--expected-commit 195c374eb6cdc585dcfae538a4bd41f3bc308fe8', run)
        self.assertIn('--expected-tree 409d6754d6d7b9431671f04d5b8a5fe2bc8ffa62', run)
        self.assertIn('--expected-package-sha256 e330ed4b9a75084535cdc317c3ce2389402475df15eb2f65376fd563f206bcea', run)
        self.assertNotIn('pip install', run)
        validation = next(step for step in steps if step.get('name') == 'Validate policy and adversarial evidence fixtures')
        self.assertLess(steps.index(checkout), steps.index(install))
        self.assertLess(steps.index(install), steps.index(validation))
        self.assertIn('scripts/install_verified_local_package.py', workflow['on']['push']['paths'])

    def test_pr_runs_focused_schema_checks_and_collection_still_requires_full_validation(self):
        workflows = Path(__file__).resolve().parents[1] / '.github/workflows'
        estate = yaml.load((workflows / 'estate-conformance.yml').read_text(), Loader=yaml.BaseLoader)
        policy = yaml.load((workflows / 'policy-gate.yml').read_text(), Loader=yaml.BaseLoader)
        self.assertFalse(policy['on']['pull_request'])  # no path or branch filters
        required = policy['jobs']['policy-gate']
        self.assertNotIn('if', required)
        checkouts = []
        for job in (estate['jobs']['validate-policy'], required):
            checkout = next(s for s in job['steps'] if s.get('uses', '').startswith('actions/checkout@'))
            self.assertNotIn('ref', checkout['with'])  # both use the event merge ref
            checkouts.append(checkout)
        self.assertEqual(*checkouts)
        steps = estate['jobs']['validate-policy']['steps']
        full = next(s for s in steps if 'unittest discover' in s.get('run', ''))
        focused = next(s for s in steps if 'tests/test_evidence_schema_acceptance.py' in s.get('run', ''))
        self.assertEqual(full['if'], "github.event_name != 'pull_request'")
        self.assertEqual(focused['if'], "github.event_name == 'pull_request'")
        for step in (full, focused):
            self.assertNotIn('continue-on-error', step)
        self.assertEqual(estate['jobs']['reconcile-estate']['needs'], 'validate-policy')

    def test_live_schedule_collection_installs_the_existing_hash_locked_yaml_parser(self):
        workflow = yaml.load((Path(__file__).resolve().parents[1] /
                              '.github/workflows/estate-conformance.yml').read_text(), Loader=yaml.BaseLoader)
        steps = workflow['jobs']['reconcile-estate']['steps']
        installation = next(step['run'] for step in steps if step.get('name') == 'Install hash-verified schema tooling')
        self.assertIn('--require-hashes -r tooling/community-bootstrap-requirements.txt', installation)
        self.assertIn('-r tooling/community-bootstrap-build-requirements.txt', installation)
        self.assertIn('PYYAML_FORCE_LIBYAML=0', installation)
        self.assertIn('tooling/community-bootstrap*.txt', workflow['on']['push']['paths'])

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
        self.assertIn('github.event.repository.private == false', collection)
        self.assertIn("github.repository_id == '1318044577'", collection)
        self.assertIn('scripts/estate_audit_credential.py --public-owner-only', collection)
        self.assertNotIn('issues: write', collection)
        self.assertNotIn('||', collection)
        self.assertIn('if: always()', collection)
        self.assertIn('f01-private/estate-evidence.json', collection)

    def test_publication_pins_producer_digest_and_native_run_context(self):
        workflow = yaml.load((Path(__file__).resolve().parents[1] /
                              '.github/workflows/estate-conformance.yml').read_text(), Loader=yaml.BaseLoader)
        producer = workflow['jobs']['reconcile-estate']
        self.assertEqual(producer['outputs']['report_sha256'], '${{ steps.aggregate.outputs.sha256 }}')
        steps = producer['steps']
        digest = next(s for s in steps if s.get('id') == 'aggregate')
        self.assertIn('sha256sum "$RUNNER_TEMP/f01-public/estate-evidence.json"', digest['run'])
        self.assertIn('GITHUB_OUTPUT', digest['run'])
        self.assertLess(steps.index(digest), next(i for i, step in enumerate(steps)
                                                 if step.get('uses', '').startswith('actions/attest-')))
        job = workflow['jobs']['publish-aggregate']
        self.assertEqual(job['needs'], 'reconcile-estate')
        self.assertEqual(job['permissions'], {'contents': 'read', 'actions': 'read',
                                              'attestations': 'read', 'issues': 'write'})
        self.assertIn("github.repository == 'edithatogo/repository-standards'", job['if'])
        publish = job['steps'][-1]
        self.assertEqual(publish['env']['REPORT_SHA256'], '${{ needs.reconcile-estate.outputs.report_sha256 }}')
        self.assertEqual(publish['env']['GH_TOKEN'], '${{ github.token }}')
        for arg in ('python -I scripts/publish_estate_evidence.py', '--sha256 "$REPORT_SHA256"',
                    '--source-sha "$GITHUB_SHA"', '--run-id "$GITHUB_RUN_ID"',
                    '--run-attempt "$GITHUB_RUN_ATTEMPT"'):
            self.assertIn(arg, publish['run'])
        self.assertNotIn('continue-on-error', publish)
        self.assertNotIn('CHECKSUMS', publish['run'])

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
            'ESTATE_AUDIT_INSTALLATION_SELECTION': '${{ vars.ESTATE_AUDIT_INSTALLATION_SELECTION }}',
            'ESTATE_AUDIT_OWNER': '${{ github.repository_owner }}',
            'ESTATE_AUDIT_APP_PRIVATE_KEY': '${{ secrets.ESTATE_AUDIT_APP_PRIVATE_KEY }}',
            'ESTATE_AUDIT_REPOSITORY_IDS': '${{ secrets.ESTATE_AUDIT_REPOSITORY_IDS }}',
        })
        self.assertIn('python -I scripts/estate_audit_credential.py', step['run'])
        self.assertNotIn('${{', step['run'])


if __name__ == '__main__':
    unittest.main()
