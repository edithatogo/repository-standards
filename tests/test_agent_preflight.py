#!/usr/bin/env python3
"""Pure-stdlib unit and smoke tests for scripts/agent_preflight.py."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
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


def _module_available_in_current_python(module_name: str) -> bool:
    """Check whether module_name is importable in sys.executable -I (with site)."""
    proc = subprocess.run(
        [sys.executable, "-I", "-c", f"import {module_name}"],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    return proc.returncode == 0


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

    def test_composite_action_change_routes_to_pin_checks(self) -> None:
        for filename in ("action.yml", "action.yaml"):
            path = f".github/actions/nested/example/{filename}"
            _write_file(self.root, path, "runs:\n  using: composite\n  steps:\n    - uses: actions/checkout@main\n")
            for mode in ("changed-only", "full"):
                with self.subTest(filename=filename, mode=mode):
                    routing = preflight.classify_changed_files(
                        [path], root=self.root, mode=mode, pinned_paths=set()
                    )
                    self.assertTrue(routing["workflow_hygiene"])
                    self.assertIn(path, routing["touched_workflows"])
                    check = preflight.check_workflow_hygiene(self.root, routing)
                    self.assertEqual(check.status, "fail")
                    self.assertIn("tests/test_workflow_pin_coherence.py", preflight.WORKFLOW_HYGIENE_TESTS)

    def test_pin_check_does_not_read_linked_action_manifests(self) -> None:
        path = ".github/actions/example/action.yml"
        manifest = self.root / path
        manifest.parent.mkdir(parents=True)
        manifest.symlink_to(self.root / "README.md")
        result, = preflight.verify_workflow_action_pins(self.root, [path])
        self.assertEqual(result["status"], "fail")
        for supplied in (path, str(self.root.resolve() / path)):
            with self.subTest(supplied=supplied):
                self.assertEqual(preflight.normalize_explicit_files(self.root, [supplied]), [path])

        traversal = self.root.resolve() / ".github/actions/../actions/example/action.yml"
        with self.assertRaises(preflight.PreflightError):
            preflight.normalize_explicit_files(self.root, [str(traversal)])

    def test_git_quoted_action_names_reach_preflight_in_all_diff_modes(self) -> None:
        _init_git_repo(self.root)
        _git(self.root, "config", "core.quotePath", "true")
        base = _commit_all(self.root)
        path = ".github/actions/π/action.yml"
        manifest = _write_file(self.root, path, "runs:\n  steps:\n    - uses: actions/checkout@main\n")
        for mode in ("untracked", "staged", "branch", "worktree"):
            if mode == "staged":
                _git(self.root, "add", ".")
            elif mode == "branch":
                _commit_all(self.root, "add action")
            elif mode == "worktree":
                base = "HEAD"
                manifest.write_text("runs:\n  steps:\n    - uses: actions/checkout@v7\n")
            with self.subTest(mode=mode):
                changed, _ = preflight.discover_changed_files(self.root, base_ref=base)
                self.assertEqual(changed, [path])
                routing = preflight.classify_changed_files(
                    changed, root=self.root, mode="changed-only", pinned_paths=set()
                )
                self.assertEqual(preflight.check_workflow_hygiene(self.root, routing).status, "fail")

    @unittest.skipUnless(os.name == "posix", "raw POSIX Git pathnames")
    def test_git_names_keep_carriage_returns_and_undecodable_bytes(self) -> None:
        _init_git_repo(self.root)
        _commit_all(self.root)
        blob = _git(self.root, "rev-parse", "HEAD:README.md")
        # Use the index: the local filesystem may not represent every Git pathname.
        names = [b".github/actions/a\rb/action.yml", b".github/actions/\xff/action.yaml"]
        for name in names:
            _git(self.root, "update-index", "--add", "--cacheinfo", "100644", blob, os.fsdecode(name))
            with self.subTest(name=name):
                changed, _ = preflight.discover_changed_files(self.root, base_ref="HEAD")
                self.assertIn(name, [os.fsencode(path) for path in changed])

    def test_action_only_preflight_keeps_workflow_test_caches_private(self) -> None:
        action = ".github/actions/example/action.yml"
        _write_file(self.root, action, f"runs:\n  steps:\n    - uses: actions/checkout@{VALID_SHA}\n")
        shutil.copyfile(REPO_ROOT / "scripts/agent_preflight.py", self.root / "scripts/agent_preflight.py")
        _write_file(self.root, "tests/test_workflow_pin_coherence.py", (
            "import unittest\n"
            "from pathlib import Path\n"
            "from agent_preflight import action_pin_targets\n"
            "class PinTests(unittest.TestCase):\n"
            "    def test_inventory(self):\n"
            f"        self.assertEqual(action_pin_targets(Path.cwd()), [Path.cwd() / {action!r}])\n"
        ))
        with tempfile.TemporaryDirectory() as outside:
            for folder in ("scripts", "tests"):
                (self.root / folder / "__pycache__").symlink_to(outside, target_is_directory=True)
            receipt = preflight.run_preflight(self.root, files=[action])
            hygiene = next(c for c in receipt["checks"] if c["name"] == "workflow_hygiene")
            self.assertEqual(hygiene["status"], "pass", hygiene)
            self.assertEqual([i["tests_run"] for i in hygiene["items"] if i["kind"] == "workflow_test"], [1])
            self.assertEqual(list(Path(outside).iterdir()), [])

    def test_changed_action_links_never_reach_compileall(self) -> None:
        _init_git_repo(self.root)
        _commit_all(self.root)
        with tempfile.TemporaryDirectory() as outside:
            target = _write_file(Path(outside), "helper.py", "EXTERNAL_FIXTURE = !\n")
            rel = ".github/actions/π"
            folder = self.root / rel
            folder.mkdir(parents=True)
            (folder / "helper.py").symlink_to(target)
            (folder / "linked").symlink_to(target.parent, target_is_directory=True)
            changed, _ = preflight.discover_changed_files(self.root, base_ref="HEAD")
            routing = preflight.classify_changed_files(
                [*changed, f"{rel}/linked/helper.py"], root=self.root, mode="changed-only", pinned_paths=set()
            )
            self.assertEqual(routing["compileall_targets"], [])
            receipt = preflight.run_preflight(self.root, mode="changed-only", base_ref="HEAD")
            self.assertFalse(receipt["passed"])
            self.assertNotIn("EXTERNAL_FIXTURE", json.dumps(receipt))
            self.assertFalse((target.parent / "__pycache__").exists())

    def test_compileall_does_not_write_through_linked_caches(self) -> None:
        _init_git_repo(self.root)
        _commit_all(self.root)
        with tempfile.TemporaryDirectory() as outside:
            for folder in (".github/actions/π/action.yml", "tools/π"):
                source = _write_file(self.root, f"{folder}/helper.py", "VALUE = 1\n")
                (source.parent / "__pycache__").symlink_to(outside, target_is_directory=True)
            receipt = preflight.run_preflight(self.root, mode="changed-only", base_ref="HEAD")
            self.assertFalse(receipt["passed"])
            self.assertEqual(list(Path(outside).iterdir()), [])
            compiled = next(c for c in receipt["checks"] if c["name"] == "compileall_and_diff")
            self.assertEqual(compiled["items"][0]["targets"], ["tools/π/helper.py"])
            self.assertEqual(compiled["status"], "pass")

    def test_action_directory_links_cannot_hide_manifests(self) -> None:
        _write_file(self.root, "tools/example/action.yml", "runs:\n  steps:\n    - uses: actions/checkout@main\n")
        _init_git_repo(self.root)
        _commit_all(self.root)
        for path in (".github/actions", ".github/actions/example", ".github/actions/nested/example"):
            link = self.root / path
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(self.root / "tools/example", target_is_directory=True)
            changed, _ = preflight.discover_changed_files(self.root, base_ref="HEAD")
            self.assertIn(path, changed)
            for mode in ("changed-only", "full"):
                with self.subTest(path=path, mode=mode):
                    routing = preflight.classify_changed_files(
                        changed, root=self.root, mode=mode, pinned_paths=set()
                    )
                    self.assertTrue(routing["workflow_hygiene"])
                    self.assertIn(path, routing["touched_workflows"])
                    self.assertNotIn(f"{path}/action.yml", routing["touched_workflows"])
                    self.assertEqual(preflight.check_workflow_hygiene(self.root, routing).status, "fail")
            link.unlink()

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


class JsonOutputSafetyTests(unittest.TestCase):
    def _make_repo_and_external(self) -> tuple[Path, Path]:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        root = base / "repo"
        outside = base / "outside"
        root.mkdir()
        outside.mkdir()
        _init_git_repo(root)
        _write_file(root, "README.md", "# Original README\n")
        _commit_all(root, "initial")
        return root, outside

    def test_json_destination_rejects_direct_repo_source_collision(self) -> None:
        root, _ = self._make_repo_and_external()
        readme = root / "README.md"
        original = readme.read_bytes()
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            rc = preflight.main(
                [
                    "--root",
                    str(root),
                    "--files",
                    "README.md",
                    "--json",
                    str(readme),
                ]
            )
        self.assertEqual(rc, 2)
        self.assertEqual(readme.read_bytes(), original)
        self.assertIn("inside repository root", stderr.getvalue())

    def test_json_destination_rejects_nested_path_inside_repo(self) -> None:
        root, _ = self._make_repo_and_external()
        nested = root / "reports" / "receipt.json"
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            rc = preflight.main(
                [
                    "--root",
                    str(root),
                    "--files",
                    "README.md",
                    "--json",
                    str(nested),
                ]
            )
        self.assertEqual(rc, 2)
        self.assertFalse(nested.exists())
        self.assertFalse((root / "reports").exists())

    def test_json_destination_rejects_symlinks_into_repo_and_external_symlinks(self) -> None:
        root, outside = self._make_repo_and_external()
        readme = root / "README.md"
        original = readme.read_bytes()

        # 1. External file symlink pointing directly to <root>/README.md
        file_alias = outside / "readme-alias.json"
        file_alias.symlink_to(readme)
        stderr1 = io.StringIO()
        with contextlib.redirect_stderr(stderr1):
            rc1 = preflight.main(
                [
                    "--root",
                    str(root),
                    "--files",
                    "README.md",
                    "--json",
                    str(file_alias),
                ]
            )
        self.assertEqual(rc1, 2)
        self.assertEqual(readme.read_bytes(), original)

        # 2. External parent-directory symlink pointing to <root>
        dir_alias = outside / "repo-link"
        dir_alias.symlink_to(root, target_is_directory=True)
        stderr2 = io.StringIO()
        with contextlib.redirect_stderr(stderr2):
            rc2 = preflight.main(
                [
                    "--root",
                    str(root),
                    "--files",
                    "README.md",
                    "--json",
                    str(dir_alias / "README.md"),
                ]
            )
        self.assertEqual(rc2, 2)
        self.assertEqual(readme.read_bytes(), original)

        # 3. External symlink pointing to a non-repo file is still refused
        other_file = outside / "other.json"
        other_file.write_text("keep\n", encoding="utf-8")
        ext_link = outside / "ext-link.json"
        ext_link.symlink_to(other_file)
        stderr3 = io.StringIO()
        with contextlib.redirect_stderr(stderr3):
            rc3 = preflight.main(
                [
                    "--root",
                    str(root),
                    "--files",
                    "README.md",
                    "--json",
                    str(ext_link),
                ]
            )
        self.assertEqual(rc3, 2)
        self.assertEqual(other_file.read_text(encoding="utf-8"), "keep\n")


class PreflightExecutionAndFailClosedTests(unittest.TestCase):
    def _make_repo(self) -> tuple[Path, Path]:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        root = base / "repo"
        outside = base / "outside"
        root.mkdir()
        outside.mkdir()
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
        return root, outside

    def test_clean_stdlib_tests_blocks_third_party_pytest_import(self) -> None:
        root, _ = self._make_repo()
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
        self.assertEqual(stdlib_check["items"][0]["isolation_mode"], "stdlib_only")
        self.assertIn("ModuleNotFoundError", stdlib_check["items"][0]["detail"])

    def test_clean_stdlib_tests_passes_pure_stdlib_test(self) -> None:
        root, _ = self._make_repo()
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
        self.assertEqual(stdlib_check["items"][0]["isolation_mode"], "stdlib_only")
        self.assertEqual(stdlib_check["items"][0]["tests_run"], 1)

    def test_dependency_backed_test_allows_approved_policy_deps_and_blocks_pytest(self) -> None:
        root, _ = self._make_repo()
        _write_file(
            root,
            "scripts/yaml_helper.py",
            "import yaml\n\ndef load(text: str):\n    return yaml.safe_load(text)\n",
        )
        _write_file(
            root,
            "tests/test_approved_yaml.py",
            (
                "import unittest\n"
                "import yaml_helper\n\n"
                "class ApprovedYamlTests(unittest.TestCase):\n"
                "    def test_load(self):\n"
                "        self.assertEqual(yaml_helper.load('a: 1'), {'a': 1})\n"
            ),
        )
        _write_file(
            root,
            "tests/test_approved_fastjsonschema.py",
            (
                "import unittest\n"
                "import fastjsonschema\n\n"
                "class ApprovedSchemaTests(unittest.TestCase):\n"
                "    def test_compile(self):\n"
                "        validate = fastjsonschema.compile({'type': 'object'})\n"
                "        self.assertEqual(validate({'ok': True}), {'ok': True})\n"
            ),
        )
        _write_file(
            root,
            "tests/test_approved_plus_pytest.py",
            (
                "import unittest\n"
                "import yaml\n"
                "import pytest\n\n"
                "class MixedImportTests(unittest.TestCase):\n"
                "    def test_mixed(self):\n"
                "        self.assertIsNotNone(yaml)\n"
                "        self.assertIsNotNone(pytest)\n"
            ),
        )

        # Transitive detection through scripts/yaml_helper.py
        self.assertEqual(
            preflight.detect_approved_policy_deps(root, "tests/test_approved_yaml.py"),
            ["yaml"],
        )
        self.assertEqual(
            preflight.detect_approved_policy_deps(root, "tests/test_approved_fastjsonschema.py"),
            ["fastjsonschema"],
        )

        # Approved yaml test passes when PyYAML is installed, fails closed otherwise
        yaml_res = preflight.run_isolated_stdlib_test(root, "tests/test_approved_yaml.py")
        self.assertEqual(yaml_res["isolation_mode"], "policy_guarded")
        if _module_available_in_current_python("yaml"):
            self.assertEqual(yaml_res["status"], "pass")
            self.assertEqual(yaml_res["tests_run"], 1)
        else:
            self.assertEqual(yaml_res["status"], "fail")
            self.assertIn("ModuleNotFoundError", str(yaml_res["detail"]))

        # Approved fastjsonschema test passes when fastjsonschema is installed, fails closed otherwise
        fjs_res = preflight.run_isolated_stdlib_test(root, "tests/test_approved_fastjsonschema.py")
        self.assertEqual(fjs_res["isolation_mode"], "policy_guarded")
        if _module_available_in_current_python("fastjsonschema"):
            self.assertEqual(fjs_res["status"], "pass")
            self.assertEqual(fjs_res["tests_run"], 1)
        else:
            self.assertEqual(fjs_res["status"], "fail")
            self.assertIn("ModuleNotFoundError", str(fjs_res["detail"]))

        # Even when an approved dependency is imported alongside pytest, pytest MUST be blocked
        mixed_res = preflight.run_isolated_stdlib_test(root, "tests/test_approved_plus_pytest.py")
        self.assertEqual(mixed_res["isolation_mode"], "policy_guarded")
        self.assertEqual(mixed_res["status"], "fail")
        self.assertIn("ModuleNotFoundError", str(mixed_res["detail"]))

    def test_json5_dependency_uses_guard_and_blocks_unapproved_imports(self) -> None:
        root, _ = self._make_repo()
        _write_file(root, "scripts/json5_helper.py", "from json5 import loads\n")
        _write_file(root, "tests/test_approved_json5.py", (
            "import unittest\nfrom json5_helper import loads\n"
            "class Json5Tests(unittest.TestCase):\n"
            "    def test_parse(self):\n"
            "        self.assertEqual(loads('{key: 1,}'), {'key': 1})\n"
        ))
        _write_file(root, "tests/test_json5_plus_pytest.py", "import json5_helper\nimport pytest\n")
        self.assertEqual(
            preflight.detect_approved_policy_deps(root, "tests/test_approved_json5.py"), ["json5"],
        )
        result = preflight.run_isolated_stdlib_test(root, "tests/test_approved_json5.py")
        self.assertEqual(result["isolation_mode"], "policy_guarded")
        if _module_available_in_current_python("json5"):
            self.assertEqual(result["status"], "pass", result)
            self.assertEqual(result["tests_run"], 1)
            mixed = preflight.run_isolated_stdlib_test(root, "tests/test_json5_plus_pytest.py")
            self.assertEqual(mixed["status"], "fail")
            self.assertIn("Blocked unapproved third-party import", str(mixed["detail"]))
        else:
            self.assertEqual(result["status"], "fail")
            self.assertIn("ModuleNotFoundError", str(result["detail"]))

    def test_native_contract_dependency_uses_guard_and_blocks_unapproved_imports(self) -> None:
        root, _ = self._make_repo()
        _write_file(
            root,
            "scripts/native_helper.py",
            "from models_lang_decisions.contract import request_bytes\n",
        )
        _write_file(
            root,
            "tests/test_native_contract.py",
            (
                "import unittest\n"
                "from native_helper import request_bytes\n"
                "class NativeContractTests(unittest.TestCase):\n"
                "    def test_order(self):\n"
                "        self.assertEqual(request_bytes({'z': 1, 'a': 2}), b'{\"z\":1,\"a\":2}')\n"
            ),
        )
        _write_file(
            root,
            "tests/test_native_plus_pytest.py",
            "import native_helper\nimport pytest\n",
        )
        self.assertEqual(
            preflight.detect_approved_policy_deps(root, "tests/test_native_contract.py"),
            ["models_lang_decisions"],
        )
        result = preflight.run_isolated_stdlib_test(root, "tests/test_native_contract.py")
        self.assertEqual(result["isolation_mode"], "policy_guarded")
        self.assertEqual(result["status"], "pass", result)
        self.assertEqual(result["tests_run"], 1)
        mixed = preflight.run_isolated_stdlib_test(root, "tests/test_native_plus_pytest.py")
        self.assertEqual(mixed["status"], "fail")
        self.assertIn("Blocked unapproved third-party import", str(mixed["detail"]))

    def test_blob_pin_integrity_fails_closed_on_hash_drift(self) -> None:
        root, _ = self._make_repo()
        pinned_bytes = b"print('pinned')\n"
        _write_file(root, "scripts/inventory_coverage.py", pinned_bytes.decode("utf-8"))
        sha = preflight.git_blob_sha1(pinned_bytes)
        _write_file(
            root,
            "scripts/inventory_coverage_receipt.py",
            f"PRODUCER_PINS = {{'scripts/inventory_coverage.py': '{sha}'}}\n",
        )
        _commit_all(root, "add pin")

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
        root, _ = self._make_repo()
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

    def test_conductor_coherence_runs_live_audit_and_fails_on_drift(self) -> None:
        root, _ = self._make_repo()
        shutil.copy2(
            REPO_ROOT / "scripts" / "sync_conductor_views.py",
            root / "scripts" / "sync_conductor_views.py",
        )
        # Passing unit test stub to prove live audit drift cannot be masked by unit tests.
        _write_file(
            root,
            "tests/test_sync_conductor_views.py",
            (
                "import unittest\n\n"
                "class StubSyncTests(unittest.TestCase):\n"
                "    def test_stub(self):\n"
                "        self.assertTrue(True)\n"
            ),
        )
        _write_file(
            root,
            "conductor/tracks/demo_track_20261216/index.md",
            "# Demo track\n",
        )
        _write_file(
            root,
            "conductor/tracks/demo_track_20261216/plan.md",
            "- [ ] Step 1\n",
        )
        _write_file(
            root,
            "conductor/tracks/demo_track_20261216/metadata.json",
            json.dumps(
                {
                    "track_id": "demo_track_20261216",
                    "type": "feature",
                    "status": "in_progress",
                    "created_at": "2026-12-16",
                    "updated_at": "2026-12-16",
                    "description": "Demo coherent track",
                },
                indent=2,
            )
            + "\n",
        )
        _write_file(
            root,
            "conductor/tracks.md",
            (
                "# Tracks\n\n"
                "## Active\n\n"
                "- [~] **Track: Demo track**\n"
                "  *Link: [tracks/demo_track_20261216/index.md](tracks/demo_track_20261216/index.md)*\n"
            ),
        )
        _commit_all(root, "add coherent conductor")

        # 1. Clean Conductor state passes live audit + tests
        clean_receipt = preflight.run_preflight(
            root,
            mode="changed-only",
            files=["conductor/tracks.md"],
            base_ref="main",
        )
        self.assertTrue(clean_receipt["passed"], clean_receipt)
        clean_cond = next(c for c in clean_receipt["checks"] if c["name"] == "conductor_coherence")
        self.assertEqual(clean_cond["status"], "pass")
        audit_item = next(
            i for i in clean_cond["items"] if i.get("kind") == "conductor_views_audit"
        )
        self.assertEqual(audit_item["status"], "pass")
        self.assertEqual(audit_item["findings"], [])

        # 2. Introduce status_drift in tracks.md ([ ] instead of [~]) while tests still pass
        _write_file(
            root,
            "conductor/tracks.md",
            (
                "# Tracks\n\n"
                "## Active\n\n"
                "- [ ] **Track: Demo track**\n"
                "  *Link: [tracks/demo_track_20261216/index.md](tracks/demo_track_20261216/index.md)*\n"
            ),
        )
        drifted_receipt = preflight.run_preflight(
            root,
            mode="changed-only",
            files=["conductor/tracks.md"],
            base_ref="main",
        )
        self.assertFalse(drifted_receipt["passed"])
        drifted_cond = next(
            c for c in drifted_receipt["checks"] if c["name"] == "conductor_coherence"
        )
        self.assertEqual(drifted_cond["status"], "fail")
        drifted_audit = next(
            i for i in drifted_cond["items"] if i.get("kind") == "conductor_views_audit"
        )
        self.assertEqual(drifted_audit["status"], "fail")
        self.assertTrue(
            any(f.get("code") == "status_drift" for f in drifted_audit["findings"]),
            f"Expected status_drift finding, got {drifted_audit['findings']}",
        )

        # 3. Restore clean tracks.md, add a conductor_runtime.py returning an audit error, and verify fail-closed
        _write_file(
            root,
            "conductor/tracks.md",
            (
                "# Tracks\n\n"
                "## Active\n\n"
                "- [~] **Track: Demo track**\n"
                "  *Link: [tracks/demo_track_20261216/index.md](tracks/demo_track_20261216/index.md)*\n"
            ),
        )
        _write_file(
            root,
            "scripts/conductor_runtime.py",
            (
                "def audit(root):\n"
                "    return ['missing conductor/product.md']\n"
            ),
        )
        rt_receipt = preflight.run_preflight(
            root,
            mode="changed-only",
            files=["conductor/tracks.md"],
            base_ref="main",
        )
        self.assertFalse(rt_receipt["passed"])
        rt_cond = next(
            c for c in rt_receipt["checks"] if c["name"] == "conductor_coherence"
        )
        self.assertEqual(rt_cond["status"], "fail")
        rt_item = next(
            i for i in rt_cond["items"] if i.get("kind") == "conductor_runtime_audit"
        )
        self.assertEqual(rt_item["status"], "fail")
        self.assertIn("missing conductor/product.md", rt_item["errors"])

    def test_compileall_and_diff_fails_closed_on_syntax_and_whitespace(self) -> None:
        root, _ = self._make_repo()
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

        (root / "scripts/broken.py").unlink()
        _write_file(
            root,
            "scripts/sample.py",
            "def add(a: int, b: int) -> int:   \n    return a + b\n",
        )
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
        root, outside = self._make_repo()
        receipt_path = outside / "out" / "receipt.json"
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

    def test_real_registry_integrity_dependency_backed_isolation(self) -> None:
        res = preflight.run_isolated_stdlib_test(REPO_ROOT, "tests/test_registry_integrity.py")
        self.assertEqual(res["isolation_mode"], "policy_guarded")
        self.assertEqual(res["approved_deps"], ["fastjsonschema"])
        if _module_available_in_current_python("fastjsonschema"):
            self.assertEqual(res["status"], "pass", res)
            self.assertGreater(int(res["tests_run"]), 0)
        else:
            self.assertEqual(res["status"], "fail")
            self.assertIn("ModuleNotFoundError", str(res["detail"]))

    def test_real_repository_conductor_coherence_propagates_live_audit(self) -> None:
        audit_item = preflight.run_sync_conductor_audit(REPO_ROOT)
        self.assertEqual(audit_item["kind"], "conductor_views_audit")
        check = preflight.check_conductor_coherence(
            REPO_ROOT,
            {"conductor_coherence": True},
        )
        # Must include live sync_conductor_views audit and never mask its failure.
        kinds = {item.get("kind") for item in check.items}
        self.assertIn("conductor_views_audit", kinds)
        if audit_item["status"] == "fail":
            self.assertEqual(check.status, "fail")
            self.assertGreater(len(audit_item["findings"]), 0)


if __name__ == "__main__":
    unittest.main()
