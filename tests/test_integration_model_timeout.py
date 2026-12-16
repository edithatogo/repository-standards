"""Exercise the workflow's timeout argv with harmless native processes."""

import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
import unittest
from unittest import mock

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github/workflows/local-integration-model-benchmark.yml'
TIMEOUT = shutil.which('gnutimeout') or shutil.which('timeout')


def qualified_timeout():
    """Match the workflow's explicit GNU provider, independent of OS defaults."""
    executable = shutil.which('gnutimeout') or shutil.which('timeout')
    if not executable:
        raise AssertionError('GNU timeout is required for process-group cleanup')
    result = subprocess.run(
        [executable, '--version'], capture_output=True, text=True, timeout=2,
        env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'},
    )
    if (result.returncode != 0 or not result.stdout.startswith(
            ('timeout (GNU coreutils) ', 'gnutimeout (GNU coreutils) '))):
        raise AssertionError('GNU timeout is required for process-group cleanup')
    return executable, result.stdout.splitlines()[0]


class TimeoutProviderTests(unittest.TestCase):
    def test_prefers_the_verified_gnu_alternative(self):
        with mock.patch.object(shutil, 'which', side_effect=lambda name: '/usr/bin/' + name), \
                mock.patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess(
                    [], 0, 'timeout (GNU coreutils) 9.7\n', '')) as probe:
            self.assertEqual(qualified_timeout(),
                             ('/usr/bin/gnutimeout', 'timeout (GNU coreutils) 9.7'))
        self.assertEqual(probe.call_args.args[0], ['/usr/bin/gnutimeout', '--version'])

    def test_verified_gnu_default_remains_supported(self):
        with mock.patch.object(shutil, 'which', side_effect=lambda name:
                               '/usr/bin/timeout' if name == 'timeout' else None), \
                mock.patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess(
                    [], 0, 'timeout (GNU coreutils) 9.4\n', '')):
            self.assertEqual(qualified_timeout()[0], '/usr/bin/timeout')

    def test_unknown_failed_or_missing_provider_is_refused(self):
        for status, version in ((0, 'timeout (uutils coreutils) 0.10.0\n'),
                                (0, 'unknown\n'), (1, 'timeout (GNU coreutils) 9.7\n')):
            with self.subTest(status=status, version=version), \
                    mock.patch.object(shutil, 'which', return_value='/usr/bin/timeout'), \
                    mock.patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess(
                        [], status, version, '')):
                with self.assertRaisesRegex(AssertionError, 'GNU timeout is required'):
                    qualified_timeout()
        with mock.patch.object(shutil, 'which', return_value=None):
            with self.assertRaisesRegex(AssertionError, 'GNU timeout is required'):
                qualified_timeout()

    def test_workflow_selects_and_verifies_the_same_provider(self):
        workflow = yaml.safe_load(WORKFLOW.read_text(encoding='utf-8'))
        script = next(step['run'] for step in workflow['jobs']['cpu-benchmark']['steps']
                      if step.get('name') == 'Run inference without network or credentials')
        self.assertIn('timeout_bin="$(command -v gnutimeout || command -v timeout)"', script)
        self.assertIn('timeout_version="$("$timeout_bin" --version)"', script)
        self.assertIn('"timeout (GNU coreutils) "*|"gnutimeout (GNU coreutils) "*) ;;', script)
        self.assertIn("'GNU timeout is required for process-group cleanup' >&2; exit 2", script)
        self.assertIn('"$timeout_bin" --kill-after=5s 180s', script)


