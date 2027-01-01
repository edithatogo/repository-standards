"""Tests for managed-files/templates/agent-fleet-caller.yml."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

import yaml

REPO = Path(__file__).resolve().parents[1]
CALLER_PATH = REPO / "managed-files" / "templates" / "agent-fleet-caller.yml"


class AgentFleetCallerTests(unittest.TestCase):
    def test_caller_template_hygiene_and_secrets(self) -> None:
        self.assertTrue(CALLER_PATH.is_file(), "Missing managed-files/templates/agent-fleet-caller.yml")
        raw = CALLER_PATH.read_text(encoding="utf-8")
        doc = yaml.safe_load(raw) or {}
        self.assertEqual(doc.get("permissions"), {})
        self.assertIn("concurrency", doc)
        jobs = doc.get("jobs") or {}
        self.assertGreaterEqual(len(jobs), 4)
        for job_name, job in jobs.items():
            uses = str(job.get("uses", ""))
            self.assertIn("edithatogo/repository-standards/.github/workflows/agent-", uses, job_name)
            self.assertRegex(uses, re.compile(r"@(?:<REVIEWED_STANDARDS_COMMIT_SHA>|[0-9a-f]{40})$"), job_name)
            perms = job.get("permissions") or {}
            if perms.get("contents") == "write":
                self.assertEqual(
                    (job.get("secrets") or {}).get("GH_PAT"),
                    "${{ secrets.GH_PAT }}",
                    f"{job_name} must pass GH_PAT for PR creation",
                )


if __name__ == "__main__":
    unittest.main()
