"""Unit tests for the read-only deterministic stale issue and PR audit."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

import stale_items_audit as audit


ROOT = Path(__file__).resolve().parents[1]


class TestStaleItemsAudit(unittest.TestCase):
    def test_classification_rules_and_exemptions(self) -> None:
        now = datetime(2026, 12, 28, 12, 0, 0, tzinfo=timezone.utc)
        items = [
            audit.normalize_api_item(
                {
                    "number": 1,
                    "title": "Tracked hold",
                    "updated_at": "2026-01-01T00:00:00Z",
                    "labels": [{"name": "external-hold"}],
                }
            ),
            audit.normalize_api_item(
                {
                    "number": 2,
                    "title": "Fresh issue",
                    "updated_at": "2026-12-20T00:00:00Z",
                    "labels": [],
                }
            ),
            audit.normalize_api_item(
                {
                    "number": 3,
                    "title": "Old issue | with pipe",
                    "updated_at": "2026-06-01T00:00:00Z",
                    "labels": [{"name": "bug"}],
                }
            ),
            audit.normalize_api_item(
                {
                    "number": 4,
                    "title": "Old draft PR",
                    "updated_at": "2026-07-01T00:00:00Z",
                    "labels": [],
                    "draft": True,
                    "pull_request": {"url": "https://api.github.com/repos/a/b/pulls/4"},
                }
            ),
            audit.normalize_api_item(
                {
                    "number": 5,
                    "title": "Broken timestamp",
                    "updated_at": "not-a-date",
                    "labels": [],
                }
            ),
        ]
        report = audit.evaluate_items(items, repo="edithatogo/example", now=now, stale_days=90)
        self.assertEqual(report["mode"], "read_only_audit")
        self.assertEqual(
            report["counts"],
            {
                "keep_exempt_label": 1,
                "keep_recent": 1,
                "review_missing_timestamp": 1,
                "stale_candidate_pr": 1,
                "stale_candidate_issue": 1,
            },
        )
        markdown = audit.render_markdown(report)
        self.assertIn("Old issue \\| with pipe", markdown)
        self.assertIn("#4", markdown)

    def test_case_insensitive_exemption_and_cli_fixture_mode(self) -> None:
        fixture = {
            "repo": "edithatogo/example",
            "now": "2026-12-28T00:00:00Z",
            "items": [
                {
                    "number": 10,
                    "title": "Conformance tracker",
                    "updated_at": "2025-01-01T00:00:00Z",
                    "labels": [{"name": "Conformance"}],
                },
                {
                    "number": 11,
                    "title": "Unlabeled old issue",
                    "updated_at": "2026-01-01T00:00:00Z",
                    "labels": [],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fixture_path = tmp_path / "fixture.json"
            json_out = tmp_path / "out.json"
            md_out = tmp_path / "out.md"
            fixture_path.write_text(json.dumps(fixture), encoding="utf-8")
            rc = audit.main(
                [
                    "--fixture-json",
                    str(fixture_path),
                    "--stale-days",
                    "60",
                    "--json-out",
                    str(json_out),
                    "--markdown-out",
                    str(md_out),
                ]
            )
            self.assertEqual(rc, 0)
            data = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(data["counts"]["keep_exempt_label"], 1)
            self.assertEqual(data["counts"]["stale_candidate_issue"], 1)
            self.assertIn("stale_candidate_issue", md_out.read_text(encoding="utf-8"))

    def test_rejects_nonpositive_stale_days(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture_path = Path(tmp) / "fixture.json"
            fixture_path.write_text(
                json.dumps({"repo": "a/b", "now": "2026-12-28T00:00:00Z", "items": []}),
                encoding="utf-8",
            )
            self.assertEqual(
                audit.main(["--fixture-json", str(fixture_path), "--stale-days", "0"]),
                2,
            )

    def test_workflow_is_read_only_and_pinned(self) -> None:
        workflow = (ROOT / ".github/workflows/stale-items-audit.yml").read_text(encoding="utf-8")
        self.assertIn("permissions: {}", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertIn("timeout-minutes:", workflow)
        self.assertNotIn("issues: write", workflow)
        self.assertNotIn("pull-requests: write", workflow)
        self.assertNotIn("contents: write", workflow)


if __name__ == "__main__":
    unittest.main()
