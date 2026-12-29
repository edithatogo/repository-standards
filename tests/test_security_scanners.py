"""Qualified scope, safe adapters, and independent policy using inert inputs."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import security_reports as reports
import security_scanners as scanner


class ScannerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="security-profile-tests-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Inert fixture")
        self.add("README.md", "ordinary inert fixture\n")
        self.git("commit", "-qm", "Inert fixture")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, capture_output=True, check=True)

    def add(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        self.git("add", "--", name)
        return path

    def workflow(self):
        return self.add(".github/workflows/fixture.yml", "name: Inert\non: push\njobs: {}\n")

    @staticmethod
    def counts(scanned=1, skipped=0):
        return (f"sg: summary|file: scannedFileCount={scanned},skippedFileCount={skipped}\n"
                "sg: summary|rule: effectiveRuleCount=1,skippedRuleCount=0\n")

    def scans(self, side_effect):
        return (mock.patch.object(scanner.tooling, "verify_tool", return_value=Path("/inert/engine")),
                mock.patch.object(scanner, "native_json", side_effect=side_effect))

    def test_tracked_scope_includes_helpers_templates_and_excludes_yaml_from_python(self):
        self.workflow()
        self.add(".github/actions/example/action.yml", "name: Inert\nruns: {}\n")
        self.add(".github/actions/example/helper.py", "value = 1\n")
        self.add("templates/python/.github/workflows/ci.yml", "jobs: {}\n")
        self.add("managed-files/templates/workflow.yml", "jobs:\n  example: {}\n")
        self.add("managed-files/templates/config.yml", "config: {}\n")
        self.add("app.py", "value = 2\n")
        self.add("config.yml", "value: 2\n")
        (self.root / "untracked.py").write_text("value = 3\n")
        workflows = scanner.tracked_inventory(self.root, "workflows")
        self.assertEqual(len(workflows["targets"]), 5)
        self.assertIn("managed-files/templates/config.yml", workflows["targets"])
        python = scanner.tracked_inventory(self.root, "python")
        self.assertEqual(python["targets"], [".github/actions/example/helper.py", "app.py"])
        self.assertEqual(python, scanner.tracked_inventory(self.root, "python"))
        (self.root / "app.py").write_text("value = 4\n")
        self.assertNotEqual(python["sha256"], scanner.tracked_inventory(self.root, "python")["sha256"])

    def test_symlinks_wrong_root_and_unsupported_inventory_fail(self):
        self.workflow()
        (self.root / "alias.py").symlink_to(self.root / "README.md")
        self.git("add", "alias.py")
        for root, kind in ((self.root, "python"), (self.root, "unknown"),
                           (self.root / ".github", "workflows")):
            with self.subTest(kind=kind, root=root.name), self.assertRaises(scanner.ScanError):
                scanner.tracked_inventory(root, kind)

    def test_empty_scope_is_explicit_and_never_executes_an_engine(self):
        with mock.patch.object(scanner.tooling, "verify_tool", side_effect=AssertionError("must not execute")):
            result = scanner.scan_profile(self.root, "workflow-security", self.root)
        self.assertEqual([row["invocation"]["status"] for row in result], ["not_applicable"] * 2)
        self.assertEqual(reports.gate_exit_code(result), 0)

    def test_clean_repeated_inputs_produce_identical_reports_and_offline_commands(self):
        self.workflow()
        first, second = self.scans([([], "", 0), ([], self.counts(), 0)] * 2)
        with first, second as native:
            a = scanner.scan_profile(self.root, "workflow-security", self.root)
            b = scanner.scan_profile(self.root, "workflow-security", self.root)
        self.assertEqual(a, b)
        self.assertEqual(reports.gate_exit_code(a), 0)
        command = native.call_args_list[0].args[0]
        for flag in ("--offline", "--no-config", "--strict-collection", "--collect=all"):
            self.assertIn(flag, command)
        self.assertIn("--custom-languages=ignore", native.call_args_list[1].args[0])

    def test_ast_policy_finding_blocks_without_relaying_native_content(self):
        self.workflow()
        raw = [{"ruleId": "gha-step-security-banned", "file": ".github/workflows/fixture.yml",
                "severity": "error", "range": {"start": {"line": 1}},
                "text": "PRIVATE_MATCH_SENTINEL", "message": "PRIVATE_MESSAGE_SENTINEL"}]
        first, second = self.scans([([], "", 0), (raw, self.counts(), 1)])
        with first, second:
            result = scanner.scan_profile(self.root, "workflow-security", self.root)
        self.assertEqual(reports.gate_exit_code(result), 1)
        encoded = json.dumps(result)
        self.assertNotIn("PRIVATE_", encoded)
        self.assertNotIn("fixture.yml", encoded)

    def test_advisory_zizmor_findings_retain_finding_verdict_on_exit_zero(self):
        self.workflow()
        raw = [{"ignored": False, "ident": "excessive-permissions",
                "determinations": {"severity": "High"}, "desc": "PRIVATE_SENTINEL",
                "locations": [{"symbolic": {"kind": "Primary", "key": {
                    "Local": {"verbatim_path": ".github/workflows/fixture.yml"}}},
                    "concrete": {"location": {"start_point": {"row": 1}},
                                 "feature": "PRIVATE_SOURCE_SENTINEL"}}]}]
        first, second = self.scans([(raw, "", 0), ([], self.counts(), 0)])
        with first, second:
            result = scanner.scan_profile(self.root, "workflow-security", self.root)
        self.assertEqual(result[0]["policy"], {"mode": "advisory", "threshold": "warning", "verdict": "pass"})
        self.assertEqual(len(result[0]["findings"]), 1)
        self.assertEqual(reports.gate_exit_code(result), 0)
        self.assertNotIn("PRIVATE_", json.dumps(reports.to_sarif(result)))

    def test_enrolled_python_policy_uses_producer_catalogue_and_retains_every_finding(self):
        source = self.add("app.py", "value = 1\n")
        warning = {"check_id": "inert.rule", "path": "app.py", "start": {"line": 1},
                   "extra": {"severity": "WARNING", "message": "PRIVATE_NATIVE_MESSAGE"}}
        note = {"check_id": "info.rule", "path": "app.py", "start": {"line": 1},
                "extra": {"severity": "INFO", "message": "PRIVATE_INFO_MESSAGE"}}
        consumer = {"source_path": ".", "findings": [{
            "path": "app.py", "finding_sha256": scanner.admissions.review.native_finding_sha256(warning),
            "rule_id": "inert.rule", "severity": "WARNING",
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "prerequisites": [], "inventory_prerequisites": []}]}
        self.add("profiles/opengrep-frozen-admissions.json", '{"approved":true}\n')
        native = ({"results": [warning, note]},
                  {"inventory_sha256": scanner.tracked_inventory(self.root, "python")["sha256"]})
        with mock.patch.object(scanner.tooling, "verify_tool", return_value=Path("/inert/engine")), \
                mock.patch.object(scanner.security_opengrep, "scan", return_value=native), \
                mock.patch.object(scanner.admissions, "load_catalogue", return_value=consumer) as catalogue:
            result = scanner.scan_profile(self.root, "python-security", self.root,
                                          enforce_admitted=True, repository="example/fixture", repository_id=123)
            self.assertTrue(catalogue.call_args.args[0].is_relative_to(scanner.ROOT))
            self.assertEqual(catalogue.call_args.kwargs["repository_id"], 123)
            self.assertEqual(result[0]["schema_version"], 2)
            self.assertEqual(sum(row["count"] for row in result[0]["findings"]), 2)
            self.assertEqual(result[0]["reviewed_count"], 1)
            self.assertEqual(reports.gate_exit_code(result), 0)
            self.assertNotIn("PRIVATE_", json.dumps(reports.to_sarif(result)))
            catalogue.return_value = {"source_path": ".", "findings": []}
            unresolved = scanner.scan_profile(self.root, "python-security", self.root,
                                              enforce_admitted=True, repository="example/fixture", repository_id=123)
            self.assertEqual(unresolved[0]["reviewed_count"], 0)
            self.assertEqual(reports.gate_exit_code(unresolved), 1)

    def test_default_python_profile_remains_advisory_without_reading_admissions(self):
        self.add("app.py", "value = 1\n")
        raw = {"results": [{"check_id": "inert.rule", "path": "app.py", "start": {"line": 1},
                            "extra": {"severity": "WARNING"}}]}
        receipt = {"inventory_sha256": scanner.tracked_inventory(self.root, "python")["sha256"]}
        with mock.patch.object(scanner.tooling, "verify_tool", return_value=Path("/inert/engine")), \
                mock.patch.object(scanner.security_opengrep, "scan", return_value=(raw, receipt)), \
                mock.patch.object(scanner.admissions, "load_catalogue", side_effect=AssertionError("not enrolled")):
            result = scanner.scan_profile(self.root, "python-security", self.root)
        self.assertEqual(result[0]["schema_version"], 1)
        self.assertEqual(result[0]["policy"]["mode"], "advisory")
        self.assertEqual(reports.gate_exit_code(result), 0)

    def test_post_scan_verification_cannot_exceed_the_profile_deadline(self):
        self.add("app.py", "value = 1\n")
        receipt = {"inventory_sha256": scanner.tracked_inventory(self.root, "python")["sha256"]}
        with mock.patch.object(scanner.tooling, "verify_tool", return_value=Path("/inert/engine")), \
                mock.patch.object(scanner.security_opengrep, "scan", return_value=({"results": []}, receipt)), \
                mock.patch.object(scanner.admissions, "load_catalogue", return_value={"findings": []}), \
                mock.patch.object(scanner.admissions, "match_admissions",
                                  return_value=([], {"inactive_admissions": 0})), \
                mock.patch.object(scanner.time, "monotonic", side_effect=[0, 0, 300]):
            result = scanner.scan_profile(self.root, "python-security", self.root,
                                          enforce_admitted=True, repository="example/fixture", repository_id=123)
        self.assertEqual(reports.gate_exit_code(result), 2)
        self.assertEqual(result[0]["invocation"]["error_code"], "execution_failed")
        self.assertEqual(result[0]["reviewed_count"], 0)

    def test_empty_claim_cannot_skip_enrolled_canonical_python_inventory(self):
        self.add("app.py", "value = 1\n")
        claimed = {"targets": [], "sha256": "1" * 64, "bytes": 0}
        with mock.patch.object(scanner, "tracked_inventory", return_value=claimed), \
                mock.patch.object(scanner.admissions, "load_catalogue", return_value={"findings": []}), \
                mock.patch.object(scanner.security_opengrep, "scan") as native, \
                self.assertRaises(ValueError):
            scanner.scan_profile(self.root, "python-security", self.root,
                                 enforce_admitted=True, repository="example/fixture", repository_id=123)
        native.assert_not_called()

    def test_unenrolled_or_inconsistent_identity_fails_before_native_execution(self):
        self.add("app.py", "value = 1\n")
        with mock.patch.object(scanner.security_opengrep, "scan") as native:
            for profile, options in (
                ("python-security", {"enforce_admitted": True, "repository": "not/enrolled", "repository_id": 123}),
                ("python-security", {"enforce_admitted": True}),
                ("workflow-security", {"enforce_admitted": True, "repository": "example/fixture", "repository_id": 123}),
                ("python-security", {"repository": "example/fixture", "repository_id": 123}),
            ):
                with self.subTest(profile=profile, options=options), self.assertRaises(ValueError):
                    scanner.scan_profile(self.root, profile, self.root, **options)
            native.assert_not_called()

    def test_missing_coverage_and_operational_errors_never_pass_advisory_policy(self):
        self.workflow()
        for outputs in ([([], "", 0), ([], self.counts(0, 1), 0)],
                        [ValueError("PRIVATE_SENTINEL"), ([], self.counts(), 0)]):
            first, second = self.scans(outputs)
            with first, second:
                result = scanner.scan_profile(self.root, "workflow-security", self.root)
            self.assertEqual(reports.gate_exit_code(result), 2)
            self.assertNotIn("PRIVATE_SENTINEL", json.dumps(result))

    def test_source_mutation_during_scan_is_incomplete(self):
        path = self.workflow()
        def native(*_args):
            path.write_text(path.read_text() + "# changed\n")
            return [], self.counts(), 0
        first, second = self.scans(native)
        with first, second:
            result = scanner.scan_profile(self.root, "workflow-security", self.root)
        self.assertEqual(reports.gate_exit_code(result), 2)
        self.assertEqual(result[0]["invocation"]["error_code"], "incomplete_coverage")

    def test_changed_rule_digest_is_rejected_before_scanning(self):
        policy = copy.deepcopy(scanner.load_policy())
        policy["profiles"]["workflow-security"]["rules"]["ast-grep"]["sha256"] = "0" * 64
        with mock.patch.object(reports, "load_json", return_value=policy), self.assertRaises(scanner.ScanError):
            scanner.load_policy()

    def test_native_stdout_and_stderr_are_bounded_and_remain_private(self):
        data, diagnostic, code = scanner.native_json(
            [sys.executable, "-I", "-c", "import sys; print('[]'); print('ordinary', file=sys.stderr)"], self.root, 5)
        self.assertEqual((data, diagnostic, code), ([], "ordinary\n", 0))
        with mock.patch.object(scanner, "MAX_REPORT", 16), self.assertRaises(ValueError):
            scanner.native_json([sys.executable, "-I", "-c", "print('x' * 100)"], self.root, 5)

    def test_cli_parser_errors_are_fixed_and_outputs_do_not_enter_checkout(self):
        for args in (["--profile", "PRIVATE_SENTINEL"], ["--PRIVATE_SENTINEL"]):
            output, error = io.StringIO(), io.StringIO()
            with redirect_stdout(output), redirect_stderr(error):
                self.assertEqual(scanner.main(args), 2)
            self.assertNotIn("PRIVATE_SENTINEL", output.getvalue() + error.getvalue())
            self.assertEqual(error.getvalue(), "")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(scanner.main(["--profile", "python-security", "--root", str(self.root),
                "--tools", str(self.root), "--output", str(self.root / "reports")]), 2)
        self.assertFalse((self.root / "reports").exists())
        with tempfile.TemporaryDirectory(prefix="separate-consumer-") as consumer:
            with mock.patch.object(scanner, "ROOT", self.root), redirect_stdout(io.StringIO()):
                self.assertEqual(scanner.main(["--profile", "python-security", "--root", consumer,
                    "--tools", str(self.root), "--output", str(self.root / "producer-reports")]), 2)
        self.assertFalse((self.root / "producer-reports").exists())


if __name__ == "__main__":
    unittest.main()
