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

    def test_json5_does_not_normalize_string_contents(self) -> None:
        for text in (
            '{extends: ["local>edithatogo/sample,}"], // comment\n}',
            "{extends: ['local>edithatogo/sample,}'],}",
            '{"extends": ["local>edithatogo/sample,}"]}',
        ):
            with self.subTest(text=text):
                self.assertEqual(bdg._parse_renovate_config(text), {"extends": ["local>edithatogo/sample,}"]})

    def test_json5_preserves_literals_and_full_grammar(self) -> None:
        text = r'''{
            // Comments and trailing commas must not rewrite string contents.
            extends: ["local>edithatogo/sample,}",],
            literal: ',] // /* */',
            escaped: 'can\'t "quote" \\path',
            café: '\u2603',
            \u006bey: 'value',
            continued: 'line\
break',
            /* JSON5 numeric syntax */ numbers: [0x10, +2, .5, 1.,],
        }'''
        self.assertEqual(bdg._parse_renovate_config(text), {
            "extends": ["local>edithatogo/sample,}"],
            "literal": ",] // /* */",
            "escaped": 'can\'t "quote" \\path',
            "café": "☃",
            "key": "value",
            "continued": "linebreak",
            "numbers": [16, 2, 0.5, 1.0],
        })

    def test_renovate_parser_rejects_ambiguous_nonfinite_and_incomplete_input(self) -> None:
        for text in (
            '{"extends": [], "extends": ["local>edithatogo/beta"]}',
            r'{nested: {key: 1, \u006bey: 2}}',
            '{value: NaN}', '{"value": Infinity}', '{value: -Infinity}',
            '{nested: [1e9999]}', '{nested: [-1e9999]}',
            '{extends: [', '{} /* unclosed', '{} trailing', '{} {}',
            '', 'null', '[]', '"string"',
        ):
            with self.subTest(text=text):
                self.assertIsNone(bdg._parse_renovate_config(text))

    def test_renovate_parse_failure_remains_observable(self) -> None:
        for blob in ({"text": "{extends: ["}, {"text": ""}, {"text": None}, {}):
            with self.subTest(blob=blob):
                graph = bdg.build_graph(
                    {"schema_version": 1, "standards": {}, "variations": []},
                    raw_repos=[{"name": name, "visibility": "PUBLIC"} for name in ("alpha", "beta")],
                    repo_details=[
                        {
                            "name": "alpha", "visibility": "PUBLIC", "renovate_json5": blob,
                            "merge_reconcile": {"text": "uses: edithatogo/beta/.github/workflows/check.yml@deadbeef"},
                            "dependencyGraphManifests": {"nodes": [{"dependencies": {"nodes": [
                                {"packageName": "edithatogo/beta"},
                            ]}}]},
                        },
                        {"name": "beta", "visibility": "PUBLIC"},
                    ],
                )
                self.assertTrue(graph["repositories"][0]["controls"]["renovate"])
                self.assertIn("renovate_parse_error", {item["issue"] for item in graph["unannotated_drift"]})
                self.assertEqual({edge["kind"] for edge in graph["edges"]}, {"manifest_dependency", "workflow_reuse"})

    def test_renovate_parser_size_and_depth_limits(self) -> None:
        at_limit = '{"value":"' + 'a' * (64 * 1024 - len('{"value":""}')) + '"}'
        self.assertIsNotNone(bdg._parse_renovate_config(at_limit))
        self.assertIsNone(bdg._parse_renovate_config(at_limit + ' '))
        self.assertIsNone(bdg._parse_renovate_config(at_limit.replace('a', 'é')))
        self.assertIsNotNone(bdg._parse_renovate_config('{value:' + '[' * 31 + '0' + ']' * 31 + '}'))
        self.assertIsNone(bdg._parse_renovate_config('{value:' + '[' * 32 + '0' + ']' * 32 + '}'))
        self.assertIsNone(bdg._parse_renovate_config('{value:' + '[' * 2000 + '0' + ']' * 2000 + '}'))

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

    def test_paginate_manifest_deps_uses_node_id_query_when_id_present(self) -> None:
        from unittest import mock

        seen_queries: list[tuple[str, bool]] = []
        pages = [
            {
                "node": {
                    "dependencies": {
                        "pageInfo": {"hasNextPage": True, "endCursor": "c2"},
                        "nodes": [
                            {"packageName": "pkg2", "packageManager": "PIP", "requirements": "==2.0", "repository": None},
                        ],
                    }
                }
            },
            {
                "node": {
                    "dependencies": {
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                        "nodes": [
                            {"packageName": "pkg3", "packageManager": "PIP", "requirements": "==3.0", "repository": None},
                        ],
                    }
                }
            },
        ]

        def fake_gql(query: str, **kwargs: object) -> dict[str, object]:
            seen_queries.append((query, bool(kwargs.get("hawkeye"))))
            return pages[len(seen_queries) - 1]

        manifest = {
            "id": "DGM_123",
            "filename": "requirements.txt",
            "exceedsMaxSize": False,
            "parseable": True,
            "dependencies": {
                "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                "nodes": [
                    {"packageName": "pkg1", "packageManager": "PIP", "requirements": "==1.0", "repository": None},
                ],
            },
        }
        with mock.patch.object(bdg, "gql", side_effect=fake_gql):
            bdg._paginate_manifest_deps("alpha", manifest)

        self.assertEqual(len(seen_queries), 2)
        for query, hawkeye in seen_queries:
            self.assertTrue(hawkeye)
            self.assertIn('node(id: "DGM_123")', query)
            self.assertIn("dependencies(first: 100, after:", query)
            self.assertNotIn("dependencyGraphManifests(first: 100)", query)
        self.assertIn('after: "c1"', seen_queries[0][0])
        self.assertIn('after: "c2"', seen_queries[1][0])
        self.assertEqual(
            [d["packageName"] for d in manifest["dependencies"]["nodes"]],
            ["pkg1", "pkg2", "pkg3"],
        )
        self.assertFalse(manifest["dependencies"]["pageInfo"]["hasNextPage"])

    def test_paginate_manifest_deps_node_id_null_or_transient_error_preserves_incomplete(self) -> None:
        from unittest import mock

        for effect in (
            {"node": None},
            RuntimeError("HTTP 502: Bad Gateway"),
        ):
            with self.subTest(effect=effect):
                manifest = {
                    "id": "DGM_999",
                    "filename": "Cargo.toml",
                    "exceedsMaxSize": False,
                    "parseable": True,
                    "dependencies": {
                        "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                        "nodes": [],
                    },
                }
                if isinstance(effect, Exception):
                    patcher = mock.patch.object(bdg, "gql", side_effect=effect)
                else:
                    patcher = mock.patch.object(bdg, "gql", return_value=effect)
                with patcher:
                    bdg._paginate_manifest_deps("alpha", manifest)
                self.assertTrue(manifest["dependencies"]["pageInfo"]["hasNextPage"])
                self.assertIsNone(manifest["dependencies"]["pageInfo"]["endCursor"])
                node = {
                    "name": "alpha",
                    "visibility": "PUBLIC",
                    "defaultBranchRef": {"name": "main"},
                    "dependencyGraphManifests": {
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                        "nodes": [manifest],
                    },
                }
                graph = bdg.build_graph(
                    {"schema_version": 1, "standards": {}, "variations": []},
                    raw_repos=[{"name": "alpha", "visibility": "PUBLIC"}],
                    repo_details=[node],
                )
                self.assertIn("incomplete_dependency_graph", {d["issue"] for d in graph["unannotated_drift"]})

    def test_fetch_repo_details_decouples_metadata_and_preserves_repo_on_manifest_error(self) -> None:
        from unittest import mock

        raw_repos = [
            {"name": "alpha", "visibility": "PUBLIC"},
            {"name": "beta", "visibility": "PUBLIC"},
            {"name": "gamma", "visibility": "PUBLIC"},
        ]
        for workers in (1, 2):
            with self.subTest(workers=workers):
                calls: list[tuple[str, bool]] = []
                sbom_calls: list[str] = []

                def fake_gql(query: str, **kwargs: object) -> dict[str, object]:
                    hawkeye = bool(kwargs.get("hawkeye"))
                    calls.append((query, hawkeye))
                    if not hawkeye:
                        self.assertNotIn("dependencyGraphManifests", query)
                        return {
                            "r0": {"name": "alpha", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}},
                            "r1": {"name": "beta", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}},
                            "r2": {"name": "gamma", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}},
                        }
                    self.assertIn("dependencyGraphManifests(first: 100)", query)
                    self.assertNotIn("dependencies(", query)
                    if '"alpha"' in query:
                        raise RuntimeError("HTTP 502: Bad Gateway")
                    return {
                        "repository": {
                            "dependencyGraphManifests": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": [{"filename": "pyproject.toml", "exceedsMaxSize": False, "parseable": True}],
                            }
                        }
                    }

                def fake_rest_get(endpoint: str, **_kwargs: object) -> dict[str, object]:
                    sbom_calls.append(endpoint)
                    if "/gamma/" in endpoint:
                        raise RuntimeError("HTTP 404: Not Found")
                    return {"sbom": {"documentDescribes": [], "packages": []}}

                with (
                    mock.patch.object(bdg, "gql", side_effect=fake_gql),
                    mock.patch.object(bdg, "rest_get", side_effect=fake_rest_get),
                ):
                    details = bdg._fetch_repo_details(raw_repos, max_workers=workers)

                meta_calls = [c for c in calls if not c[1]]
                manifest_calls = [c for c in calls if c[1]]
                self.assertEqual(len(meta_calls), 1)
                self.assertEqual(len(manifest_calls), 3)
                self.assertEqual(len(sbom_calls), 2)
                self.assertIsNotNone(details["alpha"])
                self.assertIsNone(details["alpha"]["dependencyGraphManifests"])
                self.assertEqual(len(details["beta"]["dependencyGraphManifests"]["nodes"]), 1)
                self.assertIsNone(details["gamma"]["dependencyGraphManifests"])

                graph = bdg.build_graph(
                    {"schema_version": 1, "standards": {}, "variations": []},
                    raw_repos=raw_repos,
                    repo_details=[details["alpha"], details["beta"], details["gamma"]],
                )
                for missing in ("alpha", "gamma"):
                    row = next(r for r in graph["repositories"] if r["repository"] == f"edithatogo/{missing}")
                    self.assertEqual(row["status"], "observed")
                    self.assertIn(
                        {
                            "repository": f"edithatogo/{missing}",
                            "issue": "incomplete_dependency_graph",
                            "detail": "dependencyGraphManifests was unavailable (null)",
                        },
                        graph["unannotated_drift"],
                    )
                self.assertEqual(graph["summary"]["unavailable_repositories"], 0)

    def test_fetch_repo_details_propagates_fatal_auth_or_rate_limit_error(self) -> None:
        from unittest import mock

        raw_repos = [
            {"name": "alpha", "visibility": "PUBLIC"},
            {"name": "beta", "visibility": "PUBLIC"},
        ]
        # 1. Fatal error in metadata phase
        with mock.patch.object(bdg, "gql", side_effect=RuntimeError("HTTP 429: rate limit exceeded")):
            with self.assertRaisesRegex(RuntimeError, "HTTP 429"):
                bdg._fetch_repo_details(raw_repos, max_workers=2)

        # 2. Fatal error in manifest header phase
        def fake_gql(query: str, **kwargs: object) -> dict[str, object]:
            if not kwargs.get("hawkeye"):
                return {
                    "r0": {"name": "alpha", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}},
                    "r1": {"name": "beta", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}},
                }
            raise RuntimeError("HTTP 429: rate limit exceeded")

        with mock.patch.object(bdg, "gql", side_effect=fake_gql):
            with self.assertRaisesRegex(RuntimeError, "HTTP 429"):
                bdg._fetch_repo_details(raw_repos, max_workers=2)

        # 3. Fatal error in REST SBOM phase
        def ok_gql(_query: str, **kwargs: object) -> dict[str, object]:
            if not kwargs.get("hawkeye"):
                return {
                    "r0": {"name": "alpha", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}},
                    "r1": {"name": "beta", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}},
                }
            return {
                "repository": {
                    "dependencyGraphManifests": {
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                        "nodes": [],
                    }
                }
            }

        with (
            mock.patch.object(bdg, "gql", side_effect=ok_gql),
            mock.patch.object(bdg, "rest_get", side_effect=RuntimeError("HTTP 403: forbidden")),
        ):
            with self.assertRaisesRegex(RuntimeError, "HTTP 403"):
                bdg._fetch_repo_details(raw_repos, max_workers=2)

    def test_gql_raises_immediately_on_fatal_error_in_partial_payload(self) -> None:
        import subprocess
        from unittest import mock

        for err_entry in (
            {"type": "RATE_LIMITED", "message": "API rate limit exceeded"},
            {"type": "FORBIDDEN", "message": "Resource not accessible by integration"},
        ):
            with (
                self.subTest(err_entry=err_entry),
                mock.patch.object(
                    bdg.subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess(
                        ["gh"],
                        0,
                        stdout=json.dumps({"data": {"node": None}, "errors": [err_entry]}),
                        stderr="",
                    ),
                ) as run_mock,
                mock.patch.object(bdg.time, "sleep") as sleep_mock,
            ):
                with self.assertRaisesRegex(RuntimeError, "GraphQL error"):
                    bdg.gql("query { node(id: \"x\") { id } }")
                self.assertEqual(run_mock.call_count, 1)
                sleep_mock.assert_not_called()

    def test_pagination_breaks_fail_closed_on_repeated_cursor(self) -> None:
        from unittest import mock

        # 1. node(id) dep pagination
        manifest = {
            "id": 'DGM_"quoted"',
            "filename": "requirements.txt",
            "exceedsMaxSize": False,
            "parseable": True,
            "dependencies": {
                "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                "nodes": [],
            },
        }
        seen_queries: list[str] = []

        def repeat_node_gql(query: str, **_kw: object) -> dict[str, object]:
            seen_queries.append(query)
            return {
                "node": {
                    "dependencies": {
                        "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                        "nodes": [],
                    }
                }
            }

        with mock.patch.object(bdg, "gql", side_effect=repeat_node_gql):
            bdg._paginate_manifest_deps("alpha", manifest)
        self.assertEqual(len(seen_queries), 1)
        self.assertIn(json.dumps('DGM_"quoted"'), seen_queries[0])
        self.assertTrue(manifest["dependencies"]["pageInfo"]["hasNextPage"])
        self.assertIsNone(manifest["dependencies"]["pageInfo"]["endCursor"])

        # 2. manifest list pagination
        node = {
            "dependencyGraphManifests": {
                "pageInfo": {"hasNextPage": True, "endCursor": "m1"},
                "nodes": [],
            }
        }
        with mock.patch.object(
            bdg,
            "gql",
            return_value={
                "repository": {
                    "dependencyGraphManifests": {
                        "pageInfo": {"hasNextPage": True, "endCursor": "m1"},
                        "nodes": [],
                    }
                }
            },
        ) as gql_mock:
            bdg._paginate_manifests("alpha", node)
        self.assertEqual(gql_mock.call_count, 1)
        self.assertTrue(node["dependencyGraphManifests"]["pageInfo"]["hasNextPage"])
        self.assertIsNone(node["dependencyGraphManifests"]["pageInfo"]["endCursor"])

    def test_paginate_errors_transient_vs_fatal_across_paths(self) -> None:
        from unittest import mock

        # 1. _paginate_manifests transient preserves incomplete; fatal raises
        node = {
            "dependencyGraphManifests": {
                "pageInfo": {"hasNextPage": True, "endCursor": "m1"},
                "nodes": [],
            }
        }
        with mock.patch.object(bdg, "gql", side_effect=RuntimeError("HTTP 503 Service Unavailable")):
            bdg._paginate_manifests("alpha", node)
        self.assertTrue(node["dependencyGraphManifests"]["pageInfo"]["hasNextPage"])
        self.assertIsNone(node["dependencyGraphManifests"]["pageInfo"]["endCursor"])

        node_fatal = {
            "dependencyGraphManifests": {
                "pageInfo": {"hasNextPage": True, "endCursor": "m1"},
                "nodes": [],
            }
        }
        with mock.patch.object(bdg, "gql", side_effect=RuntimeError("HTTP 401: Bad credentials")):
            with self.assertRaisesRegex(RuntimeError, "HTTP 401"):
                bdg._paginate_manifests("alpha", node_fatal)

        # 2. _paginate_manifest_deps fatal raises on node(id) and legacy paths
        m_id = {
            "id": "DGM_1",
            "filename": "a.lock",
            "dependencies": {"pageInfo": {"hasNextPage": True, "endCursor": "d1"}, "nodes": []},
        }
        with mock.patch.object(bdg, "gql", side_effect=RuntimeError("HTTP 403: forbidden")):
            with self.assertRaisesRegex(RuntimeError, "HTTP 403"):
                bdg._paginate_manifest_deps("alpha", m_id)

        m_legacy_fatal = {
            "filename": "a.lock",
            "dependencies": {"pageInfo": {"hasNextPage": True, "endCursor": "d1"}, "nodes": []},
        }
        with mock.patch.object(bdg, "gql", side_effect=RuntimeError("HTTP 403: forbidden")):
            with self.assertRaisesRegex(RuntimeError, "HTTP 403"):
                bdg._paginate_manifest_deps("alpha", m_legacy_fatal)

        # 3. Legacy transient error preserves incomplete
        m_legacy_transient = {
            "filename": "a.lock",
            "dependencies": {"pageInfo": {"hasNextPage": True, "endCursor": "d1"}, "nodes": []},
        }
        with mock.patch.object(bdg, "gql", side_effect=RuntimeError("HTTP 502: Bad Gateway")):
            bdg._paginate_manifest_deps("alpha", m_legacy_transient)
        self.assertTrue(m_legacy_transient["dependencies"]["pageInfo"]["hasNextPage"])
        self.assertIsNone(m_legacy_transient["dependencies"]["pageInfo"]["endCursor"])

    def test_fetch_meta_chunk_fallback_and_abort_on_fatal_error(self) -> None:
        from unittest import mock

        raw_repos = [
            {"name": "alpha", "visibility": "PUBLIC"},
            {"name": "beta", "visibility": "PUBLIC"},
        ]

        # 1. Chunk query fails transiently -> falls back to single-repo queries
        def fallback_gql(query: str, **kwargs: object) -> dict[str, object]:
            if kwargs.get("hawkeye"):
                return {
                    "repository": {
                        "dependencyGraphManifests": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [],
                        }
                    }
                }
            if '"alpha"' in query and '"beta"' in query:
                raise RuntimeError("HTTP 502: Bad Gateway")
            if '"alpha"' in query:
                return {"r0": {"name": "alpha", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}}}
            raise RuntimeError("HTTP 502: Bad Gateway")

        with (
            mock.patch.object(bdg, "gql", side_effect=fallback_gql),
            mock.patch.object(bdg, "rest_get", return_value={"sbom": {"documentDescribes": [], "packages": []}}),
        ):
            details = bdg._fetch_repo_details(raw_repos, max_workers=1)
        self.assertIsNotNone(details["alpha"])
        self.assertIsNone(details["beta"])

        # 2. Fatal error during single-repo fallback propagates immediately
        def fallback_fatal_gql(query: str, **_kwargs: object) -> dict[str, object]:
            if '"alpha"' in query and '"beta"' in query:
                raise RuntimeError("HTTP 502: Bad Gateway")
            raise RuntimeError("HTTP 401: Bad credentials")

        with mock.patch.object(bdg, "gql", side_effect=fallback_fatal_gql):
            with self.assertRaisesRegex(RuntimeError, "HTTP 401"):
                bdg._fetch_repo_details(raw_repos, max_workers=1)

        # 3. Fatal manifest error cancels queued futures / skips remaining repos
        many_repos = [{"name": f"repo{i}", "visibility": "PUBLIC"} for i in range(10)]
        manifest_calls = 0

        def abort_gql(query: str, **kwargs: object) -> dict[str, object]:
            nonlocal manifest_calls
            if not kwargs.get("hawkeye"):
                return {
                    f"r{i}": {"name": f"repo{i}", "visibility": "PUBLIC", "defaultBranchRef": {"name": "main"}}
                    for i in range(10)
                }
            manifest_calls += 1
            raise RuntimeError("HTTP 429: rate limit exceeded")

        with mock.patch.object(bdg, "gql", side_effect=abort_gql):
            with self.assertRaisesRegex(RuntimeError, "HTTP 429"):
                bdg._fetch_repo_details(many_repos, max_workers=2)
        self.assertLess(manifest_calls, len(many_repos))

    def test_main_rejects_out_of_range_workers(self) -> None:
        for bad in ("0", "-1", str(bdg.MAX_WORKERS + 1)):
            with self.subTest(bad=bad), self.assertRaises(SystemExit) as ctx:
                bdg.main(["--workers", bad])
            self.assertEqual(ctx.exception.code, 2)

    def test_gql_backs_off_on_secondary_rate_limit_then_succeeds(self) -> None:
        import subprocess
        from unittest import mock

        cases = (
            subprocess.CompletedProcess(
                ["gh"],
                1,
                stdout="",
                stderr="gh: You have exceeded a secondary rate limit. Please wait a few minutes (HTTP 403)",
            ),
            subprocess.CompletedProcess(
                ["gh"],
                0,
                stdout=json.dumps(
                    {
                        "data": {"node": None},
                        "errors": [{"message": "You have exceeded a secondary rate limit"}],
                    }
                ),
                stderr="",
            ),
        )
        for first_resp in cases:
            sleeps: list[float] = []
            bdg._SECONDARY_COOLDOWN_UNTIL = 0.0
            try:
                with (
                    self.subTest(returncode=first_resp.returncode),
                    mock.patch.object(
                        bdg.subprocess,
                        "run",
                        side_effect=[
                            first_resp,
                            subprocess.CompletedProcess(
                                ["gh"],
                                0,
                                stdout=json.dumps({"data": {"ok": True}}),
                                stderr="",
                            ),
                        ],
                    ) as run_mock,
                    mock.patch.object(bdg.time, "sleep", side_effect=sleeps.append),
                ):
                    self.assertEqual(bdg.gql("query { ok }"), {"ok": True})
                    self.assertEqual(run_mock.call_count, 2)
                    self.assertEqual(sleeps, [60])
            finally:
                bdg._SECONDARY_COOLDOWN_UNTIL = 0.0

    def test_parse_sbom_dependencies_maps_purls_skips_root_and_extracts_internal_edges(self) -> None:
        alpha_sbom = {
            "sbom": {
                "documentDescribes": ["SPDXRef-Root"],
                "packages": [
                    {
                        "SPDXID": "SPDXRef-Root",
                        "name": "com.github.edithatogo/alpha",
                        "versionInfo": "main",
                        "externalRefs": [
                            {"referenceType": "purl", "referenceLocator": "pkg:github/edithatogo/alpha@main"}
                        ],
                    },
                    {
                        "SPDXID": "SPDXRef-SelfNoDescribe",
                        "name": "com.github.edithatogo/alpha",
                        "versionInfo": "main",
                        "externalRefs": [
                            {"referenceType": "purl", "referenceLocator": "pkg:github/edithatogo/alpha.git@main"}
                        ],
                    },
                    {
                        "SPDXID": "SPDXRef-Py",
                        "name": "pypdf",
                        "versionInfo": "6.1.0",
                        "externalRefs": [
                            {"referenceType": "purl", "referenceLocator": "pkg:pypi/pypdf@6.1.0"}
                        ],
                    },
                    {
                        "SPDXID": "SPDXRef-Npm",
                        "name": "@scope/pkg",
                        "versionInfo": "NOASSERTION",
                        "externalRefs": [
                            {"referenceType": "purl", "referenceLocator": "pkg:npm/%40scope/pkg@1.2.3"}
                        ],
                    },
                    {
                        "SPDXID": "SPDXRef-Cargo",
                        "name": "serde",
                        "versionInfo": "1.0.200",
                        "externalRefs": [
                            {"referenceType": "purl", "referenceLocator": "pkg:cargo/serde@1.0.200"}
                        ],
                    },
                    {
                        "SPDXID": "SPDXRef-Action",
                        "name": "Edithatogo/repository-standards/.github/actions/privacy-secrets",
                        "versionInfo": "deadbeef",
                        "externalRefs": [
                            {
                                "referenceType": "purl",
                                "referenceLocator": "pkg:githubactions/Edithatogo/repository-standards/.github/actions/privacy-secrets@deadbeef",
                            }
                        ],
                    },
                    {
                        "SPDXID": "SPDXRef-GoInternal",
                        "name": "github.com/edithatogo/beta/pkg",
                        "versionInfo": "v1.0.0",
                        "externalRefs": [
                            {
                                "referenceType": "purl",
                                "referenceLocator": "pkg:golang/github.com/edithatogo/beta/pkg@v1.0.0",
                            }
                        ],
                    },
                    {
                        "SPDXID": "SPDXRef-NoneVer",
                        "name": "left-pad",
                        "versionInfo": "NONE",
                        "externalRefs": [
                            {"referenceType": "purl", "referenceLocator": "pkg:npm/left-pad"}
                        ],
                    },
                ],
            }
        }
        beta_sbom = {
            "sbom": {
                "documentDescribes": [],
                "packages": [
                    {
                        "SPDXID": "SPDXRef-Py",
                        "name": "pypdf",
                        "versionInfo": "7.0.0",
                        "externalRefs": [
                            {"referenceType": "purl", "referenceLocator": "pkg:pypi/pypdf@7.0.0"}
                        ],
                    }
                ],
            }
        }
        alpha_deps = bdg.parse_sbom_dependencies("alpha", alpha_sbom)
        assert alpha_deps is not None
        self.assertEqual([d["packageName"] for d in alpha_deps], [
            "pypdf",
            "@scope/pkg",
            "serde",
            "Edithatogo/repository-standards/.github/actions/privacy-secrets",
            "github.com/edithatogo/beta/pkg",
            "left-pad",
        ])
        by_name = {d["packageName"]: d for d in alpha_deps}
        self.assertEqual(by_name["pypdf"]["packageManager"], "PIP")
        self.assertEqual(by_name["@scope/pkg"]["packageManager"], "NPM")
        self.assertEqual(by_name["@scope/pkg"]["requirements"], "")
        self.assertEqual(by_name["left-pad"]["requirements"], "")
        self.assertEqual(by_name["serde"]["packageManager"], "CARGO")
        self.assertEqual(
            by_name["Edithatogo/repository-standards/.github/actions/privacy-secrets"]["repository"],
            {"nameWithOwner": "edithatogo/repository-standards"},
        )
        self.assertEqual(
            by_name["github.com/edithatogo/beta/pkg"]["repository"],
            {"nameWithOwner": "edithatogo/beta"},
        )
        self.assertIsNone(bdg.parse_sbom_dependencies("alpha", {}))

        raw_repos = [
            {"name": "alpha", "visibility": "PUBLIC"},
            {"name": "beta", "visibility": "PUBLIC"},
            {"name": "repository-standards", "visibility": "PUBLIC"},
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
                            "filename": "dependency-graph/sbom",
                            "exceedsMaxSize": False,
                            "parseable": True,
                            "dependencies": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": alpha_deps,
                            },
                        }
                    ],
                },
            },
            {
                "name": "beta",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
                "dependencyGraphManifests": {
                    "pageInfo": {"hasNextPage": False, "endCursor": None},
                    "nodes": [
                        {
                            "filename": "dependency-graph/sbom",
                            "exceedsMaxSize": False,
                            "parseable": True,
                            "dependencies": {
                                "pageInfo": {"hasNextPage": False, "endCursor": None},
                                "nodes": bdg.parse_sbom_dependencies("beta", beta_sbom) or [],
                            },
                        }
                    ],
                },
            },
            {
                "name": "repository-standards",
                "visibility": "PUBLIC",
                "defaultBranchRef": {"name": "main"},
                "dependencyGraphManifests": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []},
            },
        ]
        graph = bdg.build_graph(
            {"schema_version": 1, "standards": {}, "variations": []},
            raw_repos=raw_repos,
            repo_details=details,
        )
        self.assertEqual(
            graph["edges"],
            [
                {"from": "edithatogo/alpha", "to": "edithatogo/beta", "kind": "manifest_dependency"},
                {"from": "edithatogo/alpha", "to": "edithatogo/repository-standards", "kind": "manifest_dependency"},
            ],
        )
        self.assertEqual(
            graph["third_party_version_variations"],
            [
                {
                    "package_manager": "PIP",
                    "package_name": "pypdf",
                    "versions": {
                        "6.1.0": ["edithatogo/alpha"],
                        "7.0.0": ["edithatogo/beta"],
                    },
                }
            ],
        )

    def test_rest_get_retries_transient_and_secondary_limit_and_fails_fast_on_permanent(self) -> None:
        import subprocess
        from unittest import mock

        # 1. Transient 502 retry succeeds
        sleeps: list[float] = []
        bdg._SECONDARY_COOLDOWN_UNTIL = 0.0
        try:
            with (
                mock.patch.object(
                    bdg.subprocess,
                    "run",
                    side_effect=[
                        subprocess.CompletedProcess(["gh"], 1, stdout="", stderr="HTTP 502: Bad Gateway"),
                        subprocess.CompletedProcess(["gh"], 0, stdout=json.dumps({"sbom": {}}), stderr=""),
                    ],
                ) as run_mock,
                mock.patch.object(bdg.time, "sleep", side_effect=sleeps.append),
            ):
                self.assertEqual(bdg.rest_get("repos/edithatogo/alpha/dependency-graph/sbom"), {"sbom": {}})
            self.assertEqual(run_mock.call_count, 2)
            self.assertEqual(sleeps, [2])
        finally:
            bdg._SECONDARY_COOLDOWN_UNTIL = 0.0

        # 2. Secondary rate limit backs off 60s then succeeds
        sleeps.clear()
        bdg._SECONDARY_COOLDOWN_UNTIL = 0.0
        try:
            with (
                mock.patch.object(
                    bdg.subprocess,
                    "run",
                    side_effect=[
                        subprocess.CompletedProcess(
                            ["gh"],
                            1,
                            stdout="",
                            stderr="You have exceeded a secondary rate limit (HTTP 403)",
                        ),
                        subprocess.CompletedProcess(["gh"], 0, stdout=json.dumps({"sbom": {}}), stderr=""),
                    ],
                ) as run_mock,
                mock.patch.object(bdg.time, "sleep", side_effect=sleeps.append),
            ):
                self.assertEqual(bdg.rest_get("repos/edithatogo/alpha/dependency-graph/sbom"), {"sbom": {}})
            self.assertEqual(run_mock.call_count, 2)
            self.assertEqual(sleeps, [60])
        finally:
            bdg._SECONDARY_COOLDOWN_UNTIL = 0.0

        # 3. Permanent 401/429 fails immediately and redacts tokens
        for msg in (
            "HTTP 401: Bad credentials ghp_secret1234567890",
            "HTTP 429: rate limit exceeded",
        ):
            bdg._SECONDARY_COOLDOWN_UNTIL = 0.0
            try:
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
                        bdg.rest_get("repos/edithatogo/alpha/dependency-graph/sbom")
                    self.assertEqual(run_mock.call_count, 1)
                    sleep_mock.assert_not_called()
                    self.assertNotIn("ghp_secret1234567890", str(ctx.exception))
            finally:
                bdg._SECONDARY_COOLDOWN_UNTIL = 0.0

        # 4. Rejects invalid/unsafe endpoint paths without invoking gh
        for bad_endpoint in ("-X", "repos/../secret", "https://example.com/a", "repos/a/b?x=1"):
            with self.subTest(bad_endpoint=bad_endpoint), self.assertRaises(ValueError):
                bdg.rest_get(bad_endpoint)

    def test_rest_get_timeout_bad_json_non_dict_and_interruptible_abort(self) -> None:
        import subprocess
        import threading
        from unittest import mock

        # Timeout retry + exhaustion
        bdg._SECONDARY_COOLDOWN_UNTIL = 0.0
        with (
            mock.patch.object(bdg.subprocess, "run", side_effect=subprocess.TimeoutExpired(["gh"], 1.0)) as run_mock,
            mock.patch.object(bdg.time, "sleep") as sleep_mock,
        ):
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                bdg.rest_get("repos/edithatogo/alpha/dependency-graph/sbom", retries=2, timeout=1.0)
        self.assertEqual(run_mock.call_count, 2)
        sleep_mock.assert_called_once_with(2)

        # Malformed JSON retry + exhaustion
        with (
            mock.patch.object(
                bdg.subprocess,
                "run",
                return_value=subprocess.CompletedProcess(["gh"], 0, stdout="{not-json", stderr=""),
            ) as run_mock,
            mock.patch.object(bdg.time, "sleep") as sleep_mock,
        ):
            with self.assertRaisesRegex(RuntimeError, "Invalid JSON"):
                bdg.rest_get("repos/edithatogo/alpha/dependency-graph/sbom", retries=2)
        self.assertEqual(run_mock.call_count, 2)
        sleep_mock.assert_called_once_with(2)

        # Non-dict JSON payload retry + exhaustion
        with (
            mock.patch.object(
                bdg.subprocess,
                "run",
                return_value=subprocess.CompletedProcess(["gh"], 0, stdout="[]", stderr=""),
            ) as run_mock,
            mock.patch.object(bdg.time, "sleep") as sleep_mock,
        ):
            with self.assertRaisesRegex(RuntimeError, "Invalid REST response payload"):
                bdg.rest_get("repos/edithatogo/alpha/dependency-graph/sbom", retries=2)
        self.assertEqual(run_mock.call_count, 2)
        sleep_mock.assert_called_once_with(2)

        # abort_event interrupts secondary cooldown wait without calling time.sleep
        ev = threading.Event()
        bdg._SECONDARY_COOLDOWN_UNTIL = 0.0
        try:
            with (
                mock.patch.object(
                    bdg.subprocess,
                    "run",
                    return_value=subprocess.CompletedProcess(
                        ["gh"],
                        1,
                        stdout="",
                        stderr="You have exceeded a secondary rate limit (HTTP 403)",
                    ),
                ),
                mock.patch.object(bdg.time, "sleep") as sleep_mock,
                mock.patch.object(ev, "wait", side_effect=lambda _d: (ev.set(), True)[1]) as wait_mock,
            ):
                with self.assertRaisesRegex(RuntimeError, "aborted"):
                    bdg.rest_get("repos/edithatogo/alpha/dependency-graph/sbom", retries=3, abort_event=ev)
            sleep_mock.assert_not_called()
            wait_mock.assert_called_once_with(60)
        finally:
            bdg._SECONDARY_COOLDOWN_UNTIL = 0.0

    def test_fetch_repo_manifest_headers_sbom_and_combined_graph(self) -> None:
        import threading
        from unittest import mock

        # Multi-page manifest headers
        with mock.patch.object(
            bdg,
            "gql",
            side_effect=[
                {
                    "repository": {
                        "dependencyGraphManifests": {
                            "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                            "nodes": [{"filename": "pyproject.toml", "exceedsMaxSize": False, "parseable": True}],
                        }
                    }
                },
                {
                    "repository": {
                        "dependencyGraphManifests": {
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                            "nodes": [{"filename": "Cargo.toml", "exceedsMaxSize": False, "parseable": True}],
                        }
                    }
                },
            ],
        ):
            headers = bdg._fetch_repo_manifest_headers("alpha")
        self.assertIsNotNone(headers)
        assert headers is not None
        self.assertFalse(headers["pageInfo"]["hasNextPage"])
        self.assertEqual([n["filename"] for n in headers["nodes"]], ["pyproject.toml", "Cargo.toml"])

        # Repeated cursor breaks fail-closed
        with mock.patch.object(
            bdg,
            "gql",
            side_effect=[
                {
                    "repository": {
                        "dependencyGraphManifests": {
                            "pageInfo": {"hasNextPage": True, "endCursor": "dup"},
                            "nodes": [{"filename": "a", "exceedsMaxSize": False, "parseable": True}],
                        }
                    }
                },
                {
                    "repository": {
                        "dependencyGraphManifests": {
                            "pageInfo": {"hasNextPage": True, "endCursor": "dup"},
                            "nodes": [{"filename": "b", "exceedsMaxSize": False, "parseable": True}],
                        }
                    }
                },
            ],
        ):
            headers = bdg._fetch_repo_manifest_headers("alpha")
        assert headers is not None
        self.assertTrue(headers["pageInfo"]["hasNextPage"])
        self.assertIsNone(headers["pageInfo"]["endCursor"])
        self.assertEqual([n["filename"] for n in headers["nodes"]], ["a", "b"])

        # First-page transient error -> None; second-page transient -> partial nodes with hasNextPage=True
        with mock.patch.object(bdg, "gql", side_effect=RuntimeError("HTTP 502 Bad Gateway")):
            self.assertIsNone(bdg._fetch_repo_manifest_headers("alpha"))
        with mock.patch.object(
            bdg,
            "gql",
            side_effect=[
                {
                    "repository": {
                        "dependencyGraphManifests": {
                            "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                            "nodes": [{"filename": "a", "exceedsMaxSize": False, "parseable": True}],
                        }
                    }
                },
                RuntimeError("HTTP 503 Service Unavailable"),
            ],
        ):
            partial = bdg._fetch_repo_manifest_headers("alpha")
        assert partial is not None
        self.assertTrue(partial["pageInfo"]["hasNextPage"])
        self.assertEqual(len(partial["nodes"]), 1)

        # Fatal error propagates; pre-set abort_event returns None without calling gql
        with mock.patch.object(bdg, "gql", side_effect=RuntimeError("HTTP 401 Bad credentials")):
            with self.assertRaisesRegex(RuntimeError, "401"):
                bdg._fetch_repo_manifest_headers("alpha")
        aborted = threading.Event()
        aborted.set()
        with mock.patch.object(bdg, "gql") as gql_mock:
            self.assertIsNone(bdg._fetch_repo_manifest_headers("alpha", abort_event=aborted))
            gql_mock.assert_not_called()

        # _fetch_repo_sbom: happy path, transient -> None, fatal propagates, pre-set abort -> None
        sbom_payload = {
            "sbom": {
                "documentDescribes": ["SPDXRef-Root"],
                "packages": [
                    {"SPDXID": "SPDXRef-Root", "name": "edithatogo/alpha"},
                    {
                        "SPDXID": "SPDXRef-1",
                        "name": "pypdf",
                        "versionInfo": "7.0.0",
                        "externalRefs": [
                            {"referenceType": "purl", "referenceLocator": "pkg:pypi/pypdf@7.0.0"}
                        ],
                    },
                ],
            }
        }
        with mock.patch.object(bdg, "rest_get", return_value=sbom_payload):
            deps = bdg._fetch_repo_sbom("alpha")
        assert deps is not None
        self.assertEqual(len(deps), 1)
        self.assertEqual(deps[0]["packageName"], "pypdf")
        with mock.patch.object(bdg, "rest_get", side_effect=RuntimeError("HTTP 502 Bad Gateway")):
            self.assertIsNone(bdg._fetch_repo_sbom("alpha"))
        with mock.patch.object(bdg, "rest_get", side_effect=RuntimeError("HTTP 403 forbidden")):
            with self.assertRaisesRegex(RuntimeError, "403"):
                bdg._fetch_repo_sbom("alpha")
        with mock.patch.object(bdg, "rest_get") as rest_mock:
            self.assertIsNone(bdg._fetch_repo_sbom("alpha", abort_event=aborted))
            rest_mock.assert_not_called()

        # _fetch_repo_dependency_graph merges headers + SBOM and returns None if either is None
        with (
            mock.patch.object(
                bdg,
                "_fetch_repo_manifest_headers",
                return_value={
                    "pageInfo": {"hasNextPage": False, "endCursor": None},
                    "nodes": [{"filename": "pyproject.toml", "exceedsMaxSize": False, "parseable": True}],
                },
            ),
            mock.patch.object(bdg, "_fetch_repo_sbom", return_value=deps),
        ):
            combined = bdg._fetch_repo_dependency_graph("alpha")
        assert combined is not None
        self.assertEqual([n["filename"] for n in combined["nodes"]], ["pyproject.toml", "dependency-graph/sbom"])
        with mock.patch.object(bdg, "_fetch_repo_manifest_headers", return_value=None):
            self.assertIsNone(bdg._fetch_repo_dependency_graph("alpha"))
        with (
            mock.patch.object(
                bdg,
                "_fetch_repo_manifest_headers",
                return_value={"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": []},
            ),
            mock.patch.object(bdg, "_fetch_repo_sbom", return_value=None),
        ):
            self.assertIsNone(bdg._fetch_repo_dependency_graph("alpha"))


if __name__ == "__main__":
    unittest.main()
