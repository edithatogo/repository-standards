"""Unit tests for the estate dependency advisory analyzer and cross-OS/arch matrix workflow."""

from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _load_analyzer():
    spec = importlib.util.spec_from_file_location(
        "analyze_dependency_graph",
        ROOT / "scripts/estate/analyze_dependency_graph.py",
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ADVISOR = _load_analyzer()


class EstateDependencyAdvisorTests(unittest.TestCase):
    def test_standards_registry_declares_astral_and_python_policy(self) -> None:
        standards = json.loads((ROOT / "registry/toolchain-standards.json").read_text(encoding="utf-8"))
        py = standards["standards"]["ecosystems"]["python"]
        self.assertEqual(py["env_lock"], "uv")
        self.assertEqual(py["lint_format"], "ruff")
        self.assertEqual(py["type_check"], "ty")
        self.assertEqual(py["mutation"], "pytest-gremlins")
        self.assertIn("polars", py["data_plane"])
        self.assertIn("pyarrow", py["data_plane"])
        self.assertIn("duckdb", py["data_plane"])
        self.assertIn("mypy", py["retired"])
        self.assertIn("tox", py["retired"])
        self.assertIn("nox", py["retired"])

    def test_analyzer_detects_retired_unpinned_gaps_and_builds_waves(self) -> None:
        standards = json.loads((ROOT / "registry/toolchain-standards.json").read_text(encoding="utf-8"))
        graph = {
            "generated_on": "2027-01-02",
            "owner": "edithatogo",
            "repositories": [
                {"repository": "edithatogo/a", "status": "observed", "ecosystems": ["python"]},
                {"repository": "edithatogo/b", "status": "observed", "ecosystems": ["python"]},
                {"repository": "edithatogo/c", "status": "observed", "ecosystems": ["python"]},
            ],
            "unannotated_drift": [
                {"repository": "edithatogo/a", "issue": "dual_updater", "detail": "both"}
            ],
            "third_party_version_variations": [
                {
                    "package_manager": "PIP",
                    "package_name": "mypy",
                    "versions": {"1.14": ["edithatogo/a"], "2.0": ["edithatogo/b"]},
                },
                {
                    "package_manager": "PIP",
                    "package_name": "pandas",
                    "versions": {"3.0": ["edithatogo/b"]},
                },
                {
                    "package_manager": "PIP",
                    "package_name": "httpx",
                    "versions": {"0.28": ["edithatogo/a"]},
                },
                {
                    "package_manager": "PIP",
                    "package_name": "pydantic",
                    "versions": {"2.14": ["edithatogo/c"]},
                },
                {
                    "package_manager": "PIP",
                    "package_name": "pytest",
                    "versions": {"9.2": ["edithatogo/a", "edithatogo/b"]},
                },
                {
                    "package_manager": "ACTIONS",
                    "package_name": "pypa/gh-action-pypi-publish",
                    "versions": {
                        "release/v1": ["edithatogo/a"],
                        "7245906fb61fa33a13554f9d5fb856fe61758086": ["edithatogo/c"],
                    },
                },
            ],
        }
        res = ADVISOR.analyze_graph(graph, standards, batch_size=2)
        self.assertEqual(res["summary"]["retired_packages_active"], 1)
        self.assertEqual(res["summary"]["unpinned_action_refs"], 1)
        self.assertEqual(res["summary"]["data_plane_gaps"], 1)
        self.assertEqual(res["summary"]["httpx_without_respx"], 1)
        self.assertEqual(res["summary"]["pydantic_without_polyfactory"], 1)
        self.assertEqual(res["waves"][0][0], "edithatogo/a")
        self.assertEqual(len(res["waves"][0]), 2)
        md = ADVISOR.render_markdown(res)
        self.assertIn("Estate Dependency Advisory", md)
        self.assertIn("mypy", md)

    def test_reusable_python_matrix_workflow_hygiene_and_targets(self) -> None:
        raw = (ROOT / ".github/workflows/reusable-python-matrix.yml").read_text(encoding="utf-8")
        doc = yaml.safe_load(raw)
        self.assertEqual(doc["permissions"], {})
        self.assertIn("concurrency", doc)
        for job in doc["jobs"].values():
            for step in job.get("steps", []):
                uses = str(step.get("uses", ""))
                if uses and not uses.startswith("./"):
                    self.assertRegex(uses, r"@[0-9a-f]{40}$", uses)
                self.assertNotIn("${{ inputs.", str(step.get("run", "")))
        for target in (
            "ubuntu-24.04",
            "ubuntu-24.04-arm",
            "macos-15",
            "windows-2025",
            "windows-11-arm",
            "linux/riscv64",
            "docker/setup-qemu-action@99012661954931238ded8c8b007157a8430204e1",
        ):
            self.assertIn(target, raw)


if __name__ == "__main__":
    unittest.main()
