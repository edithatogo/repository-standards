"""Tests for managed-files/templates/agent-fleet-caller.yml."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
CALLER_PATH = REPO / "managed-files" / "templates" / "agent-fleet-caller.yml"


class AgentFleetCallerTests(unittest.TestCase):
    def test_caller_permissions_and_inputs_match_each_received_interface(self) -> None:
        caller = yaml.safe_load(CALLER_PATH.read_text(encoding="utf-8"))
        for name, job in caller["jobs"].items():
            with self.subTest(job=name):
                filename = job["uses"].split("/")[-1].split("@")[0]
                callee = yaml.safe_load((REPO / ".github/workflows" / filename).read_text())
                triggers = callee.get("on", callee.get(True))
                interface = triggers["workflow_call"]
                self.assertEqual(job["permissions"], callee["jobs"]["run-agent"]["permissions"])
                self.assertLessEqual(set(job.get("with", {})), set(interface.get("inputs", {})))
                self.assertLessEqual(set(job.get("secrets", {})), set(interface.get("secrets", {})))

    def test_fleet_template_is_registered_without_automatic_enrollment(self) -> None:
        manifest = json.loads((REPO / "managed-files/manifest.json").read_text())
        entry = next(row for row in manifest["files"] if row["path"] == ".github/workflows/agent-fleet-caller.yml")
        self.assertEqual(entry["profiles"], [])
        self.assertTrue(entry["source"].endswith("managed-files/templates/agent-fleet-caller.yml"))

    def test_caller_template_hygiene_and_secrets(self) -> None:
        self.assertTrue(
            CALLER_PATH.is_file(), "Missing managed-files/templates/agent-fleet-caller.yml"
        )
        raw = CALLER_PATH.read_text(encoding="utf-8")
        doc = yaml.safe_load(raw) or {}
        self.assertEqual(doc.get("permissions"), {})
        self.assertIn("concurrency", doc)
        jobs = doc.get("jobs") or {}
        self.assertGreaterEqual(len(jobs), 4)
        for job_name, job in jobs.items():
            uses = str(job.get("uses", ""))
            self.assertIn(
                "edithatogo/repository-standards/.github/workflows/agent-", uses, job_name
            )
            self.assertRegex(
                uses, re.compile(r"@(?:<REVIEWED_STANDARDS_COMMIT_SHA>|[0-9a-f]{40})$"), job_name
            )
            dry_run = str((job.get("with") or {}).get("dry_run", ""))
            self.assertEqual(
                dry_run,
                "${{ github.event_name == 'workflow_dispatch' && inputs.dry_run == true }}",
                f"{job_name} must forward workflow_dispatch dry_run input",
            )
            perms = job.get("permissions") or {}
            if perms.get("contents") == "write":
                self.assertEqual(
                    (job.get("secrets") or {}).get("GH_PAT"),
                    "${{ secrets.GH_PAT }}",
                    f"{job_name} must pass GH_PAT for PR creation",
                )


if __name__ == "__main__":
    unittest.main()
