"""Tests for scripts/duplicate_conformance_report.py (Issue #76)."""

from __future__ import annotations

import unittest

import duplicate_conformance_report as dcr


class DuplicateConformanceReportTests(unittest.TestCase):
    def test_detects_duplicate_intent_across_prefixes_without_autoclose(self) -> None:
        issues = [
            {"number": 10, "title": "[Conformance] Standardise citation metadata"},
            {"number": 42, "title": "[Repository product metadata] Standardise citation metadata"},
            {"number": 99, "title": "[Tooling] Python quality and dependency profile"},
        ]
        report = dcr.find_duplicate_groups(issues)
        self.assertEqual(report["status"], "advisory_report_only")
        self.assertFalse(report["auto_close"])
        self.assertEqual(report["duplicate_group_count"], 1)
        grp = report["duplicate_groups"][0]
        self.assertEqual(grp["canonical_candidate"], 10)
        self.assertEqual([m["number"] for m in grp["members"]], [10, 42])
        self.assertFalse(grp["auto_close"])

    def test_negative_control_distinct_issues_with_same_prefix(self) -> None:
        issues = [
            {"number": 63, "title": "[Tooling] Python quality and dependency profile"},
            {"number": 64, "title": "[Tooling] Rust audit, licence, and coverage profile"},
            {"number": 65, "title": "[Tooling] Research and R reproducibility profile"},
        ]
        report = dcr.find_duplicate_groups(issues)
        self.assertEqual(report["duplicate_group_count"], 0)
        md = dcr.render_markdown(report)
        self.assertIn("No duplicate canonical intent groups detected.", md)

    def test_empty_input(self) -> None:
        report = dcr.find_duplicate_groups([])
        self.assertEqual(report["total_issues_scanned"], 0)
        self.assertEqual(report["duplicate_group_count"], 0)

    def test_excludes_closed_issues(self) -> None:
        issues = [
            {"number": 10, "title": "[Conformance] Standardise citation metadata", "state": "open"},
            {"number": 11, "title": "[Conformance] Standardise citation metadata", "state": "closed"},
        ]
        report = dcr.find_duplicate_groups(issues)
        self.assertEqual(report["duplicate_group_count"], 0)


if __name__ == "__main__":
    unittest.main()
