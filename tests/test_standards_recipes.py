"""Offline tests for the declarative standards recipe engine and 8 capability modules."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from standards.audit_ci_hygiene import audit_workflow_file, compute_staggered_cron  # noqa: E402
from standards.check_readme_contract import check_readme_text  # noqa: E402
from standards.check_renovate_and_rights import (  # noqa: E402
    check_renovate_governance,
    check_rights_and_fair2,
)
from standards.check_renovate_and_rights import (  # noqa: E402
    main as check_renovate_and_rights_main,
)
from standards.check_task_runner import check_task_runner, render_starter_justfile  # noqa: E402
from standards.enforce_estate_baseline import (  # noqa: E402
    build_solo_default_branch_ruleset,
    build_solo_repo_settings_payload,
)
from standards.resolve_recipes import (  # noqa: E402
    render_markdown_report,
    resolve_plan,
    run_resolved_checks,
    validate_manifest,
)
from standards.sync_citation_metadata import check_or_sync_metadata  # noqa: E402


class StandardsRecipesTests(unittest.TestCase):
    def _catalog(self) -> dict:
        return json.loads((ROOT / "profiles/standards-recipes.json").read_text(encoding="utf-8"))

    def test_resolve_and_validate_manifest(self) -> None:
        catalog = self._catalog()
        good = {
            "schema_version": 1,
            "standards_ref": "a" * 40,
            "profile": "python-research",
            "exclude_recipes": ["dynamic-release"],
            "overrides": {"release_mode": "tag-only"},
        }
        self.assertEqual(validate_manifest(good, catalog), [])
        plan = resolve_plan(good, catalog)
        self.assertNotIn("dynamic-release", plan["enabled_recipes"])
        self.assertIn("ci-concurrency-guard", plan["enabled_recipes"])

        bad = {"schema_version": 2, "standards_ref": "short", "profile": "nope", "recipes": ["bogus"]}
        errs = validate_manifest(bad, catalog)
        self.assertGreaterEqual(len(errs), 4)

    def test_run_resolved_checks_on_synthetic_repo(self) -> None:
        catalog = self._catalog()
        manifest = {
            "schema_version": 1,
            "standards_ref": "b" * 40,
            "profile": "documentation",
        }
        plan = resolve_plan(manifest, catalog)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "README.md").write_text(
                "# Demo\n## Installation\n## Usage\n## Development\n"
                "## Security\n## License\n## Citation\n",
                encoding="utf-8",
            )
            (repo / "renovate.json").write_text(
                json.dumps({"extends": ["github>edithatogo/renovate-config"]}),
                encoding="utf-8",
            )
            (repo / "LICENSE").write_text("Apache-2.0\n", encoding="utf-8")
            (repo / ".github/workflows").mkdir(parents=True)
            (repo / ".github/workflows/ci.yml").write_text(
                "name: CI\n"
                "on:\n"
                "  pull_request:\n"
                "    paths: ['docs/**']\n"
                "permissions: {}\n"
                "concurrency:\n"
                "  group: ci-${{ github.ref }}\n"
                "  cancel-in-progress: true\n"
                "jobs:\n"
                "  ok:\n"
                "    runs-on: ubuntu-latest\n"
                "    steps: []\n",
                encoding="utf-8",
            )
            summary = run_resolved_checks(plan, repo, ROOT)
            self.assertEqual(summary["total_checks"], 3)
            self.assertEqual(summary["passed_checks"], 3)
            md = render_markdown_report(summary)
            self.assertIn("Checks passed: **3/3**", md)

    def test_ci_hygiene_and_staggered_cron(self) -> None:
        c1 = compute_staggered_cron("voiage")
        c2 = compute_staggered_cron("voiage")
        c3 = compute_staggered_cron("dapane")
        self.assertEqual(c1, c2)
        self.assertNotEqual(c1, c3)

        bad_wf = (
            "name: Bad\n"
            "on:\n"
            "  pull_request:\n"
            "  schedule:\n"
            "    - cron: '0 3 * * 1'\n"
            "jobs:\n"
            "  test:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps: []\n"
        )
        rules = {f["rule"] for f in audit_workflow_file(Path("ci.yml"), bad_wf, "demo")}
        self.assertIn("missing-permissions", rules)
        self.assertIn("missing-concurrency", rules)
        self.assertIn("missing-pr-path-filter", rules)
        self.assertIn("un-staggered-cron", rules)

    def test_metadata_sync_drift_and_apply(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "pyproject.toml").write_text(
                '[project]\nname = "demo"\nversion = "2.1.0"\n',
                encoding="utf-8",
            )
            (repo / "CITATION.cff").write_text(
                'cff-version: 1.2.0\ntitle: demo\nversion: "1.0.0"\n',
                encoding="utf-8",
            )
            (repo / "codemeta.json").write_text(
                json.dumps({"name": "demo", "version": "1.0.0"}),
                encoding="utf-8",
            )
            dry = check_or_sync_metadata(repo, apply=False)
            self.assertFalse(dry["passed"])
            self.assertEqual(len(dry["drifts"]), 2)

            applied = check_or_sync_metadata(repo, apply=True)
            self.assertTrue(applied["passed"])
            self.assertIn('version: "2.1.0"', (repo / "CITATION.cff").read_text(encoding="utf-8"))
            self.assertEqual(
                json.loads((repo / "codemeta.json").read_text(encoding="utf-8"))["version"],
                "2.1.0",
            )

    def test_baseline_settings_and_ruleset_payloads(self) -> None:
        settings = build_solo_repo_settings_payload()
        self.assertEqual(settings["squash_merge_commit_title"], "PR_TITLE")
        self.assertTrue(settings["delete_branch_on_merge"])
        self.assertFalse(settings["allow_merge_commit"])

        rs = build_solo_default_branch_ruleset(["Deterministic PR Version Gate"])
        rule_types = {r["type"] for r in rs["rules"]}
        self.assertEqual(
            rule_types,
            {"deletion", "non_fast_forward", "required_linear_history", "required_status_checks"},
        )

    def test_task_runner_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "justfile").write_text(render_starter_justfile("python"), encoding="utf-8")
            res = check_task_runner(repo)
            self.assertTrue(res["passed"])
            self.assertEqual(res["missing_targets"], [])

            (repo / "justfile").unlink()
            (repo / "Makefile").write_text("lint:\n\techo ok\n", encoding="utf-8")
            res2 = check_task_runner(repo)
            self.assertFalse(res2["passed"])
            self.assertIn("check", res2["missing_targets"])

    def test_readme_contract(self) -> None:
        ok = check_readme_text(
            "# App\n## Install\n## Quickstart\n## Contributing\n"
            "## Security\n## License\n## Citing\n"
        )
        self.assertTrue(ok["passed"])
        miss = check_readme_text("# App\n## Usage\n")
        self.assertFalse(miss["passed"])
        self.assertIn("citation", miss["missing_sections"])

    def test_renovate_rights_and_fair2_spoof_protection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "paper/reproduction-environment").mkdir(parents=True)
            (repo / ".github").mkdir()
            (repo / ".github/dependabot.yml").write_text("version: 2\n", encoding="utf-8")
            (repo / "renovate.json").write_text(json.dumps({"extends": []}), encoding="utf-8")
            ren = check_renovate_governance(repo)
            self.assertFalse(ren["passed"])
            self.assertEqual(len(ren["findings"]), 3)

            (repo / "LICENSE").write_text("Apache-2.0\n", encoding="utf-8")
            (repo / "croissant.json").write_text(
                json.dumps({"@context": "https://evil.example/schema.org"}),
                encoding="utf-8",
            )
            rights = check_rights_and_fair2(repo, is_data_repo=True)
            self.assertTrue(rights["passed"])
            self.assertTrue(rights["fair2"]["checks"]["jsonld_context"])
            self.assertFalse(rights["fair2"]["checks"]["schema_org"])

    def test_renovate_presets_and_scope_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            for preset in (
                "local>edithatogo/renovate-config",
                "github>edithatogo/repository-standards//renovate/base.json",
                "local>edithatogo/repository-standards//renovate/base.json",
            ):
                (repo / "renovate.json").write_text(
                    json.dumps({"extends": [preset]}),
                    encoding="utf-8",
                )
                self.assertTrue(check_renovate_governance(repo)["passed"], preset)

            (repo / "renovate.json").write_text(json.dumps({"extends": []}), encoding="utf-8")
            (repo / "LICENSE").write_text("Apache-2.0\n", encoding="utf-8")
            self.assertEqual(
                check_renovate_and_rights_main(["--repo", str(repo), "--scope", "rights"]),
                0,
            )
            self.assertEqual(
                check_renovate_and_rights_main(["--repo", str(repo), "--scope", "renovate"]),
                1,
            )

    def test_run_resolved_checks_forwards_overrides(self) -> None:
        catalog = self._catalog()
        manifest = {
            "schema_version": 1,
            "standards_ref": "c" * 40,
            "profile": "documentation",
            "recipes": ["reuse-fair2-hygiene"],
            "overrides": {
                "readme_required_sections": ["usage", "license"],
                "frozen_paths": ["vendor/frozen/**"],
            },
        }
        plan = resolve_plan(manifest, catalog)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "README.md").write_text("# Demo\n## Usage\n## License\n", encoding="utf-8")
            (repo / "renovate.json").write_text(
                json.dumps({"extends": ["local>edithatogo/renovate-config"]}),
                encoding="utf-8",
            )
            (repo / "LICENSE").write_text("Apache-2.0\n", encoding="utf-8")
            summary = run_resolved_checks(plan, repo, ROOT)
            by_slug = {r["slug"]: r for r in summary["results"]}
            self.assertTrue(by_slug["readme-contract"]["passed"])
            self.assertEqual(by_slug["readme-contract"]["output"]["missing_sections"], [])
            self.assertTrue(by_slug["reuse-fair2-hygiene"]["passed"])
            self.assertFalse(by_slug["renovate-governance"]["passed"])
            self.assertTrue(
                any(
                    "vendor/frozen/**" in f
                    for f in by_slug["renovate-governance"]["output"]["renovate"]["findings"]
                )
            )

    def test_workflows_and_agent_config_hygiene(self) -> None:
        for wf_name in ("reusable-standards-recipe.yml", "reusable-publish-artifact.yml"):
            raw = (ROOT / ".github/workflows" / wf_name).read_text(encoding="utf-8")
            doc = yaml.safe_load(raw)
            self.assertEqual(doc["permissions"], {})
            self.assertIn("concurrency", doc)
            for job in doc["jobs"].values():
                for step in job["steps"]:
                    run_text = str(step.get("run", ""))
                    self.assertNotIn("${{ inputs.", run_text)
                    self.assertNotIn("${{ github.event.", run_text)
                    uses = str(step.get("uses", ""))
                    if uses and not uses.startswith("./"):
                        self.assertRegex(uses, r"@[0-9a-f]{40}$")

        cfg = yaml.safe_load(
            (ROOT / "configs/mini-swe-agent/readme-contract-fixer.yaml").read_text(encoding="utf-8")
        )
        self.assertEqual(cfg["model"]["model_name"], "openai/qwen3.5-4b-mtp")
        self.assertEqual(cfg["agent"]["step_limit"], 12)
        self.assertEqual(cfg["environment"]["environment_class"], "local")


if __name__ == "__main__":
    unittest.main()
