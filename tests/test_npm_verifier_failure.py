"""Verifier acceptance failures remain failures under optimized Python.

Only inert command receipts are supplied; no Node, npm or network is invoked.
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("npm_verifier", ROOT / "tooling/npm-cli/verify_npm_cli.py")
verifier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verifier)


class NpmVerifierFailureTests(unittest.TestCase):
    def exercise(self, receipts, expected_commands):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            npm = root / "inert-npm.js"
            npm.write_text("// inert fixture, never executed\n")
            report = root / "results.json"
            arguments = ["verify_npm_cli.py", "--npm", str(npm), "--node", sys.executable,
                         "--label", "inert", "--report", str(report)]
            with mock.patch.object(sys, "argv", arguments), \
                    mock.patch.object(verifier.tempfile, "mkdtemp", return_value=str(root)), \
                    mock.patch.object(verifier.subprocess, "run", side_effect=receipts) as run:
                with self.assertRaises(AssertionError):
                    verifier.main()
            value = json.loads(report.read_text())
            self.assertFalse(value["passed"])
            self.assertEqual(value["checks"], [])
            self.assertEqual(len(value["commands"]), expected_commands)
            self.assertEqual(run.call_count, expected_commands)
            return value

    def test_failed_command_is_retained_and_stops_acceptance(self):
        value = self.exercise([subprocess.CompletedProcess([], 7, "", "inert failure")], 1)
        self.assertEqual(value["commands"][0]["returncode"], 7)
        self.assertEqual(value["commands"][0]["expected_returncode"], 0)

    def test_failed_acceptance_condition_is_never_recorded_as_passed(self):
        self.exercise([subprocess.CompletedProcess([], 0, "v25.0.0\n", ""),
                       subprocess.CompletedProcess([], 0, "wrong-version\n", "")], 2)


if __name__ == "__main__":
    unittest.main()
