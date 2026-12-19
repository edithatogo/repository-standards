"""Exercise the public-only lock candidate and its hosted boundary."""

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml

from colab_wheel_lock_candidate import prepare, verify, read_pins
from nli_wheel_lock_candidate import LockError

ROOT = Path(__file__).resolve().parents[1]
PINS = ROOT / 'tooling/colab-cli-0.8.1-observed-pins.txt'
WORKFLOW = ROOT / '.github/workflows/colab-wheel-lock-canary.yml'


class ClosureTests(unittest.TestCase):
    def test_observed_pins_bind_both_published_roots(self):
        pins = read_pins(PINS)
        self.assertEqual(len(pins), 59)
        self.assertEqual(pins['google-colab-cli'], '0.8.1')
        self.assertEqual(pins['jupyter-kernel-client'], '0.9.0')
        with tempfile.TemporaryDirectory() as tmp:
            invalid = Path(tmp) / 'pins.txt'
            invalid.write_text(PINS.read_text().replace('jupyter-kernel-client==0.9.0',
                                                       'jupyter-kernel-client==0.8.0'))
            with self.assertRaises(LockError):
                read_pins(invalid)

    def test_prepare_and_verify_bind_exact_wheels_and_offline_resolution(self):
        pins = read_pins(PINS)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wheels = root / 'wheels'
            wheels.mkdir()
            metadata, rows = {}, []
            for name, version in pins.items():
                filename = f"{name.replace('-', '_')}-{version}-py3-none-any.whl"
                data = f'synthetic fixture {name} {version}'.encode()
                (wheels / filename).write_bytes(data)
                sha = hashlib.sha256(data).hexdigest()
                metadata[name, version] = {'urls': [{'filename': filename,
                    'packagetype': 'bdist_wheel', 'yanked': False,
                    'size': len(data), 'digests': {'sha256': sha}}]}
                rows.append({'metadata': {'name': name, 'version': version},
                             'download_info': {'url': 'file:///input/wheels/' + filename,
                                               'archive_info': {'hashes': {'sha256': sha}}}})
            result = prepare(PINS, root, lookup=lambda n, v: metadata[n, v])
            self.assertEqual(result['wheel_count'], 59)
            self.assertTrue(result['release_metadata_verified'])
            self.assertFalse(result['offline_resolution_verified'])
            (root / 'resolution.json').write_text(json.dumps({'install': rows}))
            result = verify(PINS, root)
            self.assertTrue(result['offline_resolution_verified'])
            self.assertFalse(result['packages_installed'])
            self.assertFalse(result['runtime_qualified'])
            self.assertFalse(result['provider_allocation_authorized'])
            self.assertFalse(result['write_authorized'])
            original = (root / 'requirements.lock').read_bytes()
            (root / 'requirements.lock').write_bytes(original + b'# changed\n')
            with self.assertRaises(LockError):
                verify(PINS, root)
            (root / 'requirements.lock').write_bytes(original)
            rows.pop()
            (root / 'resolution.json').write_text(json.dumps({'install': rows}))
            with self.assertRaises(LockError):
                verify(PINS, root)
            (wheels / next(iter(metadata.values()))['urls'][0]['filename']).unlink()
            with self.assertRaises(LockError):
                prepare(PINS, root, lookup=lambda n, v: metadata[n, v])


class WorkflowTests(unittest.TestCase):
    def test_only_reviewed_public_pr_canary_without_privileged_execution(self):
        doc = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(set(doc['on']), {'pull_request'})
        self.assertEqual(doc['permissions'], {'contents': 'read'})
        self.assertEqual(set(doc['jobs']), {'candidate'})
        job = doc['jobs']['candidate']
        self.assertEqual(job['if'].split(' && '), [
            "github.repository == 'edithatogo/repository-standards'",
            "github.event_name == 'pull_request'",
            'github.event.pull_request.head.repo.full_name == github.repository',
            "github.base_ref == 'main'", 'github.run_attempt == 1'])
        self.assertEqual(job['runs-on'], 'ubuntu-24.04')
        self.assertEqual(job['timeout-minutes'], '25')
        self.assertNotIn('environment', job)
        self.assertNotIn('permissions', job)
        for step in job['steps']:
            self.assertNotIn('secrets.', str(step))
            self.assertNotIn('continue-on-error', step)
            if 'uses' in step:
                self.assertRegex(step['uses'], r'^[\w/-]+@[0-9a-f]{40}$')
            if 'run' in step:
                checked = subprocess.run(['bash', '-n'], input=step['run'], text=True,
                                         capture_output=True, timeout=5)
                self.assertEqual(checked.returncode, 0, checked.stderr)
        text = WORKFLOW.read_text()
        self.assertIn('persist-credentials: false', text)
        self.assertIn('--only-binary=:all:', text)
        self.assertIn('google-colab-cli==0.8.1', text)
        self.assertIn('--network=none --read-only --cap-drop=ALL', text)
        self.assertIn('install --dry-run --ignore-installed', text)
        self.assertIn('--require-hashes --no-index', text)
        self.assertIn('colab-evidence/', text)
        self.assertNotIn('COLAB_ADC_JSON', text)
        self.assertNotIn('id-token: write', text)
        self.assertNotIn('gh run rerun', text)
