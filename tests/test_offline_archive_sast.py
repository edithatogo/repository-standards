"""Test exact-source review and default blocking for the full Workbench scan."""
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "security/offline-ai/scripts/scan_archive_sast.py"
SCAN = runpy.run_path(str(SCRIPT))

PATH = "workbench.py"
RULE = "offline-python-raw-to-egress"


class ArchiveSourceScanTests(unittest.TestCase):
    def setUp(self):
        self.targets = [PATH, "modules/archive.py"]
        self.finding = {"path": PATH, "check_id": f"central.config.{RULE}",
                        "start": {"line": 7, "col": 5}, "end": {"line": 7, "col": 30}}
        self.receipt = {
            "schema_version": 1,
            "source_sha256": "source",
            "rules_sha256": "rules",
            "targets_sha256": SCAN["target_digest"](self.targets),
            "reviewed": [{"path": PATH, "rule_id": RULE, "start_line": 7, "start_col": 5,
                          "end_line": 7, "end_col": 30}],
        }

    def summarize(self, findings, *, source="source", rules="rules", targets=None, errors=(), exit_code=None):
        report = {"results": findings, "paths": {"scanned": self.targets if targets is None else targets},
                  "errors": list(errors)}
        return SCAN["summarize"](report, int(bool(findings)) if exit_code is None else exit_code,
                                 self.receipt, source, rules)

    def test_exact_review_still_reports_the_match(self):
        result = self.summarize([self.finding])
        self.assertEqual((result["detected"], result["reviewed_local"], result["blocking"]), (1, 1, 0))

    def test_only_exact_source_rules_and_targets_can_use_the_review(self):
        for difference in ({"source": "changed"}, {"rules": "changed"}, {"targets": [PATH]}):
            with self.subTest(difference=difference):
                result = self.summarize([self.finding], **difference)
                self.assertEqual((result["status"], result["blocking"]), ("scope_changed", 1))
                self.assertEqual(self.summarize([], **difference)["status"], "scope_changed")

    def test_new_or_duplicate_findings_still_block(self):
        new = {**self.finding, "path": "modules/archive.py"}
        self.assertEqual(self.summarize([self.finding, new])["blocking"], 1)
        self.assertEqual(self.summarize([self.finding, self.finding])["blocking"], 1)

    def test_incomplete_scan_cannot_qualify_the_review(self):
        for options in ({"errors": ["parse error"]}, {"targets": []},
                        {"targets": [PATH, PATH]}, {"exit_code": 0}):
            with self.subTest(options=options), self.assertRaises(SCAN["ScanError"]):
                self.summarize([self.finding], **options)
        with self.assertRaises(SCAN["ScanError"]):
            self.summarize([])

    def test_tree_binding_allows_only_the_workflow_pin_to_change(self):
        with TemporaryDirectory() as location:
            root = Path(location).resolve()
            git = ["git", "-C", str(root), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test"]
            subprocess.run([*git, "init", "-q", "--template="], check=True)
            caller = root / SCAN["CALLER"].decode()
            caller.parent.mkdir(parents=True)
            workflow = ("    uses: edithatogo/repository-standards"
                        "/.github/workflows/reusable-ai-sec-pipeline.yml@")
            caller.write_text(workflow + "a" * 40 + "\n")
            app = root / PATH
            app.write_text("print('fixture')\n")
            subprocess.run([*git, "add", "."], check=True)
            subprocess.run([*git, "commit", "-qm", "Fixture"], check=True)
            initial = SCAN["checked_source"](root)
            caller.write_text(workflow + "b" * 40 + "\n")
            with self.assertRaises(SCAN["ScanError"]):
                SCAN["checked_source"](root)
            subprocess.run([*git, "commit", "-qam", "Update caller pin"], check=True)
            self.assertEqual(SCAN["checked_source"](root), initial)
            caller.write_text(workflow + "b" * 40 + "\n    permissions: {}\n")
            subprocess.run([*git, "commit", "-qam", "Change caller configuration"], check=True)
            self.assertNotEqual(SCAN["checked_source"](root), initial)
            caller.write_text(workflow + "b" * 40 + "\n")
            app.write_text("print('changed fixture')\n")
            subprocess.run([*git, "commit", "-qam", "Change application"], check=True)
            self.assertNotEqual(SCAN["checked_source"](root), initial)


if __name__ == "__main__":
    unittest.main()
