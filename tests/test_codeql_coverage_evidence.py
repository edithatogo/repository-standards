"""CodeQL configuration, execution and source currency are distinct observations."""

from datetime import UTC, datetime, timedelta
import unittest
from unittest.mock import Mock

import audit_estate_conformance as audit


class CodeQLCoverageTests(unittest.TestCase):
    def client(self, setup=None, analysis=None, head="a" * 40, workflow="", live_branch="main"):
        client = Mock()
        client.tree.return_value = [{"type": "blob", "path": ".github/workflows/codeql.yml"}]
        client.texts.return_value = [workflow]

        def get(path, **kwargs):
            if path == "/repos/example/project":
                return {"full_name": "example/project", "default_branch": live_branch}
            if path.endswith("/code-scanning/default-setup"):
                return setup
            if "/code-scanning/analyses?" in path:
                self.assertIn("tool_name=CodeQL", path)
                self.assertIn("ref=refs%2Fheads%2F" + live_branch, path)
                return analysis
            if path.endswith("/branches/" + live_branch):
                return {"commit": {"sha": head}}
            return []

        client.get.side_effect = get
        return client

    def analysis(self, **changes):
        item = {
            "id": 12, "tool": {"name": "CodeQL"}, "commit_sha": "a" * 40,
            "ref": "refs/heads/main", "error": "",
            "created_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
        }
        return [{**item, **changes}]

    def row(self, client):
        return audit.audit_one(
            client,
            {"repository": "example/project", "default_branch": "main", "profile": "example"},
            {"profiles": {"example": {}}, "supply_chain_profiles": {"baseline": ["codeql"]}},
            {"files": []},
        )

    def test_filename_and_scorecard_sarif_uploader_cannot_prove_codeql(self):
        for workflow in ("", "  uses: github/codeql-action/upload-sarif@v4"):
            with self.subTest(workflow=workflow):
                row = self.row(self.client(analysis=[], workflow=workflow))
                self.assertFalse(row["controls"]["codeql"])
                self.assertIn("codeql", row["violations"])
                self.assertEqual(row["codeql_evidence"]["latest_analysis"], "not_observed")

    def test_native_default_configuration_does_not_imply_executed_scan(self):
        row = self.row(self.client(setup={"state": "configured"}, analysis=[]))
        self.assertTrue(row["controls"]["codeql"])
        self.assertFalse(row["controls"]["codeql_current_analysis"])
        self.assertEqual(row["codeql_evidence"]["language_coverage"], "not_verified")
        self.assertEqual(row["codeql_evidence"]["required_check_enforcement"], "not_verified")

    def test_actual_analysis_supports_advanced_setup_without_default_setup_access(self):
        row = self.row(self.client(analysis=self.analysis()))
        self.assertTrue(row["controls"]["codeql"])
        self.assertTrue(row["controls"]["codeql_current_analysis"])
        self.assertEqual(row["codeql_evidence"]["default_setup"], "unknown")
        self.assertFalse(row["codeql_evidence"]["configuration_observed"])

    def test_failure_staleness_and_different_sources_do_not_prove_current_execution(self):
        cases = [
            {"error": "synthetic sensitive diagnostic"},
            {"created_at": (datetime.now(UTC) - timedelta(days=9)).isoformat()},
            {"commit_sha": "b" * 40},
        ]
        for change in cases:
            with self.subTest(change=change):
                row = self.row(self.client(analysis=self.analysis(**change)))
                self.assertFalse(row["controls"]["codeql"])
                self.assertIn("codeql", row["violations"])
                self.assertFalse(row["controls"]["codeql_current_analysis"])
                self.assertNotIn("synthetic sensitive diagnostic", str(row))

    def test_disabled_setup_and_historical_result_do_not_satisfy_codeql(self):
        row = self.row(self.client(setup={"state": "not-configured"}, analysis=self.analysis(
            created_at=(datetime.now(UTC) - timedelta(days=90)).isoformat())))
        self.assertFalse(row["controls"]["codeql"])
        self.assertIn("codeql", row["violations"])

    def test_former_default_branch_analysis_is_not_current_default_evidence(self):
        row = self.row(self.client(analysis=self.analysis(), live_branch="trunk"))
        self.assertFalse(row["controls"]["codeql_current_analysis"])
        self.assertFalse(row["controls"]["codeql"])
        self.assertFalse(row["codeql_evidence"]["registry_branch_matches"])
        self.assertEqual(row["codeql_evidence"]["default_branch"], "trunk")

    def test_unavailable_or_malformed_observations_remain_unknown(self):
        for setup, analysis in (
            (None, None), ({"state": []}, None),
            (None, self.analysis(tool={"name": "Scorecard"})),
            (None, self.analysis(ref="refs/heads/other")),
            (None, self.analysis(error=None)),
            (None, self.analysis(id=True)),
            (None, self.analysis(created_at="2026-01-01")),
            (None, self.analysis(created_at=(datetime.now(UTC) + timedelta(days=1)).isoformat())),
        ):
            with self.subTest(setup=setup, analysis=analysis):
                result = audit.observe_codeql(self.client(setup, analysis), "example/project", "main")
                self.assertFalse(result["configuration_observed"])
                self.assertEqual(result["latest_analysis"], "unknown")


if __name__ == "__main__":
    unittest.main()
