import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCUMENT = yaml.load((ROOT / '.github/workflows/rust-audit.yml').read_text(),
                     Loader=yaml.BaseLoader)


class RustAuditProfileTests(unittest.TestCase):
    def test_additive_read_only_workflow_and_pins(self):
        self.assertEqual(DOCUMENT['permissions'], {'contents': 'read'})
        job = DOCUMENT['jobs']['advisory-audit']
        self.assertNotIn('continue-on-error', job)
        self.assertEqual(job['steps'][0]['with']['persist-credentials'], 'false')
        for step in job['steps']:
            self.assertNotIn('continue-on-error', step)
            if 'uses' in step:
                self.assertRegex(step['uses'], r'@[0-9a-f]{40}$')
            if 'run' in step:
                subprocess.run(['bash', '-n', '-c', step['run']], check=True)
        self.assertIn('sha256sum --check --status', job['steps'][2]['run'])

    def test_lock_and_advisory_controls_are_fail_closed(self):
        inputs = DOCUMENT['on']['workflow_call']['inputs']
        self.assertEqual(inputs['generate-library-lock']['default'], 'false')
        script = DOCUMENT['jobs']['advisory-audit']['steps'][-1]['run']
        for clause in ('git ls-files --error-unmatch Cargo.lock',
                       'cargo locate-project --workspace --message-format plain',
                       'cargo metadata --locked --format-version 1',
                       'cargo audit --file Cargo.lock', 'sha256sum Cargo.lock'):
            self.assertIn(clause, script)
        self.assertNotIn('--ignore', script)
        self.assertNotIn('--no-fetch', script)

    def test_workspace_escape_fails_before_cargo_is_called(self):
        import os
        script = DOCUMENT['jobs']['advisory-audit']['steps'][-1]['run']
        with TemporaryDirectory() as root:
            checkout = Path(root) / 'checkout'
            checkout.mkdir()
            result = subprocess.run(['bash', '-euo', 'pipefail', '-c', script],
                                    env={**os.environ, 'GITHUB_WORKSPACE': str(checkout),
                                         'AUDIT_DIRECTORY': '..', 'ALLOW_LIBRARY_LOCK': 'true'},
                                    capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
