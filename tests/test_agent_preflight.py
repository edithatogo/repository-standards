#!/usr/bin/env python3
"""Pure-stdlib unit and smoke tests for scripts/agent_preflight.py."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import agent_preflight as preflight

REPO_ROOT = Path(__file__).resolve().parents[1]
VALID_SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_git_repo(root: Path) -> None:
    _git(root, "init", "--quiet", "-b", "main")
    _git(root, "config", "user.name", "Preflight Test")
    _git(root, "config", "user.email", "preflight@example.invalid")


def _write_file(root: Path, rel: str, content: str) -> Path:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def _commit_all(root: Path, message: str = "commit") -> str:
    _git(root, "add", ".")
    _git(root, "commit", "--quiet", "-m", message)
    return _git(root, "rev-parse", "HEAD")


class FileClassificationRoutingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        _write_file(self.root, "scripts/helper.py", "VALUE = 1\n")
        _write_file(self.root, "tests/test_helper.py", "import unittest\n")
        _write_file(self.root, ".github/workflows/ci.yml", "name: CI\n")
        _write_file(self.root, "conductor/index.md", "# Index\n")
        _write_file(self.root, "registry/repositories.json", "{}\n")
        _write_file(self.root, "profiles/agentic-solo.json", "{}\n")
        _write_file(self.root, "schemas/example.schema.json", "{}\n")
        _write_file(self.root, "README.md", "# Demo\n")

    def test_scripts_change_routes_to_blob_pin_and_compileall(self) -> None:
        routing = preflight.classify_changed_files(
            ["scripts/helper.py"],
            root=self.root,
            mode="changed-only",
            pinned_paths={"scripts/pinned.py"},
        )
        self.assertFalse(routing["clean_stdlib_tests"])
        self.assertTrue(routing["blob_pin_integrity"])
        self.assertFalse(routing["workflow_hygiene"])
        self.assertFalse(routing["conductor_coherence"])
        self.assertTrue(routing["compileall_and_diff"])
        self.assertEqual(routing["compileall_targets"], ["scripts/helper.py"])
        self.assertEqual(routing["modified_pinned_files"], [])

    def test_registry_profiles_schemas_route_to_blob_pin_integrity(self) -> None:
        for path in (
            "registry/repositories.json",
            "profiles/agentic-solo.json",
            "schemas/example.schema.json",
        ):
            with self.subTest(path=path):
                routing = preflight.classify_changed_files(
                    [path],
                    root=self.root,
                    mode="changed-only",
                    pinned_paths=set(),
                )
                self.assertTrue(routing["blob_pin_integrity"])
                self.assertFalse(routing["workflow_hygiene"])
                self.assertFalse(routing["conductor_coherence"])

    def test_workflow_change_routes_to_workflow_hygiene(self) -> None:
        routing = preflight.classify_changed_files(
            [".github/workflows/ci.yml"],
            root=self.root,
            mode="changed-only",
            pinned_paths=set(),
        )
        self.assertTrue(routing["workflow_hygiene"])
        self.assertEqual(routing["touched_workflows"], [".github/workflows/ci.yml"])
        self.assertFalse(routing["blob_pin_integrity"])
        self.assertFalse(routing["conductor_coherence"])
        self.assertFalse(routing["clean_stdlib_tests"])

    def test_conductor_change_routes_to_conductor_coherence(self) -> None:
        routing = preflight.classify_changed_files(
            ["conductor/index.md"],
            root=self.root,
            mode="changed-only",
            pinned_paths=set(),
        )
        self.assertTrue(routing["conductor_coherence"])
        self.assertFalse(routing["workflow_hygiene"])
        self.assertFalse(routing["blob_pin_integrity"])

    def test_test_change_routes_to_clean_stdlib_tests(self) -> None:
        routing = preflight.classify_changed_files(
            ["tests/test_helper.py"],
            root=self.root,
            mode="changed-only",
            pinned_paths=set(),
        )
        self.assertTrue(routing["clean_stdlib_tests"])
        self.assertEqual(routing["touched_tests"], ["tests/test_helper.py"])
        self.assertEqual(routing["compileall_targets"], ["tests/test_helper.py"])

    def test_pinned_file_modification_is_flagged(self) -> None:
        routing = preflight.classify_changed_files(
            ["docs/pinned.txt"],
            root=self.root,
            mode="changed-only",
            pinned_paths={"docs/pinned.txt"},
        )
        self.assertTrue(routing["blob_pin_integrity"])
        self.assertEqual(routing["modified_pinned_files"], ["docs/pinned.txt"])

    def test_full_mode_activates_all_checks(self) -> None:
        _write_file(self.root, "tests/test_policy_control_plane.py", "import unittest\n")
        routing = preflight.classify_changed_files(
            [],
            root=self.root,
            mode="full",
            pinned_paths=set(),
        )
        self.assertTrue(routing["clean_stdlib_tests"])
        self.assertTrue(routing["blob_pin_integrity"])
        self.assertTrue(routing["workflow_hygiene"])
        self.assertTrue(routing["conductor_coherence"])
        self.assertTrue(routing["compileall_and_diff"])

    def test_explicit_files_reject_path_traversal(self) -> None:
        with self.assertRaises(preflight.PreflightError):
            preflight.normalize_explicit_files(self.root, ["../escape.py"])


class PreflightExecutionAndFailClosedTests(unittest.TestCase):
    def _make_repo(self) -> Path:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name) / "repo"
        root.mkdir()
        _init_git_repo(root)
        _write_file(root, "scripts/sample.py", "def add(a: int, b: int) -> int:\n    return a + b\n")
        _write_file(
            root,
            "tests/test_sample.py",
            (
                "import unittest\n"
                "import sample\n\n"
                "class SampleTests(unittest.TestCase):\n"
                "    def test_add(self):\n"
                "        self.assertEqual(sample.add(2, 3), 5)\n"
            ),
        )
        _commit_all(root, "initial")
        return root

    def test_clean_stdlib_tests_blocks_third_party_pytest_import(self) -> None:
        root = self._make_repo()
        _write_file(
            root,
            "tests/test_bad_import.py",
            (
                "import pytest\n"
                "import unittest\n\n"
                "class BadImportTests(unittest.TestCase):\n"
                "    def test_noop(self):\n"
                "        self.assertTrue(True)\n"
            ),
        )
        receipt = preflight.run_preflight(
            root,
            mode="changed-only",
            base_ref="main",
            explicit_base_ref=True,
        )
        self.assertFalse(receipt["passed"])
        self.assertEqual(receipt["overall_status"], "fail")
        stdlib_check = next(c for c in receipt["checks"] if c["name"] == "clean_stdlib_tests")
        self.assertEqual(stdlib_check["status"], "fail")
        self.assertIn("ModuleNotFoundError", stdlib_check["items"][0]["detail"])

    def test_clean_stdlib_tests_passes_pure_stdlib_test(self) -> None:
        root = self._make_repo()
        receipt = preflight.run_preflight(
            root,
            mode="changed-only",
            files=["tests/test_sample.py"],
            base_ref="main",
        )
        self.assertTrue(receipt["passed"])
        self.assertEqual(receipt["overall_status"], "pass")
        stdlib_check = next(c for c in receipt["checks"] if c["name"] == "clean_stdlib_tests")
        self.assertEqual(stdlib_check["status"], "pass")
        self.assertEqual(stdlib_check["items"][0]["tests_run"], 1)

    def test_blob_pin_integrity_fails_closed_on_hash_drift(self) -> None:
        root = self._make_repo()
        pinned_bytes = b"print('pinned')\n"
        _write_file(root, "scripts/inventory_coverage.py", pinned_bytes.decode("utf-8"))
        sha = preflight.git_blob_sha1(pinned_bytes)
        _write_file(
            root,
            "scripts/inventory_coverage_receipt.py",
            f"PRODUCER_PINS = {{'scripts/inventory_coverage.py': '{sha}'}}\n",
        )
        _commit_all(root, "add pin")

        # Baseline passes when bytes match the pin.
        ok_receipt = preflight.run_preflight(
            root,
            mode="changed-only",
            files=["scripts/inventory_coverage.py"],
            base_ref="main",
        )
        self.assertTrue(ok_receipt["passed"])
        self.assertEqual(
            ok_receipt["routing"]["modified_pinned_files"],
            ["scripts/inventory_coverage.py"],
        )

        # Mutating the pinned file without updating PRODUCER_PINS must fail closed.
        _write_file(root, "scripts/inventory_coverage.py", "print('drifted')\n")
        bad_receipt = preflight.run_preflight(
            root,
            mode="changed-only",
            base_ref="main",
            explicit_base_ref=True,
        )
        self.assertFalse(bad_receipt["passed"])
        pin_check = next(c for c in bad_receipt["checks"] if c["name"] == "blob_pin_integrity")
        self.assertEqual(pin_check["status"], "fail")
        self.assertIn("scripts/inventory_coverage.py", bad_receipt["routing"]["modified_pinned_files"])

    def test_workflow_hygiene_fails_closed_on_unpinned_action(self) -> None:
        root = self._make_repo()
        _write_file(
            root,
            ".github/workflows/good.yml",
            (
                "name: Good\n"
                "on: [pull_request]\n"
                "jobs:\n"
                "  check:\n"
                "    runs-on: ubuntu-latest\n"
                "    steps:\n"
                f"      - uses: actions/checkout@{VALID_SHA} # v7\n"
                "      - uses: ./.github/actions/local\n"
            ),
        )
        ok_receipt = preflight.run_preflight(
            root,
            mode="changed-only",
            files=[".github/workflows/good.yml"],
            base_ref="main",
        )
        self.assertTrue(ok_receipt["passed"])
        wf_check = next(c for c in ok_receipt["checks"] if c["name"] == "workflow_hygiene")
        self.assertEqual(wf_check["status"], "pass")

        _write_file(
            root,
            ".github/workflows/bad.yml",
            (
                "name: Bad\n"
                "on: [pull_request]\n"
                "jobs:\n"
                "  check:\n"
                "    runs-on: ubuntu-latest\n"
                "    steps:\n"
                "      - uses: actions/checkout@v4\n"
            ),
        )
        bad_receipt = preflight.run_preflight(
            root,
            mode="changed-only",
            files=[".github/workflows/bad.yml"],
            base_ref="main",
        )
        self.assertFalse(bad_receipt["passed"])
        bad_wf_check = next(c for c in bad_receipt["checks"] if c["name"] == "workflow_hygiene")
        self.assertEqual(bad_wf_check["status"], "fail")
        self.assertIn("actions/checkout@v4", bad_wf_check["items"][0]["detail"])

    def test_conductor_coherence_runs_and_fails_closed_on_test_failure(self) -> None:
        root = self._make_repo()
        _write_file(root, "conductor/index.md", "# Conductor\n")
        _write_file(
            root,
            "tests/test_conductor_runtime.py",
            (
                "import unittest\n\n"
                "class ConductorStubTests(unittest.TestCase):\n"
                "    def test_broken(self):\n"
                "        self.fail('simulated conductor drift')\n"
            ),
        )
        receipt = preflight.run_preflight(
            root,
            mode="changed-only",
            files=["conductor/index.md"],
            base_ref="main",
        )
        self.assertFalse(receipt["passed"])
        cond_check = next(c for c in receipt["checks"] if c["name"] == "conductor_coherence")
        self.assertEqual(cond_check["status"], "fail")
        self.assertIn("simulated conductor drift", cond_check["items"][0]["detail"])

    def test_compileall_and_diff_fails_closed_on_syntax_and_whitespace(self) -> None:
        root = self._make_repo()
        # Syntax error in touched Python file
        _write_file(root, "scripts/broken.py", "def bad(:\n    pass\n")
        syntax_receipt = preflight.run_preflight(
            root,
            mode="changed-only",
            files=["scripts/broken.py"],
            base_ref="main",
        )
        self.assertFalse(syntax_receipt["passed"])
        comp_check = next(c for c in syntax_receipt["checks"] if c["name"] == "compileall_and_diff")
        self.assertEqual(comp_check["status"], "fail")

        # Clean up broken.py and introduce trailing whitespace in a tracked file
        (root / "scripts/broken.py").unlink()
        _write_file(root, "scripts/sample.py", "def add(a: int, b: int) -> int:   \n    return a + b\n")
        ws_receipt = preflight.run_preflight(
            root,
            mode="changed-only",
            files=["scripts/sample.py"],
            base_ref="main",
        )
        self.assertFalse(ws_receipt["passed"])
        ws_check = next(c for c in ws_receipt["checks"] if c["name"] == "compileall_and_diff")
        self.assertEqual(ws_check["status"], "fail")
        failed_kinds = {item["kind"] for item in ws_check["items"] if item["status"] == "fail"}
        self.assertIn("git_diff_check_worktree", failed_kinds)

    def test_json_receipt_schema_and_cli_exit_codes(self) -> None:
        root = self._make_repo()
        receipt_path = root / "out" / "receipt.json"
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            rc = preflight.main(
                [
                    "--root",
                    str(root),
                    "--changed-only",
                    "--files",
                    "tests/test_sample.py",
                    "--json",
                    str(receipt_path),
                ]
            )
        self.assertEqual(rc, 0)
        self.assertTrue(receipt_path.is_file())
        data = json.loads(receipt_path.read_text(encoding="utf-8"))
        required_top = {
            "schema_version",
            "tool",
            "mode",
            "base_ref",
            "effective_base_ref",
            "generated_at",
            "python_executable",
            "python_version",
            "changed_files",
            "routing",
            "overall_status",
            "passed",
            "total_duration_s",
            "checks",
        }
        self.assertTrue(required_top.issubset(data.keys()))
        self.assertEqual(data["schema_version"], "1.0")
        self.assertEqual(data["tool"], "agent_preflight")
        self.assertEqual(data["mode"], "changed-only")
        self.assertTrue(data["passed"])
        self.assertEqual(
            [c["name"] for c in data["checks"]],
            [
                "clean_stdlib_tests",
                "blob_pin_integrity",
                "workflow_hygiene",
                "conductor_coherence",
                "compileall_and_diff",
            ],
        )

        # Invalid option combination (--full with --files) fails closed with exit code 2
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            bad_rc = preflight.main(
                ["--root", str(root), "--full", "--files", "tests/test_sample.py"]
            )
        self.assertEqual(bad_rc, 2)

        # Missing explicit --base-ref fails closed with exit code 2
        stderr2 = io.StringIO()
        with contextlib.redirect_stderr(stderr2):
            bad_ref_rc = preflight.main(
                ["--root", str(root), "--changed-only", "--base-ref", "refs/heads/does-not-exist"]
            )
        self.assertEqual(bad_ref_rc, 2)


class RealRepositorySmokeTest(unittest.TestCase):
    def test_real_agent_preflight_subprocess_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            receipt_path = Path(tmp) / "smoke-receipt.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "scripts" / "agent_preflight.py"),
                    "--root",
                    str(REPO_ROOT),
                    "--changed-only",
                    "--files",
                    "tests/test_policy_control_plane.py",
                    "--json",
                    str(receipt_path),
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"Smoke test failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertTrue(receipt["passed"])
            self.assertEqual(receipt["overall_status"], "pass")
            by_name = {c["name"]: c for c in receipt["checks"]}
            self.assertEqual(by_name["clean_stdlib_tests"]["status"], "pass")
            self.assertEqual(by_name["compileall_and_diff"]["status"], "pass")
            self.assertEqual(by_name["workflow_hygiene"]["status"], "not_applicable")
            self.assertEqual(by_name["conductor_coherence"]["status"], "not_applicable")


if __name__ == "__main__":
    unittest.main()
