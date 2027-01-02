"""Unit tests for scripts/typing/migrate_ty.py and reusable-ty-check.yml."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from py_typing.migrate_ty import migrate_repo  # noqa: E402


class MigrateTyTests(unittest.TestCase):
    def test_reusable_ty_workflow_hygiene(self) -> None:
        doc = yaml.safe_load((ROOT / ".github/workflows/reusable-ty-check.yml").read_text(encoding="utf-8"))
        self.assertEqual(doc["permissions"], {"contents": "read"})
        job = doc["jobs"]["ty-check"]
        self.assertEqual(job["timeout-minutes"], 10)
        for step in job["steps"]:
            if "uses" in step:
                self.assertRegex(step["uses"], r"@[0-9a-f]{40}$")
            if "run" in step:
                self.assertNotIn("${{ inputs.", step["run"])
        install_run = next(s["run"] for s in job["steps"] if s.get("name") == "Install verified ty binary")
        self.assertIn("de0fbbcdecc1de7c6afc6f27719e342786113836ee1dc493c998b5a311e95e2e", install_run)

    def test_dry_run_does_not_mutate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            pyproject = repo / "pyproject.toml"
            original = '[project]\nname = "demo"\n\n[tool.mypy]\npython_version = "3.14"\n'
            pyproject.write_text(original, encoding="utf-8")

            res = migrate_repo(repo, apply=False)
            self.assertIn("pyproject.toml", res["changed_files"])
            self.assertEqual(pyproject.read_text(encoding="utf-8"), original)

    def test_apply_migrates_mypy_pyright_and_workflows_idempotently(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "pyproject.toml").write_text(
                '[project]\nname = "demo"\n\n'
                '[project.optional-dependencies]\n'
                'dev = [\n'
                '  "mypy>=1.0",\n'
                '  "pytest>=9.0",\n'
                ']\n\n'
                '[tool.mypy]\npython_version = "3.14"\n\n'
                '[tool.pyright]\nexclude = ["build"]\n',
                encoding="utf-8",
            )
            (repo / "pyrightconfig.json").write_text(
                '{"pythonVersion": "3.14", "include": ["src"]}\n',
                encoding="utf-8",
            )
            wf_dir = repo / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "quality.yml").write_text(
                "name: Quality\n"
                "jobs:\n"
                "  q:\n"
                "    uses: edithatogo/repository-standards/.github/workflows/python-quality.yml@deadbeef\n"
                "    with:\n"
                "      type-checker: mypy\n",
                encoding="utf-8",
            )

            res1 = migrate_repo(repo, apply=True, add_workflow=True, standards_ref="a" * 40)
            self.assertIn("pyproject.toml", res1["changed_files"])
            self.assertIn(".github/workflows/quality.yml", res1["changed_files"])
            self.assertIn("pyrightconfig.json", res1["removed_files"])
            self.assertFalse((repo / "pyrightconfig.json").exists())

            new_toml = (repo / "pyproject.toml").read_text(encoding="utf-8")
            self.assertIn("[tool.ty.environment]", new_toml)
            self.assertIn('python-version = "3.14"', new_toml)
            self.assertIn("[tool.ty.src]", new_toml)
            self.assertNotIn("[tool.mypy]", new_toml)
            self.assertNotIn("[tool.pyright]", new_toml)
            self.assertNotIn('"mypy>=1.0"', new_toml)
            self.assertIn('"pytest>=9.0"', new_toml)

            new_wf = (wf_dir / "quality.yml").read_text(encoding="utf-8")
            self.assertIn("type-checker: ty", new_wf)
            self.assertNotIn("type-checker: mypy", new_wf)

            # Second run should be a no-op
            res2 = migrate_repo(repo, apply=True, add_workflow=True, standards_ref="a" * 40)
            self.assertEqual(res2["changed_files"], [])
            self.assertEqual(res2["removed_files"], [])

    def test_apply_strips_mypy_array_of_tables_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "pyproject.toml").write_text(
                '[project]\nname = "demo"\n\n'
                '[tool.mypy]\npython_version = "3.14"\nplugins = ["pydantic.mypy"]\n\n'
                '[[tool.mypy.overrides]]\nmodule = "tests.*"\nignore_missing_imports = true\n\n'
                '[tool.ruff]\nline-length = 100\n',
                encoding="utf-8",
            )

            res = migrate_repo(repo, apply=True)
            self.assertIn("pyproject.toml", res["changed_files"])
            new_toml = (repo / "pyproject.toml").read_text(encoding="utf-8")
            self.assertNotIn("[tool.mypy]", new_toml)
            self.assertNotIn("[[tool.mypy.overrides]]", new_toml)
            self.assertNotIn("ignore_missing_imports", new_toml)
            self.assertIn("[tool.ruff]", new_toml)
            self.assertIn("line-length = 100", new_toml)
            self.assertIn("[tool.ty.environment]", new_toml)
            self.assertIn('python-version = "3.14"', new_toml)


if __name__ == "__main__":
    unittest.main()
