"""Benign integrity and receipt controls for the supplemental rule bundle."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("qodana_scan", ROOT / "opengrep/scan_qodana.py")
assert SPEC and SPEC.loader
qodana = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(qodana)


class BundleTests(unittest.TestCase):
    def test_exact_audited_python_bundle(self):
        manifest = qodana.verify_bundle(ROOT / "opengrep/qodana")
        self.assertEqual(len(manifest["rules"]), 68)
        self.assertEqual({r["license"] for r in manifest["rules"]}, {"MIT"})
        self.assertEqual({r["severity"] for r in manifest["rules"]}, {"INFO", "WARNING", "ERROR"})

    def test_tampering_extra_rule_and_symlink_are_rejected(self):
        for mutation in ("changed", "extra", "symlink", "missing-license", "duplicate-id"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                bundle = Path(tmp) / "bundle"
                shutil.copytree(ROOT / "opengrep/qodana", bundle)
                manifest = json.loads((bundle / "manifest.json").read_text())
                first = bundle / manifest["rules"][0]["path"]
                if mutation == "changed":
                    first.write_text(first.read_text() + "\n# changed\n")
                elif mutation == "extra":
                    (bundle / "python/extra.yaml").write_text("rules: []\n")
                elif mutation == "symlink":
                    first.unlink()
                    first.symlink_to(ROOT / "opengrep/qodana" / manifest["rules"][0]["path"])
                elif mutation == "missing-license":
                    (bundle / "LICENSE").unlink()
                else:
                    manifest["rules"][1]["id"] = manifest["rules"][0]["id"]
                    (bundle / "manifest.json").write_text(json.dumps(manifest))
                with self.assertRaises(qodana.QualificationError):
                    qodana.verify_bundle(bundle)


    def test_python_derivative_preserves_exact_selector_scope_and_original_bytes(self):
        bundle = ROOT / "opengrep/qodana"
        manifest = qodana.verify_bundle(bundle)
        transform = qodana.PYTHON_TRANSFORM
        original = (bundle / transform["path"]).read_bytes()
        original_manifest = (bundle / "manifest.json").read_bytes()
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "rules"
            applied = qodana.stage_rules(bundle, destination, manifest["rules"], [transform])
            self.assertEqual(len(applied), 1)
            self.assertEqual(applied[0]["name"], "python-wildcard-call-selector")
            self.assertEqual(applied[0]["original_sha256"], transform["original_sha256"])
            self.assertEqual(applied[0]["derived_sha256"], transform["derived_sha256"])
            actual = {path.relative_to(destination).as_posix()
                      for path in destination.rglob("*") if path.is_file()}
            self.assertEqual(actual, {rule["path"] for rule in manifest["rules"]})
            self.assertEqual(len(actual), 68)
            for rule in manifest["rules"]:
                staged = (destination / rule["path"]).read_bytes()
                raw = (bundle / rule["path"]).read_bytes()
                expected = (raw.replace(transform["before"].encode(), transform["after"].encode(), 1)
                            if rule["id"] == transform["rule_id"] else raw)
                self.assertEqual(staged, expected)
            derived = (destination / transform["path"]).read_bytes()
            self.assertEqual(hashlib.sha256(derived).hexdigest(), transform["derived_sha256"])
            before = yaml.safe_load(original)["rules"][0]
            after = yaml.safe_load(derived)["rules"][0]
            self.assertNotIn("metavariable-regex", after)
            old_branches = before["patterns"][0]["pattern-either"]
            branches = after["patterns"][0]["pattern-either"]
            self.assertEqual(len(branches), 2)
            self.assertEqual(branches[0], {"patterns": [old_branches[0], {
                "metavariable-regex": {"metavariable": "$X", "regex": before["metavariable-regex"]["X"]},
            }]})
            self.assertEqual(branches[1], old_branches[1])
            self.assertEqual(after["patterns"][1:], before["patterns"][1:])
            self.assertEqual({key: value for key, value in after.items() if key != "patterns"},
                             {key: value for key, value in before.items()
                              if key not in ("patterns", "metavariable-regex")})
        self.assertEqual((bundle / transform["path"]).read_bytes(), original)
        self.assertEqual((bundle / "manifest.json").read_bytes(), original_manifest)

    def test_python_derivative_rejects_unbound_or_tampered_staging(self):
        bundle = ROOT / "opengrep/qodana"
        rules = qodana.verify_bundle(bundle)["rules"]
        for mutation in ("before", "after", "derived-digest", "original-digest", "boolean-count", "missing-rule"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                transform = copy.deepcopy(qodana.PYTHON_TRANSFORM)
                selected = rules
                if mutation == "before":
                    transform["before"] = "absent original block\n"
                elif mutation == "after":
                    transform["after"] = transform["after"].replace("metavariable: $X", "metavariable: $OTHER")
                elif mutation == "derived-digest":
                    transform["derived_sha256"] = "0" * 64
                elif mutation == "original-digest":
                    transform["original_sha256"] = "0" * 64
                elif mutation == "boolean-count":
                    transform["occurrences"] = True
                else:
                    selected = [rule for rule in rules if rule["id"] != transform["rule_id"]]
                with self.assertRaises(qodana.QualificationError):
                    qodana.stage_rules(bundle, Path(temporary) / "rules", selected, [transform])


class DiagnosticTests(unittest.TestCase):
    def test_only_exact_version_bound_option_notices_are_accepted(self):
        for version, notices in qodana.OPTION_NOTICES.items():
            for notice in notices:
                for framing in (notice, "[00.09]" + notice, "\x1b[33m[00.09]" + notice + "\x1b[0m"):
                    with self.subTest(version=version, framing=framing):
                        self.assertEqual(qodana.qualify_diagnostics(framing, version), 1)
            self.assertEqual(qodana.qualify_diagnostics("\n".join(sorted(notices)), version), len(notices))
        for version, notice in (("1.33.1", qodana.UNSUPPORTED_VERSION_NOTICE),
                                ("9.9.9", qodana.EXPERIMENTAL_OPTION_NOTICE)):
            with self.subTest(version=version), self.assertRaises(qodana.QualificationError):
                qodana.qualify_diagnostics(notice, version)

    def test_analysis_diagnostics_cannot_hide_behind_valid_option_notices(self):
        notice = qodana.EXPERIMENTAL_OPTION_NOTICE
        diagnostics = (
            "[00.02][WARNING]: new analysis warning",
            "\x1b[31m[ERROR]\x1b[0m: parsing failed",
            "WARNING: incomplete analysis", "ERROR: incomplete analysis",
            "Skipping unknown field 'metavariable-regex' in rule", "Skipped unknown field 'selector'",
            "Ignoring field 'selector'", "Fixpoint timeout while analysing source",
            notice + " appended detail", notice.replace("without notice", "without any notice"),
            notice + "\n[WARNING]: another warning", notice + "\nSkipping unknown field 'selector'",
        )
        for diagnostic in diagnostics:
            with self.subTest(diagnostic=diagnostic), self.assertRaises(qodana.QualificationError):
                qodana.qualify_diagnostics(diagnostic, "2.0.0")
        benign = ("[00.10][INFO]: scanning tools/error-handler.py\n"
                  "[INFO]: loaded warning-handler and timeout-counter rules\n"
                  "2 files scanned, 0 errors, 0 warnings\n")
        self.assertEqual(qodana.qualify_diagnostics(benign, "2.0.0"), 0)

    def test_diagnostic_input_is_bounded_before_qualification(self):
        with mock.patch.object(qodana, "MAX_DIAGNOSTIC_BYTES", 8):
            with self.assertRaises(qodana.QualificationError):
                qodana.qualify_diagnostics("x" * 9, "2.0.0")
            with tempfile.TemporaryDirectory() as temporary:
                path = Path(temporary) / "diagnostics.txt"
                path.write_bytes(b"x" * 9)
                with self.assertRaises(qodana.QualificationError):
                    qodana.read_diagnostics(path, "2.0.0")


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.manifest = qodana.verify_bundle(ROOT / "opengrep/qodana")
        self.targets = ["tools/example.py"]
        self.report = {
            "version": "1.33.1", "results": [], "errors": [], "skipped_rules": [],
            "paths": {"scanned": self.targets.copy(), "skipped": []},
            "time": {"rules": [r["id"] for r in self.manifest["rules"]]},
        }

    def qualify(self, report=None, exit_code=0):
        return qodana.qualify_report(
            self.report if report is None else report,
            exit_code=exit_code, targets=self.targets,
            manifest=self.manifest, engine_version="1.33.1",
        )

    def test_all_severities_are_advisory_without_raw_findings(self):
        for severity in ("INFO", "WARNING", "ERROR"):
            rule = next(r for r in self.manifest["rules"] if r["severity"] == severity)
            self.report["results"].append({
                "check_id": rule["id"], "path": self.targets[0],
                "extra": {"severity": severity, "message": "PRIVATE_SENTINEL"},
            })
        receipt = self.qualify()
        self.assertEqual(receipt["advisory_findings"], 3)
        self.assertEqual(receipt["rules_loaded"], 68)
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(receipt))
        self.assertNotIn("tools/example.py", json.dumps(receipt))

    def test_failure_receipts_are_distinct_and_do_not_echo_report_content(self):
        secret = "PRIVATE_SENTINEL"
        cases = (
            ({"version": secret}, 3, "Supplemental scanner returned nonzero exit code 3"),
            ({"version": secret}, secret, "Supplemental scanner returned an invalid exit code"),
            ([secret], 0, "Supplemental scanner report is not an object"),
            ({"version": secret}, 0,
             "Supplemental scanner report engine version differs from the qualified pin"),
        )
        for report, exit_code, expected in cases:
            with self.subTest(exit_code=exit_code, expected=expected):
                with self.assertRaises(qodana.QualificationError) as error:
                    self.qualify(report=report, exit_code=exit_code)
                self.assertEqual(str(error.exception), expected)
                self.assertNotIn(secret, str(error.exception))

    def test_failed_or_incomplete_execution_cannot_pass(self):
        invalid = []
        for key in ("results", "errors", "paths", "time", "version", "skipped_rules"):
            report = copy.deepcopy(self.report)
            del report[key]
            invalid.append(report)
        for values in ([], ["tools/other.py"], self.targets * 2):
            report = copy.deepcopy(self.report)
            report["paths"]["scanned"] = values
            invalid.append(report)
        report = copy.deepcopy(self.report)
        report["errors"] = [{"message": "PRIVATE_SENTINEL"}]
        invalid.append(report)
        for skipped in (None, [{"path": "PRIVATE_SENTINEL"}]):
            report = copy.deepcopy(self.report)
            report["paths"]["skipped"] = skipped
            invalid.append(report)
        report = copy.deepcopy(self.report)
        report["time"]["rules"].pop()
        invalid.append(report)
        report = copy.deepcopy(self.report)
        report["time"]["rules"].append(report["time"]["rules"][0])
        invalid.append(report)
        report = copy.deepcopy(self.report)
        report["results"] = [{"check_id": "unknown", "path": self.targets[0]}]
        invalid.append(report)
        for report in invalid:
            with self.subTest(report=report), self.assertRaises(qodana.QualificationError):
                self.qualify(report)
        for code in (1, 2, 3, 123, -9):
            with self.subTest(code=code), self.assertRaises(qodana.QualificationError):
                self.qualify(exit_code=code)

    def test_supplement_uses_all_rules_and_never_remote_config(self):
        args = qodana.scan_command(Path("/verified/opengrep"), ROOT / "opengrep/qodana", self.targets)
        self.assertIn("--strict", args)
        self.assertIn("--time", args)
        self.assertIn("--disable-version-check", args)
        self.assertNotIn("--error", args)
        self.assertNotIn("--severity", args)
        self.assertNotIn("--validate", args)
        self.assertNotIn("p/python", args)
        self.assertEqual(args[-2:], ["--", "tools/example.py"])


    def test_python_entrypoint_checks_stderr_and_removes_temporary_derivatives(self):
        cases = (
            ("1.33.1", "", 0, 0),
            ("1.33.1", "[00.09]" + qodana.EXPERIMENTAL_OPTION_NOTICE, 0, 1),
            ("2.0.0", qodana.EXPERIMENTAL_OPTION_NOTICE + "\n" + qodana.UNSUPPORTED_VERSION_NOTICE, 0, 2),
            ("2.1.0", qodana.EXPERIMENTAL_OPTION_NOTICE + "\n" + qodana.UNSUPPORTED_VERSION_NOTICE, 0, 2),
            ("2.1.0", "[WARNING]: Skipping unknown field 'PRIVATE_SENTINEL'", 2, None),
            ("1.33.1", qodana.UNSUPPORTED_VERSION_NOTICE, 2, None),
            ("2.0.0", "[00.09][WARNING]: Skipping unknown field 'PRIVATE_SENTINEL'", 2, None),
            ("2.0.0", qodana.EXPERIMENTAL_OPTION_NOTICE + " PRIVATE_SENTINEL", 2, None),
        )
        for version, diagnostic, expected_status, notices in cases:
            with self.subTest(version=version, diagnostic=diagnostic), tempfile.TemporaryDirectory() as temporary:
                engine = Path(temporary) / "engine"
                engine.write_bytes(b"mocked executable identity")
                directories = []

                def run(command, **kwargs):
                    if command[-1] == "--version":
                        return subprocess.CompletedProcess(command, 0, stdout=version + "\n", stderr="")
                    config = Path(command[command.index("--config") + 1])
                    directories.append(config.parent)
                    staged = config / qodana.PYTHON_TRANSFORM["path"]
                    self.assertEqual(hashlib.sha256(staged.read_bytes()).hexdigest(),
                                     qodana.PYTHON_TRANSFORM["derived_sha256"])
                    report = copy.deepcopy(self.report)
                    report["version"] = version
                    kwargs["stdout"].write(json.dumps(report).encode())
                    kwargs["stderr"].write(diagnostic.encode())
                    return subprocess.CompletedProcess(command, 0)

                stdout, stderr = io.StringIO(), io.StringIO()
                with (mock.patch.object(qodana, "tracked_targets", return_value=self.targets),
                      mock.patch.object(qodana.subprocess, "run", side_effect=run),
                      redirect_stdout(stdout), redirect_stderr(stderr)):
                    status = qodana.main(["--engine", str(engine), "--engine-version", version,
                                          "--engine-sha256", hashlib.sha256(engine.read_bytes()).hexdigest()])
                self.assertEqual(status, expected_status)
                if status == 0:
                    receipt = json.loads(stdout.getvalue())
                    self.assertEqual(receipt["rules_loaded"], 68)
                    self.assertEqual(receipt["accepted_option_notices"], notices)
                    self.assertEqual(receipt["compatibility_transforms"][0]["name"],
                                     qodana.PYTHON_TRANSFORM["name"])
                else:
                    self.assertEqual(stdout.getvalue(), "")
                self.assertNotIn("PRIVATE_SENTINEL", stderr.getvalue())
                self.assertEqual(len(directories), 1)
                self.assertTrue(all(not directory.exists() for directory in directories))


class TargetTests(unittest.TestCase):
    def test_explicit_tracked_targets_are_not_filtered_by_ignore_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "tools").mkdir()
            (root / "tests").mkdir()
            (root / ".gitignore").write_text("tests/\n")
            (root / ".semgrepignore").write_text("tests/\n")
            (root / "tools/example.py").write_text("value = 1\n")
            (root / "tests/example.py").write_text("value = 2\n")
            (root / "tests/untracked.py").write_text("value = 3\n")
            subprocess.run(["git", "-C", str(root), "add", "tools/example.py"], check=True)
            subprocess.run(["git", "-C", str(root), "add", "-f", "tests/example.py"], check=True)
            targets = qodana.tracked_targets(root, ".")
            self.assertEqual(targets, ["tests/example.py", "tools/example.py"])
            command = qodana.scan_command(Path("/verified/opengrep"), root, targets)
            boundary = command.index("--")
            self.assertEqual(command[boundary + 1:], targets)
            for flag in ("--no-git-ignore", "--x-ignore-semgrepignore-files"):
                self.assertEqual(command[:boundary].count(flag), 1)

    def test_directory_with_git_glob_characters_is_literal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            for name in ("tools[1]", "tools1"):
                (root / name).mkdir()
                (root / name / "example.py").write_text("value = 1\n")
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            self.assertEqual(qodana.tracked_targets(root, "tools[1]"), ["tools[1]/example.py"])

    def test_tracked_source_only_with_no_symlink_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "tools").mkdir()
            (root / "tools/example.py").write_text("value = 1\n")
            (root / "tools/untracked.py").write_text("value = 2\n")
            (root / "tools/readme.txt").write_text("ordinary data\n")
            subprocess.run(["git", "-C", str(root), "add", "tools/example.py", "tools/readme.txt"], check=True)
            self.assertEqual(qodana.tracked_targets(root, "tools"), ["tools/example.py"])
            for source in ("../tools", "/tmp", "--help", "tools/../tools"):
                with self.subTest(source=source), self.assertRaises(qodana.QualificationError):
                    qodana.tracked_targets(root, source)
            (root / "tools/example.py").unlink()
            (root / "tools/example.py").symlink_to(root / "tools/untracked.py")
            with self.assertRaises(qodana.QualificationError):
                qodana.tracked_targets(root, "tools")


if __name__ == "__main__":
    unittest.main()
