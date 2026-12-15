"""Regression checks for CI trigger scope, concurrency hygiene, and merge queue readiness."""

from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS_DIR = ROOT / ".github" / "workflows"


def _load_workflow(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict), f"Workflow did not parse as mapping: {path.name}"
    return data


def _on_block(workflow: dict):
    if "on" in workflow:
        return workflow["on"]
    if True in workflow:
        return workflow[True]
    raise AssertionError("Workflow is missing an 'on' trigger block")


def _has_trigger(on_block, event_name: str) -> bool:
    if isinstance(on_block, str):
        return on_block == event_name
    if isinstance(on_block, list):
        return event_name in on_block
    if isinstance(on_block, dict):
        return event_name in on_block
    return False


class CITriggerHygieneTests(unittest.TestCase):
    def test_merge_conflict_reconcile_uses_explicit_workflow_allowlist(self):
        path = WORKFLOWS_DIR / "merge-conflict-reconcile.yml"
        raw = path.read_text(encoding="utf-8")
        workflow = _load_workflow(path)
        on_block = _on_block(workflow)

        self.assertIn("workflow_run", on_block)
        workflow_run = on_block["workflow_run"]
        workflows = workflow_run.get("workflows")
        self.assertIsInstance(workflows, list)
        self.assertTrue(workflows, "workflow_run.workflows must not be empty")
        self.assertNotIn("*", workflows, "merge-conflict-reconcile.yml must not use wildcard ['*']")
        self.assertEqual(workflow_run.get("types"), ["completed"])

        # Every allowlisted workflow name must match an existing workflow name in this repo.
        known_names = {
            _load_workflow(wf).get("name")
            for wf in WORKFLOWS_DIR.glob("*.yml")
        }
        for allowed in workflows:
            self.assertIn(allowed, known_names, f"Unknown workflow_run target: {allowed}")

        # Preserve push: main, workflow_dispatch, schedule, self-loop guard, and zizmor rationale.
        self.assertEqual(on_block.get("push"), {"branches": ["main"]})
        self.assertIn("workflow_dispatch", on_block)
        self.assertIn("schedule", on_block)
        self.assertIn("zizmor: ignore[dangerous-triggers]", raw)
        job_if = workflow["jobs"]["reconcile"]["if"]
        self.assertIn("github.event_name != 'workflow_run'", job_if)
        self.assertIn("github.event.workflow_run.name != 'Merge conflict reconciliation'", job_if)

    def test_all_pull_request_workflows_define_concurrency(self):
        missing = []
        invalid = []
        pr_workflow_count = 0

        for path in sorted(WORKFLOWS_DIR.glob("*.yml")):
            workflow = _load_workflow(path)
            on_block = _on_block(workflow)
            if not _has_trigger(on_block, "pull_request"):
                continue
            pr_workflow_count += 1
            concurrency = workflow.get("concurrency")
            if not isinstance(concurrency, dict):
                missing.append(path.name)
                continue
            group = concurrency.get("group")
            cancel = concurrency.get("cancel-in-progress")
            valid_cancel = isinstance(cancel, bool) or (
                isinstance(cancel, str)
                and cancel.strip().startswith("${{")
                and cancel.strip().endswith("}}")
                and len(cancel.strip()) > 5
            )
            if not isinstance(group, str) or not group.strip() or not valid_cancel:
                invalid.append((path.name, concurrency))

        self.assertGreater(pr_workflow_count, 0)
        self.assertEqual(missing, [], f"PR workflows missing top-level concurrency: {missing}")
        self.assertEqual(invalid, [], f"PR workflows with invalid concurrency config: {invalid}")

    def test_template_catalog_has_pr_paths_and_unfiltered_push_main(self):
        workflow = _load_workflow(WORKFLOWS_DIR / "template-catalog.yml")
        on_block = _on_block(workflow)

        pr_cfg = on_block.get("pull_request")
        self.assertIsInstance(pr_cfg, dict, "template-catalog.yml pull_request must define paths")
        paths = pr_cfg.get("paths")
        self.assertIsInstance(paths, list)
        self.assertTrue(paths)
        for required_path in (
            "templates/**",
            "profiles/**",
            "scripts/create_project.py",
            "scripts/conductor_runtime.py",
            "tooling/conductor-lock.json",
            ".repo-tools/conductor",
            ".github/workflows/*-ci.yml",
            ".github/workflows/template-catalog.yml",
            "tests/test_create_project*.py",
            "tests/test_template_catalog*.py",
        ):
            self.assertIn(required_path, paths)

        push_cfg = on_block.get("push")
        self.assertEqual(push_cfg, {"branches": ["main"]})
        self.assertNotIn("paths", push_cfg)
        self.assertNotIn("paths-ignore", push_cfg)
        self.assertIn("workflow_dispatch", on_block)

    def test_zizmor_has_pr_paths_merge_group_unfiltered_push_main_and_current_harden_runner(self):
        path = WORKFLOWS_DIR / "zizmor.yml"
        workflow = _load_workflow(path)
        on_block = _on_block(workflow)

        pr_cfg = on_block.get("pull_request")
        self.assertIsInstance(pr_cfg, dict, "zizmor.yml pull_request must define paths")
        self.assertEqual(pr_cfg.get("paths"), [".github/**"])

        self.assertIn("merge_group", on_block, "zizmor.yml must include merge_group trigger")
        push_cfg = on_block.get("push")
        self.assertEqual(push_cfg, {"branches": ["main"]})
        self.assertNotIn("paths", push_cfg)
        self.assertNotIn("paths-ignore", push_cfg)
        self.assertIn("schedule", on_block)

        steps = workflow["jobs"]["zizmor"]["steps"]
        harden_steps = [
            step for step in steps
            if isinstance(step, dict) and str(step.get("uses", "")).startswith("step-security/harden-runner@")
        ]
        self.assertEqual(len(harden_steps), 1)
        self.assertEqual(
            harden_steps[0]["uses"],
            "step-security/harden-runner@a0aec960f8e7f7f2a0335a089fb53d28a4bedeab",
        )


if __name__ == "__main__":
    unittest.main()
