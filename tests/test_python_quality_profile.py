import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCUMENT = yaml.load((ROOT / '.github/workflows/python-quality.yml').read_text(),
                     Loader=yaml.BaseLoader)


class PythonQualityProfileTests(unittest.TestCase):
    def test_source_permissions_and_immutable_actions(self):
        self.assertEqual(DOCUMENT['permissions'], {'contents': 'read'})
        for job in DOCUMENT['jobs'].values():
            self.assertNotIn('secrets', job)
            self.assertNotIn('continue-on-error', job)
            for step in job['steps']:
                self.assertNotIn('continue-on-error', step)
                if 'uses' in step:
                    self.assertRegex(step['uses'], r'@[0-9a-f]{40}$')
                    if step['uses'].startswith('actions/checkout@'):
                        self.assertEqual(step['with']['persist-credentials'], 'false')
                if 'run' in step:
                    self.assertNotIn('${{ inputs.', step['run'])

    def test_audit_is_explicit_public_and_strict(self):
        audit = DOCUMENT['jobs']['dependency-audit']
        self.assertIn('inputs.audit-public-dependencies', audit['if'])
        self.assertIn("visibility == 'public'", audit['if'])
        quality_python = DOCUMENT['jobs']['quality']['steps'][1]['with']['python-version']
        self.assertEqual(audit['steps'][1]['with']['python-version'], quality_python)
        self.assertEqual(quality_python, '${{ inputs.python-version }}')
        options = audit['steps'][-1]['with']
        self.assertEqual(options['inputs'], 'requirements-audit.txt')
        self.assertEqual(options['no-deps'], 'true')
        self.assertEqual(options['require-hashes'], 'true')
        self.assertEqual(options['internal-be-careful-extra-flags'], '--strict')

    def test_repeated_generation_accepts_equal_and_rejects_drift_or_empty(self):
        step = next(s for s in DOCUMENT['jobs']['quality']['steps']
                    if s.get('name') == 'Repeat generated artifact command')
        with TemporaryDirectory() as directory:
            subprocess.run(['git', 'init', '-q', directory], check=True)
            subprocess.run(['git', '-C', directory, '-c', 'user.name=Fixture',
                            '-c', 'user.email=fixture@example.invalid', 'commit',
                            '--allow-empty', '-qm', 'fixture'], check=True)
            for command, success in (
                ('printf stable > "$OUTPUT_DIR/result.txt"', True),
                ('printf %s "$OUTPUT_DIR" > "$OUTPUT_DIR/result.txt"', False),
                (':', False),
                ('ln -s /dev/null "$OUTPUT_DIR/result.txt"', False),
            ):
                with self.subTest(command=command):
                    import os
                    result = subprocess.run(
                        ['bash', '-euo', 'pipefail', '-c', step['run']],
                        cwd=directory, env={**os.environ, 'RUNNER_TEMP': directory,
                                            'GENERATE': command},
                        capture_output=True, timeout=15)
                    self.assertEqual(result.returncode == 0, success)
