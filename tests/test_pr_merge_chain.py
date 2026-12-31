"""Unit tests for .github/workflows/pr-merge-chain.yml."""

from __future__ import annotations

from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "pr-merge-chain.yml"


class PrMergeChainWorkflowTests(unittest.TestCase):
    def test_workflow_hygiene_and_single_pr_chaining(self):
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        wf = yaml.safe_load(raw)
        on_block = wf["on"] if "on" in wf else wf.get(True)

        self.assertEqual(on_block.get("push"), {"branches": ["main"]})
        self.assertIn("workflow_dispatch", on_block)
        self.assertEqual(wf.get("permissions"), {})
        self.assertEqual(
            wf.get("concurrency"),
            {"group": "pr-merge-chain", "cancel-in-progress": False},
        )

        self.assertEqual(list(wf["jobs"].keys()), ["advance"])
        job = wf["jobs"]["advance"]
        self.assertEqual(job.get("runs-on"), "ubuntu-latest")
        self.assertEqual(job.get("timeout-minutes"), 5)
        self.assertEqual(job.get("permissions"), {"contents": "read", "pull-requests": "read"})
        self.assertEqual(len(job["steps"]), 1)

        step = job["steps"][0]
        self.assertEqual(
            step.get("env"),
            {"GH_TOKEN": "${{ secrets.GH_PAT }}", "REPO_NAME": "${{ github.repository }}"},
        )
        run_script = step["run"]
        self.assertNotIn("${{ github.event.", run_script)
        self.assertNotIn("${{ inputs.", run_script)
        self.assertIn("sort_by(.number) | .[0].number", run_script)
        self.assertIn('gh pr update-branch "$NEXT_PR"', run_script)


if __name__ == "__main__":
    unittest.main()
