from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = (
    Path(__file__).resolve().parents[1] / "scripts" / "find_shared_ci_blockers.py"
)
SPEC = importlib.util.spec_from_file_location("find_shared_ci_blockers", MODULE_PATH)
assert SPEC and SPEC.loader
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class FindSharedCiBlockersTests(unittest.TestCase):
    def test_groups_shared_failures_and_skips_drafts(self) -> None:
        prs = [
            {
                "number": 1,
                "isDraft": False,
                "statusCheckRollup": [
                    {"name": "android-emulator", "conclusion": "FAILURE"},
                    {"name": "android-emulator", "conclusion": "FAILURE"},
                    {"name": "lint", "conclusion": "SUCCESS"},
                ],
            },
            {
                "number": 2,
                "isDraft": False,
                "statusCheckRollup": [
                    {"name": "android-emulator", "conclusion": "FAILURE"},
                    {"context": "renovate/artifacts", "state": "FAILURE"},
                ],
            },
            {
                "number": 3,
                "isDraft": True,
                "statusCheckRollup": [
                    {"context": "renovate/artifacts", "state": "FAILURE"},
                ],
            },
        ]

        result = MOD.find_shared_blockers(prs, main_failures=set(), min_prs=2)
        self.assertEqual(
            result, [{"check": "android-emulator", "prs": [1, 2], "on_main": False}]
        )

    def test_includes_single_pr_when_also_failing_on_main(self) -> None:
        prs = [
            {
                "number": 10,
                "isDraft": False,
                "statusCheckRollup": [
                    {"name": "pdf_bytes (advisory)", "conclusion": "FAILURE"}
                ],
            },
            {
                "number": 11,
                "isDraft": False,
                "statusCheckRollup": [
                    {"name": "unique-flake", "conclusion": "TIMED_OUT"}
                ],
            },
        ]

        result = MOD.find_shared_blockers(
            prs, main_failures={"pdf_bytes (advisory)"}, min_prs=2
        )
        self.assertEqual(
            result, [{"check": "pdf_bytes (advisory)", "prs": [10], "on_main": True}]
        )

    def test_extract_main_failures_aggregates_all_pages(self) -> None:
        check_pages = [
            {"check_runs": [{"name": "page1-ok", "conclusion": "SUCCESS"}]},
            {"check_runs": [{"name": "page2-fail", "conclusion": "FAILURE"}]},
        ]
        status_pages = [
            {"statuses": [{"context": "s1-ok", "state": "SUCCESS"}]},
            {"statuses": [{"context": "s2-err", "state": "ERROR"}]},
        ]
        self.assertEqual(
            MOD.extract_main_failures(check_pages, status_pages),
            {"page2-fail", "s2-err"},
        )


if __name__ == "__main__":
    unittest.main()
