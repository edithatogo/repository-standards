"""Verify the Digital Equity producer checks without running any workflows."""

from pathlib import Path
import shlex
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1] / ".github"
CHECK = "python -I -c 'import sys; sys.exit(sys.version_info[:3] != (3, 15, 1))'"


class ProducerToolsTests(unittest.TestCase):
    def test_runner_labels_are_exact_no_exclusions(self):
        config = yaml.safe_load((ROOT / "actionlint.yaml").read_text())
        self.assertEqual(config, {"self-hosted-runner": {
            "labels": ["ai-security-offline-apple", "conductor-cycle"],
        }})

    def test_actionlint_archive_has_the_reviewed_digest_and_member(self):
        install = (ROOT / "actions/universal-health/install.sh").read_text()
        archives = [
            shlex.split(line) for line in install.replace("\\\n", "").splitlines()
            if line.startswith("install_binary ") and "actionlint" in line
        ]
        self.assertEqual(archives, [[
            "install_binary",
            "https://github.com/kjanat/actionlint/releases/download/v1.17.1/"
            "actionlint_1.17.1_linux_amd64.tar.gz",
            "6bfe0f49f0e108b9b23732baf7de63bfa4d89174fa40f9cb98feb9676df3318f",
            "actionlint", "actionlint",
        ]])

    def test_conductor_uses_the_verified_python_for_its_checks(self):
        workflow = (ROOT / "workflows/conductor.yml").read_text()
        self.assertNotIn("python3 ", workflow)
        self.assertIn("python scripts/sync_conductor_views.py", workflow)
        self.assertIn("python -m unittest discover -s tests -p test_sync_conductor_views.py", workflow)

    def test_apm_and_marker_jobs_check_the_selected_runtime_before_use(self):
        for workflow in ["conductor", "opengrep-explicit-targets-canary"]:
            jobs = yaml.safe_load((ROOT / f"workflows/{workflow}.yml").read_text())["jobs"]
            self.assertEqual(len(jobs), 2)
            for name, job in jobs.items():
                with self.subTest(workflow=workflow, name=name):
                    steps = job["steps"]
                    setup, = [i for i, step in enumerate(steps)
                              if step.get("uses", "").startswith("actions/setup-python@")]
                    self.assertEqual(steps[setup]["with"]["python-version"], "3.15.1")
                    self.assertEqual(steps[setup + 1], {
                        "name": "Verify the selected Python patch",
                        "run": CHECK + "\n",
                    })
        self.assertIn(".venv/bin/" + CHECK + "\n", (ROOT / "workflows/conductor.yml").read_text())


if __name__ == "__main__":
    unittest.main()