@unittest.skipUnless(os.name == 'posix' and TIMEOUT, 'native POSIX timeout required')
class IntegrationModelTimeoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.timeout, version = qualified_timeout()
        print(f'Qualified timeout provider: {cls.timeout}; {version}', flush=True)

    def _scaled_timeout_prefix(self):
        workflow = yaml.safe_load(WORKFLOW.read_text(encoding='utf-8'))
        steps = workflow['jobs']['cpu-benchmark']['steps']
        script = next(step['run'] for step in steps
                      if step.get('name') == 'Run inference without network or credentials')
        line = next(line for line in script.splitlines()
                    if re.match(r'^\s*"\$timeout_bin"\s+', line))
        argv = shlex.split(line.rstrip().removesuffix('\\'))
        command = argv.index('$RUNNER_TEMP/model-venv/bin/python')
        prefix = argv[:command]
        prefix[0] = self.timeout

        def seconds(value):
            match = re.fullmatch(r'(\d+(?:\.\d+)?)([smhd]?)', value)
            self.assertIsNotNone(match, 'timeout duration must be explicit and bounded')
            return float(match[1]) * {'': 1, 's': 1, 'm': 60, 'h': 3600, 'd': 86400}[match[2]]

        duration = seconds(prefix[-1])
        self.assertGreater(duration, 0)
        self.assertLessEqual(duration, 180)
        prefix[-1] = f'{duration / 100}s'
        for index, option in enumerate(prefix[1:-1], start=1):
            self.assertTrue(option.startswith('--kill-after='), 'unexpected timeout option')
            grace = seconds(option.split('=', 1)[1])
            self.assertGreater(grace, 0)
            self.assertLessEqual(grace, 5)
            prefix[index] = f'--kill-after={grace / 100}s'
        return prefix

    def _run(self, code):
        command = self._scaled_timeout_prefix() + [sys.executable, '-I', '-c', code]
        process = subprocess.Popen(
            command, start_new_session=True,
            env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        try:
            stdout, stderr = process.communicate(timeout=5)
            return process.returncode, stdout, stderr
        except subprocess.TimeoutExpired:
            self.fail('workflow timeout did not forcibly stop the synthetic process group')
        finally:
            self._cleanup(process)

    @staticmethod
    def _cleanup(process):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except PermissionError:
            # A dying descendant can briefly produce EPERM on macOS.
            # Require a reaped leader and an absent group before accepting it.
            if process.returncode is None:
                raise
            time.sleep(0.05)
            try:
                os.killpg(process.pid, 0)
            except ProcessLookupError:
                pass
            else:
                raise
        process.communicate(timeout=2)

    def test_cleanup_requires_verified_absence_after_permission_error(self):
        process = mock.Mock(pid=123, returncode=0)
        with mock.patch.object(os, 'killpg', side_effect=[PermissionError, ProcessLookupError]) as send:
            self._cleanup(process)
        self.assertEqual(send.call_args_list, [mock.call(123, signal.SIGKILL), mock.call(123, 0)])
        process.communicate.assert_called_once_with(timeout=2)
        for status, responses in ((None, [PermissionError]), (0, [PermissionError, None]),
                                  (0, [PermissionError, PermissionError])):
            with self.subTest(status=status, responses=responses), self.assertRaises(PermissionError):
                with mock.patch.object(os, 'killpg', side_effect=responses):
                    self._cleanup(mock.Mock(pid=123, returncode=status))

    def test_ordinary_exit_status_and_output_are_preserved(self):
        for status in (0, 23):
            with self.subTest(status=status):
                result, stdout, stderr = self._run(
                    f'import sys; print("ordinary"); sys.exit({status})')
                self.assertEqual(result, status)
                self.assertEqual(stdout, b'ordinary\n')
                self.assertEqual(stderr, b'')

    def test_term_ignoring_child_is_forcibly_stopped(self):
        result, stdout, _ = self._run(
            'import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); '
            'print("child-ready", flush=True); time.sleep(30)')
        self.assertIn(result, (-signal.SIGKILL, 128 + signal.SIGKILL))
        self.assertEqual(stdout, b'child-ready\n')

    def test_term_ignoring_process_group_is_forcibly_stopped(self):
        child = ('import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); '
                 'print("descendant-ready", flush=True); time.sleep(30)')
        code = (
            'import signal,subprocess,sys,time; '
            'signal.signal(signal.SIGTERM, signal.SIG_IGN); '
            f'subprocess.Popen([sys.executable, "-I", "-c", {child!r}]); '
            'print("parent-ready", flush=True); time.sleep(30)'
        )
        result, stdout, _ = self._run(code)
        self.assertIn(result, (-signal.SIGKILL, 128 + signal.SIGKILL))
        self.assertEqual(set(stdout.splitlines()), {b'parent-ready', b'descendant-ready'})

    def test_fixture_cleanup_after_monitored_parent_exits(self):
        processes = []
        real_popen = subprocess.Popen

        def capture(*args, **kwargs):
            process = real_popen(*args, **kwargs)
            processes.append(process)
            return process

        child = ('import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); '
                 'print("descendant-ready", flush=True); time.sleep(30)')
        code = ('import subprocess,sys; '
                f'subprocess.Popen([sys.executable, "-I", "-c", {child!r}])')
        try:
            with mock.patch.object(subprocess, 'Popen', side_effect=capture):
                with self.assertRaisesRegex(AssertionError, 'did not forcibly stop'):
                    self._run(code)
            self.assertEqual(len(processes), 1)
            self.assertEqual(processes[0].returncode, 0)
            self.assertTrue(processes[0].stdout.closed)
            self.assertTrue(processes[0].stderr.closed)
        finally:
            # Also bound cleanup when the fixture implementation regresses.
            for process in processes:
                self._cleanup(process)


if __name__ == '__main__':
    unittest.main()
