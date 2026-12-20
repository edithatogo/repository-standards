"""Execute the shared observer's source/caller guard without a GitHub token."""
import os
from pathlib import Path
import subprocess
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/reusable-repository-maintenance.yml"
PIN = "a" * 40


class MaintenanceWorkflowIdentityTests(unittest.TestCase):
    def guard(self, **changes):
        source = WORKFLOW.read_text()
        marker = "      - name: Verify shared source and caller identity\n"
        step = source.split(marker, 1)[1].split("\n      - ", 1)[0]
        script = textwrap.dedent(step.split("        run: |\n", 1)[1])
        values = {
            "PATH": os.environ["PATH"],
            "STANDARDS_REVISION": PIN,
            "WORKFLOW_REPOSITORY": "edithatogo/repository-standards",
            "WORKFLOW_FILE_PATH": ".github/workflows/reusable-repository-maintenance.yml",
            "WORKFLOW_SHA": PIN,
            "WORKFLOW_REF": "edithatogo/repository-standards/.github/workflows/reusable-repository-maintenance.yml@" + PIN,
            "CALLER_REPOSITORY": "edithatogo/pelican-bench",
            "CALLER_REPOSITORY_ID": "1318907000",
            "CALLER_REF": "refs/heads/main",
            "CALLER_SHA": "b" * 40,
            "DEFAULT_BRANCH": "main",
            "EVENT_NAME": "push",
            "MODE": "observe",
        }
        values.update(changes)
        return subprocess.run(["bash", "-c", script], env=values, capture_output=True,
                              check=False, timeout=10).returncode

    def test_observe_supported_default_branch_events(self):
        for event in ("push", "schedule", "workflow_dispatch", "workflow_run"):
            with self.subTest(event=event):
                self.assertEqual(self.guard(EVENT_NAME=event), 0)

    def test_validation_allows_candidate_merge_revision(self):
        self.assertEqual(self.guard(MODE="validate", EVENT_NAME="pull_request",
                                    CALLER_REF="refs/pull/14/merge"), 0)

    def test_wrong_source_or_mode_is_refused(self):
        cases = (
            {"STANDARDS_REVISION": "c" * 40},
            {"STANDARDS_REVISION": "main"},
            {"WORKFLOW_REPOSITORY": "another/repository-standards"},
            {"WORKFLOW_FILE_PATH": ".github/workflows/other.yml"},
            {"WORKFLOW_REF": "edithatogo/repository-standards/.github/workflows/reusable-repository-maintenance.yml@refs/heads/main"},
            {"CALLER_REPOSITORY": "another/pelican-bench"},
            {"CALLER_REPOSITORY_ID": "0"},
            {"MODE": "repair"},
            {"MODE": "observe", "EVENT_NAME": "pull_request"},
            {"MODE": "validate", "EVENT_NAME": "push"},
            {"CALLER_REF": "refs/heads/feature"},
            {"DEFAULT_BRANCH": "../main"},
            {"DEFAULT_BRANCH": "main", "CALLER_REF": "refs/tags/main"},
        )
        for changes in cases:
            with self.subTest(changes=changes):
                self.assertNotEqual(self.guard(**changes), 0)

    def test_other_default_branch_is_supported_without_global_state(self):
        self.assertEqual(self.guard(DEFAULT_BRANCH="master", CALLER_REF="refs/heads/master"), 0)
        self.assertNotEqual(self.guard(DEFAULT_BRANCH="main", CALLER_REF="refs/heads/master"), 0)
        self.assertEqual(self.guard(), 0)

    def test_runner_omitted_ref_suffix_still_requires_exact_source_sha(self):
        prefix = "edithatogo/repository-standards/.github/workflows/reusable-repository-maintenance.yml"
        for ref in (prefix, prefix + "@"):
            with self.subTest(ref=ref):
                self.assertEqual(self.guard(WORKFLOW_REF=ref), 0)
                self.assertNotEqual(self.guard(WORKFLOW_REF=ref, WORKFLOW_SHA="c" * 40), 0)


if __name__ == "__main__":
    unittest.main()
