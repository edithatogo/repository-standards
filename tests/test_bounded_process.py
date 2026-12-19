"""Native evidence distinguishing actual deadlines from ordinary CLI failures,
and B01 conformance checks separating PGID-scoped RSS sampling from single-PID polling.
"""

import subprocess
import sys
import unittest
from unittest.mock import patch

import bounded_execution_conformance as conformance
import bounded_process


CANONICAL_PGID_RUNNER = """\
import os
import signal
import subprocess
import time

def run(cmd, log_path, rss_limit_bytes=4 * 1024 ** 3, timeout_s=2400):
    deadline = time.monotonic() + timeout_s
    with open(log_path, 'wb') as log_file:
        proc = subprocess.Popen(cmd, stdout=log_file, stderr=subprocess.STDOUT, start_new_session=True)
        pgid = proc.pid
        try:
            while proc.poll() is None:
                out = subprocess.check_output(['ps', '-o', 'pid=,rss=', '-g', str(pgid)], text=True)
                total_rss = sum(int(line.split()[1]) * 1024 for line in out.splitlines() if line.strip())
                if total_rss > rss_limit_bytes or time.monotonic() > deadline:
                    os.killpg(pgid, signal.SIGTERM)
                    raise SystemExit(124)
                time.sleep(0.5)
        finally:
            if proc.poll() is None:
                os.killpg(pgid, signal.SIGKILL)
"""

SINGLE_PID_PS_RUNNER = """\
import os
import signal
import subprocess
import time

def run(cmd, log_path):
    with open(log_path, 'wb') as log_file:
        proc = subprocess.Popen(cmd, stdout=log_file, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while proc.poll() is None:
                out = subprocess.check_output(['ps', '-o', 'rss=', '-p', str(proc.pid)], text=True)
                if int(out.strip() or '0') * 1024 > 4 * 1024 ** 3:
                    os.killpg(proc.pid, signal.SIGTERM)
                    raise SystemExit(124)
                time.sleep(0.5)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
"""

COMMENT_SPOOFED_SINGLE_PID_RUNNER = """\
\"\"\"Docstring claiming ps -o pid=,rss= -g <pgid> conformance.\"\"\"
import os
import signal
import subprocess

# Comment mentioning ps -o pid=,rss= -g pgid
def run(cmd):
    proc = subprocess.Popen(cmd, start_new_session=True)
    out = subprocess.check_output(['ps', '-p', str(proc.pid), '-o', 'pid=,rss='], text=True)
    os.killpg(proc.pid, signal.SIGTERM)
    return out
"""

LOG_ONLY_SPOOFED_PGID_RUNNER = """\
import logging
import os
import signal
import subprocess

def run(cmd):
    logging.info("Expected sampler: ps -o pid=,rss= -g <pgid>")
    print("Expected sampler: ps -o pid=,rss= -g <pgid>")
    proc = subprocess.Popen(cmd, start_new_session=True)
    try:
        proc.wait()
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
"""

CONFORMANT_WITH_PROHIBITED_WARNING_RUNNER = """\
import logging
import os
import signal
import subprocess

def run(cmd):
    logging.warning("Do not use ps -o rss= -p <pid> or /proc/<pid>/status")
    proc = subprocess.Popen(cmd, start_new_session=True)
    pgid = proc.pid
    out = subprocess.check_output(["ps", "-o", "pid=,rss=", "-g", str(pgid)], text=True)
    os.killpg(pgid, signal.SIGTERM)
    return out
"""

RESOLVED_VAR_PGID_RUNNER = """\
import os
import signal
import subprocess

def run(cmd):
    proc = subprocess.Popen(cmd, start_new_session=True)
    pgid = proc.pid
    sampler_cmd = ["ps", "-o", "pid=,rss=", "-g", str(pgid)]
    out = subprocess.check_output(sampler_cmd, text=True)
    os.killpg(pgid, signal.SIGTERM)
    return out
"""

RESOLVED_VAR_SINGLE_PID_RUNNER = """\
import os
import signal
import subprocess

def run(cmd):
    proc = subprocess.Popen(cmd, start_new_session=True)
    pid = proc.pid
    sampler_cmd = ["ps", "-o", "rss=", "-p", str(pid)]
    out = subprocess.check_output(sampler_cmd, text=True)
    os.killpg(pid, signal.SIGTERM)
    return out
"""

HELPER_WRAPPER_PGID_RUNNER = """\
import os
import signal
import subprocess

PS_PREFIX = ["ps", "-o", "pid=,rss="]

def _capture(command):
    return subprocess.check_output(command, text=True)

def run(cmd):
    proc = subprocess.Popen(cmd, start_new_session=True)
    pgid = proc.pid
    out = _capture(PS_PREFIX + ["-g", str(pgid)])
    os.killpg(pgid, signal.SIGTERM)
    return out
"""

