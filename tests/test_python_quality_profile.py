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

    def test_ty_uses_sha256_verified_release_binary(self):
        step = next(s for s in DOCUMENT['jobs']['quality']['steps']
                    if s.get('name') == 'Profile-specific type checking')
        command = step['run']
        self.assertIn('ty)', command)
        self.assertIn('https://github.com/astral-sh/ty/releases/download/1.5.0/ty-x86_64-unknown-linux-gnu.tar.gz', command)
        self.assertIn('de0fbbcdecc1de7c6afc6f27719e342786113836ee1dc493c998b5a311e95e2e', command)
        self.assertIn('"$root/ty" check .', command)

    def test_type_check_install_requires_tracked_hashed_wheel_lock(self):
        step = next(s for s in DOCUMENT['jobs']['quality']['steps']
                    if s.get('name') == 'Profile-specific type checking')
        command = step['run']
        self.assertNotIn("pip install -e", command)
        self.assertIn('git ls-files --error-unmatch requirements-audit.txt', command)
        self.assertIn('[[ -f requirements-audit.txt && ! -L requirements-audit.txt ]]', command)
        self.assertIn('--require-hashes', command)
        self.assertIn('--only-binary=:all:', command)
        self.assertIn('--no-deps', command)
        self.assertIn('-r requirements-audit.txt', command)
        self.assertIn('-m pip check', command)
        self.assertIn('-m venv', command)

    def test_type_check_missing_or_untracked_lock_cannot_install(self):
        import os

        step = next(s for s in DOCUMENT['jobs']['quality']['steps']
                    if s.get('name') == 'Profile-specific type checking')
        with TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(['git', 'init', '-q', directory], check=True)
            # A stub records any Python process, including venv creation.
            # Missing/untracked input must hold before invoking it.
            bin_dir = root / 'bin'
            bin_dir.mkdir()
            stub = bin_dir / 'python'
            stub.write_text('#!/bin/sh\nprintf called > "$CALLS"\nexit 99\n')
            stub.chmod(0o755)
            calls = root / 'calls'
            environment = {**os.environ, 'PATH': str(bin_dir) + ':' + os.environ['PATH'],
                           'RUNNER_TEMP': directory, 'CALLS': str(calls),
                           'GITHUB_PATH': str(root / 'github-path')}
            for selection, expected in (('none', True), ('mypy', False), ('pyright', False)):
                with self.subTest(selection=selection):
                    result = subprocess.run(['bash', '-euo', 'pipefail', '-c', step['run']],
                                            cwd=root, env={**environment, 'TYPE_CHECKER': selection},
                                            capture_output=True, timeout=15)
                    self.assertEqual(result.returncode == 0, expected)
                    self.assertFalse(calls.exists())
            (root / 'requirements-audit.txt').write_text('synthetic==1.0 --hash=sha256:' + 'a' * 64 + '\n')
            result = subprocess.run(['bash', '-euo', 'pipefail', '-c', step['run']], cwd=root,
                                    env={**environment, 'TYPE_CHECKER': 'mypy'}, capture_output=True,
                                    timeout=15)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(calls.exists())

    def test_lock_rejects_direct_sources_and_pip_option_overrides(self):
        import os
        import shlex
        import sys

        step = next(s for s in DOCUMENT['jobs']['quality']['steps']
                    if s.get('name') == 'Profile-specific type checking')
        digest = 'a' * 64
        valid = 'synthetic==1.0 --hash=sha256:' + digest + '\n'
        with TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(['git', 'init', '-q', directory], check=True)
            bin_dir = root / 'bin'
            bin_dir.mkdir()
            stub = bin_dir / 'python'
            stub.write_text('#!/bin/sh\nif [ "$1" = "-I" ] && [ "$2" = "-S" ] && [ "$3" = "-" ]; then\n'
                            '  exec ' + shlex.quote(sys.executable) + ' "$@"\nfi\n'
                            'printf called > "$CALLS"\nexit 99\n')
            stub.chmod(0o755)
            calls = root / 'calls'
            lock = root / 'requirements-audit.txt'
            env = {**os.environ, 'PATH': str(bin_dir) + ':' + os.environ['PATH'],
                   'RUNNER_TEMP': directory, 'CALLS': str(calls), 'TYPE_CHECKER': 'mypy',
                   'GITHUB_PATH': str(root / 'github-path')}
            for extra in (
                'demo @ file:///tmp/demo-1.0.tar.gz --hash=sha256:' + digest + '\n',
                'https://example.invalid/demo-1.0.tar.gz --hash=sha256:' + digest + '\n',
                '--no-binary=:all:\n',
                'demo==1.0 ; python_version > "3" --no-binary=:all: --hash=sha256:' + digest + '\n',
                '--no-bin\\\nary=:all:\n',
                '# comment\\\n--no-binary=:all:\n',
                'demo==1.0 --hash=sha256:' + digest + ' # comment\\\n--no-binary=:all:\n',
                'demo==$' + '{UNVERIFIED_VERSION} --hash=sha256:' + digest + '\n',
                'demo==1.0\n',
            ):
                with self.subTest(extra=extra):
                    lock.write_text(valid + extra)
                    subprocess.run(['git', 'add', 'requirements-audit.txt'], cwd=root, check=True)
                    result = subprocess.run(['bash', '-euo', 'pipefail', '-c', step['run']],
                                            cwd=root, env=env, capture_output=True, timeout=15)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse(calls.exists(), 'installer reached for unsafe lock')
            lock.write_text('# pip-compile style lock\n'
                            'synthetic==1.0 ; python_version >= "3.12" \\\n'
                            '    --hash=sha256:' + digest + ' \\\n'
                            '    --hash=sha256:' + 'b' * 64 + '\n')
            subprocess.run(['git', 'add', 'requirements-audit.txt'], cwd=root, check=True)
            result = subprocess.run(['bash', '-euo', 'pipefail', '-c', step['run']],
                                    cwd=root, env=env, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 99)
            self.assertTrue(calls.exists(), 'valid hash lock did not reach venv setup')
