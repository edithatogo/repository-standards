"""Guard the optional Colab preflight against privilege and trigger expansion."""

from pathlib import Path
import subprocess
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/colab-qualification-preflight.yml"
SOURCE = "43b8ae016f57a61779b6a6916c8625f49efa9f3c"


class ColabQualificationWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.document = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
        self.job = self.document["jobs"]["preflight"]

    def test_opt_in_main_first_attempt_only(self):
        self.assertEqual(self.document["on"], {"workflow_dispatch": ""})
        self.assertEqual(self.document["permissions"], {"contents": "read"})
        self.assertEqual(set(self.document["jobs"]), {"preflight"})
        self.assertEqual(
            self.job["if"].split(" && "),
            [
                "github.repository == 'edithatogo/repository-standards'",
                "github.ref == 'refs/heads/main'",
                "github.event_name == 'workflow_dispatch'",
                "github.run_attempt == 1",
                "vars.COLAB_PREFLIGHT_ENABLED == 'true'",
            ],
        )
        self.assertEqual(self.document["concurrency"]["cancel-in-progress"], "false")
        self.assertEqual(self.job["timeout-minutes"], "8")

    def test_no_privileged_environment_or_mutable_external_code(self):
        for forbidden in ("environment", "secrets", "env", "permissions", "container", "services", "strategy"):
            self.assertNotIn(forbidden, self.job)
        steps = self.job["steps"]
        self.assertEqual(len(steps), 4)
        for step in steps:
            self.assertNotIn("env", step)
            self.assertNotIn("continue-on-error", step)
            self.assertNotIn("${{ secrets.", str(step))
            self.assertNotIn("${{ inputs.", str(step))
            if "uses" in step:
                self.assertRegex(step["uses"], r"^[\w/-]+@[0-9a-f]{40}$")
        self.assertEqual(
            steps[1]["with"],
            {
                "repository": "edithatogo/liquid-finetune",
                "ref": SOURCE,
                "path": "colab-qualification",
                "persist-credentials": "false",
                "submodules": "false",
                "fetch-depth": "1",
            },
        )
        self.assertEqual(steps[2]["with"], {"python-version": "3.12"})
        self.assertEqual(steps[3]["working-directory"], "colab-qualification")

    def test_fixed_fake_boundary_suites_and_shell_syntax(self):
        step = self.job["steps"][-1]
        self.assertEqual(step["shell"], "bash")
        self.assertEqual(
            step["run"].strip(),
            '\n'.join([
                "set -euo pipefail",
                "umask 077",
                f'test "$(git rev-parse HEAD)" = \'{SOURCE}\'',
                'printf \'Qualification source: %s\\n\' "$(git rev-parse HEAD)"',
                "python --version",
                "for suite in test_colab_ci.py test_public_lifecycle.py test_cpu_qualification.py; do",
                '  env -i PATH="$PATH" HOME="$RUNNER_TEMP" TMPDIR="$RUNNER_TEMP" PYTHONNOUSERSITE=1 \\',
                '    timeout --kill-after=10s 180s python -B "fork-qualification/$suite" -v',
                "done",
            ]),
        )
        result = subprocess.run(
            ["bash", "-n"], input=step["run"], text=True,
            capture_output=True, timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
