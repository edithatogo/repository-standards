"""Policy tests for deterministic_maintenance_hardening_20261228 Phase 3."""

from __future__ import annotations

import json
import pathlib
import unittest

import yaml

REPO = pathlib.Path(__file__).resolve().parent.parent


class TestDeterministicMaintenancePhase3(unittest.TestCase):
    def test_managed_files_manifest_includes_bootstrap_entries(self) -> None:
        manifest = json.loads((REPO / "managed-files" / "manifest.json").read_text(encoding="utf-8"))
        paths = {entry["path"] for entry in manifest.get("files", [])}
        required = {
            ".editorconfig",
            ".gitignore",
            "CODEOWNERS",
            ".github/ISSUE_TEMPLATE/",
            ".github/pull_request_template.md",
        }
        missing = sorted(required - paths)
        self.assertEqual(missing, [], f"managed-files/manifest.json missing: {missing}")

    def test_reusable_ast_autofix_workflow_is_dry_run_first(self) -> None:
        wf_path = REPO / ".github" / "workflows" / "reusable-ast-autofix.yml"
        self.assertTrue(wf_path.is_file(), "Missing .github/workflows/reusable-ast-autofix.yml")
        doc = yaml.safe_load(wf_path.read_text(encoding="utf-8")) or {}
        self.assertIn("concurrency", doc)
        on_block = doc.get("on") or doc.get(True) or {}
        self.assertIn("workflow_call", on_block)
        inputs = (on_block["workflow_call"] or {}).get("inputs") or {}
        self.assertIn("apply", inputs)
        self.assertIs(inputs["apply"].get("default"), False)

    def test_consolidated_drift_report_workflow_is_read_only(self) -> None:
        wf_path = REPO / ".github" / "workflows" / "consolidated-drift-report.yml"
        self.assertTrue(wf_path.is_file(), "Missing .github/workflows/consolidated-drift-report.yml")
        text = wf_path.read_text(encoding="utf-8")
        doc = yaml.safe_load(text) or {}
        self.assertIn("concurrency", doc)
        self.assertEqual(doc.get("permissions"), {})
        self.assertIn("f02_apply_settings.py", text)
        self.assertIn("audit_repository_product_metadata.py", text)


if __name__ == "__main__":
    unittest.main()
