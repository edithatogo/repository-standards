"""Native evidence distinguishing actual deadlines from ordinary CLI failures."""

import subprocess
import sys
import unittest
from unittest.mock import patch

import bounded_process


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


if __name__ == '__main__':
    unittest.main()
