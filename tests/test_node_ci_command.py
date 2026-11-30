"""Keep the reusable Node workflow's trusted shell-command interface intact."""

import os
from pathlib import Path
import shutil
import subprocess
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("bash"), "bash is required to exercise workflow commands")
class NodeCICommandTests(unittest.TestCase):
    def test_only_one_trusted_command_and_no_build_uploader(self) -> None:
        workflow = yaml.safe_load((ROOT / ".github/workflows/node-ci.yml").read_text())
        jobs = workflow["jobs"]
        build = jobs["test"]
        steps = build["steps"]
        calls = [step for step in steps
                 if "${{ inputs.test-command }}" in step.get("env", {}).values()]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["env"], {"CI_COMMAND": "${{ inputs.test-command }}"})
        self.assertNotIn("eval", calls[0]["run"])
        self.assertEqual(build["permissions"], {"contents": "read"})
        self.assertFalse(any(step.get("uses", "").startswith("codecov/")
                             for step in steps))
        self.assertEqual(jobs["coverage"]["needs"], "test")
        self.assertEqual(jobs["coverage"]["permissions"],
                         {"contents": "read", "id-token": "write"})
        self.assertEqual(sum(step.get("uses", "").startswith("codecov/")
                             for step in jobs["coverage"]["steps"]), 1)

    def run_test_command(self, command: str) -> subprocess.CompletedProcess[str]:
        workflow = yaml.safe_load((ROOT / ".github/workflows/node-ci.yml").read_text())
        step = next(
            step for step in workflow["jobs"]["test"]["steps"]
            if "CI_COMMAND" in step.get("env", {})
        )
        self.assertEqual(step["shell"], "bash")
        return subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]],
            env={"PATH": os.defpath, "CI_COMMAND": command},
            capture_output=True, text=True, timeout=10,
        )

    def test_quoted_arguments_and_command_chaining(self) -> None:
        completed = self.run_test_command(
            "printf '%s\\n' 'first value' && printf '%s\\n' 'second value'"
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stdout, "first value\nsecond value\n")

    def test_multiline_commands_preserve_shell_assignments(self) -> None:
        completed = self.run_test_command("result='two words'\nprintf '%s\\n' \"$result\"")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stdout, "two words\n")

    def test_failed_pipeline_fails_the_workflow_step(self) -> None:
        completed = self.run_test_command("false | true\nprintf 'should not run'")
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout, "")


if __name__ == "__main__":
    unittest.main()
