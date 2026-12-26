"""Tests for the canonical parallel policy-gate runner and workflow integration."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml

import run_policy_gate as gate


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "policy-gate.yml"


def _create_fixture_repo(root: Path, test_modules: dict[str, str], *, bad_json: str | None = None,
                         sci_exit: int = 0) -> Path:
    """Create a minimal synthetic repository tree matching policy-gate static checks."""
    for rel in gate.AUTHORITATIVE_JSON_FILES:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if bad_json == rel:
            target.write_text("{not valid json", encoding="utf-8")
        else:
            target.write_text('{"ok": true}\n', encoding="utf-8")

    sci_profile = root / "profiles" / "scientific-native.json"
    sci_profile.parent.mkdir(parents=True, exist_ok=True)
    sci_profile.write_text('{"profile": "fixture"}\n', encoding="utf-8")

    scripts_dir = root / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    (scripts_dir / "scientific_ecosystem.py").write_text(
        f"import sys\n"
        f"assert sys.argv[1] == 'policy'\n"
        f"sys.exit({sci_exit})\n",
        encoding="utf-8",
    )
    (scripts_dir / "fixture_helper.py").write_text(
        "VALUE = 'from-scripts-pythonpath'\n",
        encoding="utf-8",
    )

    tests_dir = root / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    for name, body in test_modules.items():
        (tests_dir / name).write_text(body, encoding="utf-8")
    return root


class PolicyGateRunnerTests(unittest.TestCase):
    def _invoke_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "run_policy_gate.py"), *args],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )

    def _invoke_main(self, *args: str) -> tuple[int, str, str]:
        import contextlib
        import io
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = gate.main(list(args))
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 2
        return rc, out.getvalue(), err.getvalue()

    def test_full_gate_discovers_estate_schema_acceptance(self):
        self.assertIn("test_evidence_schema_acceptance.py", gate.discover_test_modules(ROOT / "tests"))
        for name in ("estate-evidence", "estate-evidence-public"):
            self.assertIn(f"schemas/{name}.schema.json", gate.AUTHORITATIVE_JSON_FILES)

    def test_static_checks_pass_on_real_repository(self):
        results = gate.run_static_checks(ROOT, python_executable=sys.executable)
        expected_names = [f"json:{rel}" for rel in gate.AUTHORITATIVE_JSON_FILES] + [
            "scientific_ecosystem:profiles/scientific-native.json",
            "compileall:scripts,tests",
        ]
        self.assertEqual([item.name for item in results], expected_names)
        for item in results:
            with self.subTest(check=item.name):
                self.assertEqual(item.status, "pass", item.detail)

    def test_static_check_failures_fail_closed(self):
        for case in ("bad_json", "missing_json", "scientific_policy_fail", "compileall_fail"):
            with self.subTest(case=case):
                with tempfile.TemporaryDirectory(prefix="policy-gate-static-") as tmp:
                    root = Path(tmp)
                    _create_fixture_repo(
                        root,
                        {"test_ok.py": "import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n"},
                        bad_json="registry/canaries.json" if case == "bad_json" else None,
                        sci_exit=1 if case == "scientific_policy_fail" else 0,
                    )
                    if case == "missing_json":
                        (root / "registry" / "assurance-controls.json").unlink()
                    elif case == "compileall_fail":
                        (root / "scripts" / "broken_syntax.py").write_text("def broken(:\n", encoding="utf-8")

                    receipt_path = root / "receipt.json"
                    rc, out, err = self._invoke_main(
                        "--full", "--workers", "2", "--root", str(root), "--json-out", str(receipt_path)
                    )
                    self.assertNotEqual(rc, 0, out + err)
                    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                    self.assertEqual(receipt["status"], "fail")
                    self.assertEqual(receipt["modules"], [])
                    self.assertTrue(any(item["status"] == "fail" for item in receipt["static_checks"]))

    def test_parallel_execution_isolates_env_sys_path_and_cwd(self):
        with tempfile.TemporaryDirectory(prefix="policy-gate-iso-") as tmp:
            root = Path(tmp)
            modules = {
                "test_z_mutator.py": (
                    "import os, sys, tempfile, time, unittest\n"
                    "import fixture_helper\n"
                    "class MutatorTest(unittest.TestCase):\n"
                    "    def test_mutates_process_state(self):\n"
                    "        self.assertEqual(fixture_helper.VALUE, 'from-scripts-pythonpath')\n"
                    "        os.environ['POLICY_GATE_MUTATION_SENTINEL'] = 'mutated'\n"
                    "        sys.path.insert(0, '/nonexistent/mutated-path')\n"
                    "        os.chdir(tempfile.gettempdir())\n"
                    "        time.sleep(0.15)\n"
                ),
                "test_a_observer.py": (
                    "import os, sys, time, unittest\n"
                    "import fixture_helper\n"
                    "class ObserverTest(unittest.TestCase):\n"
                    "    def test_observes_clean_process_state(self):\n"
                    "        time.sleep(0.05)\n"
                    "        self.assertEqual(fixture_helper.VALUE, 'from-scripts-pythonpath')\n"
                    "        self.assertNotIn('POLICY_GATE_MUTATION_SENTINEL', os.environ)\n"
                    "        self.assertNotIn('/nonexistent/mutated-path', sys.path)\n"
                ),
                "test_m_sibling_import.py": (
                    "import unittest\n"
                    "import test_a_observer\n"
                    "class SiblingImportTest(unittest.TestCase):\n"
                    "    def test_can_import_sibling_test_module(self):\n"
                    "        self.assertTrue(hasattr(test_a_observer, 'ObserverTest'))\n"
                ),
            }
            _create_fixture_repo(root, modules)
            receipt_path = root / "out" / "receipt.json"
            proc = self._invoke_cli(
                "--full", "--workers", "3", "--root", str(root), "--json-out", str(receipt_path), "--verbose"
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["status"], "pass")
            self.assertEqual(receipt["mode"], "full")
            self.assertEqual(receipt["workers"], 3)
            self.assertEqual(
                [m["module"] for m in receipt["modules"]],
                ["test_a_observer.py", "test_m_sibling_import.py", "test_z_mutator.py"],
            )
            self.assertEqual(receipt["test_summary"]["modules_total"], 3)
            self.assertEqual(receipt["test_summary"]["modules_passed"], 3)
            self.assertEqual(receipt["test_summary"]["modules_failed"], 0)
            self.assertEqual(receipt["test_summary"]["tests_run"], 3)
            self.assertEqual(receipt["test_summary"]["failures"], 0)
            self.assertEqual(receipt["test_summary"]["errors"], 0)
            self.assertEqual(receipt["test_summary"]["crashes"], 0)
            self.assertEqual(receipt["test_summary"]["timeouts"], 0)

    def test_failing_module_causes_nonzero_exit(self):
        with tempfile.TemporaryDirectory(prefix="policy-gate-fail-") as tmp:
            root = Path(tmp)
            modules = {
                "test_good.py": "import unittest\nclass Good(unittest.TestCase):\n    def test_ok(self): self.assertEqual(1, 1)\n",
                "test_bad.py": "import unittest\nclass Bad(unittest.TestCase):\n    def test_boom(self): self.assertEqual(1, 2)\n",
            }
            _create_fixture_repo(root, modules)
            receipt_path = root / "receipt.json"
            proc = self._invoke_cli(
                "--full", "--workers", "2", "--root", str(root), "--json-out", str(receipt_path)
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["status"], "fail")
            by_mod = {m["module"]: m for m in receipt["modules"]}
            self.assertEqual(by_mod["test_good.py"]["status"], "pass")
            self.assertEqual(by_mod["test_bad.py"]["status"], "fail")
            self.assertEqual(by_mod["test_bad.py"]["failures"], 1)
            self.assertEqual(receipt["test_summary"]["modules_failed"], 1)

    def test_crashing_and_silent_exit_subprocesses_fail_closed(self):
        cases = (
            ("hard_exit_nonzero", "import os, unittest\nclass C(unittest.TestCase):\n    def test_crash(self): os._exit(2)\n"),
            ("silent_exit_zero", "import os, unittest\nclass C(unittest.TestCase):\n    def test_silent(self): os._exit(0)\n"),
        )
        if hasattr(os, "kill"):
            import signal
            cases += (
                (
                    "sigkill",
                    f"import os, signal, unittest\nclass C(unittest.TestCase):\n"
                    f"    def test_kill(self): os.kill(os.getpid(), {int(signal.SIGKILL)})\n",
                ),
            )
        for name, body in cases:
            with self.subTest(case=name):
                with tempfile.TemporaryDirectory(prefix=f"policy-gate-{name}-") as tmp:
                    root = Path(tmp)
                    _create_fixture_repo(root, {"test_crash.py": body})
                    receipt_path = root / "receipt.json"
                    rc, out, err = self._invoke_main(
                        "--full", "--workers", "1", "--root", str(root), "--json-out", str(receipt_path)
                    )
                    self.assertNotEqual(rc, 0, out + err)
                    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                    self.assertEqual(receipt["status"], "fail")
                    self.assertEqual(receipt["modules"][0]["status"], "crash")
                    self.assertEqual(receipt["test_summary"]["crashes"], 1)

    def test_timed_out_subprocess_fails_closed(self):
        with tempfile.TemporaryDirectory(prefix="policy-gate-timeout-") as tmp:
            root = Path(tmp)
            _create_fixture_repo(
                root,
                {
                    "test_hang.py": (
                        "import time, unittest\n"
                        "class Hang(unittest.TestCase):\n"
                        "    def test_sleep(self): time.sleep(5)\n"
                    ),
                },
            )
            receipt_path = root / "receipt.json"
            proc = self._invoke_cli(
                "--full", "--workers", "1", "--timeout", "0.4", "--root", str(root), "--json-out", str(receipt_path)
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["status"], "fail")
            self.assertEqual(receipt["modules"][0]["status"], "timeout")
            self.assertEqual(receipt["test_summary"]["timeouts"], 1)

    def test_json_receipt_schema_and_deterministic_ordering(self):
        with tempfile.TemporaryDirectory(prefix="policy-gate-receipt-") as tmp:
            root = Path(tmp)
            _create_fixture_repo(
                root,
                {
                    "test_b.py": (
                        "import unittest\n"
                        "class B(unittest.TestCase):\n"
                        "    def test_1(self): self.assertTrue(True)\n"
                        "    def test_2(self): self.assertTrue(True)\n"
                    ),
                    "test_a.py": (
                        "import unittest\n"
                        "class A(unittest.TestCase):\n"
                        "    def test_1(self): self.assertTrue(True)\n"
                    ),
                },
            )
            receipt_path = root / "receipt.json"
            proc = self._invoke_cli(
                "--full", "--workers", "2", "--root", str(root), "--json-out", str(receipt_path)
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            required_top = {
                "schema_version",
                "mode",
                "status",
                "python_version",
                "python_executable",
                "workers",
                "total_duration_s",
                "static_checks",
                "test_summary",
                "modules",
                "slowest_modules",
            }
            self.assertEqual(set(receipt.keys()), required_top)
            self.assertEqual(receipt["schema_version"], gate.SCHEMA_VERSION)
            self.assertEqual([m["module"] for m in receipt["modules"]], ["test_a.py", "test_b.py"])
            self.assertCountEqual(
                [(m["module"], m["duration_s"]) for m in receipt["slowest_modules"]],
                [(m["module"], m["duration_s"]) for m in receipt["modules"]],
            )
            durations = [m["duration_s"] for m in receipt["slowest_modules"]]
            self.assertEqual(durations, sorted(durations, reverse=True))
            self.assertEqual(receipt["test_summary"]["tests_run"], 3)
            self.assertGreaterEqual(receipt["total_duration_s"], 0.0)

    def test_slowest_modules_use_duration_then_name_without_wall_clock_assumptions(self):
        # A sleep in one parallel worker cannot control scheduling on a busy host.
        modules = [
            gate.ModuleResult(module=name, status="pass", returncode=0, tests_run=1,
                              failures=0, errors=0, skipped=0, duration_s=duration)
            for name, duration in [("test_c.py", 2.0), ("test_a.py", 1.0), ("test_b.py", 2.0)]
        ]
        receipt = gate.build_receipt(
            mode="full", workers=2, python_executable=sys.executable, static_checks=[],
            module_results=modules, test_wall_s=3.0, total_duration_s=3.0,
        )
        self.assertEqual([m["module"] for m in receipt["slowest_modules"]],
                         ["test_b.py", "test_c.py", "test_a.py"])

    def test_fast_mode_and_modules_targeting(self):
        with tempfile.TemporaryDirectory(prefix="policy-gate-fast-") as tmp:
            root = Path(tmp)
            _create_fixture_repo(
                root,
                {
                    "test_alpha.py": "import unittest\nclass A(unittest.TestCase):\n    def test_ok(self): pass\n",
                    "test_beta.py": "import unittest\nclass B(unittest.TestCase):\n    def test_fail(self): self.fail('should not run')\n",
                },
            )
            receipt_path = root / "receipt.json"
            proc = self._invoke_cli(
                "--fast", "--modules", "test_alpha", "--workers", "2",
                "--root", str(root), "--json-out", str(receipt_path),
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["mode"], "fast")
            self.assertEqual([m["module"] for m in receipt["modules"]], ["test_alpha.py"])

            # Unknown module must fail closed.
            bad = self._invoke_cli("--fast", "--modules", "test_nonexistent.py", "--root", str(root))
            self.assertNotEqual(bad.returncode, 0)

            # --full + --modules must be rejected.
            conflict = self._invoke_cli("--full", "--modules", "test_alpha.py", "--root", str(root))
            self.assertNotEqual(conflict.returncode, 0)

    def test_workers_and_timeout_validation_rejects_bools_and_nonpositive(self):
        for bad_worker in (True, False, 0, -1, -100, 1.5, "0", "-3", "true", "abc", None):
            with self.subTest(bad_worker=bad_worker):
                with self.assertRaises(ValueError):
                    gate.validate_workers(bad_worker)
        for good_worker, expected in ((1, 1), (4, 4), ("2", 2)):
            with self.subTest(good_worker=good_worker):
                self.assertEqual(gate.validate_workers(good_worker), expected)

        for bad_timeout in (True, False, 0, -1, float("nan"), float("inf"), "0", "-2.5", "true"):
            with self.subTest(bad_timeout=bad_timeout):
                with self.assertRaises(ValueError):
                    gate.validate_timeout(bad_timeout)
        self.assertEqual(gate.validate_timeout(12), 12.0)

        for cli_bad in ("0", "-1", "true", "false", "1.5"):
            with self.subTest(cli_workers=cli_bad):
                rc, _, _ = self._invoke_main("--fast", "--workers", cli_bad)
                self.assertNotEqual(rc, 0)
        proc = self._invoke_cli("--fast", "--workers", "0")
        self.assertNotEqual(proc.returncode, 0)

    def test_policy_gate_workflow_uses_canonical_runner_and_merge_group(self):
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        workflow = yaml.safe_load(raw)
        event_key = "on" if "on" in workflow else True
        events = workflow[event_key]
        self.assertIn("pull_request", events)
        self.assertIn("merge_group", events)
        self.assertIn("workflow_dispatch", events)

        job = workflow["jobs"]["policy-gate"]
        steps = job["steps"]
        validate_step = next(s for s in steps if s.get("name") == "Validate policy control plane")
        self.assertIn("python scripts/run_policy_gate.py --full --workers 4", validate_step["run"])

        # Security and runtime invariants remain intact.
        self.assertFalse(any(s.get("uses", "").startswith("step-security/harden-runner@") for s in steps))
        self.assertTrue(
            any("scripts/prepare_ci_python.py --with-pip" in s.get("run", "") for s in steps)
        )
        install_step = next(s for s in steps if s.get("name") == "Install hash-verified policy tooling")
        self.assertIn("--require-hashes", install_step["run"])
        self.assertIn("community-standards", workflow["jobs"])


    def test_fork_worker_resolves_repo_root_and_scripts_imports_without_pythonpath(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _create_fixture_repo(
                root,
                {
                    "test_imports.py": (
                        "import sys, unittest\n"
                        "from pathlib import Path\n"
                        "from toppkg.helper import TOP_VALUE\n"
                        "from scripts.local_tool import SCRIPT_VALUE\n"
                        "import local_tool\n"
                        "class ImportParityTest(unittest.TestCase):\n"
                        "    def test_imports_and_argv(self):\n"
                        "        self.assertEqual(TOP_VALUE, 'from-root')\n"
                        "        self.assertEqual(SCRIPT_VALUE, 'from-scripts')\n"
                        "        self.assertEqual(local_tool.SCRIPT_VALUE, 'from-scripts')\n"
                        "        self.assertNotIn('--_fork-worker', sys.argv)\n"
                        "        self.assertEqual(Path(sys.path[0]).resolve(), (Path.cwd() / 'tests').resolve())\n"
                        "        self.assertEqual(Path(sys.path[1]).resolve(), Path.cwd().resolve())\n"
                        "        self.assertEqual(Path(sys.path[2]).resolve(), (Path.cwd() / 'scripts').resolve())\n"
                    ),
                },
            )
            (root / "toppkg").mkdir()
            (root / "toppkg" / "__init__.py").write_text("", encoding="utf-8")
            (root / "toppkg" / "helper.py").write_text("TOP_VALUE = 'from-root'\n", encoding="utf-8")
            (root / "scripts" / "local_tool.py").write_text("SCRIPT_VALUE = 'from-scripts'\n", encoding="utf-8")

            env = dict(os.environ)
            env.pop("PYTHONPATH", None)
            receipt_path = root / "receipt.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "run_policy_gate.py"),
                    "--full",
                    "--workers",
                    "2",
                    "--root",
                    str(root),
                    "--json-out",
                    str(receipt_path),
                ],
                cwd=str(ROOT),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(receipt["status"], "pass")
            self.assertEqual(receipt["test_summary"]["modules_passed"], 1)

if __name__ == "__main__":
    unittest.main()
