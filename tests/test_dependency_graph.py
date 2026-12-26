"""Offline unit tests for scripts/build_dependency_graph.py and registry/toolchain-standards.json."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_dependency_graph as bdg  # noqa: E402


class DependencyGraphTests(unittest.TestCase):
    def test_committed_standards_validate_offline(self) -> None:
        errors = bdg.validate_standards_and_graph(
            ROOT / "registry" / "toolchain-standards.json",
            None,
        )
        self.assertEqual(errors, [])

    def test_renovate_variants_and_structured_edges(self) -> None:
        standards = {
            "schema_version": 1,
            "standards": {"universal": {}, "ecosystems": {}},
            "variations": [],
        }
        raw_repos = [
            {"name": "alpha", "visibility": "PUBLIC"},
            {"name": "beta", "visibility": "PUBLIC"},
            {"name": "renovate-config", "visibility": "PUBLIC"},
            {"name": "repository-standards", "visibility": "PUBLIC"},
        ]
        details = [
            {
                "name": "alpha",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
                "gh_renovate_json5": {
                    "text": (
                        '{\n'
                        '  // comment\n'
                        '  "extends": ["github>edithatogo/renovate-config"],\n'
                        '  "packageRules": [{"matchPackageNames": ["edithatogo/beta"], "enabled": false}],\n'
                        '}\n'
                    )
                },
                "dependabot_yml": {"__typename": "Blob"},
                "merge_reconcile": {
                    "text": "uses: edithatogo/repository-standards/.github/workflows/reusable-merge-conflict-reconcile.yml@deadbeef\n"
                },
                "dependencyGraphManifests": {
                    "nodes": [
                        {
                            "filename": "package.json",
                            "dependencies": {"nodes": [{"packageName": "edithatogo/beta"}]},
                        }
                    ]
                },
            },
            {
                "name": "beta",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
                "package_json": {"__typename": "Blob"},
            },
            {
                "name": "renovate-config",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
            },
            {
                "name": "repository-standards",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
            },
        ]
        graph = bdg.build_graph(standards, raw_repos=raw_repos, repo_details=details)
        alpha = next(r for r in graph["repositories"] if r["repository"] == "edithatogo/alpha")
        self.assertTrue(alpha["controls"]["renovate"])
        self.assertTrue(alpha["controls"]["dependabot_yml"])
        self.assertEqual(
            graph["edges"],
            [
                {"from": "edithatogo/alpha", "to": "edithatogo/beta", "kind": "manifest_dependency"},
                {"from": "edithatogo/alpha", "to": "edithatogo/renovate-config", "kind": "renovate_preset"},
                {"from": "edithatogo/alpha", "to": "edithatogo/repository-standards", "kind": "workflow_reuse"},
            ],
        )
        # Ensure disabled packageRules mention of beta does NOT emit a renovate_preset edge.
        self.assertNotIn(
            {"from": "edithatogo/alpha", "to": "edithatogo/beta", "kind": "renovate_preset"},
            graph["edges"],
        )
        self.assertIn(
            {
                "repository": "edithatogo/alpha",
                "issue": "dual_updater",
                "detail": "Both Renovate config and .github/dependabot.yml/.yaml present",
            },
            graph["unannotated_drift"],
        )

    def test_unavailable_repository_is_retained(self) -> None:
        standards = {"schema_version": 1, "standards": {}, "variations": []}
        raw_repos = [
            {"name": "present", "visibility": "PUBLIC"},
            {"name": "vanished", "visibility": "PUBLIC"},
        ]
        details = [
            {"name": "present", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}},
            None,
        ]
        graph = bdg.build_graph(standards, raw_repos=raw_repos, repo_details=details)
        self.assertEqual(graph["summary"]["total_repositories"], 2)
        self.assertEqual(graph["summary"]["unavailable_repositories"], 1)
        vanished = next(r for r in graph["repositories"] if r["repository"] == "edithatogo/vanished")
        self.assertEqual(vanished["status"], "unavailable")

    def test_validate_rejects_truncated_graph(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            sp = t / "standards.json"
            gp = t / "graph.json"
            sp.write_text(json.dumps({"schema_version": 1, "standards": {}, "variations": []}), encoding="utf-8")
            gp.write_text(
                json.dumps({"schema_version": 1, "summary": {"total_repositories": 0, "internal_edges": 0}}),
                encoding="utf-8",
            )
            errs = bdg.validate_standards_and_graph(sp, gp)
            self.assertGreater(len(errs), 3)

    def test_refuses_private_output_inside_registry(self) -> None:
        rc = bdg.main([
            "--include-private",
            "--graph-out",
            str(ROOT / "registry" / "should-not-exist.json"),
        ])
        self.assertEqual(rc, 2)

    def test_json5_unquoted_keys_and_single_quotes(self) -> None:
        text = "{\n  // preset\n  extends: ['github>edithatogo/renovate-config'],\n}\n"
        edges = bdg.extract_renovate_extends_edges("alpha", text, {"alpha", "renovate-config"})
        self.assertEqual(
            edges,
            [{"from": "edithatogo/alpha", "to": "edithatogo/renovate-config", "kind": "renovate_preset"}],
        )

    def test_managed_caller_satisfies_merge_conflict_and_workflow_edge(self) -> None:
        standards = {"schema_version": 1, "standards": {}, "variations": []}
        raw_repos = [
            {"name": "alpha", "visibility": "PUBLIC"},
            {"name": "repository-standards", "visibility": "PUBLIC"},
        ]
        details = [
            {
                "name": "alpha",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
                "standards_automation": {
                    "text": (
                        "uses: edithatogo/repository-standards/.github/workflows/reusable-merge-conflict-reconcile.yml@deadbeef\n"
                        "uses: edithatogo/repository-standards/.github/actions/privacy-secrets@deadbeef\n"
                    )
                },
                "dependencyGraphManifests": {
                    "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                    "nodes": [],
                },
            },
            {"name": "repository-standards", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}},
        ]
        graph = bdg.build_graph(standards, raw_repos=raw_repos, repo_details=details)
        alpha = next(r for r in graph["repositories"] if r["repository"] == "edithatogo/alpha")
        self.assertTrue(alpha["controls"]["merge_conflict_reconcile"])
        self.assertTrue(alpha["controls"]["privacy_secrets"])
        self.assertIn(
            {"from": "edithatogo/alpha", "to": "edithatogo/repository-standards", "kind": "workflow_reuse"},
            graph["edges"],
        )
        self.assertIn("incomplete_dependency_graph", {d["issue"] for d in graph["unannotated_drift"]})

    def test_manifest_dependency_requires_owner_match_and_flags_oversized(self) -> None:
        standards = {"schema_version": 1, "standards": {}, "variations": []}
        raw_repos = [
            {"name": "alpha", "visibility": "PUBLIC"},
            {"name": "beta", "visibility": "PUBLIC"},
            {"name": "tobac", "visibility": "PUBLIC"},
        ]
        details = [
            {
                "name": "alpha",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
                "dependencyGraphManifests": {
                    "pageInfo": {"hasNextPage": False, "endCursor": None},
                    "nodes": [
                        {
                            "filename": "pyproject.toml",
                            "exceedsMaxSize": False,
                            "parseable": True,
                            "dependencies": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [
                                    # Third-party repo sharing name with estate repo 'tobac' -> no edge
                                    {"packageName": "tobac", "repository": {"nameWithOwner": "other-org/tobac"}},
                                    # Unqualified bare name with no repository -> no edge
                                    {"packageName": "tobac", "repository": None},
                                    # Matching estate owner repository -> edge emitted
                                    {"packageName": "beta-pkg", "repository": {"nameWithOwner": "edithatogo/beta"}},
                                ],
                            },
                        },
                        {
                            "filename": "package-lock.json",
                            "exceedsMaxSize": True,
                            "parseable": False,
                            "dependencies": None,
                        },
                    ],
                },
            },
            {"name": "beta", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}},
            {"name": "tobac", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}},
        ]
        graph = bdg.build_graph(standards, raw_repos=raw_repos, repo_details=details)
        self.assertEqual(
            graph["edges"],
            [{"from": "edithatogo/alpha", "to": "edithatogo/beta", "kind": "manifest_dependency"}],
        )
        self.assertIn("incomplete_dependency_graph", {d["issue"] for d in graph["unannotated_drift"]})

    def test_null_dependency_graph_manifests_preserved_as_incomplete(self) -> None:
        node = {"name": "alpha", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}, "dependencyGraphManifests": None}
        bdg._paginate_manifests("alpha", node)
        self.assertIsNone(node["dependencyGraphManifests"])
        standards = {"schema_version": 1, "standards": {}, "variations": []}
        graph = bdg.build_graph(standards, raw_repos=[{"name": "alpha", "visibility": "PUBLIC"}], repo_details=[node])
        self.assertIn(
            {
                "repository": "edithatogo/alpha",
                "issue": "incomplete_dependency_graph",
                "detail": "dependencyGraphManifests was unavailable (null)",
            },
            graph["unannotated_drift"],
        )

    def test_null_subsequent_manifest_and_dep_pages_preserve_incomplete(self) -> None:
        orig_gql = bdg.gql
        try:
            # 1. Subsequent manifest page returns null repository
            bdg.gql = lambda _query, **_kw: {"repository": None}
            node = {
                "name": "alpha",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
                "dependencyGraphManifests": {
                    "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                    "nodes": [],
                },
            }
            bdg._paginate_manifests("alpha", node)
            self.assertTrue(node["dependencyGraphManifests"]["pageInfo"]["hasNextPage"])
            graph = bdg.build_graph(
                {"schema_version": 1, "standards": {}, "variations": []},
                raw_repos=[{"name": "alpha", "visibility": "PUBLIC"}],
                repo_details=[node],
            )
            self.assertIn("incomplete_dependency_graph", {d["issue"] for d in graph["unannotated_drift"]})

            # 2. Subsequent dependency page returns manifest with null dependencies
            bdg.gql = lambda _query, **_kw: {
                "repository": {
                    "dependencyGraphManifests": {
                        "nodes": [{"filename": "Cargo.toml", "dependencies": None}]
                    }
                }
            }
            manifest = {
                "filename": "Cargo.toml",
                "exceedsMaxSize": False,
                "parseable": True,
                "dependencies": {
                    "pageInfo": {"hasNextPage": True, "endCursor": "d1"},
                    "nodes": [],
                },
            }
            bdg._paginate_manifest_deps("alpha", manifest)
            self.assertTrue(manifest["dependencies"]["pageInfo"]["hasNextPage"])
            node2 = {
                "name": "alpha",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
                "dependencyGraphManifests": {
                    "pageInfo": {"hasNextPage": False, "endCursor": None},
                    "nodes": [manifest],
                },
            }
            graph2 = bdg.build_graph(
                {"schema_version": 1, "standards": {}, "variations": []},
                raw_repos=[{"name": "alpha", "visibility": "PUBLIC"}],
                repo_details=[node2],
            )
            self.assertIn("incomplete_dependency_graph", {d["issue"] for d in graph2["unannotated_drift"]})
        finally:
            bdg.gql = orig_gql



    def test_initial_null_manifest_dependencies_flagged_incomplete(self) -> None:
        standards = {"schema_version": 1, "standards": {}, "variations": []}
        node = {
            "name": "alpha",
            "visibility": "PUBLIC",
            "defaultBranchRef": {"name": "main"},
            "dependencyGraphManifests": {
                "pageInfo": {"hasNextPage": False, "endCursor": None},
                "nodes": [
                    {
                        "filename": "Cargo.toml",
                        "exceedsMaxSize": False,
                        "parseable": True,
                        "dependencies": None,
                    }
                ],
            },
        }
        bdg._paginate_manifests("alpha", node)
        graph = bdg.build_graph(
            standards,
            raw_repos=[{"name": "alpha", "visibility": "PUBLIC"}],
            repo_details=[node],
        )
        self.assertIn("incomplete_dependency_graph", {d["issue"] for d in graph["unannotated_drift"]})


    def test_extract_third_party_variations_groups_graphql_requirements(self) -> None:
        standards = {"schema_version": 1, "standards": {}, "variations": []}
        alpha = {
            "name": "alpha",
            "visibility": "PUBLIC",
            "defaultBranchRef": {"name": "main"},
            "dependencyGraphManifests": {
                "pageInfo": {"hasNextPage": False, "endCursor": None},
                "nodes": [
                    {
                        "filename": "pyproject.toml",
                        "exceedsMaxSize": False,
                        "parseable": True,
                        "dependencies": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {"packageName": "pypdf", "packageManager": "PIP", "requirements": ">= 6,< 7", "repository": {"nameWithOwner": "py-pdf/pypdf"}},
                                {"packageName": "single-repo-only", "packageManager": "PIP", "requirements": "== 1.0", "repository": None},
                                {"packageName": "single-repo-only", "packageManager": "PIP", "requirements": "== 2.0", "repository": None},
                                {"packageName": "edithatogo/beta", "packageManager": "ACTIONS", "requirements": "v1", "repository": None},
                                {"packageName": "aligned", "packageManager": "PIP", "requirements": "== 1.0", "repository": None},
                                {"packageName": "internal-pkg", "packageManager": "PIP", "requirements": "== 0.1", "repository": {"nameWithOwner": "edithatogo/beta"}},
                            ],
                        },
                    }
                ],
            },
        }
        beta = {
            "name": "beta",
            "visibility": "PUBLIC",
            "defaultBranchRef": {"name": "main"},
            "dependencyGraphManifests": {
                "pageInfo": {"hasNextPage": False, "endCursor": None},
                "nodes": [
                    {
                        "filename": "pyproject.toml",
                        "exceedsMaxSize": False,
                        "parseable": True,
                        "dependencies": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [
                                {"packageName": "pypdf", "packageManager": "PIP", "requirements": ">= 7,< 8", "repository": {"nameWithOwner": "py-pdf/pypdf"}},
                                {"packageName": "edithatogo/beta", "packageManager": "ACTIONS", "requirements": "v2", "repository": None},
                                {"packageName": "aligned", "packageManager": "PIP", "requirements": "== 1.0", "repository": None},
                            ],
                        },
                    }
                ],
            },
        }
        graph = bdg.build_graph(
            standards,
            raw_repos=[{"name": "alpha", "visibility": "PUBLIC"}, {"name": "beta", "visibility": "PUBLIC"}],
            repo_details=[alpha, beta],
        )
        self.assertEqual(graph["summary"]["third_party_variation_count"], 1)
        self.assertEqual(
            graph["third_party_version_variations"],
            [
                {
                    "package_manager": "PIP",
                    "package_name": "pypdf",
                    "versions": {
                        ">= 6,< 7": ["edithatogo/alpha"],
                        ">= 7,< 8": ["edithatogo/beta"],
                    },
                }
            ],
        )

    def test_gql_retries_transient_errors_with_exponential_backoff(self) -> None:
        import subprocess
        from unittest import mock

        responses = [
            subprocess.CompletedProcess(["gh"], 1, stdout="", stderr="HTTP 502: Bad Gateway"),
            subprocess.TimeoutExpired(["gh"], 60.0),
            subprocess.CompletedProcess(["gh"], 0, stdout="not json", stderr=""),
            subprocess.CompletedProcess(
                ["gh"], 0, stdout=json.dumps({"data": None, "errors": [{"message": "Something went wrong"}]}), stderr=""
            ),
        ]
        sleeps: list[float] = []
        with (
            mock.patch.object(bdg.subprocess, "run", side_effect=responses) as run_mock,
            mock.patch.object(bdg.time, "sleep", side_effect=sleeps.append),
        ):
            with self.assertRaisesRegex(RuntimeError, "GraphQL error"):
                bdg.gql("query { viewer { login } }", retries=4)
        self.assertEqual(run_mock.call_count, 4)
        self.assertEqual(sleeps, [2, 4, 8])

        sleeps.clear()
        with (
            mock.patch.object(
                bdg.subprocess,
                "run",
                side_effect=[
                    subprocess.CompletedProcess(["gh"], 1, stdout="", stderr="HTTP 503 Service Unavailable"),
                    subprocess.CompletedProcess(
                        ["gh"], 0, stdout=json.dumps({"data": {"ok": True}}), stderr=""
                    ),
                ],
            ) as run_mock,
            mock.patch.object(bdg.time, "sleep", side_effect=sleeps.append),
        ):
            self.assertEqual(bdg.gql("query { ok }"), {"ok": True})
        self.assertEqual(run_mock.call_count, 2)
        self.assertEqual(sleeps, [2])

    def test_gql_fails_immediately_on_permanent_or_rate_limit_error_and_redacts(self) -> None:
        import subprocess
        from unittest import mock

        for msg in (
            "HTTP 401: Bad credentials",
            "HTTP 429: rate limit exceeded ghp_secret1234567890",
        ):
            with (
                self.subTest(msg=msg),
                mock.patch.object(
                    bdg.subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess(["gh"], 1, stdout="", stderr=msg),
                ) as run_mock,
                mock.patch.object(bdg.time, "sleep") as sleep_mock,
            ):
                with self.assertRaises(RuntimeError) as ctx:
                    bdg.gql("query { viewer { login } }")
                self.assertEqual(run_mock.call_count, 1)
                sleep_mock.assert_not_called()
                self.assertNotIn("ghp_secret1234567890", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
