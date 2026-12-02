"""Behavioral checks for the private hosted test interpreter."""

import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
import venv


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/prepare_ci_python.py'


class PrepareCiPythonTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='ci-python-test-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.path_file = self.root / 'github-path'
        self.path_file.write_text('existing-path\n')
        self.target = self.root / 'standards-test-python'

    def invoke(self, *, executable=None, extra_env=None, arguments=()):
        env = dict(os.environ)
        env.update(GITHUB_ACTIONS='true', RUNNER_TEMP=str(self.root),
                   GITHUB_PATH=str(self.path_file))
        env.update(extra_env or {})
        return subprocess.run(
            [str(executable or sys.executable), '-I', '-S', '-B', str(SCRIPT),
             *arguments], env=env, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=45, check=False)

    def assert_refused(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(result.stdout)['status'], 'held')
        self.assertEqual(self.path_file.read_text(), 'existing-path\n')
        self.assertNotIn(str(self.root), result.stdout + result.stderr)

    def test_copies_unsafe_parent_runtime_without_mutating_source(self):
        source = self.root / 'source-python'
        venv.EnvBuilder(with_pip=False, symlinks=False).create(source)
        source_python = source / 'bin/python'
        source_python.chmod(0o777)
        source_python.parent.chmod(0o777)
        original = source_python.read_bytes()
        source_mode = source_python.stat().st_mode
        parent_mode = source_python.parent.stat().st_mode

        result = self.invoke(executable=source_python)

        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        receipt = json.loads(result.stdout)
        copied = self.target / 'bin/python'
        self.assertFalse(copied.is_symlink())
        self.assertEqual(copied.read_bytes(), original)
        self.assertEqual(receipt['python_sha256'], hashlib.sha256(original).hexdigest())
        self.assertEqual(receipt['python_version'], '3.15.2')
        self.assertIs(receipt['isolated_startup_verified'], True)
        self.assertIs(receipt['pip_included'], False)
        self.assertEqual(stat.S_IMODE(self.target.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(copied.parent.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(copied.stat().st_mode), 0o700)
        self.assertEqual(source_python.read_bytes(), original)
        self.assertEqual(source_python.stat().st_mode, source_mode)
        self.assertEqual(source_python.parent.stat().st_mode, parent_mode)
        self.assertEqual(self.path_file.read_text(),
                         f'existing-path\n{self.target}/bin\n')
        startup = subprocess.run(
            [str(copied), '-I', '-S', '-B', '-c',
             'import sys; print(sys.version_info[:3]); print(sys.flags.isolated, '
             'sys.flags.no_site, sys.flags.dont_write_bytecode)'],
            env={'PATH': os.defpath, 'LC_ALL': 'C'}, capture_output=True,
            text=True, timeout=15, check=False)
        self.assertEqual(startup.returncode, 0, startup.stderr)
        self.assertEqual(startup.stdout, '(3, 15, 2)\n1 1 1\n')

    def test_policy_copy_includes_offline_bundled_pip(self):
        result = self.invoke(arguments=('--with-pip',))
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIs(json.loads(result.stdout)['pip_included'], True)
        pip = subprocess.run(
            [str(self.target / 'bin/python'), '-I', '-m', 'pip', '--version'],
            env={'PATH': os.defpath, 'LC_ALL': 'C'}, capture_output=True,
            text=True, timeout=15, check=False)
        self.assertEqual(pip.returncode, 0, pip.stderr)
        self.assertTrue(pip.stdout.startswith('pip '), pip.stdout)
        self.assertIn(str(self.target), pip.stdout)

    def test_failed_isolated_probe_never_exports_partial_environment(self):
        bootstrap = '''import runpy, subprocess, sys
from unittest.mock import patch
namespace = runpy.run_path(sys.argv[1])
with patch('subprocess.run', return_value=subprocess.CompletedProcess([], 1, b'')):
    raise SystemExit(namespace['main']([]))
'''
        env = dict(os.environ, GITHUB_ACTIONS='true', RUNNER_TEMP=str(self.root),
                   GITHUB_PATH=str(self.path_file))
        result = subprocess.run(
            [sys.executable, '-I', '-S', '-B', '-c', bootstrap, str(SCRIPT)],
            env=env, text=True, capture_output=True, timeout=15, check=False)
        self.assert_refused(result)
        self.assertTrue(self.target.is_dir())
        self.assertEqual(stat.S_IMODE(self.target.stat().st_mode), 0o700)
        self.assert_refused(self.invoke())

    def test_existing_directory_is_not_reused_or_changed(self):
        self.target.mkdir()
        sentinel = self.target / 'keep'
        sentinel.write_bytes(b'unchanged')
        self.assert_refused(self.invoke())
        self.assertEqual(list(self.target.iterdir()), [sentinel])
        self.assertEqual(sentinel.read_bytes(), b'unchanged')

    def test_existing_symlink_does_not_touch_its_target(self):
        neighbour = self.root / 'neighbour'
        neighbour.mkdir()
        sentinel = neighbour / 'keep'
        sentinel.write_bytes(b'unchanged')
        self.target.symlink_to(neighbour, target_is_directory=True)
        self.assert_refused(self.invoke())
        self.assertTrue(self.target.is_symlink())
        self.assertEqual(list(neighbour.iterdir()), [sentinel])
        self.assertEqual(sentinel.read_bytes(), b'unchanged')

    def test_non_ci_invocation_does_not_prepare_runtime(self):
        self.assert_refused(self.invoke(extra_env={'GITHUB_ACTIONS': 'false'}))
        self.assertFalse(self.target.exists())

    def test_path_command_symlink_is_refused_before_creation(self):
        real = self.root / 'real-path'
        self.path_file.rename(real)
        self.path_file.symlink_to(real)
        self.assert_refused(self.invoke())
        self.assertFalse(self.target.exists())
        self.assertEqual(real.read_text(), 'existing-path\n')

    def test_temp_path_injection_and_symlink_are_refused(self):
        for name in ('bad\npath', 'linked-root'):
            with self.subTest(name=name):
                candidate = self.root / name
                if name == 'linked-root':
                    candidate.symlink_to(self.root, target_is_directory=True)
                else:
                    candidate.mkdir()
                self.assert_refused(self.invoke(extra_env={'RUNNER_TEMP': str(candidate)}))
                self.assertFalse(self.target.exists())

    def test_three_validation_jobs_prepare_before_dependencies_and_tests(self):
        expected = {
            'merge-conflict-qualification.yml': ('synthetic-repair', False),
            'policy-gate.yml': ('policy-gate', True),
            'estate-conformance.yml': ('validate-policy', True),
        }
        for filename, (job, pip) in expected.items():
            with self.subTest(filename=filename):
                raw = (ROOT / '.github/workflows' / filename).read_text()
                text = raw.split(f'\n  {job}:\n', 1)[1]
                lines = text.splitlines()
                next_job = next((i for i, line in enumerate(lines)
                                 if line.startswith('  ') and not line.startswith('   ')
                                 and line.endswith(':')), len(lines))
                job_text = '\n'.join(lines[:next_job])
                command = 'python -I -S -B scripts/prepare_ci_python.py'
                if pip:
                    command += ' --with-pip'
                self.assertIn(command, job_text)
                self.assertEqual(raw.count('scripts/prepare_ci_python.py\n') +
                                 raw.count('scripts/prepare_ci_python.py --with-pip\n'), 1)
                preparation = job_text.index(command)
                self.assertLess(job_text.index('actions/setup-python@'), preparation)
                self.assertLess(preparation, job_text.index('python -m unittest'))
                if pip:
                    self.assertLess(preparation, job_text.index('python -m pip install'))
                else:
                    self.assertNotIn('pip install', job_text)


if __name__ == '__main__':
    unittest.main()
