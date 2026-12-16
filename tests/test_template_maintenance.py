"""Regression tests for consolidated starter maintenance and local-selection parity."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - bare stdlib verification fallback
    yaml = None

from create_project import create_project

ROOT = Path(__file__).resolve().parents[1]
TRACK_DIR = ROOT / "conductor/tracks/template_maintenance_20261213"
STARTER_PROFILES = (
    ("python", "replace-me", "replace_me", 1),
    ("data", "replace-me-data", "replace_me_data", 2),
)


def _extract_ci_test_command(ci_text: str) -> str:
    """Return jobs.ci.with.test-command from a starter CI workflow."""
    if yaml is not None:
        ci_doc = yaml.safe_load(ci_text)
        return str(ci_doc["jobs"]["ci"]["with"]["test-command"])
    match = re.search(r"(?m)^\s+test-command:\s*(.+)\s*$", ci_text)
    if match is None:
        raise AssertionError("Starter CI workflow missing jobs.ci.with.test-command")
    return match.group(1).strip()


def _prepare_generated_starter_env(project_dir: Path, dist_name: str, module_name: str) -> dict[str, str]:
    """Stage fallback VCS version and PEP 621 dist-info metadata in a temp starter."""
    version_file = project_dir / "src" / module_name / "_version.py"
    version_file.write_text('__version__ = "0.0.0"\n__version_tuple__ = (0, 0, 0)\n', encoding="utf-8")
    overlay = project_dir / ".test_overlay"
    dist_info = overlay / f"{module_name}-0.0.0.dist-info"
    dist_info.mkdir(parents=True, exist_ok=True)
    (dist_info / "METADATA").write_text(
        f"Metadata-Version: 2.1\nName: {dist_name}\nVersion: 0.0.0\n",
        encoding="utf-8",
    )
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{project_dir / 'src'}:{overlay}"
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    return env


class StarterLocalSelectionAndCIContractTests(unittest.TestCase):
    def test_python_and_data_pyproject_define_bounded_testpaths_and_strict_slow_marker(self) -> None:
        for profile, _, _, _ in STARTER_PROFILES:
            with self.subTest(profile=profile):
                template_pyproject_path = ROOT / f"templates/{profile}/pyproject.toml"
                template_lock_path = ROOT / f"templates/{profile}/uv.lock"
                pyproject = tomllib.loads(template_pyproject_path.read_text(encoding="utf-8"))
                pytest_cfg = pyproject["tool"]["pytest"]["ini_options"]
                self.assertEqual(pytest_cfg["testpaths"], ["tests"])
                addopts = pytest_cfg.get("addopts", "")
                if isinstance(addopts, list):
                    addopts_text = " ".join(addopts)
                else:
                    addopts_text = str(addopts)
                self.assertIn("--strict-markers", addopts_text)
                # Default pytest options must never silently deselect slow tests in CI.
                self.assertNotIn("not slow", addopts_text)
                markers = pytest_cfg["markers"]
                self.assertTrue(
                    any(m.startswith("slow:") for m in markers),
                    f"{profile} must register an explicit 'slow' marker",
                )
                # Do not force coverage core=sysmon (incompatible with dynamic contexts/plugins).
                cov_run = pyproject.get("tool", {}).get("coverage", {}).get("run", {})
                self.assertNotEqual(cov_run.get("core"), "sysmon")

                # Verify create_project preserves bounded pytest config and uv.lock unconditionally.
                with tempfile.TemporaryDirectory() as tmpdir:
                    dest = Path(tmpdir) / f"starter-{profile}"
                    create_project(ROOT, profile, dest)
                    generated_pyproject = tomllib.loads((dest / "pyproject.toml").read_text(encoding="utf-8"))
                    self.assertEqual(generated_pyproject["tool"]["pytest"]["ini_options"], pytest_cfg)
                    self.assertEqual(
                        (dest / "uv.lock").read_bytes(),
                        template_lock_path.read_bytes(),
                    )

    def test_makefile_and_ci_preserve_full_verification_while_exposing_opt_in_fast_target(self) -> None:
        for profile, _, _, _ in STARTER_PROFILES:
            with self.subTest(profile=profile):
                makefile = (ROOT / f"templates/{profile}/Makefile").read_text(encoding="utf-8")
                self.assertRegex(makefile, r"(?m)^\.PHONY:.*\bverify\b.*\btest-fast\b")

                verify_match = re.search(r"(?m)^verify:\n((?:\t[^\n]*\n)+)", makefile)
                self.assertIsNotNone(verify_match, f"{profile} Makefile missing verify target")
                verify_body = verify_match.group(1)
                self.assertIn("uv sync --locked --extra test", verify_body)
                self.assertIn("uv run --locked --extra test python -m pytest --cov --cov-report=xml", verify_body)
                self.assertIn("uv build --no-sources", verify_body)
                self.assertNotIn("not slow", verify_body)

                fast_match = re.search(r"(?m)^test-fast:\n((?:\t[^\n]*\n)+)", makefile)
                self.assertIsNotNone(fast_match, f"{profile} Makefile missing test-fast target")
                fast_body = fast_match.group(1)
                self.assertIn('uv run --locked --extra test python -m pytest -m "not slow"', fast_body)

                ci_text = (ROOT / f"templates/{profile}/.github/workflows/ci.yml").read_text(encoding="utf-8")
                test_cmd = _extract_ci_test_command(ci_text)
                self.assertIn("make verify", test_cmd)
                self.assertNotIn("test-fast", test_cmd)
                self.assertNotIn("not slow", test_cmd)

                contributing = (ROOT / f"templates/{profile}/CONTRIBUTING.md").read_text(encoding="utf-8")
                self.assertIn("make verify", contributing)
                self.assertIn("make test-fast", contributing)

    @unittest.skipUnless(
        importlib.util.find_spec("pytest") is not None,
        "pytest is not installed in the hash-verified policy-gate stdlib interpreter; "
        "starter pytest execution is qualified in template-catalog native starter jobs and local benchmark runs",
    )
    def test_generated_starters_enforce_testpaths_strict_markers_and_local_selection_parity(self) -> None:
        for profile, dist_name, module_name, expected_count in STARTER_PROFILES:
            with self.subTest(profile=profile):
                with tempfile.TemporaryDirectory() as tmpdir:
                    dest = Path(tmpdir) / f"starter-{profile}"
                    create_project(ROOT, profile, dest)
                    env = _prepare_generated_starter_env(dest, dist_name, module_name)

                    # 1. Full suite executes exact expected starter test count with zero warnings.
                    full = subprocess.run(
                        [sys.executable, "-W", "error", "-m", "pytest", "-q"],
                        cwd=dest,
                        env=env,
                        capture_output=True,
                        text=True,
                        timeout=60,
                    )
                    self.assertEqual(full.returncode, 0, full.stdout + full.stderr)
                    self.assertIn(f"{expected_count} passed", full.stdout)

                    # 2. testpaths = ["tests"] prevents scanning unrelated trees outside tests/.
                    stray = dest / "unrelated_dir/test_stray.py"
                    stray.parent.mkdir(parents=True)
                    stray.write_text("def test_should_not_be_collected():\n    assert False\n", encoding="utf-8")
                    try:
                        isolated = subprocess.run(
                            [sys.executable, "-W", "error", "-m", "pytest", "-q"],
                            cwd=dest,
                            env=env,
                            capture_output=True,
                            text=True,
                            timeout=60,
                        )
                        self.assertEqual(isolated.returncode, 0, isolated.stdout + isolated.stderr)
                        self.assertIn(f"{expected_count} passed", isolated.stdout)
                    finally:
                        stray.unlink()
                        stray.parent.rmdir()

                    # 3. Synthetic @pytest.mark.slow test runs in full suite and is deselected only by -m "not slow".
                    slow_test = dest / "tests/test_slow_marker_probe.py"
                    slow_test.write_text(
                        "import pytest\n\n@pytest.mark.slow\ndef test_slow_probe():\n    assert True\n",
                        encoding="utf-8",
                    )
                    try:
                        full_with_slow = subprocess.run(
                            [sys.executable, "-W", "error", "-m", "pytest", "-q"],
                            cwd=dest,
                            env=env,
                            capture_output=True,
                            text=True,
                            timeout=60,
                        )
                        self.assertEqual(full_with_slow.returncode, 0, full_with_slow.stdout + full_with_slow.stderr)
                        self.assertIn(f"{expected_count + 1} passed", full_with_slow.stdout)

                        fast_without_slow = subprocess.run(
                            [sys.executable, "-W", "error", "-m", "pytest", "-m", "not slow", "-q"],
                            cwd=dest,
                            env=env,
                            capture_output=True,
                            text=True,
                            timeout=60,
                        )
                        self.assertEqual(fast_without_slow.returncode, 0, fast_without_slow.stdout + fast_without_slow.stderr)
                        self.assertIn(f"{expected_count} passed, 1 deselected", fast_without_slow.stdout)
                    finally:
                        slow_test.unlink()

                    # 4. --strict-markers rejects unregistered markers.
                    bad_marker = dest / "tests/test_bad_marker_probe.py"
                    bad_marker.write_text(
                        "import pytest\n\n@pytest.mark.unregistered_probe\ndef test_bad():\n    assert True\n",
                        encoding="utf-8",
                    )
                    try:
                        strict = subprocess.run(
                            [sys.executable, "-m", "pytest", "-q"],
                            cwd=dest,
                            env=env,
                            capture_output=True,
                            text=True,
                            timeout=60,
                        )
                        self.assertNotEqual(strict.returncode, 0)
                        self.assertIn("unregistered_probe", strict.stdout + strict.stderr)
                    finally:
                        bad_marker.unlink()


class StarterMaintenanceEvidenceAndProviderTests(unittest.TestCase):
    def test_docs_and_node_lockfiles_match_recorded_katex_and_zero_dep_state(self) -> None:
        docs_pkg = json.loads((ROOT / "templates/docs/package.json").read_text(encoding="utf-8"))
        docs_lock = json.loads((ROOT / "templates/docs/package-lock.json").read_text(encoding="utf-8"))
        self.assertEqual(docs_pkg["devDependencies"]["markdownlint-cli2"], "0.24.2")
        self.assertEqual(docs_pkg["overrides"]["micromark-extension-math"]["katex"], "0.19.1")
        self.assertEqual(docs_lock["packages"]["node_modules/katex"]["version"], "0.19.1")
        self.assertEqual(docs_lock["packages"]["node_modules/micromark-extension-math"]["version"], "3.1.0")
        self.assertEqual(
            docs_lock["packages"]["node_modules/micromark-extension-math"]["dependencies"]["katex"],
            "^0.16.0",
        )

        node_lock = json.loads((ROOT / "templates/node/package-lock.json").read_text(encoding="utf-8"))
        self.assertEqual(list(node_lock["packages"].keys()), [""])

    def test_catalog_and_renovate_have_no_competing_dependabot_and_keep_templates_in_scope(self) -> None:
        catalog = json.loads((ROOT / "templates/catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(len(catalog["templates"]), 7)
        for entry in catalog["templates"]:
            template_dir = ROOT / entry["path"]
            self.assertTrue(template_dir.is_dir(), entry["path"])
            self.assertFalse((template_dir / ".github/dependabot.yml").exists())
            self.assertTrue((template_dir / "renovate.json").is_file())

        renovate_cfg = json.loads((ROOT / "renovate.json").read_text(encoding="utf-8"))
        ignore_paths = renovate_cfg.get("pip_requirements", {}).get("ignorePaths", [])
        self.assertFalse(any("templates" in pattern for pattern in ignore_paths))

    def test_maintenance_track_records_honest_status_and_evidence(self) -> None:
        metadata = json.loads((TRACK_DIR / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["track_id"], "template_maintenance_20261213")
        self.assertEqual(metadata["status"], "in_progress")
        self.assertIs(metadata["f04_live_consumer_qualified"], False)

        plan_text = (TRACK_DIR / "plan.md").read_text(encoding="utf-8")
        # KaTeX upstream native support and live npm re-audit remain honestly open.
        self.assertIn("- [ ] Receive supported KaTeX-chain remediation and repeat the actual Markdown lint/audit.", plan_text)
        self.assertEqual(len(re.findall(r"(?m)^- \[x\] ", plan_text)), 5)
        self.assertEqual(len(re.findall(r"(?m)^- \[ \] ", plan_text)), 1)

        evidence = (TRACK_DIR / "benchmark-and-audit-20261216.md").read_text(encoding="utf-8")
        for required_marker in (
            "SYSMON_DEFAULT",
            "no-sysmon",
            "testpaths",
            "katex@0.19.1",
            "micromark-extension-math@3.1.0",
            "F04 live-consumer qualification",
            "Issue `#115`",
        ):
            self.assertIn(required_marker, evidence)


if __name__ == "__main__":
    unittest.main()
