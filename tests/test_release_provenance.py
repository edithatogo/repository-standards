"""Tests for .github/workflows/release-provenance.yml and Scorecard hardening."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

import yaml

REPO = Path(__file__).resolve().parents[1]
WF = REPO / ".github" / "workflows" / "release-provenance.yml"
TF = REPO / "infra" / "github-settings" / "main.tf"
SHA_PIN_RE = re.compile(r"@[0-9a-f]{40}$")


class ReleaseProvenanceTests(unittest.TestCase):
    def test_release_provenance_workflow_hygiene(self) -> None:
        self.assertTrue(WF.is_file(), "Missing release-provenance.yml")
        raw = WF.read_text(encoding="utf-8")
        doc = yaml.safe_load(raw) or {}
        self.assertEqual(doc.get("permissions"), {})
        self.assertIn("concurrency", doc)
        job = doc["jobs"]["release"]
        for step in job["steps"]:
            uses = str(step.get("uses", ""))
            if uses and not uses.startswith("./"):
                self.assertRegex(uses, SHA_PIN_RE, f"unpinned {uses}")
            rs = str(step.get("run", ""))
            self.assertNotIn("${{ inputs.", rs)
        self.assertIn("actions/attest-build-provenance@4d101475d8b20a2381f78447822ac1eab6504dd8", raw)
        self.assertIn("softprops/action-gh-release@4b16ca36ffa01f3b44351ceb81325d21f48602d5", raw)
        self.assertIn("dist/provenance.intoto.jsonl", raw)

    def test_opentofu_dismiss_stale_reviews_enabled(self) -> None:
        tftxt = TF.read_text(encoding="utf-8")
        self.assertIn("dismiss_stale_reviews_on_push     = true", tftxt)


if __name__ == "__main__":
    unittest.main()
