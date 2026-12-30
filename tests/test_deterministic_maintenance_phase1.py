"""Policy tests for deterministic_maintenance_hardening_20261228 Phase 1."""

from __future__ import annotations

import pathlib
import re
import unittest

import yaml

REPO = pathlib.Path(__file__).resolve().parent.parent
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
WRITE_PERM_WORKFLOWS = (
    "maintenance-hosted.yml",
    "coverage-evidence.yml",
    "rust-ci.yml",
)


class TestDeterministicMaintenancePhase1(unittest.TestCase):
    def test_pre_commit_hooks_pinned_to_sha(self) -> None:
        cfg = yaml.safe_load((REPO / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
        repos = cfg.get("repos") or []
        self.assertTrue(repos, "Expected at least one pre-commit repo")
        for entry in repos:
            rev = str(entry.get("rev") or "")
            self.assertRegex(
                rev,
                SHA_RE,
                f"Mutable pre-commit rev for {entry.get('repo')}: {rev!r}",
            )

    def test_all_workflows_declare_top_level_concurrency(self) -> None:
        missing = []
        for wf in sorted((REPO / ".github" / "workflows").glob("*.yml")):
            doc = yaml.safe_load(wf.read_text(encoding="utf-8")) or {}
            if "concurrency" not in doc:
                missing.append(wf.name)
        self.assertEqual(missing, [], f"Workflows missing top-level concurrency: {missing}")

    def test_reusable_workflows_do_not_share_the_callers_concurrency_group(self) -> None:
        # GitHub supplies the caller's workflow/ref to every reusable workflow.
        # Project those shared values before comparing the actual source groups;
        # spelling differences or case must not hide a shared cancellation slot.
        context = {"workflow": "Consumer checks", "ref": "refs/heads/main"}
        expression = re.compile(r"\$\{\{\s*github\.(workflow|ref)\s*\}\}")

        def same_caller(group: str) -> str:
            return expression.sub(lambda match: context[match[1]], group).casefold()

        groups = {same_caller("${{ github.workflow }}-${{ github.ref }}"): ["caller"]}
        for wf in sorted((REPO / ".github" / "workflows").glob("*.yml")):
            doc = yaml.safe_load(wf.read_text(encoding="utf-8")) or {}
            triggers = doc.get("on", doc.get(True, {}))
            if not isinstance(triggers, dict) or "workflow_call" not in triggers:
                continue
            group = doc["concurrency"]["group"]
            self.assertIsInstance(group, str, wf.name)
            groups.setdefault(same_caller(group), []).append(wf.name)
        collisions = [names for names in groups.values() if len(names) > 1]
        self.assertEqual(collisions, [], f"Reusable concurrency collisions: {collisions}")

    def test_no_top_level_write_permissions_in_target_workflows(self) -> None:
        for name in WRITE_PERM_WORKFLOWS:
            doc = yaml.safe_load(
                (REPO / ".github" / "workflows" / name).read_text(encoding="utf-8")
            ) or {}
            perms = doc.get("permissions")
            self.assertNotEqual(perms, "write-all", f"{name} grants write-all")
            if isinstance(perms, dict):
                writes = [k for k, v in perms.items() if v == "write"]
                self.assertEqual(writes, [], f"{name} has top-level write perms: {writes}")

    def test_labeler_config_and_workflow_exist_and_pinned(self) -> None:
        cfg_path = REPO / ".github" / "labeler.yml"
        wf_path = REPO / ".github" / "workflows" / "pr-labeler.yml"
        self.assertTrue(cfg_path.is_file(), "Missing .github/labeler.yml")
        self.assertTrue(wf_path.is_file(), "Missing .github/workflows/pr-labeler.yml")
        labeler_cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        self.assertIsInstance(labeler_cfg, dict)
        self.assertGreaterEqual(len(labeler_cfg), 4)
        wf_txt = wf_path.read_text(encoding="utf-8")
        self.assertRegex(wf_txt, r"actions/labeler@[0-9a-f]{40}")


if __name__ == "__main__":
    unittest.main()