PSUTIL_SINGLE_PID_RUNNER = """\
import os
import signal
import subprocess
import psutil

def run(cmd):
    proc = subprocess.Popen(cmd, start_new_session=True)
    rss = psutil.Process(proc.pid).memory_info().rss
    os.killpg(proc.pid, signal.SIGTERM)
    return rss
"""

PROC_SINGLE_PID_RUNNER = """\
import os
import signal
import subprocess

def run(cmd):
    proc = subprocess.Popen(cmd, start_new_session=True)
    data = open(f'/proc/{proc.pid}/status').read()
    os.killpg(proc.pid, signal.SIGTERM)
    return data
"""

GETRUSAGE_RUNNER = """\
import os
import resource
import signal
import subprocess

def run(cmd):
    proc = subprocess.Popen(cmd, start_new_session=True)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    os.killpg(proc.pid, signal.SIGTERM)
    return usage
"""

MISSING_SESSION_RUNNER = """\
import os
import signal
import subprocess

def run(cmd):
    proc = subprocess.Popen(cmd)
    subprocess.check_output(['ps', '-o', 'pid=,rss=', '-g', str(proc.pid)], text=True)
    os.killpg(proc.pid, signal.SIGTERM)
"""

LEADER_ONLY_KILL_RUNNER = """\
import subprocess

def run(cmd):
    proc = subprocess.Popen(cmd, start_new_session=True)
    subprocess.check_output(['ps', '-o', 'pid=,rss=', '-g', str(proc.pid)], text=True)
    proc.kill()
"""

ALT_FLAG_ORDER_AND_NEG_KILL_RUNNER = """\
import os
import signal
import subprocess

def run(cmd):
    proc = subprocess.Popen(cmd, start_new_session=True)
    ps_cmd = ('ps', '-g', str(proc.pid), '-o', 'pid=,rss=')
    subprocess.check_output(ps_cmd, text=True)
    os.kill(-proc.pid, signal.SIGTERM)
"""


class ProcessOutcomeTests(unittest.TestCase):
    def invoke(self, body, *, timeout=0.2, limit=64):
        children = []
        popen = subprocess.Popen
        def start(*args, **kwargs):
            child = popen(*args, **kwargs)
            children.append(child)
            return child
        try:
            with patch.object(bounded_process.subprocess, 'Popen', side_effect=start):
                return bounded_process.run_bounded(
                    [sys.executable, '-I', '-S', '-c', body], env={},
                    timeout=timeout, limit=limit)
        finally:
            self.assertEqual(len(children), 1)
            self.assertIsNotNone(children[0].returncode)
            self.assertTrue(children[0].stdout.closed)

    def test_silent_native_child_expires_at_the_read_deadline(self):
        with self.assertRaisesRegex(bounded_process.ProcessTimeout, '^process_timeout$'):
            self.invoke('import time; time.sleep(30)')

    def test_child_closing_output_still_expires_while_waiting_for_exit(self):
        with self.assertRaisesRegex(bounded_process.ProcessTimeout, '^process_timeout$'):
            self.invoke('import os,time; os.close(1); time.sleep(30)')

    def test_delayed_nonzero_exit_is_not_a_timeout(self):
        with self.assertRaises(bounded_process.ProcessError) as caught:
            self.invoke('import time,sys; time.sleep(0.1); sys.exit(7)', timeout=2)
        self.assertIs(type(caught.exception), bounded_process.ProcessError)
        self.assertEqual(str(caught.exception), 'process_unavailable')

    def test_excess_output_is_not_a_timeout(self):
        with self.assertRaises(bounded_process.ProcessError) as caught:
            self.invoke('import os,time; os.write(1,b"x"*65); time.sleep(30)')
        self.assertIs(type(caught.exception), bounded_process.ProcessError)
        self.assertEqual(str(caught.exception), 'process_unavailable')


