"""Offline tests for the hybrid dynamic versioning standard."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from estate.enforce_version_rulesets import (  # noqa: E402
    build_squash_merge_payload,
    build_version_ruleset_payload,
    has_baseline_semver_tag,
)
from versioning.detect_breaking_api import (  # noqa: E402
    detect_json_schema_breaking_changes,
    detect_python_breaking_changes,
    validate_conventional_title,
)
from versioning.migrate_dynamic_versioning import (  # noqa: E402
    audit_repo,
    detect_ecosystem,
    migrate_init_version,
    migrate_pyproject_dynamic,
    run_agentic_fallback,
)
from versioning.validate_changelog import verify_changelog_grounding  # noqa: E402


class DynamicVersioningTests(unittest.TestCase):
    def test_conventional_title_validation(self) -> None:
        for title in (
            "feat: add parser",
            "fix(cli): handle empty input",
            "feat(api)!: drop v1 endpoint",
            "chore: bump deps",
            "revert(core): rollback change",
        ):
            res = validate_conventional_title(title)
            self.assertTrue(res["valid"], title)
        self.assertTrue(validate_conventional_title("feat(api)!: drop v1")["breaking"])
        for bad in ("Update README", "feature: nope", "fix: ", ""):
            self.assertFalse(validate_conventional_title(bad)["valid"], bad)

    def test_python_ast_breaking_detection(self) -> None:
        old = (
            "def _private(x): return x\n"
            "def compute(a, b=1): return a + b\n"
            "class Client:\n"
            "    def run(self, flag): pass\n"
            "def cli(parser):\n"
            "    parser.add_argument('--old-flag')\n"
        )
        new = (
            "def compute(a): return a\n"
            "class Client:\n"
            "    pass\n"
            "def cli(parser):\n"
            "    parser.add_argument('--new-flag')\n"
        )
        findings = detect_python_breaking_changes(old, new, "pkg/mod.py")
        joined = "\n".join(findings)
        self.assertNotIn("_private", joined)
        self.assertIn("removed parameter(s) ['b'] from `compute`", joined)
        self.assertIn("removed public method `Client.run`", joined)
        self.assertIn("removed CLI flag `--old-flag`", joined)

    def test_json_schema_breaking_detection(self) -> None:
        old = json.dumps({"properties": {"a": {}, "b": {}}, "required": ["a"]})
        new = json.dumps({"properties": {"a": {}, "c": {}}, "required": ["a", "c"]})
        findings = detect_json_schema_breaking_changes(old, new, "s.schema.json")
        self.assertIn("s.schema.json: removed schema property `b`", findings)
        self.assertIn("s.schema.json: added required schema field `c`", findings)

    def test_migrate_pyproject_hatch_and_setuptools(self) -> None:
        hatch = (
            '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n\n'
            '[project]\nname = "demo"\nversion = "1.2.3"\n'
        )
        out, backend, changed = migrate_pyproject_dynamic(hatch)
        self.assertTrue(changed)
        self.assertEqual(backend, "hatch-vcs")
        self.assertNotIn('version = "1.2.3"', out)
        self.assertIn('dynamic = ["version"]', out)
        self.assertIn('"hatch-vcs"', out)
        self.assertIn("[tool.hatch.version]", out)

        st = (
            '[build-system]\nrequires = ["setuptools>=68"]\n'
            'build-backend = "setuptools.build_meta"\n\n'
            '[project]\nname = "demo2"\nversion = "0.4.0"\n'
        )
        out2, backend2, changed2 = migrate_pyproject_dynamic(st)
        self.assertTrue(changed2)
        self.assertEqual(backend2, "setuptools-scm")
        self.assertIn('"setuptools-scm"', out2)
        self.assertIn("[tool.setuptools_scm]", out2)

    def test_migrate_init_version_and_legacy_fallback(self) -> None:
        src = '"""pkg"""\n__version__ = "1.0.0"\n'
        updated, changed = migrate_init_version(src, "demo")
        self.assertTrue(changed)
        self.assertIn('__version__ = _pkg_version("demo")', updated)

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "setup.py").write_text("from setuptools import setup\nsetup()\n")
            self.assertEqual(detect_ecosystem(repo), "python")
            audit = audit_repo(repo)
            self.assertTrue(audit["needs_agent_fallback"])
            self.assertIn("legacy setup.py present", audit["fallback_reasons"])

            mock_runner = MagicMock(
                return_value=subprocess.CompletedProcess(args=[], returncode=0)
            )
            rc = run_agentic_fallback(
                repo,
                ROOT / "configs/mini-swe-agent/migrate-vcs-version.yaml",
                "http://127.0.0.1:8080/v1",
                runner=mock_runner,
            )
            self.assertEqual(rc, 0)
            called_cmd = mock_runner.call_args.args[0]
            self.assertIn("openai/qwen3.5-9b-mtp", called_cmd)
            called_env = mock_runner.call_args.kwargs["env"]
            self.assertNotIn("GITHUB_TOKEN", called_env)
            self.assertNotIn("OPENAI_API_KEY", called_env)

    def test_changelog_anti_hallucination(self) -> None:
        valid_shas = {"a1b2c3d4e5f6789012345678901234567890abcd"}
        corpus = "feat(cli): add detect_breaking_api in scripts/versioning/detect_breaking_api.py"
        good = "Added `detect_breaking_api` in commit a1b2c3d."
        ok, issues = verify_changelog_grounding(good, valid_shas, corpus)
        self.assertTrue(ok, issues)

        bad = "Fixed `phantom_helper` in commit deadbeef1234."
        ok2, issues2 = verify_changelog_grounding(bad, valid_shas, corpus)
        self.assertFalse(ok2)
        self.assertEqual(len(issues2), 2)

    def test_rulesets_payloads_and_semver_tags(self) -> None:
        self.assertEqual(build_squash_merge_payload()["squash_merge_commit_title"], "PR_TITLE")
        rs = build_version_ruleset_payload("Deterministic PR Version Gate")
        self.assertEqual(rs["conditions"]["ref_name"]["include"], ["~DEFAULT_BRANCH"])
        self.assertTrue(has_baseline_semver_tag(["v0.1.0"]))
        self.assertFalse(has_baseline_semver_tag(["latest", "nightly"]))

    def test_configs_and_workflows_hygiene(self) -> None:
        expected_tiers = {
            "version-pr-triage.yaml": ("openai/qwen3.5-4b-mtp", 12),
            "changelog-polish.yaml": ("openai/qwen3.5-4b-mtp", 12),
            "migrate-vcs-version.yaml": ("openai/qwen3.5-9b-mtp", 6),
        }
        for fname, (model, limit) in expected_tiers.items():
            doc = yaml.safe_load((ROOT / "configs/mini-swe-agent" / fname).read_text())
            self.assertEqual(doc["model"]["model_name"], model)
            self.assertEqual(doc["model"]["cost_tracking"], "ignore_errors")
            self.assertEqual(doc["agent"]["step_limit"], limit)
            self.assertEqual(doc["environment"]["environment_class"], "local")

        for wf in ("reusable-pr-version-gate.yml", "reusable-dynamic-release.yml"):
            raw = (ROOT / ".github/workflows" / wf).read_text()
            doc = yaml.safe_load(raw)
            self.assertEqual(doc["permissions"], {})
            self.assertIn("concurrency", doc)
            for job in doc["jobs"].values():
                for step in job["steps"]:
                    run_text = str(step.get("run", ""))
                    self.assertNotIn("${{ inputs.", run_text)
                    self.assertNotIn("${{ github.event.", run_text)


if __name__ == "__main__":
    unittest.main()
