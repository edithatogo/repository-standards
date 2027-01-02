"""Behavioral checks for deterministic, value-free scanner reports."""

import copy
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from contextlib import redirect_stdout

import fastjsonschema

from _schema_validation import compile_schema

import security_reports as reports


class SecurityReportTests(unittest.TestCase):
    def setUp(self):
        self.tool = {
            "name": "opengrep", "version": "1.33.1", "sha256": "a" * 64,
            "rules_sha256": "b" * 64,
        }
        self.source = {
            "commit": "c" * 40, "inventory_sha256": "d" * 64,
            "config_sha256": "e" * 64,
        }
        self.coverage = {"selected": 2, "scanned": 2, "skipped": 0}

    def report(self, findings=(), **kwargs):
        return reports.build_report(
            self.tool, self.source, self.coverage, list(findings), **kwargs
        )

    def test_findings_gate_is_independent_of_sarif_exit_zero(self):
        finding = {"rule_id": "example.rule", "severity": "warning"}
        blocking = self.report([finding], exit_code=0)
        self.assertEqual(blocking["policy"]["verdict"], "fail")
        self.assertEqual(reports.gate_exit_code(blocking), 1)
        sarif = reports.to_sarif(blocking)
        self.assertTrue(sarif["runs"][0]["invocations"][0]["executionSuccessful"])
        advisory = self.report([finding], mode="advisory")
        self.assertEqual(reports.gate_exit_code(advisory), 0)
        self.assertEqual(len(reports.to_sarif(advisory)["runs"][0]["results"]), 1)

    def test_admitted_policy_preserves_occurrences_and_sarif_results(self):
        finding = {"rule_id": "example.rule", "severity": "warning", "count": 2,
                   "reviewed_not_applicable_count": 2}
        admission = {"kind": "producer_catalogue", "catalogue_sha256": "f" * 64, "inactive_count": 1}
        report = self.report([finding, {"rule_id": "info.rule", "severity": "note"}], admission=admission)
        self.assertEqual(report["schema_version"], 2)
        self.assertEqual(report["reviewed_count"], 2)
        self.assertEqual(sum(row["count"] for row in report["findings"]), 3)
        self.assertEqual(reports.gate_exit_code(report), 0)
        self.assertEqual(reports.validate_report(report), report)
        sarif = reports.to_sarif(report)
        self.assertEqual(len(sarif["runs"][0]["results"]), 2)
        self.assertNotIn("suppressions", json.dumps(sarif))
        plain = self.report([{"rule_id": "example.rule", "severity": "warning", "count": 2}], mode="advisory")
        self.assertEqual(report["findings"][0]["fingerprint"], plain["findings"][0]["fingerprint"])

    def test_partial_admission_and_new_findings_remain_blocking(self):
        admission = {"kind": "producer_catalogue", "catalogue_sha256": "f" * 64, "inactive_count": 0}
        rows = [{"rule_id": "example.rule", "severity": "warning", "count": 3,
                 "reviewed_not_applicable_count": 2}]
        report = self.report(rows, admission=admission)
        self.assertEqual(reports.gate_exit_code(report), 1)
        self.assertEqual(report["findings"][0]["count"], 3)
        rows[0]["reviewed_not_applicable_count"] = 3
        rows.append({"rule_id": "new.rule", "severity": "error"})
        self.assertEqual(reports.gate_exit_code(self.report(rows, admission=admission)), 1)

    def test_admitted_aggregation_preserves_private_boundary_and_total_arithmetic(self):
        admission = {"kind": "producer_catalogue", "catalogue_sha256": "f" * 64, "inactive_count": 0}
        rows = [{"rule_id": "example.rule", "severity": "warning", "path": "private/one.py",
                 "reviewed_not_applicable_count": 1},
                {"rule_id": "example.rule", "severity": "warning", "path": "private/two.py"}]
        report = self.report(rows, admission=admission)
        self.assertEqual(len(report["findings"]), 1)
        self.assertEqual(report["findings"][0]["count"], 2)
        self.assertEqual(report["findings"][0]["reviewed_not_applicable_count"], 1)
        self.assertEqual(report["reviewed_count"], 1)
        self.assertNotIn("private/", json.dumps(reports.to_sarif(report)))
        self.assertEqual(report, self.report(list(reversed(rows)), admission=admission))

    def test_admission_counts_cannot_override_policy_or_apply_to_other_owners(self):
        admission = {"kind": "producer_catalogue", "catalogue_sha256": "f" * 64, "inactive_count": 0}
        row = {"rule_id": "example.rule", "severity": "warning", "reviewed_not_applicable_count": 1}
        for value in (-1, 2, True):
            with self.subTest(value=value), self.assertRaises(reports.ReportError):
                self.report([dict(row, reviewed_not_applicable_count=value)], admission=admission)
        with self.assertRaises(reports.ReportError):
            self.report([dict(row, severity="note")], admission=admission)
        for tool in ("gitleaks", "presidio", "zizmor", "ast-grep"):
            with self.subTest(tool=tool), self.assertRaises(reports.ReportError):
                reports.build_report(dict(self.tool, name=tool), self.source, self.coverage,
                                     [row], admission=admission)
        for changes in ({"mode": "advisory"}, {"threshold": "error"}, {"reviewed_count": 1}):
            with self.subTest(changes=changes), self.assertRaises(reports.ReportError):
                self.report([row], admission=admission, **changes)
        report = self.report([row], admission=admission)
        for field, value in (("reviewed_count", 0), ("reviewed_count", True),
                             ("reviewed_count", 1.0), ("schema_version", 1)):
            changed = copy.deepcopy(report)
            changed[field] = value
            with self.assertRaises(reports.ReportError):
                reports.validate_report(changed)
        changed = copy.deepcopy(report)
        changed["findings"][0]["reviewed_not_applicable_count"] = 0
        with self.assertRaises(reports.ReportError):
            reports.validate_report(changed)

    def test_v1_cannot_accept_admission_rows_and_reviewed_count_does_not_suppress(self):
        finding = {"rule_id": "example.rule", "severity": "warning"}
        before = self.report([finding], reviewed_count=1)
        self.assertEqual(before["schema_version"], 1)
        self.assertEqual(reports.gate_exit_code(before), 1)
        self.assertNotIn("admission", before)
        with self.assertRaises(reports.ReportError):
            self.report([dict(finding, reviewed_not_applicable_count=1)])

    def test_v2_schema_accepts_report_and_rejects_cross_version_fields(self):
        schema = json.loads((reports.ROOT / "schemas/security-scan.schema.json").read_text())
        validate = compile_schema(schema)
        admission = {"kind": "producer_catalogue", "catalogue_sha256": "f" * 64, "inactive_count": 0}
        row = {"rule_id": "example.rule", "severity": "warning", "reviewed_not_applicable_count": 1}
        report = self.report([row], admission=admission)
        validate(report)
        validate(self.report())
        for version, changes in ((1, {}), (2, {"tool": dict(self.tool, name="gitleaks")})):
            changed = dict(report, schema_version=version, **changes)
            with self.assertRaises(fastjsonschema.JsonSchemaException):
                validate(changed)

    def test_structural_schema_requires_path_when_line_is_present(self):
        schema = json.loads((reports.ROOT / "schemas/security-scan.schema.json").read_text())
        validate = compile_schema(schema)
        report = self.report([{"rule_id": "example.rule", "severity": "warning",
                               "path": "src/example.py", "line": 2}], public_paths=True)
        validate(report)
        del report["findings"][0]["path"]
        with self.assertRaises(fastjsonschema.JsonSchemaException):
            validate(report)

    def test_incomplete_coverage_and_execution_errors_never_pass(self):
        for coverage in (
            {"selected": 2, "scanned": 1, "skipped": 1},
            {"selected": 2, "scanned": 1, "skipped": 0},
        ):
            with self.subTest(coverage=coverage):
                report = reports.build_report(
                    self.tool, self.source, coverage, [], mode="advisory"
                )
                self.assertEqual(report["invocation"]["status"], "error")
                self.assertEqual(reports.gate_exit_code(report), 2)
        report = self.report(status="error", error_code="invalid_report", exit_code=0)
        self.assertEqual(reports.gate_exit_code(report), 2)
        self.assertFalse(reports.to_sarif(report)["runs"][0]["invocations"][0]["executionSuccessful"])
        for exit_code in (1, 2, -9):
            self.assertEqual(reports.gate_exit_code(self.report(exit_code=exit_code)), 2)

    def test_empty_scope_requires_explicit_not_applicable(self):
        zero = {"selected": 0, "scanned": 0, "skipped": 0}
        empty = reports.build_report(self.tool, self.source, zero, [])
        self.assertEqual(reports.gate_exit_code(empty), 2)
        declared = reports.build_report(
            self.tool, self.source, zero, [], status="not_applicable", exit_code=None
        )
        self.assertEqual(declared["policy"]["verdict"], "not_applicable")
        self.assertEqual(reports.gate_exit_code(declared), 0)
        with self.assertRaises(reports.ReportError):
            self.report(status="not_applicable", exit_code=None)

    def test_completed_admits_findings_but_rejects_errors_and_empty_scope(self):
        complete = self.report()
        blocking = self.report([{"rule_id": "example.rule", "severity": "warning"}], exit_code=1)
        incomplete = reports.build_report(
            self.tool, self.source, {"selected": 2, "scanned": 1, "skipped": 1}, [], mode="advisory"
        )
        not_applicable = reports.build_report(
            dict(self.tool, name="zizmor"), self.source,
            {"selected": 0, "scanned": 0, "skipped": 0}, [],
            status="not_applicable", exit_code=None,
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reports.json"
            for value, expected_exit in (
                (complete, 0), (blocking, 0), (incomplete, 1),
                (not_applicable, 1), ([complete, not_applicable], 1),
            ):
                with self.subTest(expected_exit=expected_exit, value=value):
                    path.write_text(json.dumps(value))
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(reports.main(["completed", str(path)]), expected_exit)
                    self.assertEqual(json.loads(output.getvalue())["completed"], expected_exit == 0)

    def test_all_input_identities_and_typed_counts_are_required(self):
        for missing in self.tool:
            tool = dict(self.tool)
            del tool[missing]
            with self.subTest(missing=missing), self.assertRaises(reports.ReportError):
                reports.build_report(tool, self.source, self.coverage, [])
        for missing in self.source:
            source = dict(self.source)
            del source[missing]
            with self.subTest(missing=missing), self.assertRaises(reports.ReportError):
                reports.build_report(self.tool, source, self.coverage, [])
        for coverage in (
            {"selected": True, "scanned": 1, "skipped": 0},
            {"selected": 1, "scanned": 2, "skipped": 0},
            {"selected": -1, "scanned": 0, "skipped": 0},
        ):
            with self.assertRaises(reports.ReportError):
                reports.build_report(self.tool, self.source, coverage, [])
        for field in ("status", "mode", "threshold", "error_code"):
            with self.subTest(field=field), self.assertRaises(reports.ReportError):
                self.report(**{field: ["invalid"]})

    def test_private_locations_and_their_hashes_are_not_published(self):
        private_path = "records/value-never-published.py"
        findings = [
            {"rule_id": "b.rule", "severity": "warning", "path": private_path, "line": 4},
            {"rule_id": "a.rule", "severity": "error", "path": "src/other.py", "line": 2},
            {"rule_id": "b.rule", "severity": "warning", "path": "src/third.py", "line": 8},
        ]
        report = self.report(findings)
        self.assertEqual(report, self.report(list(reversed(findings))))
        self.assertEqual(sum(x["count"] for x in report["findings"]), 3)
        output = json.dumps(reports.to_sarif(report), sort_keys=True)
        for forbidden in (private_path, hashlib.sha256(private_path.encode()).hexdigest(), "locations"):
            self.assertNotIn(forbidden, output)
        # Private filenames never contribute to a public fingerprint.
        changed = copy.deepcopy(findings)
        changed[0]["path"] = "records/different-private-name.py"
        self.assertEqual(report, self.report(changed))

    def test_public_locations_require_opt_in_and_valid_relative_paths(self):
        finding = {"rule_id": "rule.one", "severity": "note", "path": "src/space name.py", "line": 7}
        report = self.report([finding], public_paths=True)
        result = reports.to_sarif(report)["runs"][0]["results"][0]
        location = result["locations"][0]["physicalLocation"]
        self.assertEqual(location["artifactLocation"]["uri"], "src/space%20name.py")
        self.assertEqual(location["region"]["startLine"], 7)
        for bad in ("../private.py", "/private.py", "src/../private.py", "C:\\private.py", "./src.py", "x\ny.py", "src/\ud800.py"):
            with self.subTest(path=bad), self.assertRaises(reports.ReportError):
                self.report([dict(finding, path=bad)], public_paths=True)

    def test_policy_and_fingerprint_cannot_be_overridden(self):
        report = self.report([{"rule_id": "rule.one", "severity": "error"}])
        for target, key, value in (
            ("policy", "verdict", "pass"),
            ("invocation", "status", "not_applicable"),
            ("source", "extra", "private-data"),
        ):
            changed = copy.deepcopy(report)
            changed[target][key] = value
            with self.assertRaises(reports.ReportError):
                reports.validate_report(changed)
        changed = copy.deepcopy(report)
        changed["findings"][0]["fingerprint"] = "f" * 64
        with self.assertRaises(reports.ReportError):
            reports.validate_report(changed)
        with self.assertRaises(reports.ReportError):
            self.report([{"rule_id": "rule.one", "severity": "error", "message": "private-data"}])

    def test_sarif_keeps_tool_owners_distinct_and_rejects_duplicates(self):
        first = self.report([{"rule_id": "shared.rule", "severity": "warning"}])
        second = reports.build_report(
            dict(self.tool, name="zizmor"), self.source, self.coverage,
            [{"rule_id": "shared.rule", "severity": "warning"}],
        )
        sarif = reports.to_sarif([second, first])
        self.assertEqual([run["tool"]["driver"]["name"] for run in sarif["runs"]], ["opengrep", "zizmor"])
        self.assertEqual(len(sarif["runs"]), 2)
        self.assertEqual(sarif, reports.to_sarif([first, second]))
        with self.assertRaises(reports.ReportError):
            reports.to_sarif([first, first])
        with self.assertRaises(reports.ReportError):
            reports.gate_exit_code([])

    def test_privacy_summaries_are_aggregate_only(self):
        gitleaks = dict(self.tool, name="gitleaks", version="8.30.1")
        summary = {
            "scanner": "gitleaks", "status": "findings", "finding_count": 2,
            "counts_by_rule": {"example-rule": 2}, "reviewed_nonsecret_count": 1,
            "detected_finding_count": 3,
            "findings": [{"file": "records/value-never-published", "line": 7, "Secret": "private-marker"}],
        }
        result = reports.privacy_report(gitleaks, self.source, summary, coverage=self.coverage, exit_code=1)
        output = json.dumps(reports.to_sarif(result))
        self.assertEqual(result["reviewed_count"], 1)
        self.assertEqual(result["findings"][0]["count"], 2)
        for forbidden in ("records/", "private-marker", "locations"):
            self.assertNotIn(forbidden, output)
        with self.assertRaises(reports.ReportError):
            reports.privacy_report(gitleaks, self.source, summary, exit_code=1)
        presidio = dict(self.tool, name="presidio", version="2.2.366+python315.1")
        summary = {
            "engine": "presidio", "status": "advisory_findings", "files_selected": 2,
            "files_scanned": 2, "skipped_count": 0, "blocking_findings": 0,
            "advisory_findings": 2, "reviewed_nonidentifier_count": 1,
            "findings": [{"path": "records/private-name", "entity": "private-marker"}],
        }
        result = reports.privacy_report(presidio, self.source, summary)
        self.assertEqual(result["policy"]["verdict"], "pass")
        self.assertEqual(result["policy"]["threshold"], "error")
        self.assertNotIn("private-", json.dumps(result))
        summary["skipped_count"] = 1
        summary["files_scanned"] = 1
        summary["status"] = "incomplete"
        self.assertEqual(reports.gate_exit_code(reports.privacy_report(presidio, self.source, summary)), 2)
        for change in ({"coverage_complete": True}, {"status": "no_supported_identifiers_detected"}):
            with self.subTest(change=change), self.assertRaises(reports.ReportError):
                reports.privacy_report(presidio, self.source, dict(summary, **change))
        with self.assertRaises(reports.ReportError):
            reports.privacy_report(presidio, self.source, summary, mode="advisory")

    def test_strict_bounded_json_reader_rejects_aliases_and_invalid_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "input.json"
            for data in ('{"a": 1, "a": 2}', '{"a": NaN}', '{"a": Infinity}', 'not-json'):
                path.write_text(data)
                with self.assertRaises(reports.ReportError):
                    reports.load_json(path)
            path.write_text('{}')
            alias = root / "alias.json"
            alias.symlink_to(path)
            with self.assertRaises(reports.ReportError):
                reports.load_json(alias)
            alias.unlink()
            os.link(path, alias)
            with self.assertRaises(reports.ReportError):
                reports.load_json(path)
            alias.unlink()
            path.write_bytes(b" " * (reports.MAX_BYTES + 1))
            with self.assertRaises(reports.ReportError):
                reports.load_json(path)

    def test_output_is_new_private_file_outside_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.mkdir()
            path = root / "report.json"
            reports.write_json(self.report(), path, source_root=source)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(reports.load_json(path), self.report())
            with self.assertRaises(reports.ReportError):
                reports.write_json(self.report(), path, source_root=source)
            with self.assertRaises(reports.ReportError):
                reports.write_json(self.report(), source / "generated.json", source_root=source)
            alias = root / "linked"
            alias.symlink_to(source, target_is_directory=True)
            with self.assertRaises(reports.ReportError):
                reports.write_json(self.report(), alias / "generated.json", source_root=source)
            with self.assertRaises(reports.ReportError):
                reports.write_json(self.report(), root / "invalid\x00.json", source_root=source)
            with self.assertRaises(reports.ReportError):
                reports.write_json(self.report(), root / "generated.json", source_root="invalid\x00")

    def test_schema_matches_admitted_reports_and_rejects_extra_payload(self):
        root = Path(__file__).resolve().parents[1]
        schema = json.loads((root / 'schemas/security-scan.schema.json').read_text())
        validate = compile_schema(schema)
        report = self.report()
        validate(report)
        validate(self.report([{"rule_id": "rule.one", "severity": "error", "path": "src/code.py", "line": 1}], public_paths=True))
        with self.assertRaises(fastjsonschema.JsonSchemaException):
            validate(dict(report, raw_scanner_output="private-marker"))

    def test_cli_failure_is_safe_and_missing_report_never_passes(self):
        output = io.StringIO()
        with redirect_stdout(output):
            result = reports.main(["gate", "/missing/private-marker.json"])
        self.assertEqual(result, 2)
        self.assertNotIn("private-marker", output.getvalue())
        self.assertEqual(json.loads(output.getvalue())["status"], "error")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "scan.json"
            path.write_text(json.dumps(self.report([{"rule_id": "rule.one", "severity": "warning"}])))
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(reports.main(["gate", str(path)]), 1)
            self.assertEqual(json.loads(output.getvalue())["policy_verdict"], "fail")

    def test_cli_accepts_generated_report_arrays_and_single_report_files(self):
        blocking = self.report([{"rule_id": "rule.one", "severity": "warning"}])
        advisory = reports.build_report(
            dict(self.tool, name="zizmor"), self.source, self.coverage,
            [{"rule_id": "rule.two", "severity": "warning"}], mode="advisory",
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.mkdir()
            artifact = root / "reports.json"
            reports.write_json([advisory, blocking], artifact, source_root=source)
            for action, expected_exit in (("validate", 0), ("gate", 1), ("sarif", 0)):
                with self.subTest(action=action):
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(reports.main([action, str(artifact)]), expected_exit)
                    document = json.loads(output.getvalue())
                    if action == "sarif":
                        self.assertEqual(document, reports.to_sarif([blocking, advisory]))
                    else:
                        self.assertEqual(document["reports"], 2)
                        self.assertEqual(document["policy_verdict"], "fail" if action == "gate" else "not_evaluated")
            single = root / "single.json"
            array = root / "array.json"
            reports.write_json(blocking, single, source_root=source)
            reports.write_json([advisory], array, source_root=source)
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(reports.main(["sarif", str(single), str(array)]), 0)
            self.assertEqual(json.loads(output.getvalue()), reports.to_sarif([blocking, advisory]))

    def test_cli_rejects_nested_arrays_and_duplicate_owners_across_files(self):
        report = self.report()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact = root / "reports.json"
            duplicate = root / "duplicate.json"
            duplicate.write_text(json.dumps(report))
            for payload in ([[report]], [report, [report]], [], [report, report]):
                artifact.write_text(json.dumps(payload))
                for action in ("validate", "gate", "completed", "sarif"):
                    with self.subTest(action=action, payload=payload):
                        output = io.StringIO()
                        with redirect_stdout(output):
                            self.assertEqual(reports.main([action, str(artifact)]), 2)
                        self.assertEqual(json.loads(output.getvalue())["status"], "error")
            artifact.write_text(json.dumps([report]))
            for action in ("validate", "gate", "completed", "sarif"):
                with self.subTest(action=action, cross_file_duplicate=True):
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(reports.main([action, str(artifact), str(duplicate)]), 2)
                    self.assertEqual(json.loads(output.getvalue())["status"], "error")


if __name__ == "__main__":
    unittest.main()
