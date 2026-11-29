import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from inventory_coverage import CoverageError, gh_get, gh_read


class InventoryTransportTests(unittest.TestCase):
    def invoke(self, body, *, limit=1024, timeout=2, json_response=False):
        children = []
        popen = subprocess.Popen

        def start(*args, **kwargs):
            child = popen(*args, **kwargs)
            children.append(child)
            return child

        with tempfile.TemporaryDirectory() as directory:
            command = Path(directory) / 'gh'
            command.write_text(f'#!{sys.executable}\nimport os, sys, time\n' + body)
            command.chmod(0o700)
            output, errors = io.StringIO(), io.StringIO()
            try:
                with patch.dict(os.environ, {'PATH': directory + os.pathsep + os.environ.get('PATH', '')}), \
                     patch('inventory_coverage.subprocess.Popen', side_effect=start), \
                     contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                    if json_response:
                        return gh_get('repos/example/project/actions/runs', {'page': 1})
                    return gh_read('repos/example/project/actions/artifacts/42/zip', {}, limit, timeout=timeout)
            finally:
                self.assertEqual(len(children), 1)
                self.assertIsNotNone(children[0].returncode, 'child must be reaped')
                self.assertTrue(children[0].stdout.closed)
                self.assertEqual(output.getvalue(), '')
                self.assertNotIn('private-error-marker', errors.getvalue())
                self.assertNotIn('private-body-marker', errors.getvalue())

    def test_exact_bounded_binary_response_and_fixed_get_argv(self):
        body = "assert sys.argv[1:] == ['api', '--hostname', 'github.com', '--method', 'GET', 'repos/example/project/actions/artifacts/42/zip']\nos.write(1, bytes(range(256)))\n"
        self.assertEqual(self.invoke(body, limit=256), bytes(range(256)))

    def test_over_limit_and_unending_producer_are_killed(self):
        body = "os.write(1, b'x' * 65536)\ntime.sleep(60)\n"
        with self.assertRaisesRegex(CoverageError, '^provider_unavailable$'):
            self.invoke(body, limit=128)

    def test_stalled_producer_is_killed_at_deadline(self):
        with self.assertRaisesRegex(CoverageError, '^provider_unavailable$'):
            self.invoke('time.sleep(60)\n', timeout=0.1)

    def test_nonzero_exit_cannot_expose_provider_errors(self):
        with self.assertRaisesRegex(CoverageError, '^provider_unavailable$'):
            self.invoke("os.write(2, b'private-error-marker')\nos.write(1, b'private-body-marker')\nsys.exit(7)\n")

    def test_invalid_json_is_sanitized(self):
        with self.assertRaisesRegex(CoverageError, '^provider_unavailable$'):
            self.invoke("os.write(1, b'private-body-marker')\n", json_response=True)


if __name__ == '__main__':
    unittest.main()
