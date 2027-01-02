"""Contract tests for the relaxed estate yamllint + check-jsonschema standard."""

from __future__ import annotations

import json
import pathlib
import re
import unittest

import yaml

REPO = pathlib.Path(__file__).resolve().parent.parent
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


class TestYamlLintStandard(unittest.TestCase):
    def test_yamllint_configs_are_relaxed_and_consistent(self) -> None:
        paths = (
            REPO / ".yamllint.yml",
            REPO / "templates" / "python" / ".yamllint.yml",
            REPO / "templates" / "data" / ".yamllint.yml",
        )
        baseline = paths[0].read_text(encoding="utf-8")
        for path in paths:
            self.assertTrue(path.is_file(), f"Missing {path}")
            self.assertEqual(path.read_text(encoding="utf-8"), baseline)
            cfg = yaml.safe_load(baseline)
            rules = cfg["rules"]
            self.assertEqual(rules["line-length"], "disable")
            self.assertEqual(rules["document-start"], "disable")
            self.assertIs(rules["truthy"]["check-keys"], False)

    def test_pre_commit_templates_pin_yamllint_and_check_jsonschema(self) -> None:
        for rel in (
            ".pre-commit-config.yaml",
            "templates/python/.pre-commit-config.yaml",
            "templates/data/.pre-commit-config.yaml",
        ):
            cfg = yaml.safe_load((REPO / rel).read_text(encoding="utf-8"))
            by_repo = {entry["repo"]: entry for entry in cfg["repos"]}
            for url in (
                "https://github.com/adrienverge/yamllint",
                "https://github.com/python-jsonschema/check-jsonschema",
            ):
                self.assertIn(url, by_repo, f"{rel} missing {url}")
                self.assertRegex(str(by_repo[url]["rev"]), SHA_RE)

    def test_toolchain_standards_registers_yaml_and_schema_lint(self) -> None:
        data = json.loads((REPO / "registry" / "toolchain-standards.json").read_text(encoding="utf-8"))
        universal = data["standards"]["universal"]
        self.assertEqual(universal["yaml_lint"]["canonical"], "yamllint")
        self.assertEqual(universal["yaml_lint"]["config"], ".yamllint.yml")
        self.assertEqual(universal["schema_lint"]["canonical"], "check-jsonschema")

    def test_source_quality_folds_yamllint_into_actionlint_job(self) -> None:
        wf = yaml.safe_load((REPO / ".github" / "workflows" / "source-quality.yml").read_text(encoding="utf-8"))
        steps = wf["jobs"]["actionlint"]["steps"]
        runs = "\n".join(str(step.get("run", "")) for step in steps)
        self.assertIn("yamllint==1.38.0 -c .yamllint.yml .", runs)
