"""Native source-bound checks for the retained conflict reconciliation receipt."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import unittest

import yaml

import secrets_scan as scanner


ROOT = Path(__file__).resolve().parents[1]
RECEIPT = (
    "conductor/tracks/frontier_07_observability_certification_20261113/"
    "evidence/cf-f-20261230/pending-isolation.json"
)
SOURCE_ROOT = os.environ.get("CONFLICT_REVIEW_ROOT")
BINARY = os.environ.get("GITLEAKS_BINARY")
RANGES = (
    ("6e36c6625f44ea7da4313156b36c53cbe7f5ea97",
     "dd168f694bfcf97cc4d273e15bb8518254ee5930", 1),
    ("a7ae05f69be87f20512536073cd023bfe6f8671f",
     "f8ebcb0c47a929542e255535ee0041f6702ee9f1", 1),
    ("97f1709129954c437e6cef88f910c3bdaafc3465",
     "188d7bf8824875cbb399f2b3f7c24b03e905861b", 7),
)


@unittest.skipUnless(SOURCE_ROOT and BINARY,
                     "Exact retained Git ranges and native Gitleaks required")
class ConflictConsolidationNativeReviewTests(unittest.TestCase):
    observations: list[dict] = []

    @classmethod
    def setUpClass(cls) -> None:
        cls.observations = []

    def setUp(self) -> None:
        self.root = Path(SOURCE_ROOT)
        self.reviewed = scanner.load_reviewed_findings()
        self.copies = scanner.load_reviewed_merge_copies(self.reviewed)
        field = (ROOT / RECEIPT).read_text().splitlines()[78].strip().rstrip(",")
        self.finding = {
            "Commit": "31537aca6161f5b8e53b63eb6e53a490e1514bb1",
            "File": RECEIPT,
            "RuleID": "generic-api-key",
            "StartLine": 79,
            "EndLine": 79,
            "Secret": json.loads("{" + field + "}")["api_feature_head"],
            "Match": field,
        }

    def test_actual_retained_ranges_are_natively_reviewed(self) -> None:
        for base, head, count in RANGES:
            with self.subTest(base=base, head=head):
                code, summary = scanner.scan(
                    root=self.root, base=base, head=head, binary=BINARY
                )
                self.observations.append({
                    "base": base,
                    "head": head,
                    "base_tree": scanner.git_output(self.root, "rev-parse", base + "^{tree}"),
                    "head_tree": scanner.git_output(self.root, "rev-parse", head + "^{tree}"),
                    "exit_code": code,
                    "expected_finding_count": count,
                    "detected_finding_count": summary.get("detected_finding_count"),
                    "reviewed_nonsecret_count": summary.get("reviewed_nonsecret_count"),
                    "blocking_finding_count": summary.get("finding_count"),
                })
                self.assertEqual(
                    (code, summary.get("detected_finding_count"),
                     summary.get("reviewed_nonsecret_count"),
                     summary.get("finding_count")),
                    (0, count, count, 0),
                )

    def test_whole_file_copy_keeps_two_parent_and_exact_value_boundaries(self) -> None:
        self.assertTrue(scanner.is_reviewed_merge_copy(
            self.finding, self.copies, self.root, enabled=True
        ))
        self.assertFalse(scanner.is_reviewed_merge_copy(
            self.finding, self.copies, self.root, enabled=False
        ))
        for commit in (
            "523f281fd17e2fccf9709ae99ed288df585664be",
            "329220f7356a7813a091b8556d4d5cdc3421aea7",
        ):
            with self.subTest(commit=commit):
                finding = self.finding | {"Commit": commit}
                self.assertFalse(scanner.is_reviewed_merge_copy(
                    finding, self.copies, self.root, enabled=True
                ))
                self.assertTrue(scanner.is_reviewed_nonsecret(
                    finding, self.reviewed, enabled=True
                ))
        for change in (
            {"EndLine": 80},
            {"File": "unreviewed/receipt.json"},
            {"Secret": "independent invented neighboring value"},
        ):
            with self.subTest(changed_field=next(iter(change))):
                self.assertFalse(scanner.is_reviewed_merge_copy(
                    self.finding | change, self.copies, self.root, enabled=True
                ))


class ConflictConsolidationWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.workflow = yaml.load(
            (ROOT / ".github/workflows/privacy-guard-tests.yml").read_text(),
            Loader=yaml.BaseLoader,
        )
        self.steps = self.workflow["jobs"]["canary-scan"]["steps"]
        self.named = {step["name"]: step for step in self.steps if "name" in step}

    def test_replay_uses_existing_locked_tools_and_immutable_public_history(self) -> None:
        self.assertEqual(self.workflow["permissions"], {"contents": "read"})
        fetch = self.named["Fetch retained conflict reconciliation ranges"]
        self.assertIn("https://github.com/edithatogo/repository-standards.git", fetch["run"])
        for _, head, _ in RANGES:
            self.assertIn(head, fetch["run"])
        self.assertIn("core.hooksPath=/dev/null", fetch["run"])
        self.assertIn("--no-tags --no-recurse-submodules", fetch["run"])
        self.assertNotIn("--depth", fetch["run"])
        self.assertEqual(fetch["env"]["GIT_TERMINAL_PROMPT"], "0")
        verify = self.named["Verify original conflict reconciliation ranges"]
        self.assertLess(self.steps.index(fetch), self.steps.index(verify))
        self.assertEqual(verify["env"]["CONFLICT_REVIEW_ROOT"], "${{ github.workspace }}")
        self.assertEqual(verify["env"]["GITLEAKS_BINARY"], "${{ runner.temp }}/privacy-guard/bin/gitleaks")
        self.assertIn('"$RUNNER_TEMP/privacy-guard/venv/bin/python"', verify["run"])
        for step in (fetch, verify):
            self.assertNotIn("continue-on-error", step)
            parsed = subprocess.run(["bash", "-n"], input=step["run"], text=True,
                                    capture_output=True, timeout=5)
            self.assertEqual(parsed.returncode, 0, parsed.stderr)

    def test_receipt_requires_all_native_tests_without_skips(self) -> None:
        verify = self.named["Verify original conflict reconciliation ranges"]["run"]
        self.assertIn("source != os.environ['GITHUB_SHA']", verify)
        self.assertIn("result.wasSuccessful() and not result.skipped and result.testsRun == 2", verify)
        self.assertIn("len(observations) == 3", verify)
        self.assertIn("raise SystemExit(0 if passed else 1)", verify)
        self.assertIn("ConflictConsolidationNativeReviewTests", verify)

    def test_retention_preserves_failed_results_without_raw_scanner_matches(self) -> None:
        retain = self.named["Retain original conflict range qualification"]
        self.assertEqual(retain["if"], "${{ always() }}")
        self.assertEqual(retain["uses"], "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9")
        self.assertEqual(retain["with"]["retention-days"], "7")
        self.assertEqual(retain["with"]["if-no-files-found"], "error")
        self.assertEqual(retain["with"]["path"].splitlines(), [
            "${{ runner.temp }}/conflict-range-privacy.log",
            "${{ runner.temp }}/conflict-range-privacy-summary.json",
        ])


if __name__ == "__main__":
    unittest.main()
