"""Offline adapter contracts using inert source and a controlled engine response."""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import security_opengrep as adapter


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_SHA256 = "a004b78f0f7cbe4594fdfeed85e6238e5fb3b405a9d7df4b71e42f2db0ea532b"


class OfflineAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="security-opengrep-test-")
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.root = self.directory / "source"
        self.root.mkdir()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.names = ["main.py", ".github/actions/example/helper.py"]
        for path in self.names:
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("marker = 1\n", encoding="utf-8")
        (self.root / ".github/workflows").mkdir()
        (self.root / ".github/workflows/check.yml").write_text("name: Example\n")
        (self.root / "main.js").write_text("const marker = 1;\n")
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True)
        self.engine = self.directory / "engine"
        self.engine.write_bytes(b"inert engine identity; subprocess is mocked")
        self.engine.chmod(0o700)
        self.engine_sha = hashlib.sha256(self.engine.read_bytes()).hexdigest()
        self.manifest = adapter.qodana.verify_bundle()
        self.report = {
            "version": "1.33.1", "results": [], "errors": [], "skipped_rules": [],
            "paths": {"scanned": sorted(self.names), "skipped": []},
            "time": {"rules": [rule["id"] for rule in self.manifest["rules"]]},
        }
        self.commands = []
        self.private_directories = []
        self.payload = None
        self.diagnostics = ""
        self.after_scan = None

    def run_engine(self, command, **kwargs):
        self.commands.append((command, kwargs["env"]))
        if command[-1] == "--version":
            return subprocess.CompletedProcess(command, 0, stdout="1.33.1\n", stderr="")
        self.private_directories.append(Path(kwargs["env"]["TMPDIR"]))
        raw = self.payload if self.payload is not None else json.dumps(self.report)
        kwargs["stdout"].write(raw.encode())
        kwargs["stderr"].write(self.diagnostics.encode())
        if self.after_scan:
            self.after_scan()
        return subprocess.CompletedProcess(command, 0)

    def scan(self, **kwargs):
        with mock.patch.object(adapter, "run_engine", side_effect=self.run_engine):
            return adapter.scan(
                self.root, self.engine, engine_sha256=self.engine_sha,
                manifest_sha256=MANIFEST_SHA256, **kwargs)

    def test_reuses_verified_bundle_and_all_tracked_python_with_private_state(self):
        rule = self.manifest["rules"][0]
        self.report["results"] = [{
            "check_id": rule["id"], "path": "main.py",
            "extra": {"severity": rule["severity"], "message": "PRIVATE_SENTINEL"},
        }]
        with mock.patch.dict(os.environ, {"GITHUB_TOKEN": "PRIVATE_SENTINEL"}):
            raw, receipt = self.scan()
        self.assertEqual(raw["results"], self.report["results"])
        self.assertEqual(receipt["scanned_python_files"], 2)
        self.assertEqual(receipt["rules_loaded"], 68)
        self.assertEqual(receipt["manifest_sha256"], MANIFEST_SHA256)
        self.assertEqual(receipt["rules_license"], "MIT")
        self.assertEqual(receipt["historical_registry_parity"], "unavailable")
        self.assertEqual(receipt["compatibility_transforms"][0]["name"],
                         "python-wildcard-call-selector")
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(receipt))
        self.assertNotIn("main.py", json.dumps(receipt))
        command, environment = self.commands[-1]
        self.assertEqual(command[command.index("--") + 1:], sorted(self.names))
        self.assertNotIn("p/python", command)
        self.assertNotIn("--error", command)
        self.assertEqual(command[command.index("--jobs") + 1], "4")
        self.assertEqual(environment["OPENGREP_SEND_METRICS"], "off")
        self.assertEqual(environment["OPENGREP_ENABLE_VERSION_CHECK"], "0")
        self.assertNotIn("GITHUB_TOKEN", environment)
        self.assertNotIn("HOME", environment)
        self.assertTrue(self.private_directories)
        self.assertTrue(all(not path.exists() for path in self.private_directories))

    def test_inventory_is_deterministic_and_binds_bytes_without_yaml_or_javascript(self):
        before = adapter.inventory(self.root)
        self.assertEqual(before["targets"], sorted(self.names))
        self.assertEqual(before, adapter.inventory(self.root))
        (self.root / "main.py").write_text("marker = 2\n")
        self.assertNotEqual(before["sha256"], adapter.inventory(self.root)["sha256"])

    def test_optional_review_uses_qualified_native_results_and_preserves_default_receipt(self):
        from test_security_opengrep_review import make_declaration

        rule = next(rule for rule in self.manifest["rules"] if rule["severity"] == "WARNING")
        self.report["results"] = [{"check_id": rule["id"], "path": "main.py",
                                   "extra": {"severity": "WARNING", "message": "PRIVATE_SENTINEL"}}]
        expected = {
            "engine": {"name": "opengrep", "version": "1.33.1", "sha256": self.engine_sha},
            "rules": {"manifest_sha256": MANIFEST_SHA256,
                      "effective_sha256": adapter.effective_rules_sha256(MANIFEST_SHA256)},
            "producer_config_sha256": adapter.review_configuration_sha256(),
            "source_path": ".", "inventory_sha256": adapter.inventory(self.root)["sha256"],
        }
        document = make_declaration(self.root, self.report, expected, sorted(self.names))
        (self.root / "review.json").write_text(json.dumps(document))
        subprocess.run(["git", "-C", str(self.root), "add", "review.json"], check=True)
        original, default_receipt = self.scan()
        reviewed, receipt = self.scan(reviewed_findings="review.json")
        self.assertEqual(reviewed, original)
        self.assertEqual(receipt.pop("review_evidence")["matched_declarations"], 1)
        self.assertEqual(receipt, default_receipt)
        self.assertEqual(receipt["advisory_findings"], 1)
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(receipt))
        document["findings"][0]["finding_sha256"] = "0" * 64
        (self.root / "review.json").write_text(json.dumps(document))
        subprocess.run(["git", "-C", str(self.root), "add", "review.json"], check=True)
        with self.assertRaisesRegex(adapter.QualificationError, "offline_opengrep_incomplete"):
            self.scan(reviewed_findings="review.json")
        self.assertTrue(all(not path.exists() for path in self.private_directories))

    def test_consumer_cannot_replace_producer_review_module_or_configuration(self):
        original = adapter.review_configuration_sha256()
        scripts = self.root / "scripts"
        scripts.mkdir()
        (scripts / "security_opengrep_review.py").write_text("raise RuntimeError('PRIVATE_SPOOF_SENTINEL')\n")
        self.assertEqual(adapter.review_configuration_sha256(), original)
        self.assertTrue(Path(adapter.review.__file__).resolve().is_relative_to(ROOT))

    def test_changed_source_during_review_validation_is_rejected(self):
        def change_source(*_args, **_kwargs):
            (self.root / "main.py").write_text("marker = 3\n")
            return {"status": "matched"}

        with mock.patch.object(adapter.review, "validate_reviewed_findings", side_effect=change_source):
            with self.assertRaisesRegex(adapter.QualificationError, "offline_opengrep_incomplete"):
                self.scan(reviewed_findings="review.json")

    def test_changed_inventory_during_scan_cannot_attest_coverage(self):
        self.after_scan = lambda: (self.root / "main.py").write_text("marker = 2\n")
        with self.assertRaises(adapter.QualificationError):
            self.scan()
        self.assertTrue(all(not path.exists() for path in self.private_directories))

    def test_duplicate_json_diagnostics_and_incomplete_coverage_are_errors(self):
        for case in ("duplicate-json", "diagnostics", "coverage", "skip"):
            with self.subTest(case=case):
                self.payload = None
                self.diagnostics = ""
                report = copy.deepcopy(self.report)
                if case == "duplicate-json":
                    self.payload = '{"version":"1.33.1","version":"PRIVATE_SENTINEL"}'
                elif case == "diagnostics":
                    self.diagnostics = "[WARNING]: PRIVATE_SENTINEL"
                elif case == "coverage":
                    report["paths"]["scanned"] = ["main.py"]
                    self.payload = json.dumps(report)
                else:
                    report["paths"]["skipped"] = [{"path": "main.py"}]
                    self.payload = json.dumps(report)
                with self.assertRaises(adapter.QualificationError):
                    self.scan()
                self.assertTrue(all(not path.exists() for path in self.private_directories))

    def test_unbound_engine_or_manifest_never_launches_a_process(self):
        for pins in ({"engine_sha256": "0" * 64}, {"manifest_sha256": "0" * 64}):
            with self.subTest(pins=pins):
                arguments = {"engine_sha256": self.engine_sha, "manifest_sha256": MANIFEST_SHA256}
                arguments.update(pins)
                with mock.patch.object(adapter, "run_engine") as run:
                    with self.assertRaises(adapter.QualificationError):
                        adapter.scan(self.root, self.engine, **arguments)
                    run.assert_not_called()

    def test_resource_bounds_refuse_excessive_scope_and_reports(self):
        for limits in ({"jobs": 0}, {"jobs": True}, {"timeout": 601}):
            with self.subTest(limits=limits), self.assertRaises(adapter.QualificationError):
                self.scan(**limits)
        with mock.patch.object(adapter, "MAX_REPORT_BYTES", 8):
            with self.assertRaises(adapter.QualificationError):
                self.scan()
        with mock.patch.object(adapter, "MAX_SOURCE_FILE_BYTES", 8):
            with self.assertRaises(adapter.QualificationError):
                adapter.inventory(self.root)
        self.assertTrue(all(not path.exists() for path in self.private_directories))

    def test_live_output_limit_removes_private_scan_files(self):
        def ordinary_child(command, **kwargs):
            if command[-1] == "--version":
                return subprocess.CompletedProcess(command, 0, stdout="1.33.1\n", stderr="")
            self.private_directories.append(Path(kwargs["env"]["TMPDIR"]))
            return adapter.run_bounded(
                [sys.executable, "-I", "-c", "import sys; sys.stdout.buffer.write(b'x' * 65536)"],
                **kwargs)

        with (mock.patch.object(adapter, "run_engine", side_effect=ordinary_child),
              mock.patch.object(adapter, "MAX_REPORT_BYTES", 1024)):
            with self.assertRaisesRegex(adapter.QualificationError, "offline_opengrep_incomplete"):
                adapter.scan(self.root, self.engine, engine_sha256=self.engine_sha,
                             manifest_sha256=MANIFEST_SHA256)
        self.assertTrue(self.private_directories)
        self.assertTrue(all(not path.exists() for path in self.private_directories))

    def test_version_probe_and_rule_staging_reduce_the_shared_scan_budget(self):
        clock, timeouts = [100.0], []
        original_stage = adapter.qodana.stage_rules

        def timed_engine(command, **kwargs):
            timeouts.append(kwargs["timeout"])
            result = self.run_engine(command, **kwargs)
            clock[0] += 7 if command[-1] == "--version" else 2
            return result

        def timed_stage(*args, **kwargs):
            result = original_stage(*args, **kwargs)
            clock[0] += 4
            return result

        with (mock.patch.object(adapter.time, "monotonic", side_effect=lambda: clock[0]),
              mock.patch.object(adapter, "run_engine", side_effect=timed_engine),
              mock.patch.object(adapter.qodana, "stage_rules", side_effect=timed_stage)):
            _, receipt = adapter.scan(self.root, self.engine, engine_sha256=self.engine_sha,
                                      manifest_sha256=MANIFEST_SHA256, timeout=60)
        self.assertEqual(timeouts, [30, 49])
        self.assertEqual(receipt["scanned_python_files"], 2)
        self.assertTrue(all(not path.exists() for path in self.private_directories))

    def test_shared_deadline_expiration_never_accepts_a_receipt(self):
        original_stage = adapter.qodana.stage_rules
        original_qualify = adapter.qodana.qualify_report
        for phase in ("version", "staging", "qualification"):
            clock, calls, private = [100.0], [], []

            def timed_engine(command, **kwargs):
                calls.append(command)
                private.append(Path(kwargs["env"]["TMPDIR"]))
                result = self.run_engine(command, **kwargs)
                if phase == "version" and command[-1] == "--version":
                    clock[0] += 10
                return result

            def timed_stage(*args, **kwargs):
                result = original_stage(*args, **kwargs)
                if phase == "staging":
                    clock[0] += 10
                return result

            def timed_qualify(*args, **kwargs):
                result = original_qualify(*args, **kwargs)
                if phase == "qualification":
                    clock[0] += 10
                return result

            with (self.subTest(phase=phase),
                  mock.patch.object(adapter.time, "monotonic", side_effect=lambda: clock[0]),
                  mock.patch.object(adapter, "run_engine", side_effect=timed_engine),
                  mock.patch.object(adapter.qodana, "stage_rules", side_effect=timed_stage),
                  mock.patch.object(adapter.qodana, "qualify_report", side_effect=timed_qualify)):
                with self.assertRaisesRegex(adapter.QualificationError, "offline_opengrep_incomplete"):
                    adapter.scan(self.root, self.engine, engine_sha256=self.engine_sha,
                                 manifest_sha256=MANIFEST_SHA256, timeout=10)
                self.assertEqual(len(calls), 2 if phase == "qualification" else 1)
                self.assertTrue(private)
                self.assertTrue(all(not path.exists() for path in private))

    def test_empty_or_symlinked_python_inventory_is_not_a_clean_scan(self):
        for name in self.names:
            (self.root / name).unlink()
        subprocess.run(["git", "-C", str(self.root), "add", "-u"], check=True)
        with self.assertRaises(adapter.QualificationError):
            adapter.inventory(self.root)
        (self.root / "main.py").symlink_to(self.engine)
        subprocess.run(["git", "-C", str(self.root), "add", "main.py"], check=True)
        with self.assertRaises(adapter.QualificationError):
            adapter.inventory(self.root)

    def test_cli_error_does_not_relay_private_exception_text(self):
        stream = io.StringIO()
        with (mock.patch.object(adapter, "scan", side_effect=ValueError("PRIVATE_SENTINEL")),
              redirect_stdout(stream)):
            status = adapter.main(["--root", str(self.root), "--engine", str(self.engine),
                                   "--engine-sha256", self.engine_sha,
                                   "--manifest-sha256", MANIFEST_SHA256])
        self.assertEqual(status, 2)
        self.assertNotIn("PRIVATE_SENTINEL", stream.getvalue())
        self.assertEqual(json.loads(stream.getvalue())["status"], "error")

    def test_cli_unknown_and_malformed_options_use_the_safe_error_boundary(self):
        valid = ["--engine", str(self.engine), "--engine-sha256", self.engine_sha,
                 "--manifest-sha256", MANIFEST_SHA256]
        for arguments in (valid + ["--PRIVATE_SENTINEL"],
                          valid + ["--root", "PRIVATE_SENTINEL", "--source"],
                          ["--engine=PRIVATE_SENTINEL"]):
            with self.subTest(arguments=arguments):
                stdout, stderr = io.StringIO(), io.StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    code = adapter.main(arguments)
                self.assertEqual(code, 2)
                self.assertEqual(stderr.getvalue(), "")
                self.assertNotIn("PRIVATE_SENTINEL", stdout.getvalue())
                self.assertEqual(json.loads(stdout.getvalue())["status"], "error")


