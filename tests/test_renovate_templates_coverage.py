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

SEMVER_RE = r"^\d+\.\d+\.\d+$"
SHA256_DIGEST_RE = r"^sha256:[0-9a-f]{64}$"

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


def _find_matches(manager: dict[str, object], content: str) -> list[re.Match[str]]:
    match_strings = manager["matchStrings"]
    if not isinstance(match_strings, list):
        raise AssertionError(f"Expected list matchStrings, got {match_strings!r}")
    return [
        match
        for pattern in match_strings
        for match in _compile_renovate_regex(pattern).finditer(content)
    ]


class RenovateTemplatesCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = json.loads(RENOVATE_CONFIG.read_text(encoding="utf-8"))

    def _get_custom_manager(self, *, dep_name: str | None = None, datasource: str | None = None) -> dict[str, object]:
        matches = [
            manager
            for manager in self.config.get("customManagers", [])
            if (dep_name is None or manager.get("depNameTemplate") == dep_name)
            and (datasource is None or manager.get("datasourceTemplate") == datasource)
        ]
        self.assertEqual(len(matches), 1)
        return matches[0]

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
        typst_bytes = TYPST_CI.read_text(encoding="utf-8")
        latex_bytes = LATEX_CI.read_text(encoding="utf-8")

        for repo in ("typst/typst", "typstyle-rs/typstyle"):
            with self.subTest(repo=repo):
                mgr = self._get_custom_manager(dep_name=repo)
                self.assertEqual(mgr.get("customType"), "regex")
                self.assertEqual(mgr.get("datasourceTemplate"), "github-releases")
                self.assertEqual(
                    mgr.get("extractVersionTemplate"),
                    r"^v(?<version>\d+\.\d+\.\d+)$",
                )
                self.assertTrue(
                    _matches_manager_file_patterns(
                        mgr["managerFilePatterns"],
                        "templates/typst/.github/workflows/ci.yml",
                    )
                )
                self.assertFalse(
                    _matches_manager_file_patterns(
                        mgr["managerFilePatterns"],
                        "templates/latex/.github/workflows/ci.yml",
                    )
                )
                matches = _find_matches(mgr, typst_bytes)
                self.assertEqual(len(matches), 1)
                current_value = matches[0].group("currentValue")
                self.assertRegex(current_value, SEMVER_RE)
                self.assertIn(
                    f"https://github.com/{repo}/releases/download/v{current_value}/",
                    typst_bytes,
                )
                extract_re = _compile_renovate_regex(mgr["extractVersionTemplate"])
                extracted = extract_re.match(f"v{current_value}")
                self.assertIsNotNone(extracted)
                self.assertEqual(extracted.group("version"), current_value)
                self.assertIsNone(extract_re.match(f"v{current_value}-rc.1"))

        latex_mgr = self._get_custom_manager(datasource="docker")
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
        latex_matches = _find_matches(latex_mgr, latex_bytes)
        self.assertEqual(len(latex_matches), 1)
        dep_name = latex_matches[0].group("depName")
        current_digest = latex_matches[0].group("currentDigest")
        self.assertEqual(dep_name, "ghcr.io/xu-cheng/texlive-debian")
        self.assertRegex(current_digest, SHA256_DIGEST_RE)
        self.assertIn(f"{dep_name}@{current_digest}", latex_bytes)

    def test_custom_managers_extract_exact_values_from_fixed_fixtures(self) -> None:
        typst_fixture = (
            "curl --fail --location "
            "https://github.com/typst/typst/releases/download/v1.2.3/"
            "typst-x86_64-unknown-linux-musl.tar.xz\n"
            "curl --fail --location "
            "https://github.com/typstyle-rs/typstyle/releases/download/v4.5.6/"
            "typstyle-x86_64-unknown-linux-musl\n"
        )
        typst_mgr = self._get_custom_manager(dep_name="typst/typst")
        typst_matches = _find_matches(typst_mgr, typst_fixture)
        self.assertEqual(len(typst_matches), 1)
        self.assertEqual(typst_matches[0].group("currentValue"), "1.2.3")
        typst_extract = _compile_renovate_regex(typst_mgr["extractVersionTemplate"])
        self.assertEqual(typst_extract.match("v1.2.3").group("version"), "1.2.3")
        self.assertIsNone(typst_extract.match("v1.2.3-rc.1"))

        typstyle_mgr = self._get_custom_manager(dep_name="typstyle-rs/typstyle")
        typstyle_matches = _find_matches(typstyle_mgr, typst_fixture)
        self.assertEqual(len(typstyle_matches), 1)
        self.assertEqual(typstyle_matches[0].group("currentValue"), "4.5.6")
        typstyle_extract = _compile_renovate_regex(
            typstyle_mgr["extractVersionTemplate"]
        )
        self.assertEqual(typstyle_extract.match("v4.5.6").group("version"), "4.5.6")
        self.assertIsNone(typstyle_extract.match("v4.5.6-beta.1"))

        synthetic_digest = "sha256:" + "a" * 64
        latex_fixture = (
            "        with:\n"
            f"          docker_image: ghcr.io/xu-cheng/texlive-debian@{synthetic_digest}\n"
            "          os: debian\n"
        )
        latex_mgr = self._get_custom_manager(datasource="docker")
        latex_matches = _find_matches(latex_mgr, latex_fixture)
        self.assertEqual(len(latex_matches), 1)
        self.assertEqual(
            latex_matches[0].group("depName"),
            "ghcr.io/xu-cheng/texlive-debian",
        )
        self.assertEqual(latex_matches[0].group("currentDigest"), synthetic_digest)

        invalid_latex_fixture = (
            "docker_image: ghcr.io/xu-cheng/texlive-debian@sha256:short\n"
            f"docker_image: ghcr.io/other/image@{synthetic_digest}\n"
        )
        self.assertEqual(_find_matches(latex_mgr, invalid_latex_fixture), [])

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

    def test_maven_host_rule_and_openrewrite_isolation(self) -> None:
        host_rules = self.config.get("hostRules", [])
        maven_rules = [
            rule
            for rule in host_rules
            if isinstance(rule, dict) and rule.get("matchHost") == "repo.maven.apache.org"
        ]
        self.assertEqual(len(maven_rules), 1)
        self.assertEqual(maven_rules[0].get("concurrentRequestLimit"), 1)
        self.assertEqual(maven_rules[0].get("maxRequestsPerSecond"), 1)

        rules = self.config.get("packageRules", [])
        openrewrite_rules = [
            rule
            for rule in rules
            if rule.get("matchManagers") == ["gradle"]
            and rule.get("matchFileNames") == ["tooling/openrewrite/**"]
        ]
        self.assertEqual(len(openrewrite_rules), 1)
        self.assertEqual(openrewrite_rules[0].get("groupName"), "tooling-openrewrite")
        self.assertIs(openrewrite_rules[0].get("automerge"), False)
        self.assertIs(openrewrite_rules[0].get("platformAutomerge"), False)


if __name__ == "__main__":
    unittest.main()
