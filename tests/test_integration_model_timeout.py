"""Exercise the workflow's timeout argv with harmless native processes."""

import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import subprocess
import sys
import unittest
from unittest import mock

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github/workflows/local-integration-model-benchmark.yml'
TIMEOUT = shutil.which('timeout')


@unittest.skipUnless(os.name == 'posix' and TIMEOUT, 'native POSIX timeout required')
class IntegrationModelTimeoutTests(unittest.TestCase):
    def _scaled_timeout_prefix(self):
        workflow = yaml.safe_load(WORKFLOW.read_text(encoding='utf-8'))
        steps = workflow['jobs']['cpu-benchmark']['steps']
        script = next(step['run'] for step in steps
                      if step.get('name') == 'Run inference without network or credentials')
        line = next(line for line in script.splitlines()
                    if re.match(r'^\s*timeout\s+', line))
        argv = shlex.split(line.rstrip().removesuffix('\\'))
        command = argv.index('$RUNNER_TEMP/model-venv/bin/python')
        prefix = argv[:command]
        prefix[0] = TIMEOUT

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
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.communicate(timeout=2)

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
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.communicate(timeout=2)


if __name__ == '__main__':
    unittest.main()
