"""Benign integrity and receipt controls for the supplemental rule bundle."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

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


class TargetTests(unittest.TestCase):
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