class BoundedExecutionTests(unittest.TestCase):
    def test_ordinary_child_output_is_capped_before_it_can_fill_files(self):
        for channel in ("stdout", "stderr"):
            with self.subTest(channel=channel), tempfile.TemporaryDirectory() as temporary:
                stdout, stderr = Path(temporary) / "out", Path(temporary) / "err"
                program = (f"import sys,time; sys.{channel}.buffer.write(b'x' * 65536); "
                           f"sys.{channel}.flush(); time.sleep(0.2)")
                with stdout.open("wb") as out, stderr.open("wb") as err:
                    with self.assertRaisesRegex(adapter.BoundedProcessError, "output_limit"):
                        adapter.run_bounded([sys.executable, "-I", "-c", program],
                                            stdout=out, stderr=err, stdout_limit=1024,
                                            stderr_limit=512, timeout=2)
                self.assertLessEqual(stdout.stat().st_size, 1024)
                self.assertLessEqual(stderr.stat().st_size, 512)

    def test_small_child_output_is_captured_with_exit_status(self):
        result = adapter.run_bounded(
            [sys.executable, "-I", "-c",
             "import sys; print('one'); print('two',file=sys.stderr); sys.exit(3)"],
            capture_output=True, text=True, stdout_limit=32, stderr_limit=32, timeout=2)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (3, "one\n", "two\n"))

    def test_child_timeout_is_reaped_without_echoing_the_command(self):
        processes = []
        original_popen = subprocess.Popen

        def start(*args, **kwargs):
            process = original_popen(*args, **kwargs)
            processes.append(process)
            return process

        with (mock.patch.object(adapter.subprocess, "Popen", side_effect=start),
              self.assertRaisesRegex(adapter.BoundedProcessError, "timeout") as caught):
            adapter.run_bounded(
                [sys.executable, "-I", "-c", "import time; marker='PRIVATE_SENTINEL'; time.sleep(0.2)"],
                capture_output=True, stdout_limit=32, stderr_limit=32, timeout=0.03)
        self.assertNotIn("PRIVATE_SENTINEL", str(caught.exception))
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].returncode)
        with self.assertRaises(ChildProcessError):
            os.waitpid(processes[0].pid, os.WNOHANG)


if __name__ == "__main__":
    unittest.main()
