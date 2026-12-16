"""Regression and security-hygiene tests for .github/workflows/docs-link-check.yml."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "docs-link-check.yml"

CANONICAL_PINS = {
    "step-security/harden-runner": "a0aec960f8e7f7f2a0335a089fb53d28a4bedeab",
    "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1",
    "lycheeverse/lychee-action": "e7477775783ea5526144ba13e8db5eec57747ce8",
    "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9",
}

REQUIRED_PR_PATHS = (
    "README.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "SUPPORT.md",
    "ACCESSIBILITY.md",
    "AGENTS.md",
    "docs/**",
    ".github/workflows/docs-link-check.yml",
)


def _load_workflow() -> tuple[str, dict]:
    raw = WORKFLOW_PATH.read_text(encoding="utf-8")
    data = yaml.safe_load(raw)
    assert isinstance(data, dict), "docs-link-check.yml must parse to a YAML mapping"
    return raw, data


def _on_block(workflow: dict) -> dict:
    if "on" in workflow:
        return workflow["on"]
    if True in workflow:
        return workflow[True]
    raise AssertionError("docs-link-check.yml missing 'on' trigger block")


class DocsLinkCheckWorkflowTests(unittest.TestCase):
    def test_triggers_permissions_and_concurrency(self) -> None:
        _, workflow = _load_workflow()
        on_block = _on_block(workflow)

        pr_cfg = on_block.get("pull_request")
        self.assertIsInstance(pr_cfg, dict)
        pr_paths = pr_cfg.get("paths")
        self.assertIsInstance(pr_paths, list)
        for required_path in REQUIRED_PR_PATHS:
            self.assertIn(required_path, pr_paths)

        schedule = on_block.get("schedule")
        self.assertEqual(schedule, [{"cron": "23 8 * * 1"}])

        dispatch = on_block.get("workflow_dispatch")
        self.assertIsInstance(dispatch, dict)
        check_external = dispatch["inputs"]["check_external"]
        self.assertEqual(check_external["type"], "boolean")
        self.assertIs(check_external["default"], False)

        self.assertEqual(workflow.get("permissions"), {"contents": "read"})
        self.assertEqual(
            workflow.get("concurrency"),
            {
                "group": "docs-link-check-${{ github.ref }}",
                "cancel-in-progress": True,
            },
        )

    def test_local_links_job_runs_offline_and_fails_closed(self) -> None:
        _, workflow = _load_workflow()
        job = workflow["jobs"]["local-links"]
        self.assertEqual(job["runs-on"], "ubuntu-latest")
        self.assertEqual(job["timeout-minutes"], 15)
        self.assertEqual(job["permissions"], {"contents": "read"})
        self.assertNotIn("if", job)

        steps = job["steps"]
        harden = next(s for s in steps if str(s.get("uses", "")).startswith("step-security/harden-runner@"))
        self.assertEqual(harden["with"]["egress-policy"], "audit")

        checkout = next(s for s in steps if str(s.get("uses", "")).startswith("actions/checkout@"))
        self.assertIs(checkout["with"]["persist-credentials"], False)

        lychee = next(s for s in steps if str(s.get("uses", "")).startswith("lycheeverse/lychee-action@"))
        args = str(lychee["with"]["args"])
        self.assertIn("--offline", args)
        self.assertIn("--no-progress", args)
        self.assertIn('--root-dir "${{ github.workspace }}"', args)
        for doc_target in (
            "README.md",
            "CONTRIBUTING.md",
            "SECURITY.md",
            "SUPPORT.md",
            "ACCESSIBILITY.md",
            "AGENTS.md",
            "docs",
        ):
            self.assertIn(doc_target, args.split())
        self.assertIs(lychee["with"]["fail"], True)
        self.assertEqual(lychee["with"]["output"], "lychee/out.md")

        upload = next(s for s in steps if str(s.get("uses", "")).startswith("actions/upload-artifact@"))
        self.assertEqual(upload["if"], "always()")
        self.assertEqual(upload["with"]["path"], "lychee/out.md")

    def test_external_links_job_is_schedule_or_dispatch_only_and_advisory(self) -> None:
        _, workflow = _load_workflow()
        job = workflow["jobs"]["external-links"]
        self.assertEqual(job["runs-on"], "ubuntu-latest")
        self.assertEqual(job["timeout-minutes"], 20)
        self.assertEqual(job["permissions"], {"contents": "read"})

        job_if = str(job.get("if", ""))
        self.assertIn("github.event_name == 'schedule'", job_if)
        self.assertIn("github.event_name == 'workflow_dispatch'", job_if)
        self.assertIn("inputs.check_external == true", job_if)
        self.assertNotIn("pull_request", job_if)

        steps = job["steps"]
        lychee = next(s for s in steps if str(s.get("uses", "")).startswith("lycheeverse/lychee-action@"))
        args = str(lychee["with"]["args"])
        self.assertNotIn("--offline", args)
        self.assertIn("--no-progress", args)
        self.assertIs(lychee["with"]["fail"], False)
        self.assertEqual(lychee["with"]["output"], "lychee/out.md")

        summary_steps = [s for s in steps if "GITHUB_STEP_SUMMARY" in str(s.get("run", ""))]
        self.assertEqual(len(summary_steps), 1)
        self.assertEqual(summary_steps[0]["if"], "always()")

        upload = next(s for s in steps if str(s.get("uses", "")).startswith("actions/upload-artifact@"))
        self.assertEqual(upload["if"], "always()")
        self.assertEqual(upload["with"]["path"], "lychee/out.md")

    def test_all_action_pins_and_zizmor_hygiene(self) -> None:
        raw, workflow = _load_workflow()

        # No dangerous triggers or write permissions.
        self.assertNotIn("pull_request_target", raw)
        self.assertNotIn(": write", raw)

        # Every external uses: must match canonical 40-hex SHA.
        uses_refs = re.findall(r"^\s*-?\s*uses:\s*([^\s#]+)", raw, re.MULTILINE)
        self.assertEqual(len(uses_refs), 8)
        for ref in uses_refs:
            self.assertRegex(ref, r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}$")
            action, sha = ref.split("@", 1)
            self.assertIn(action, CANONICAL_PINS)
            self.assertEqual(sha, CANONICAL_PINS[action])

        # Every job has harden-runner and checkout with persist-credentials: false.
        for job_id, job in workflow["jobs"].items():
            with self.subTest(job=job_id):
                steps = job["steps"]
                harden_steps = [
                    s for s in steps
                    if str(s.get("uses", "")).startswith("step-security/harden-runner@")
                ]
                self.assertEqual(len(harden_steps), 1)
                self.assertEqual(harden_steps[0]["with"]["egress-policy"], "audit")

                checkout_steps = [
                    s for s in steps
                    if str(s.get("uses", "")).startswith("actions/checkout@")
                ]
                self.assertEqual(len(checkout_steps), 1)
                self.assertIs(checkout_steps[0]["with"]["persist-credentials"], False)

        # No ${{ ... }} interpolation inside any run: block.
        in_run = False
        run_indent = 0
        for line in raw.splitlines():
            stripped = line.lstrip()
            indent = len(line) - len(stripped)
            if stripped.startswith("run:"):
                in_run = True
                run_indent = indent
                self.assertNotIn("${{", stripped, f"Template interpolation in run line: {line}")
                continue
            if in_run:
                if stripped and indent <= run_indent:
                    in_run = False
                else:
                    self.assertNotIn(
                        "${{", line, f"Template interpolation inside run block: {line}"
                    )


if __name__ == "__main__":
    unittest.main()
