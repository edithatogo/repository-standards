"""Unit tests for .github/workflows/pinact-verify.yml."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "pinact-verify.yml"


class PinactVerifyWorkflowTests(unittest.TestCase):
    def test_workflow_hygiene_and_sha_verification(self):
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        wf = yaml.safe_load(raw)
        on_block = wf["on"] if "on" in wf else wf.get(True)

        self.assertIn("pull_request", on_block)
        self.assertIn("workflow_dispatch", on_block)
        self.assertEqual(wf.get("permissions"), {})
        self.assertIsInstance(wf.get("concurrency"), dict)
        self.assertIs(wf["concurrency"].get("cancel-in-progress"), True)

        job = wf["jobs"]["verify-pins"]
        self.assertEqual(job.get("runs-on"), "ubuntu-24.04")
        self.assertEqual(job.get("timeout-minutes"), 10)
        self.assertEqual(job.get("permissions"), {"contents": "read"})

        checkout = job["steps"][0]
        self.assertRegex(
            checkout["uses"],
            re.compile(r"^actions/checkout@[0-9a-f]{40}$"),
        )
        self.assertIs(checkout["with"]["persist-credentials"], False)

        run_script = job["steps"][1]["run"]
        self.assertNotIn("${{ github.event.", run_script)
        self.assertNotIn("${{ inputs.", run_script)
        self.assertIn("sha256sum --check --status", run_script)
        self.assertRegex(run_script, re.compile(r"\b[0-9a-f]{64}\b"))
        self.assertIn("--fix=false --no-api", run_script)



    def test_covers_new_deterministic_workflows(self) -> None:
        raw = (Path(__file__).resolve().parents[1] / ".github/workflows/pinact-verify.yml").read_text(encoding="utf-8")
        for name in (
            "deterministic-agent-escalation.yml",
            "deterministic-health-suite.yml",
            "opentofu-validate.yml",
            "changelog-preview.yml",
            "repo-standards-harness.yml",
            "release-provenance.yml",
        ):
            self.assertIn(name, raw)


if __name__ == "__main__":
    unittest.main()
