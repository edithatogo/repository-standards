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

    def test_audit_ignores_caller_project_and_home_configuration(self):
        import os
        script = DOCUMENT['jobs']['advisory-audit']['steps'][-1]['run']
        with TemporaryDirectory() as root:
            base = Path(root)
            checkout = base / 'checkout'
            checkout.mkdir()
            (checkout / '.cargo').mkdir()
            home = base / 'caller-home'
            home.mkdir()
            for config in (checkout / '.cargo/audit.toml', home / 'audit.toml'):
                config.write_text('[advisories]\nignore = ["RUSTSEC-EXAMPLE"]\n')
            (checkout / 'Cargo.toml').write_text('[package]\nname = "fixture"\nversion = "0.1.0"\n')
            (checkout / 'Cargo.lock').write_text('version = 4\n')
            subprocess.run(['git', 'init', '-q', str(checkout)], check=True)
            subprocess.run(['git', '-C', str(checkout), 'add', 'Cargo.lock'], check=True)
            tools = base / 'bin'
            tools.mkdir()
            cargo = tools / 'cargo'
            cargo.write_text("""#!/bin/bash
set -eu
case "$1" in
  locate-project) printf '%s/Cargo.toml\\n' "$PWD" ;;
  metadata|--version) ;;
  audit)
    [[ ! -e .cargo/audit.toml && ! -e "$CARGO_HOME/audit.toml" ]]
    [[ "$CARGO_HOME" == "$PWD/cargo-home" ]]
    [[ -f Cargo.lock ]]
    ;;
  *) exit 8 ;;
esac
""")
            cargo.chmod(0o755)
            rustc = tools / 'rustc'
            rustc.write_text('#!/bin/sh\nexit 0\n')
            rustc.chmod(0o755)
            result = subprocess.run(['bash', '-euo', 'pipefail', '-c', script],
                                    env={**os.environ, 'PATH': str(tools) + os.pathsep + os.environ['PATH'],
                                         'RUNNER_TEMP': root, 'CARGO_HOME': str(home),
                                         'GITHUB_WORKSPACE': str(checkout),
                                         'AUDIT_DIRECTORY': '.', 'ALLOW_LIBRARY_LOCK': 'false'},
                                    capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr.decode())
