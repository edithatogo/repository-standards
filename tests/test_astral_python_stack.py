"""Unit tests for the Astral Python stack standard, workflows, templates, and migrator."""

from __future__ import annotations

import importlib.util
import json
import tempfile
import tomllib
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _load_migrate_repo():
    spec = importlib.util.spec_from_file_location(
        "migrate_astral_stack",
        ROOT / "scripts/py_astral/migrate_astral_stack.py",
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.migrate_repo


migrate_repo = _load_migrate_repo()


class AstralPythonStackTests(unittest.TestCase):
    def test_reusable_astral_ci_and_publish_workflows_are_pinned_and_safe(self) -> None:
        for rel in (
            ".github/workflows/reusable-python-astral-ci.yml",
            ".github/workflows/python-ci.yml",
            ".github/workflows/data-ci.yml",
            ".github/workflows/reusable-publish-artifact.yml",
        ):
            doc = yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))
            self.assertIn("concurrency", doc, rel)
            for job in doc["jobs"].values():
                for step in job.get("steps", []):
                    uses = str(step.get("uses", ""))
                    if uses and not uses.startswith("./"):
                        self.assertRegex(uses, r"@[0-9a-f]{40}$", f"{rel}: {uses}")
                    run = str(step.get("run", ""))
                    self.assertNotIn("${{ inputs.", run, rel)

        pub = (ROOT / ".github/workflows/reusable-publish-artifact.yml").read_text(encoding="utf-8")
        self.assertIn("astral-sh/attest-action@feb3cb0c981e24ce823147a4d0027be06c8276d5", pub)
        self.assertIn("uv build", pub)

        ci = (ROOT / ".github/workflows/reusable-python-astral-ci.yml").read_text(encoding="utf-8")
        self.assertIn("astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951", ci)
        self.assertIn("astral-sh/ruff-action@278981a28ce3188b1e39527901f38254bf3aac89", ci)
        self.assertIn("uv run ty check", ci)

    def test_templates_include_astral_config_pre_commit_and_vscode(self) -> None:
        for profile in ("python", "data"):
            base = ROOT / "templates" / profile
            pyproject = tomllib.loads((base / "pyproject.toml").read_text(encoding="utf-8"))
            self.assertIn("dependency-groups", pyproject)
            self.assertIn("ruff", pyproject["tool"])
            self.assertIn("ty", pyproject["tool"])

            pc = (base / ".pre-commit-config.yaml").read_text(encoding="utf-8")
            self.assertIn("astral-sh/ruff-pre-commit", pc)
            self.assertIn("astral-sh/uv-pre-commit", pc)

            ext = json.loads((base / ".vscode/extensions.json").read_text(encoding="utf-8"))
            self.assertIn("charliermarsh.ruff", ext["recommendations"])
            self.assertIn("astral-sh.ty", ext["recommendations"])

    def test_migrator_skips_non_python_and_dry_run_does_not_mutate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            res = migrate_repo(repo, apply=False)
            self.assertFalse(res["is_python"])

            pyproject = repo / "pyproject.toml"
            original = '[project]\nname = "demo"\n\n[tool.black]\nline-length = 88\n'
            pyproject.write_text(original, encoding="utf-8")
            res2 = migrate_repo(repo, apply=False)
            self.assertTrue(res2["is_python"])
            self.assertIn("pyproject.toml", res2["changed_files"])
            self.assertEqual(pyproject.read_text(encoding="utf-8"), original)

    def test_migrator_replaces_legacy_configs_hooks_and_merges_vscode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "pyproject.toml").write_text(
                '[project]\nname = "demo"\n\n'
                '[project.optional-dependencies]\n'
                'dev = [\n'
                '  "black>=24",\n'
                '  "flake8>=7",\n'
                '  "mypy>=1.14",\n'
                '  "pytest>=9.0",\n'
                ']\n\n'
                '[tool.black]\nline-length = 88\n\n'
                '[tool.mypy]\npython_version = "3.14"\n\n'
                '[[tool.mypy.overrides]]\nmodule = "tests.*"\nignore_missing_imports = true\n',
                encoding="utf-8",
            )
            (repo / ".flake8").write_text("[flake8]\nmax-line-length = 88\nignore = E203\n", encoding="utf-8")
            (repo / ".pre-commit-config.yaml").write_text(
                "repos:\n"
                "- repo: https://github.com/gitleaks/gitleaks\n"
                "  rev: deadbeef\n"
                "  hooks:\n"
                "  - id: gitleaks\n"
                "- repo: https://github.com/psf/black\n"
                "  rev: 24.10.0\n"
                "  hooks:\n"
                "  - id: black\n",
                encoding="utf-8",
            )
            (repo / ".vscode").mkdir()
            (repo / ".vscode/extensions.json").write_text(
                json.dumps({"recommendations": ["ms-python.python"]}),
                encoding="utf-8",
            )

            res = migrate_repo(repo, apply=True, add_workflow=True, standards_ref="a" * 40)
            self.assertIn(".flake8", res["removed_files"])
            self.assertFalse((repo / ".flake8").exists())

            new_toml = (repo / "pyproject.toml").read_text(encoding="utf-8")
            self.assertIn("[dependency-groups]", new_toml)
            self.assertIn("[tool.ruff]", new_toml)
            self.assertIn("line-length = 88", new_toml)
            self.assertIn("[tool.ty.environment]", new_toml)
            self.assertNotIn("[tool.black]", new_toml)
            self.assertNotIn("[tool.mypy]", new_toml)
            self.assertNotIn("[[tool.mypy.overrides]]", new_toml)
            self.assertNotIn('"black>=24"', new_toml)
            self.assertIn('"pytest>=9.0"', new_toml)

            pc = (repo / ".pre-commit-config.yaml").read_text(encoding="utf-8")
            self.assertIn("gitleaks", pc)
            self.assertNotIn("psf/black", pc)
            self.assertIn("astral-sh/ruff-pre-commit", pc)
            self.assertIn("astral-sh/uv-pre-commit", pc)

            ext = json.loads((repo / ".vscode/extensions.json").read_text(encoding="utf-8"))
            self.assertEqual(
                ext["recommendations"],
                ["ms-python.python", "charliermarsh.ruff", "astral-sh.ty"],
            )

            # Second run should make no further config edits
            res2 = migrate_repo(repo, apply=True, add_workflow=True, standards_ref="a" * 40)
            self.assertEqual(res2["changed_files"], [])
            self.assertEqual(res2["removed_files"], [])


if __name__ == "__main__":
    unittest.main()
