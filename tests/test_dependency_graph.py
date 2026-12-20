"""Offline unit tests for scripts/build_dependency_graph.py and registry artifacts."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_dependency_graph as bdg  # noqa: E402


class DependencyGraphTests(unittest.TestCase):
    def test_committed_registry_and_graph_validate_offline(self) -> None:
        errors = bdg.validate_standards_and_graph(
            ROOT / "registry" / "toolchain-standards.json",
            ROOT / "registry" / "toolchain-dependency-graph.json",
        )
        self.assertEqual(errors, [])

    def test_detect_ecosystems_and_dedup_edges(self) -> None:
        standards = {
            "schema_version": 1,
            "standards": {"universal": {}, "ecosystems": {}},
            "variations": [
                {
                    "repository": "edithatogo/alpha",
                    "subject": "codemod",
                    "standard": "ast-grep",
                    "actual": "openrewrite",
                    "rationale": "JVM repo",
                    "owner": "edithatogo",
                    "review_after": "2027-06-20",
                }
            ],
        }
        raw_repos = [
            {"name": "alpha", "visibility": "PUBLIC"},
            {"name": "repository-standards", "visibility": "PUBLIC"},
            {"name": "renovate-config", "visibility": "PUBLIC"},
        ]
        details = [
            {
                "name": "alpha",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
                "build_gradle": {"__typename": "Blob"},
                "renovate_json": {"text": '{"extends":["github>edithatogo/renovate-config"]}'},
                "merge_reconcile": {
                    "text": (
                        "uses: edithatogo/repository-standards/.github/workflows/"
                        "reusable-merge-conflict-reconcile.yml@deadbeef\n"
                        "uses: edithatogo/repository-standards/.github/workflows/"
                        "reusable-merge-conflict-reconcile.yml@deadbeef"
                    )
                },
            },
            {
                "name": "repository-standards",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
                "pyproject": {"__typename": "Blob"},
                "merge_reconcile": {"text": ""},
                "dependabot_yml": {"__typename": "Blob"},
            },
            {
                "name": "renovate-config",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
                "package_json": {"__typename": "Blob"},
                "merge_reconcile": {"text": ""},
            },
        ]
        graph = bdg.build_graph(standards, raw_repos=raw_repos, repo_details=details)
        self.assertEqual(graph["summary"]["total_repositories"], 3)
        self.assertEqual(graph["summary"]["by_ecosystem"], {"javascript_typescript": 1, "jvm_android": 1, "python": 1})
        self.assertEqual(
            graph["edges"],
            [
                {"from": "edithatogo/alpha", "to": "edithatogo/renovate-config", "kind": "renovate_preset"},
                {"from": "edithatogo/alpha", "to": "edithatogo/repository-standards", "kind": "workflow_reuse"},
            ],
        )
        alpha = next(r for r in graph["repositories"] if r["repository"] == "edithatogo/alpha")
        self.assertTrue(alpha["has_variation_annotation"])
        self.assertEqual(
            graph["unannotated_drift"],
            [
                {
                    "detail": ".github/dependabot.yml present without renovate.json",
                    "issue": "dependabot_without_renovate",
                    "repository": "edithatogo/repository-standards",
                }
            ],
        )

    def test_validate_rejects_bad_variation_date_and_unknown_edge(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            sp = t / "standards.json"
            gp = t / "graph.json"
            sp.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "variations": [
                            {
                                "repository": "edithatogo/a",
                                "subject": "s",
                                "standard": "std",
                                "actual": "act",
                                "rationale": "r",
                                "owner": "edithatogo",
                                "review_after": "not-a-date",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            gp.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "summary": {"total_repositories": 1, "internal_edges": 1},
                        "repositories": [{"repository": "edithatogo/a"}],
                        "edges": [{"from": "edithatogo/a", "to": "edithatogo/missing", "kind": "x"}],
                    }
                ),
                encoding="utf-8",
            )
            errs = bdg.validate_standards_and_graph(sp, gp)
            self.assertEqual(len(errs), 2)


if __name__ == "__main__":
    unittest.main()
