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


def _trigger_names(on_block) -> set[str]:
    if isinstance(on_block, str):
        return {on_block}
    if isinstance(on_block, list):
        return {str(event) for event in on_block}
    if isinstance(on_block, dict):
        return {str(event) for event in on_block.keys()}
    return set()


def _has_trigger(on_block, event_name: str) -> bool:
    return event_name in _trigger_names(on_block)


def _is_valid_concurrency(concurrency) -> bool:
    if not isinstance(concurrency, dict):
        return False
    group = concurrency.get("group")
    cancel = concurrency.get("cancel-in-progress")
    valid_cancel = isinstance(cancel, bool) or (
        isinstance(cancel, str)
        and cancel.strip().startswith("${{")
        and cancel.strip().endswith("}}")
        and len(cancel.strip()) > 5
    )
    return isinstance(group, str) and bool(group.strip()) and valid_cancel


def _is_valid_timeout_minutes(value) -> bool:
    if type(value) is int and value > 0:
        return True
    return (
        isinstance(value, str)
        and value.strip().startswith("${{")
        and value.strip().endswith("}}")
        and len(value.strip()) > 5
    )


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

        # Target-branch updates can introduce conflicts without a PR-head push.
        # This broader event scope must execute the same immutable trusted source.
        self.assertEqual(on_block.get("push"), {"branches": ["**"]})
        job = workflow["jobs"]["reconcile"]
        revision = job["with"]["standards_revision"]
        self.assertRegex(revision, r"^[0-9a-f]{40}$")
        self.assertEqual(job["uses"], "edithatogo/repository-standards/.github/workflows/"
                         "reusable-merge-conflict-reconcile.yml@" + revision)
        self.assertEqual(workflow["permissions"], {"contents": "read", "pull-requests": "read"})
        self.assertNotIn("secrets", job)
        self.assertEqual(job["cache-mode"], "none")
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
            "**.typ",  # The shared Typst job runs typstyle --check . across the checkout.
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

    def test_zizmor_covers_static_inputs_and_merge_group_without_retired_runner(self):
        path = WORKFLOWS_DIR / "zizmor.yml"
        workflow = _load_workflow(path)
        on_block = _on_block(workflow)

        pr_cfg = on_block.get("pull_request")
        self.assertIsInstance(pr_cfg, dict, "zizmor.yml pull_request must define paths")
        for required in (".github/**", "templates/**/.github/workflows/**", "managed-files/templates/**",
                         "scripts/security_*.py", "profiles/security-scanners.json",
                         "tooling/security-scanners.lock.json", "ast-grep/**"):
            self.assertIn(required, pr_cfg.get("paths", []))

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
        self.assertEqual(len(harden_steps), 0)

    def test_all_standalone_workflows_define_concurrency(self):
        missing = []
        invalid = []
        standalone_count = 0

        for path in sorted(WORKFLOWS_DIR.glob("*.yml")):
            workflow = _load_workflow(path)
            triggers = _trigger_names(_on_block(workflow))
            if not (triggers - {"workflow_call"}):
                continue
            standalone_count += 1
            concurrency = workflow.get("concurrency")
            if not isinstance(concurrency, dict):
                missing.append(path.name)
            elif not _is_valid_concurrency(concurrency):
                invalid.append((path.name, concurrency))

        self.assertGreater(standalone_count, 0)
        self.assertEqual(missing, [], f"Standalone workflows missing top-level concurrency: {missing}")
        self.assertEqual(invalid, [], f"Standalone workflows with invalid concurrency config: {invalid}")

    def test_all_non_reusable_caller_jobs_define_timeout_minutes(self):
        missing = []
        invalid = []
        checked_jobs = 0
        gh_aw_framework_jobs = {"pre_activation", "activation", "conclusion"}

        for path in sorted(WORKFLOWS_DIR.glob("*.yml")):
            raw = path.read_text(encoding="utf-8")
            is_gh_aw_lock = path.name.endswith(".lock.yml") and raw.startswith("# gh-aw-metadata:")
            workflow = _load_workflow(path)
            jobs = workflow.get("jobs")
            self.assertIsInstance(jobs, dict, f"{path.name} missing jobs mapping")
            for job_id, job in jobs.items():
                if not isinstance(job, dict):
                    continue
                if "uses" in job or "steps" not in job:
                    continue
                if is_gh_aw_lock and job_id in gh_aw_framework_jobs:
                    continue
                checked_jobs += 1
                if "timeout-minutes" not in job:
                    missing.append(f"{path.name}:{job_id}")
                elif not _is_valid_timeout_minutes(job["timeout-minutes"]):
                    invalid.append((f"{path.name}:{job_id}", job["timeout-minutes"]))

        self.assertGreater(checked_jobs, 0)
        self.assertEqual(missing, [], f"Non-caller jobs missing timeout-minutes: {missing}")
        self.assertEqual(invalid, [], f"Non-caller jobs with invalid timeout-minutes: {invalid}")


if __name__ == "__main__":
    unittest.main()
