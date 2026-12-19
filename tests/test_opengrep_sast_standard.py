"""Contracts for the proposed reusable SAST workflow; do not infer runtime qualification."""
import hashlib
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class OpenGrepStandardContractTests(unittest.TestCase):
    def test_fixed_asset_and_fail_closed_workflow(self):
        policy = json.loads((ROOT / "profiles/opengrep-sast-pilot.json").read_text())
        workflow = (ROOT / ".github/workflows/reusable-opengrep-sast.yml").read_text()
        self.assertEqual(policy["stage"], "pilot")
        self.assertTrue(policy["scope"]["block_warning"])
        self.assertTrue(policy["scope"]["block_error"])
        self.assertIn(policy["scanner"]["asset_sha256"], workflow)
        for expected in ("workflow_call:", "persist-credentials: false",
                         "contents: read", "--strict --error", "--config p/python",
                         'test "$detected" -eq 1', "SCANNER_EXIT", "report.json"):
            self.assertIn(expected, workflow)
        self.assertNotIn("continue-on-error: true", workflow)
        self.assertNotIn("upload-artifact", workflow)
        self.assertNotIn("security-events: write", workflow)

    def test_incomplete_scan_receipts_cannot_pass(self):
        workflow = (ROOT / ".github/workflows/reusable-opengrep-sast.yml").read_text()
        for expected in ("not isinstance(results, list)", "not isinstance(errors, list)",
                         "not isinstance(scanned, list) or not scanned",
                         'if errors or int(os.environ["SCANNER_EXIT"]) != 0:'):
            self.assertIn(expected, workflow)

    def test_no_unsupported_language_promotion(self):
        policy = json.loads((ROOT / "profiles/opengrep-sast-pilot.json").read_text())
        self.assertEqual(policy["supported_profiles"], ["python"])
        self.assertFalse(policy["rule_source"]["immutable"])
        self.assertFalse(policy["rule_source"]["semgrep_parity_verified"])
        self.assertIn("rust", policy["not_yet_qualified"])

    def test_supplement_is_pinned_and_retains_the_registry_gate(self):
        policy = json.loads((ROOT / "profiles/opengrep-sast-pilot.json").read_text())
        source = policy["supplemental_rule_sources"][0]
        workflow = (ROOT / ".github/workflows/reusable-opengrep-sast.yml").read_text()
        self.assertEqual(source["mode"], "advisory-findings-strict-execution")
        self.assertEqual(source["rule_count"], 68)
        self.assertTrue(source["immutable"])
        self.assertIn("@" + source["action_commit"], workflow)
        self.assertIn("--config p/python --severity WARNING --severity ERROR", workflow)
        self.assertIn('source_path: ${{ inputs.source_path }}', workflow)

    def test_configured_severities_detect_inert_markers_with_actual_engine(self):
        engine_value = os.environ.get("OPENGREP_SEVERITY_ENGINE")
        if not engine_value:
            self.skipTest("Actual pinned OpenGrep engine required; hosted canary supplies it")
        engine = Path(engine_value).resolve(strict=True)
        policy = json.loads((ROOT / "profiles/opengrep-sast-pilot.json").read_text())
        self.assertEqual(hashlib.sha256(engine.read_bytes()).hexdigest(),
                         policy["scanner"]["asset_sha256"])
        workflow = (ROOT / ".github/workflows/reusable-opengrep-sast.yml").read_text()
        scan_lines = [line for line in workflow.splitlines()
                      if line.strip().startswith("--config p/python ")]
        self.assertEqual(len(scan_lines), 1)
        severities = re.findall(r"--severity ([A-Z]+)", scan_lines[0])
        self.assertEqual(severities, ["WARNING", "ERROR"])
        rules = {"rules": [
            {"id": "benign-warning-control", "languages": ["python"],
             "message": "Inert WARNING qualification marker", "severity": "WARNING",
             "pattern": "opengrep_warning_marker = 1"},
            {"id": "benign-error-control", "languages": ["python"],
             "message": "Inert ERROR qualification marker", "severity": "ERROR",
             "pattern": "opengrep_error_marker = 1"},
        ]}
        with tempfile.TemporaryDirectory(prefix="opengrep-severity-") as temporary:
            root = Path(temporary)
            settings_dir = root / "settings"
            settings_dir.mkdir()
            cache_dir = root / "cache"
            cache_dir.mkdir()
            env = {"PATH": os.environ["PATH"], "TMPDIR": str(root),
                   "LANG": "C.UTF-8", "XDG_CONFIG_HOME": str(settings_dir),
                   "XDG_CACHE_HOME": str(cache_dir),
                   "OPENGREP_LOG_FILE": str(root / "opengrep.log"),
                   "OPENGREP_VERSION_CACHE_PATH": str(cache_dir / "opengrep-version"),
                   "SEMGREP_SEND_METRICS": "off", "OPENGREP_SEND_METRICS": "off",
                   "SEMGREP_ENABLE_VERSION_CHECK": "0", "OPENGREP_ENABLE_VERSION_CHECK": "0"}
            version = subprocess.run([str(engine), "--version"], env=env,
                                     capture_output=True, text=True, check=True, timeout=30)
            self.assertEqual(version.stdout.strip(), policy["scanner"]["version"])
            config = root / "rules.json"
            config.write_text(json.dumps(rules), encoding="utf-8")
            source = root / "control.py"
            cases = (
                ("historical-warning-only", "opengrep_error_marker = 1\n", ["WARNING"], []),
                ("configured-error", "opengrep_error_marker = 1\n", severities,
                 [("benign-error-control", "ERROR")]),
                ("configured-warning", "opengrep_warning_marker = 1\n", severities,
                 [("benign-warning-control", "WARNING")]),
                ("configured-safe", "value = 1\n", severities, []),
            )
            for name, content, selected, expected in cases:
                with self.subTest(case=name):
                    source.write_text(content, encoding="utf-8")
                    command = [str(engine), "scan", "--json", "--strict", "--error",
                               "--no-rewrite-rule-ids", "--config", str(config)]
                    for severity in selected:
                        command.extend(["--severity", severity])
                    command.append(str(source))
                    result = subprocess.run(command, cwd=root, env=env, capture_output=True,
                                            text=True, timeout=90)
                    self.assertEqual(result.returncode, 1 if expected else 0)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["errors"], [])
                    self.assertEqual(len(report["paths"]["scanned"]), 1)
                    self.assertEqual(
                        [(item["check_id"], item["extra"]["severity"])
                         for item in report["results"]], expected)


if __name__ == "__main__":
    unittest.main()