class PgidConformanceTests(unittest.TestCase):
    def test_canonical_pgid_group_runner_passes_structural_conformance(self):
        result = conformance.assess_pgid_runner_conformance(CANONICAL_PGID_RUNNER)
        self.assertTrue(result['conformant'])
        self.assertEqual(result['sampling_scope'], 'pgid_group')
        self.assertEqual(result['violations'], [])
        self.assertTrue(all(result['checks'].values()))
        self.assertFalse(result['runtime_verified'])

    def test_alternate_ps_flag_order_and_negative_pid_kill_pass(self):
        result = conformance.assess_pgid_runner_conformance(ALT_FLAG_ORDER_AND_NEG_KILL_RUNNER)
        self.assertTrue(result['conformant'])
        self.assertEqual(result['sampling_scope'], 'pgid_group')
        self.assertEqual(result['violations'], [])
        self.assertFalse(result['runtime_verified'])

    def test_log_only_diagnostic_string_does_not_satisfy_pgid_sampling(self):
        result = conformance.assess_pgid_runner_conformance(LOG_ONLY_SPOOFED_PGID_RUNNER)
        self.assertFalse(result['conformant'])
        self.assertEqual(result['sampling_scope'], 'unknown')
        self.assertIn('missing_pgid_rss_sampling', result['violations'])
        self.assertFalse(result['checks']['pgid_group_rss_sampling'])
        self.assertFalse(result['runtime_verified'])

    def test_conformant_runner_logging_prohibited_single_pid_warning_still_passes(self):
        result = conformance.assess_pgid_runner_conformance(CONFORMANT_WITH_PROHIBITED_WARNING_RUNNER)
        self.assertTrue(result['conformant'])
        self.assertEqual(result['sampling_scope'], 'pgid_group')
        self.assertEqual(result['violations'], [])
        self.assertTrue(result['checks']['single_pid_polling_absent'])
        self.assertFalse(result['runtime_verified'])

    def test_resolved_local_variable_and_helper_wrapper_commands_are_classified_accurately(self):
        pgid_var = conformance.assess_pgid_runner_conformance(RESOLVED_VAR_PGID_RUNNER)
        self.assertTrue(pgid_var['conformant'])
        self.assertEqual(pgid_var['sampling_scope'], 'pgid_group')
        self.assertEqual(pgid_var['violations'], [])

        wrapper = conformance.assess_pgid_runner_conformance(HELPER_WRAPPER_PGID_RUNNER)
        self.assertTrue(wrapper['conformant'])
        self.assertEqual(wrapper['sampling_scope'], 'pgid_group')
        self.assertEqual(wrapper['violations'], [])

        single_var = conformance.assess_pgid_runner_conformance(RESOLVED_VAR_SINGLE_PID_RUNNER)
        self.assertFalse(single_var['conformant'])
        self.assertEqual(single_var['sampling_scope'], 'single_pid')
        self.assertIn('single_pid_rss_polling', single_var['violations'])

    def test_single_pid_polling_variants_are_rejected(self):
        cases = (
            ('ps_minus_p', SINGLE_PID_PS_RUNNER),
            ('comment_spoofed_ps_minus_p', COMMENT_SPOOFED_SINGLE_PID_RUNNER),
            ('psutil_single_pid', PSUTIL_SINGLE_PID_RUNNER),
            ('proc_single_pid', PROC_SINGLE_PID_RUNNER),
            ('getrusage', GETRUSAGE_RUNNER),
        )
        for name, source in cases:
            with self.subTest(fixture=name):
                result = conformance.assess_pgid_runner_conformance(source)
                self.assertFalse(result['conformant'])
                self.assertEqual(result['sampling_scope'], 'single_pid')
                self.assertIn('single_pid_rss_polling', result['violations'])
                self.assertFalse(result['checks']['single_pid_polling_absent'])
                self.assertFalse(result['runtime_verified'])

    def test_missing_isolated_session_and_leader_only_kill_are_rejected(self):
        no_session = conformance.assess_pgid_runner_conformance(MISSING_SESSION_RUNNER)
        self.assertFalse(no_session['conformant'])
        self.assertIn('missing_isolated_session', no_session['violations'])
        self.assertFalse(no_session['checks']['isolated_session'])

        leader_only = conformance.assess_pgid_runner_conformance(LEADER_ONLY_KILL_RUNNER)
        self.assertFalse(leader_only['conformant'])
        self.assertIn('missing_pgid_termination', leader_only['violations'])
        self.assertFalse(leader_only['checks']['pgid_group_termination'])

    def test_invalid_syntax_and_invalid_inputs_fail_closed(self):
        bad_syntax = conformance.assess_pgid_runner_conformance('def broken(:\n')
        self.assertFalse(bad_syntax['conformant'])
        self.assertEqual(bad_syntax['sampling_scope'], 'unknown')
        self.assertEqual(bad_syntax['violations'], ['invalid_syntax'])
        self.assertFalse(bad_syntax['runtime_verified'])

        for invalid in ('', '   ', None, 123, 'x' * (conformance.MAX_SOURCE_BYTES + 1)):
            with self.subTest(invalid=type(invalid).__name__):
                with self.assertRaisesRegex(bounded_process.ProcessError, '^invalid_runner_source$'):
                    conformance.assess_pgid_runner_conformance(invalid)

    def test_workstation_default_constants_match_b01_contract(self):
        self.assertEqual(conformance.DEFAULT_WORKSTATION_RSS_LIMIT_GIB, 4)
        self.assertEqual(conformance.DEFAULT_WORKSTATION_RSS_LIMIT_BYTES, 4 * 1024 * 1024 * 1024)
        self.assertEqual(conformance.DEFAULT_WORKSTATION_TIMEOUT_MINUTES, 40)
        self.assertEqual(conformance.DEFAULT_WORKSTATION_TIMEOUT_SECONDS, 2400)
        self.assertEqual(conformance.CANONICAL_PGID_PS_ARGS, ('ps', '-o', 'pid=,rss=', '-g'))


if __name__ == '__main__':
    unittest.main()
