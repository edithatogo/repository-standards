"""Tests for .alint.yml and .github/workflows/repo-standards-harness.yml."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

import yaml

REPO = Path(__file__).resolve().parents[1]
HARNESS = REPO / ".github" / "workflows" / "repo-standards-harness.yml"
ALINT = REPO / ".alint.yml"
SI = REPO / "security-insights.yml"
SHA_PIN_RE = re.compile(r"@[0-9a-f]{40}$")


class RepoStandardsHarnessTests(unittest.TestCase):
    def test_alint_config_schema_and_rules(self) -> None:
        self.assertTrue(ALINT.is_file(), "Missing .alint.yml")
        doc = yaml.safe_load(ALINT.read_text(encoding="utf-8")) or {}
        self.assertEqual(doc.get("version"), 1)
        rules = doc.get("rules") or []
        ids = {r.get("id") for r in rules if isinstance(r, dict)}
        for expected in (
            "readme-exists",
            "license-exists",
            "security-md-exists",
            "codeowners-exists",
            "security-insights-exists",
            "no-committed-env",
            "no-committed-tfstate",
        ):
            self.assertIn(expected, ids)
        for rule in rules:
            if rule.get("root_only"):
                for p in rule.get("paths") or []:
                    self.assertNotIn("/", str(p), f"alint root_only cannot contain '/': {p}")

    def test_harness_workflow_hygiene_and_pins(self) -> None:
        self.assertTrue(HARNESS.is_file(), "Missing repo-standards-harness.yml")
        raw = HARNESS.read_text(encoding="utf-8")
        doc = yaml.safe_load(raw) or {}
        self.assertEqual(doc.get("permissions"), {})
        self.assertIn("concurrency", doc)
        jobs = doc.get("jobs") or {}
        for jname in ("alint", "repohealth", "editorconfig", "security-insights", "typos"):
            self.assertIn(jname, jobs, f"Missing job {jname}")
        for jname, job in jobs.items():
            for step in job.get("steps") or []:
                uses = str(step.get("uses", ""))
                if uses and not uses.startswith("./"):
                    self.assertRegex(uses, SHA_PIN_RE, f"{jname}: unpinned {uses}")
                rs = str(step.get("run", ""))
                self.assertNotIn("${{ inputs.", rs, f"{jname}: untrusted input interpolation in run")
        self.assertIn(
            "68a2fee769ae8f3652d503d07508a91ec1cf73c8463b6846d030762f6d2459d2",
            raw,
        )

    def test_security_insights_required_fields(self) -> None:
        doc = yaml.safe_load(SI.read_text(encoding="utf-8")) or {}
        self.assertIn("schema-version", doc.get("header") or {})
        self.assertIn("vulnerability-reporting", doc.get("project") or {})
        self.assertIn("security", doc.get("repository") or {})


if __name__ == "__main__":
    unittest.main()
