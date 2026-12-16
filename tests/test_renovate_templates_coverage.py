"""Verify Renovate template customManagers and templates/** packageRules."""

from __future__ import annotations

import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
RENOVATE_CONFIG = ROOT / "renovate.json"
TYPST_CI = ROOT / "templates/typst/.github/workflows/ci.yml"
LATEX_CI = ROOT / "templates/latex/.github/workflows/ci.yml"

VALID_TEMPLATE_MANAGERS = frozenset(
    {
        "cargo",
        "custom.regex",
        "npm",
        "pep621",
        "pip_requirements",
    }
)


def _compile_renovate_regex(pattern: str) -> re.Pattern[str]:
    """Translate Renovate/RE2 named groups (?<name>...) to Python (?P<name>...)."""
    python_pattern = re.sub(r"\(\?<([A-Za-z_][A-Za-z0-9_]*)>", r"(?P<\1>", pattern)
    return re.compile(python_pattern)


def _matches_manager_file_patterns(patterns: list[str], rel_path: str) -> bool:
    for raw in patterns:
        if not (raw.startswith("/") and raw.endswith("/") and len(raw) >= 2):
            raise AssertionError(f"Expected /regex/ managerFilePattern, got {raw!r}")
        if re.search(raw[1:-1], rel_path):
            return True
    return False


class RenovateTemplatesCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = json.loads(RENOVATE_CONFIG.read_text(encoding="utf-8"))

    def test_preserves_existing_custom_managers_and_github_actions_grouping(self) -> None:
        self.assertIn("github>edithatogo/renovate-config", self.config.get("extends", []))

        custom_managers = self.config.get("customManagers", [])
        self.assertIsInstance(custom_managers, list)
        dep_templates = {m.get("depNameTemplate") for m in custom_managers}
        self.assertIn("gemini-cli-extensions/conductor", dep_templates)
        self.assertIn("npm", dep_templates)

        rules = self.config.get("packageRules", [])
        ga_rules = [
            rule
            for rule in rules
            if rule.get("matchManagers") == ["github-actions"]
            and rule.get("groupName") == "github-actions"
        ]
        self.assertEqual(len(ga_rules), 1)
        self.assertTrue(ga_rules[0].get("enabled", True))
        self.assertNotIn("automerge", ga_rules[0])
        self.assertNotIn("platformAutomerge", ga_rules[0])

    def test_custom_managers_match_live_typst_and_latex_workflows(self) -> None:
        custom_managers = self.config.get("customManagers", [])
        typst_bytes = TYPST_CI.read_text(encoding="utf-8")
        latex_bytes = LATEX_CI.read_text(encoding="utf-8")

        typst_managers = [
            m for m in custom_managers if m.get("depNameTemplate") == "typst/typst"
        ]
        self.assertEqual(len(typst_managers), 1)
        typst_mgr = typst_managers[0]
        self.assertEqual(typst_mgr.get("customType"), "regex")
        self.assertEqual(typst_mgr.get("datasourceTemplate"), "github-releases")
        self.assertEqual(
            typst_mgr.get("extractVersionTemplate"),
            r"^v(?<version>\d+\.\d+\.\d+)$",
        )
        self.assertTrue(
            _matches_manager_file_patterns(
                typst_mgr["managerFilePatterns"],
                "templates/typst/.github/workflows/ci.yml",
            )
        )
        self.assertFalse(
            _matches_manager_file_patterns(
                typst_mgr["managerFilePatterns"],
                "templates/latex/.github/workflows/ci.yml",
            )
        )
        typst_matches = [
            match
            for pattern in typst_mgr["matchStrings"]
            for match in _compile_renovate_regex(pattern).finditer(typst_bytes)
        ]
        self.assertEqual(len(typst_matches), 1)
        self.assertEqual(typst_matches[0].group("currentValue"), "0.15.1")
        typst_extract = _compile_renovate_regex(typst_mgr["extractVersionTemplate"])
        self.assertEqual(typst_extract.match("v0.15.1").group("version"), "0.15.1")
        self.assertIsNone(typst_extract.match("v0.15.1-rc.1"))

        typstyle_managers = [
            m
            for m in custom_managers
            if m.get("depNameTemplate") == "typstyle-rs/typstyle"
        ]
        self.assertEqual(len(typstyle_managers), 1)
        typstyle_mgr = typstyle_managers[0]
        self.assertEqual(typstyle_mgr.get("customType"), "regex")
        self.assertEqual(typstyle_mgr.get("datasourceTemplate"), "github-releases")
        self.assertEqual(
            typstyle_mgr.get("extractVersionTemplate"),
            r"^v(?<version>\d+\.\d+\.\d+)$",
        )
        self.assertTrue(
            _matches_manager_file_patterns(
                typstyle_mgr["managerFilePatterns"],
                "templates/typst/.github/workflows/ci.yml",
            )
        )
        self.assertFalse(
            _matches_manager_file_patterns(
                typstyle_mgr["managerFilePatterns"],
                "templates/latex/.github/workflows/ci.yml",
            )
        )
        typstyle_matches = [
            match
            for pattern in typstyle_mgr["matchStrings"]
            for match in _compile_renovate_regex(pattern).finditer(typst_bytes)
        ]
        self.assertEqual(len(typstyle_matches), 1)
        self.assertEqual(typstyle_matches[0].group("currentValue"), "0.15.4")
        typstyle_extract = _compile_renovate_regex(
            typstyle_mgr["extractVersionTemplate"]
        )
        self.assertEqual(typstyle_extract.match("v0.15.4").group("version"), "0.15.4")
        self.assertIsNone(typstyle_extract.match("v0.15.4-rc.1"))

        latex_managers = [
            m for m in custom_managers if m.get("datasourceTemplate") == "docker"
        ]
        self.assertEqual(len(latex_managers), 1)
        latex_mgr = latex_managers[0]
        self.assertEqual(latex_mgr.get("customType"), "regex")
        self.assertEqual(latex_mgr.get("currentValueTemplate"), "latest")
        self.assertTrue(
            _matches_manager_file_patterns(
                latex_mgr["managerFilePatterns"],
                "templates/latex/.github/workflows/ci.yml",
            )
        )
        self.assertFalse(
            _matches_manager_file_patterns(
                latex_mgr["managerFilePatterns"],
                "templates/typst/.github/workflows/ci.yml",
            )
        )
        latex_matches = [
            match
            for pattern in latex_mgr["matchStrings"]
            for match in _compile_renovate_regex(pattern).finditer(latex_bytes)
        ]
        self.assertEqual(len(latex_matches), 1)
        self.assertEqual(
            latex_matches[0].group("depName"),
            "ghcr.io/xu-cheng/texlive-debian",
        )
        self.assertRegex(
            latex_matches[0].group("currentDigest"),
            r"^sha256:[0-9a-f]{64}$",
        )
        self.assertEqual(
            latex_matches[0].group("currentDigest"),
            "sha256:78ac2204b8df113aca0561e8f173ad5b89ee51e90795173d2fe9bcf0fbce162e",
        )

    def test_templates_package_rules_enforce_automerge_holds_and_never_split_actions(
        self,
    ) -> None:
        rules = self.config.get("packageRules", [])
        template_rules = [
            rule
            for rule in rules
            if any(
                isinstance(pattern, str) and pattern.startswith("templates/")
                for pattern in rule.get("matchFileNames", [])
            )
        ]
        self.assertGreaterEqual(len(template_rules), 5)

        for rule in template_rules:
            with self.subTest(description=rule.get("description")):
                self.assertIs(rule.get("automerge"), False)
                self.assertIs(rule.get("platformAutomerge"), False)
                self.assertTrue(rule.get("enabled", True))
                managers = rule.get("matchManagers")
                self.assertIsInstance(managers, list)
                self.assertTrue(managers, "templates/** rule must scope matchManagers")
                self.assertNotIn(
                    "github-actions",
                    managers,
                    "templates/** rules must never override atomic github-actions grouping",
                )
                for manager in managers:
                    self.assertIn(manager, VALID_TEMPLATE_MANAGERS)

        by_group = {
            rule["groupName"]: rule for rule in template_rules if "groupName" in rule
        }
        self.assertEqual(
            set(by_group.keys()),
            {
                "templates-typst-latex",
                "templates-python-data",
                "templates-node-docs",
                "templates-rust",
            },
        )

        typst_latex = by_group["templates-typst-latex"]
        self.assertEqual(typst_latex["matchManagers"], ["custom.regex"])
        self.assertEqual(
            typst_latex["matchFileNames"],
            ["templates/typst/**", "templates/latex/**"],
        )
        typst_latex_notes = " ".join(typst_latex.get("prBodyNotes", []))
        self.assertIn("TYPST_SHA256", typst_latex_notes)
        self.assertIn("TYPSTYLE_SHA256", typst_latex_notes)
        self.assertIn("template-catalog.yml", typst_latex_notes)

        py_data = by_group["templates-python-data"]
        self.assertEqual(py_data["matchManagers"], ["pep621", "pip_requirements"])
        self.assertEqual(
            py_data["matchFileNames"],
            ["templates/python/**", "templates/data/**"],
        )

        node_docs = by_group["templates-node-docs"]
        self.assertEqual(node_docs["matchManagers"], ["npm"])
        self.assertEqual(
            node_docs["matchFileNames"],
            ["templates/node/**", "templates/docs/**"],
        )

        rust_rule = by_group["templates-rust"]
        self.assertEqual(rust_rule["matchManagers"], ["cargo"])
        self.assertEqual(rust_rule["matchFileNames"], ["templates/rust/**"])

        katex_note_rules = [
            rule
            for rule in template_rules
            if rule.get("matchFileNames") == ["templates/docs/package.json"]
            and "micromark-extension-math" in rule.get("matchPackageNames", [])
        ]
        self.assertEqual(len(katex_note_rules), 1)
        katex_notes = " ".join(katex_note_rules[0].get("prBodyNotes", []))
        self.assertIn("katex >= 0.18.2", katex_notes)
        self.assertIn("PR #508", katex_notes)


if __name__ == "__main__":
    unittest.main()
