"""Model-load orchestration and signer separation regression controls."""

from copy import deepcopy
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml

import nli_model_load_canary as canary


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = '.github/workflows/nli-wheel-lock-canary.yml'


class ModelLoadWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflow = yaml.safe_load((ROOT / WORKFLOW).read_text())

    def check(self, workflow):
        events = workflow.get('on', workflow.get(True))
        self.assertEqual(set(events), {'pull_request', 'push', 'workflow_dispatch'})
        self.assertIsNone(events['workflow_dispatch'])
        self.assertEqual(events['push']['branches'], ['main'])
        for event in ('pull_request', 'push'):
            self.assertTrue(set(canary.SOURCE_FILES).issubset(events[event]['paths']))
        self.assertEqual(workflow['permissions'], {'contents': 'read'})
        self.assertFalse(workflow['concurrency']['cancel-in-progress'])
        jobs = workflow['jobs']
        self.assertEqual(set(jobs), {'candidate', 'attest', 'verify'})
        candidate, signer, verifier = (jobs[key] for key in ('candidate', 'attest', 'verify'))
        self.assertEqual(candidate['if'].split(), (
            "(github.event_name == 'pull_request' && github.event.pull_request.head.repo.full_name == github.repository) "
            "|| (github.event_name != 'pull_request' && github.ref == 'refs/heads/main')").split())
        self.assertEqual(candidate.get('permissions', workflow['permissions']), {'contents': 'read'})
        self.assertEqual(candidate['env']['IMAGE'], canary.IMAGE)
        self.assertEqual(signer['if'], "github.ref == 'refs/heads/main'")
        self.assertEqual(verifier['if'], "github.ref == 'refs/heads/main'")
        self.assertEqual(signer['needs'], 'candidate')
        self.assertEqual(set(verifier['needs']), {'candidate', 'attest'})
        self.assertEqual(signer['permissions'], {'contents': 'read', 'id-token': 'write', 'attestations': 'write'})
        self.assertEqual(verifier['permissions'], {'contents': 'read', 'actions': 'read', 'attestations': 'read'})
        self.assertEqual(len(signer['steps']), 1)
        self.assertEqual(set(signer['steps'][0]), {'uses', 'with'})
        self.assertTrue(signer['steps'][0]['uses'].startswith('actions/attest-build-provenance@'))
        self.assertEqual(signer['steps'][0]['with']['subject-digest'],
                         'sha256:${{ needs.candidate.outputs.archive-digest }}')
        self.assertFalse(signer['steps'][0]['with']['create-storage-record'])
        for job in jobs.values():
            self.assertNotIn('continue-on-error', job)
            for step in job['steps']:
                self.assertNotIn('continue-on-error', step)
                if step.get('uses', '').startswith('actions/checkout@'):
                    self.assertIs(step['with']['persist-credentials'], False)
        archive = next(step for step in candidate['steps'] if step.get('id') == 'load_archive')
        self.assertEqual(archive['with']['path'], '${{ runner.temp }}/nli-model-load.json')
        self.assertNotIn('overwrite', archive['with'])
        runs = [step['run'] for step in candidate['steps'] if 'run' in step]
        load = next(script for script in runs if 'scripts/nli_model_load_canary.py' in script)
        for control in ('env -i PATH=', 'PYTHONNOUSERSITE=1', 'timeout --kill-after=5 420',
                        'trap cleanup EXIT', 'docker rm -f "$name"',
                        'test ! -s "$RUNNER_TEMP/nli-load-cleanup.txt"',
                        'test "$(git rev-parse HEAD)" = "$GITHUB_SHA"'):
            self.assertIn(control, load)
        self.assertNotIn('GH_TOKEN', '\n'.join(runs))
        self.assertNotIn('ulimit -f', load)
        self.assertLess(next(i for i, script in enumerate(runs) if 'nli_runtime_import_probe.py verify' in script),
                        runs.index(load))

    def test_public_image_pull_has_fresh_config_and_stops_on_failure(self):
        candidate = self.workflow['jobs']['candidate']
        acquire = next(step['run'] for step in candidate['steps']
                       if step.get('name') == 'Acquire exact CPU image and public binary wheels')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docker = root / 'docker'
            docker.write_text(
                '#!/bin/sh\n'
                'printf "%s\\n" "$HOME" "${DOCKER_CONFIG-unset}" "${DOCKER_HOST-unset}" "$@"\n'
                'exit 37\n')
            docker.chmod(0o700)
            env = {'PATH': f'{root}:/usr/bin:/bin', 'RUNNER_TEMP': directory,
                   'IMAGE': canary.IMAGE, 'HOME': '/fixture-home',
                   'DOCKER_CONFIG': '/fixture-config', 'DOCKER_HOST': 'fixture-host'}
            result = subprocess.run(['bash', '-c', acquire], cwd=ROOT, env=env,
                                    capture_output=True, text=True, timeout=10)
            config = root / 'nli-docker'
            self.assertEqual(result.returncode, 37, result.stderr)
            self.assertEqual(result.stdout.splitlines(), [
                str(config), 'unset', 'unset', '--config', str(config),
                'pull', '--platform=linux/amd64', canary.IMAGE])
            self.assertEqual(config.stat().st_mode & 0o777, 0o700)
            self.assertEqual(list(config.iterdir()), [])

    def test_workflow_scopes_loading_after_verified_imports_and_authenticates_receipt(self):
        self.check(self.workflow)

    def test_forks_target_events_or_dispatch_parameters_cannot_enable_loading(self):
        for change in ('fork', 'target', 'input'):
            workflow = deepcopy(self.workflow)
            events = workflow.get('on', workflow.get(True))
            if change == 'fork':
                workflow['jobs']['candidate']['if'] = 'always()'
            elif change == 'target':
                events['pull_request_target'] = events.pop('pull_request')
            else:
                events['workflow_dispatch'] = {'inputs': {'command': {'type': 'string'}}}
            with self.subTest(change=change), self.assertRaises(AssertionError):
                self.check(workflow)

    def test_signer_has_no_model_code_or_checkout_and_cannot_sign_failed_producer(self):
        for change in ('shell', 'checkout', 'dependency', 'pr'):
            workflow = deepcopy(self.workflow)
            signer = workflow['jobs']['attest']
            if change == 'shell':
                signer['steps'][0]['run'] = 'python loader.py'
            elif change == 'checkout':
                signer['steps'].append({'uses': 'actions/checkout@untrusted'})
            elif change == 'dependency':
                signer['needs'] = []
            else:
                signer['if'] = 'always()'
            with self.subTest(change=change), self.assertRaises(AssertionError):
                self.check(workflow)

    def test_producer_cannot_receive_write_or_oidc_permission(self):
        for key in ('contents', 'id-token', 'attestations'):
            workflow = deepcopy(self.workflow)
            workflow['jobs']['candidate']['permissions'] = {'contents': 'read', key: 'write'}
            with self.subTest(key=key), self.assertRaises(AssertionError):
                self.check(workflow)

    def test_assets_and_native_stderr_are_never_uploaded(self):
        workflow = deepcopy(self.workflow)
        archive = next(step for step in workflow['jobs']['candidate']['steps'] if step.get('id') == 'load_archive')
        archive['with']['path'] = '${{ runner.temp }}/'
        with self.assertRaises(AssertionError):
            self.check(workflow)

    def test_changed_source_requires_fresh_hosted_qualification(self):
        for event in ('pull_request', 'push'):
            workflow = deepcopy(self.workflow)
            events = workflow.get('on', workflow.get(True))
            events[event]['paths'].remove('scripts/nli_model_load_probe.py')
            with self.subTest(event=event), self.assertRaises(AssertionError):
                self.check(workflow)

    def test_missing_deadline_or_cleanup_is_rejected(self):
        for missing in ('trap cleanup EXIT', 'timeout --kill-after=5 420'):
            workflow = deepcopy(self.workflow)
            step = next(step for step in workflow['jobs']['candidate']['steps']
                        if 'scripts/nli_model_load_canary.py' in step.get('run', ''))
            step['run'] = step['run'].replace(missing, '')
            with self.subTest(missing=missing), self.assertRaises(AssertionError):
                self.check(workflow)

    def test_receipt_limit_cannot_accidentally_cap_model_acquisition_files(self):
        workflow = deepcopy(self.workflow)
        step = next(step for step in workflow['jobs']['candidate']['steps']
                    if 'scripts/nli_model_load_canary.py' in step.get('run', ''))
        step['run'] = 'ulimit -f 128\n' + step['run']
        with self.assertRaises(AssertionError):
            self.check(workflow)

    def test_legacy_inference_job_keeps_unconditional_hold(self):
        legacy = yaml.safe_load((ROOT / '.github/workflows/local-integration-model-benchmark.yml').read_text())
        self.assertIs(legacy['jobs']['cpu-benchmark']['if'], False)


if __name__ == '__main__':
    unittest.main()
