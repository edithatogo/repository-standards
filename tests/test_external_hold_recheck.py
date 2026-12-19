"""Offline unit and workflow-contract tests for scripts/external_hold_recheck.py."""

from __future__ import annotations

import io
import json
import os
import re
import tempfile
import unittest
import urllib.error
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import external_hold_recheck as recheck

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "external-hold-recheck.yml"

EXPECTED_WORKFLOW_PINS = (
    "step-security/harden-runner@a0aec960f8e7f7f2a0335a089fb53d28a4bedeab # v2.24.0",
    "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
    "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0",
    "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2",
)


def _micromark_math_manifest(
    *,
    version: str,
    katex_dep: str | None = "^0.16.0",
    peer_katex: str | None = None,
) -> dict[str, object]:
    """Build a manifest matching templates/docs/package-lock.json micromark-extension-math."""
    dependencies: dict[str, str] = {
        "@types/katex": "^0.16.0",
        "devlop": "^1.0.0",
        "micromark-factory-space": "^2.0.0",
        "micromark-util-character": "^2.0.0",
        "micromark-util-symbol": "^2.0.0",
        "micromark-util-types": "^2.0.0",
    }
    if katex_dep is not None:
        dependencies["katex"] = katex_dep
    manifest: dict[str, object] = {
        "name": "micromark-extension-math",
        "version": version,
        "license": "MIT",
        "dependencies": dependencies,
    }
    if peer_katex is not None:
        manifest["peerDependencies"] = {"katex": peer_katex}
    return manifest


class SemverRangeEvaluationTests(unittest.TestCase):
    def test_caret_and_or_and_gte_core_cases(self) -> None:
        self.assertEqual(
            recheck.evaluate_semver_range("^0.16.0", "0.18.2"),
            (False, None),
        )
        self.assertEqual(
            recheck.evaluate_semver_range("^0.16.0 || ^0.18.0", "0.18.2"),
            (True, None),
        )
        self.assertEqual(
            recheck.evaluate_semver_range(">=0.16.0", "0.18.2"),
            (True, None),
        )

    def test_caret_edge_cases_across_zero_and_nonzero_majors(self) -> None:
        cases = [
            ("^0.18.2", "0.18.2", True),
            ("^0.18.3", "0.18.2", False),
            ("^0.19.0", "0.18.2", False),
            ("^0.18", "0.18.2", True),
            ("^0.16", "0.18.2", False),
            ("^0.0.2", "0.0.2", True),
            ("^0.0.2", "0.0.3", False),
            ("^1.2.3", "1.9.9", True),
            ("^1.2.3", "2.0.0", False),
        ]
        for range_spec, target, expected in cases:
            with self.subTest(range_spec=range_spec, target=target):
                satisfied, warning = recheck.evaluate_semver_range(range_spec, target)
                self.assertEqual(satisfied, expected)
                self.assertIsNone(warning)

    def test_tilde_inequality_space_and_exact_and_hyphen_ranges(self) -> None:
        cases = [
            ("~0.18.0", "0.18.2", True),
            ("~0.18.2", "0.18.2", True),
            ("~0.18.3", "0.18.2", False),
            ("~0.16.0", "0.18.2", False),
            ("~0.18", "0.18.9", True),
            (">0.18.1", "0.18.2", True),
            (">0.18.2", "0.18.2", False),
            ("<=0.18.2", "0.18.2", True),
            ("<=0.18.1", "0.18.2", False),
            ("<0.18.3", "0.18.2", True),
            ("<0.18.2", "0.18.2", False),
            ("=0.18.2", "0.18.2", True),
            ("0.18.2", "0.18.2", True),
            ("0.18.1", "0.18.2", False),
            ("0.18.x", "0.18.2", True),
            ("0.16.x", "0.18.2", False),
            (">=0.16.0 <0.19.0", "0.18.2", True),
            (">=0.16.0 <0.18.0", "0.18.2", False),
            (">= 0.16.0 < 0.19.0", "0.18.2", True),
            ("0.16.0 - 0.18.2", "0.18.2", True),
            ("0.16.0 - 0.18.1", "0.18.2", False),
            ("^0.15.0 || ^0.16.0 || ^0.17.0", "0.18.2", False),
            ("^0.15.0 || >=0.18.0 <0.19.0", "0.18.2", True),
            (">=0.18.2-alpha.1", "0.18.2", True),
            ("^0.18.0", "0.18.2-rc.1", False),
            (">=0.18.2-alpha.1", "0.18.2-beta.1", True),
        ]
        for range_spec, target, expected in cases:
            with self.subTest(range_spec=range_spec, target=target):
                satisfied, warning = recheck.evaluate_semver_range(range_spec, target)
                self.assertEqual(satisfied, expected)
                self.assertIsNone(warning)

    def test_unparseable_or_missing_ranges_fail_closed_with_warning(self) -> None:
        bad_ranges = [
            None,
            "",
            "   ",
            "latest",
            "workspace:*",
            ">>=0.16.0",
            "^0.16.0 || bogus",
            ">=0.16.0 || not-a-version",
            "^0.18.0 || ",
            "|| ^0.18.0",
            "0.16.0 - ",
            "0.16.0 - 0.17.0 - 0.18.0",
            "*.18.2",
        ]
        for range_spec in bad_ranges:
            with self.subTest(range_spec=range_spec):
                satisfied, warning = recheck.evaluate_semver_range(range_spec, "0.18.2")
                self.assertFalse(satisfied)
                self.assertIsInstance(warning, str)
                self.assertTrue(warning)


class KatexTargetResolutionTests(unittest.TestCase):
    def test_resolves_actual_repo_templates_docs_package_json_override(self) -> None:
        resolved = recheck.resolve_katex_target_from_package_json(
            ROOT / "templates" / "docs" / "package.json"
        )
        self.assertEqual(resolved, "0.19.1")
        self.assertEqual(recheck.DEFAULT_KATEX_TARGET, "0.19.1")

    def test_resolves_nested_prefixed_top_level_and_fallback_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)

            nested_exact = base / "nested_exact.json"
            nested_exact.write_text(
                json.dumps({"overrides": {"micromark-extension-math": {"katex": "0.20.3"}}}),
                encoding="utf-8",
            )
            self.assertEqual(
                recheck.resolve_katex_target_from_package_json(nested_exact),
                "0.20.3",
            )

            nested_range = base / "nested_range.json"
            nested_range.write_text(
                json.dumps({"overrides": {"micromark-extension-math": {"katex": ">=0.19.4"}}}),
                encoding="utf-8",
            )
            self.assertEqual(
                recheck.resolve_katex_target_from_package_json(nested_range),
                "0.19.4",
            )

            top_level = base / "top_level.json"
            top_level.write_text(
                json.dumps({"overrides": {"katex": "^0.19.2"}}),
                encoding="utf-8",
            )
            self.assertEqual(
                recheck.resolve_katex_target_from_package_json(top_level),
                "0.19.2",
            )

            missing_override = base / "no_override.json"
            missing_override.write_text(json.dumps({"name": "docs"}), encoding="utf-8")
            self.assertEqual(
                recheck.resolve_katex_target_from_package_json(missing_override),
                recheck.DEFAULT_KATEX_TARGET,
            )

            self.assertEqual(
                recheck.resolve_katex_target_from_package_json(base / "missing.json"),
                recheck.DEFAULT_KATEX_TARGET,
            )


class NpmProbeTests(unittest.TestCase):
    def test_npm_probe_reads_dependencies_katex_blocked_manifest(self) -> None:
        def fake_fetch(url: str, headers: dict[str, str]) -> dict[str, object]:
            self.assertEqual(url, recheck.NPM_LATEST_URL)
            self.assertIn("User-Agent", headers)
            return _micromark_math_manifest(version="3.1.0", katex_dep="^0.16.0")

        result = recheck.probe_npm_katex_readiness(fetcher=fake_fetch)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["latest_version"], "3.1.0")
        self.assertEqual(result["katex_target"], "0.19.1")
        self.assertEqual(result["dependency_field"], "dependencies")
        self.assertEqual(result["katex_range"], "^0.16.0")
        self.assertEqual(result["dependencies_katex"], "^0.16.0")
        self.assertIsNone(result["peer_dependencies_katex"])
        self.assertFalse(result["override_retirable"])
        self.assertIsNone(result["parse_warning"])
        self.assertIsNone(result["error"])

    def test_npm_probe_rejects_caret_0_18_against_0_19_1_override(self) -> None:
        def fake_fetch(_url: str, _headers: dict[str, str]) -> dict[str, object]:
            return _micromark_math_manifest(version="4.0.0", katex_dep="^0.18.0")

        result = recheck.probe_npm_katex_readiness(fetcher=fake_fetch)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["katex_target"], "0.19.1")
        self.assertEqual(result["dependency_field"], "dependencies")
        self.assertEqual(result["katex_range"], "^0.18.0")
        self.assertFalse(result["override_retirable"])
        self.assertIsNone(result["parse_warning"])

    def test_npm_probe_accepts_caret_0_19_and_gte_0_19_1_under_dependencies(self) -> None:
        for katex_dep in ("^0.19.0", ">=0.19.1", "^0.16.0 || ^0.19.0"):
            with self.subTest(katex_dep=katex_dep):
                result = recheck.probe_npm_katex_readiness(
                    fetcher=lambda _u, _h, dep=katex_dep: _micromark_math_manifest(
                        version="4.0.0", katex_dep=dep
                    )
                )
                self.assertEqual(result["status"], "ok")
                self.assertEqual(result["katex_target"], "0.19.1")
                self.assertEqual(result["dependency_field"], "dependencies")
                self.assertEqual(result["katex_range"], katex_dep)
                self.assertTrue(result["override_retirable"])
                self.assertIsNone(result["parse_warning"])

    def test_npm_probe_prefers_dependencies_over_peer_dependencies(self) -> None:
        def fake_fetch(_url: str, _headers: dict[str, str]) -> dict[str, object]:
            return _micromark_math_manifest(
                version="3.2.0",
                katex_dep="^0.16.0",
                peer_katex="^0.19.0",
            )

        result = recheck.probe_npm_katex_readiness(fetcher=fake_fetch)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["dependency_field"], "dependencies")
        self.assertEqual(result["katex_range"], "^0.16.0")
        self.assertEqual(result["dependencies_katex"], "^0.16.0")
        self.assertEqual(result["peer_dependencies_katex"], "^0.19.0")
        self.assertFalse(result["override_retirable"])

    def test_npm_probe_falls_back_to_peer_dependencies_when_absent_in_dependencies(
        self,
    ) -> None:
        def fake_fetch(_url: str, _headers: dict[str, str]) -> dict[str, object]:
            return _micromark_math_manifest(
                version="4.1.0",
                katex_dep=None,
                peer_katex="^0.16.0 || ^0.19.0",
            )

        result = recheck.probe_npm_katex_readiness(fetcher=fake_fetch)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["dependency_field"], "peerDependencies")
        self.assertEqual(result["katex_range"], "^0.16.0 || ^0.19.0")
        self.assertIsNone(result["dependencies_katex"])
        self.assertEqual(result["peer_dependencies_katex"], "^0.16.0 || ^0.19.0")
        self.assertTrue(result["override_retirable"])
        self.assertIsNone(result["parse_warning"])

    def test_npm_probe_missing_both_dependency_fields_fails_closed(self) -> None:
        def fake_fetch(_url: str, _headers: dict[str, str]) -> dict[str, object]:
            return _micromark_math_manifest(
                version="3.1.0",
                katex_dep=None,
                peer_katex=None,
            )

        result = recheck.probe_npm_katex_readiness(fetcher=fake_fetch)
        self.assertEqual(result["status"], "ok")
        self.assertIsNone(result["dependency_field"])
        self.assertIsNone(result["katex_range"])
        self.assertFalse(result["override_retirable"])
        self.assertIsNotNone(result["parse_warning"])

    def test_npm_probe_unparseable_range_fails_closed(self) -> None:
        def fake_fetch(_url: str, _headers: dict[str, str]) -> dict[str, object]:
            return _micromark_math_manifest(version="3.2.0", katex_dep="next-major")

        result = recheck.probe_npm_katex_readiness(fetcher=fake_fetch)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["dependency_field"], "dependencies")
        self.assertFalse(result["override_retirable"])
        self.assertIsNotNone(result["parse_warning"])

    def test_npm_probe_network_outage_is_fail_safe(self) -> None:
        def failing_fetch(_url: str, _headers: dict[str, str]) -> dict[str, object]:
            raise urllib.error.URLError("temporary dns failure")

        result = recheck.probe_npm_katex_readiness(fetcher=failing_fetch)
        self.assertEqual(result["status"], "error")
        self.assertIsNone(result["dependency_field"])
        self.assertFalse(result["override_retirable"])
        self.assertIn("URLError", result["error"])


class GitHubProbeTests(unittest.TestCase):
    def test_github_probe_paginates_filters_prs_and_classifies_issues(self) -> None:
        now = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)
        placeholder = "dummy-aaa"
        page1_url = (
            "https://api.github.com/repos/edithatogo/repository-standards/issues"
            "?state=open&per_page=100&page=1"
        )
        page2_url = (
            "https://api.github.com/repos/edithatogo/repository-standards/issues"
            "?state=open&per_page=100&page=2"
        )
        requested_urls: list[str] = []

        def fake_fetch(url: str, headers: dict[str, str]) -> recheck.FetchResponse:
            requested_urls.append(url)
            self.assertEqual(headers.get("Authorization"), f"Bearer {placeholder}")
            if url == page1_url:
                return recheck.FetchResponse(
                    payload=[
                        {
                            "number": 508,
                            "title": "KaTeX override hold | upstream",
                            "html_url": "https://github.com/edithatogo/repository-standards/issues/508",
                            "created_at": "2026-04-01T12:00:00Z",
                            "updated_at": "2026-05-01T12:00:00Z",
                            "labels": [{"name": "external-hold"}, {"name": "dependencies"}],
                        },
                        {
                            "number": 520,
                            "title": "Unlabeled PR must be ignored",
                            "html_url": "https://github.com/edithatogo/repository-standards/pull/520",
                            "created_at": "2026-06-01T00:00:00Z",
                            "updated_at": "2026-06-01T00:00:00Z",
                            "labels": [],
                            "pull_request": {"url": "https://api.github.com/repos/o/r/pulls/520"},
                        },
                        {
                            "number": 512,
                            "title": "Recent external hold",
                            "html_url": "https://github.com/edithatogo/repository-standards/issues/512",
                            "created_at": "2026-05-01T12:00:00Z",
                            "updated_at": "2026-05-17T12:00:00Z",
                            "labels": [{"name": "external-hold"}],
                        },
                    ],
                    headers={"Link": f'<{page2_url}>; rel="next", <{page2_url}>; rel="last"'},
                )
            if url == page2_url:
                return recheck.FetchResponse(
                    payload=[
                        {
                            "number": 525,
                            "title": "Boundary 30-day external hold",
                            "html_url": "https://github.com/edithatogo/repository-standards/issues/525",
                            "created_at": "2026-05-10T12:00:00Z",
                            "updated_at": "2026-05-16T12:00:00Z",
                            "labels": [{"name": "External-Hold"}],
                        },
                        {
                            "number": 499,
                            "title": "Backlog unlabeled issue",
                            "html_url": "https://github.com/edithatogo/repository-standards/issues/499",
                            "created_at": "2026-06-10T12:00:00Z",
                            "updated_at": "2026-06-12T12:00:00Z",
                            "labels": [],
                        },
                        {
                            "number": 530,
                            "title": "Normal labeled issue",
                            "html_url": "https://github.com/edithatogo/repository-standards/issues/530",
                            "created_at": "2026-06-14T12:00:00Z",
                            "updated_at": "2026-06-14T12:00:00Z",
                            "labels": [{"name": "enhancement"}],
                        },
                    ],
                    headers={"Link": f'<{page1_url}>; rel="prev"'},
                )
            raise AssertionError(f"Unexpected URL: {url}")

        result = recheck.probe_github_external_holds(
            repo="edithatogo/repository-standards",
            stale_days_threshold=30,
            fetcher=fake_fetch,
            now=now,
            token=placeholder,
        )
        self.assertEqual(requested_urls, [page1_url, page2_url])
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["pages_fetched"], 2)
        self.assertEqual(result["open_issue_count"], 5)
        self.assertEqual(result["pull_requests_filtered"], 1)
        self.assertEqual(result["external_hold_count"], 3)
        self.assertEqual(result["external_hold_needs_review_count"], 2)

        holds = result["external_hold_issues"]
        self.assertEqual([h["number"] for h in holds], [508, 525, 512])
        self.assertEqual(holds[0]["age_days"], 75)
        self.assertEqual(holds[0]["stale_days"], 45)
        self.assertTrue(holds[0]["needs_review"])
        self.assertEqual(holds[1]["stale_days"], 30)
        self.assertTrue(holds[1]["needs_review"])
        self.assertEqual(holds[2]["stale_days"], 29)
        self.assertFalse(holds[2]["needs_review"])

        self.assertEqual(result["unlabeled_count"], 1)
        self.assertEqual(result["unlabeled_issues"][0]["number"], 499)
        self.assertEqual(result["unlabeled_issues"][0]["age_days"], 5)
        self.assertEqual(result["unlabeled_issues"][0]["stale_days"], 3)

    def test_github_probe_rejects_off_host_pagination_link(self) -> None:
        now = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)
        placeholder = "dummy-bbb"

        def malicious_fetch(_url: str, _headers: dict[str, str]) -> recheck.FetchResponse:
            return recheck.FetchResponse(
                payload=[],
                headers={"Link": '<https://evil.example/steal>; rel="next"'},
            )

        result = recheck.probe_github_external_holds(
            fetcher=malicious_fetch,
            now=now,
            token=placeholder,
        )
        self.assertEqual(result["status"], "error")
        self.assertIn("Unexpected pagination host", result["error"])
        self.assertNotIn(placeholder, result["error"])

    def test_github_probe_redacts_credential_value_on_error(self) -> None:
        placeholder = "dummy-ccc"

        def failing_fetch(_url: str, _headers: dict[str, str]) -> recheck.FetchResponse:
            raise urllib.error.URLError(f"upstream rejected {placeholder}")

        result = recheck.probe_github_external_holds(
            fetcher=failing_fetch,
            token=placeholder,
        )
        self.assertEqual(result["status"], "error")
        self.assertNotIn(placeholder, result["error"])
        self.assertIn("[REDACTED]", result["error"])

    def test_github_probe_default_fetcher_delegates_to_shared_client(self) -> None:
        now = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)
        placeholder = "dummy-ddd"
        attempts: list[tuple[str, dict[str, str]]] = []

        class _FakeResp:
            def __init__(self, body: bytes, headers: dict[str, str] | None = None) -> None:
                self.status = 200
                self._body = body
                self.headers = headers or {}

            def read(self, _n: int = -1) -> bytes:
                return self._body

            def __enter__(self) -> _FakeResp:
                return self

            def __exit__(self, *_args: object) -> bool:
                return False

        def fake_urlopen(req: object, timeout: float = 30.0) -> _FakeResp:
            url = getattr(req, "full_url")
            hdrs = {k.lower(): v for k, v in getattr(req, "header_items")()}
            attempts.append((url, hdrs))
            if len(attempts) == 1:
                raise urllib.error.HTTPError(
                    url, 503, "Service Unavailable", hdrs={}, fp=io.BytesIO(b"")
                )
            body = json.dumps(
                [
                    {
                        "number": 508,
                        "title": "Shared client issue",
                        "html_url": "https://github.com/edithatogo/repository-standards/issues/508",
                        "created_at": "2026-04-01T12:00:00Z",
                        "updated_at": "2026-05-01T12:00:00Z",
                        "labels": [{"name": "external-hold"}],
                    }
                ]
            ).encode("utf-8")
            return _FakeResp(body)

        with patch("urllib.request.urlopen", side_effect=fake_urlopen), patch(
            "time.sleep", return_value=None
        ):
            result = recheck.probe_github_external_holds(
                now=now,
                token=placeholder,
            )
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[0][1].get("x-github-api-version"), "2022-11-28")
        self.assertEqual(attempts[0][1].get("authorization"), f"Bearer {placeholder}")
        self.assertEqual(result["external_hold_count"], 1)

    def test_github_probe_explicit_empty_token_and_linkless_pagination(self) -> None:
        now = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)
        seen_headers: list[dict[str, str]] = []
        seen_urls: list[str] = []

        def fake_fetch(url: str, headers: dict[str, str]) -> list[dict[str, object]]:
            seen_urls.append(url)
            seen_headers.append(dict(headers))
            if url.endswith("&page=1"):
                return [
                    {
                        "number": idx + 1,
                        "title": f"Issue {idx + 1}",
                        "html_url": f"https://github.com/edithatogo/repository-standards/issues/{idx + 1}",
                        "created_at": "2026-06-01T00:00:00Z",
                        "updated_at": "2026-06-01T00:00:00Z",
                        "labels": [{"name": "enhancement"}],
                    }
                    for idx in range(recheck.GITHUB_PER_PAGE)
                ]
            return []

        with patch.dict(os.environ, {"GH_TOKEN": "dummy-eee"}, clear=False):
            result = recheck.probe_github_external_holds(
                fetcher=fake_fetch,
                now=now,
                token="",
            )
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["pages_fetched"], 2)
        self.assertEqual(result["open_issue_count"], recheck.GITHUB_PER_PAGE)
        self.assertTrue(seen_urls[1].endswith("&page=2"))
        self.assertTrue(all("Authorization" not in h for h in seen_headers))


class RecheckOrchestrationAndCliTests(unittest.TestCase):
    def test_markdown_surfaces_dependency_field_for_dependencies_and_peer_fallback(
        self,
    ) -> None:
        now = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)

        report_dep = recheck.run_recheck(
            skip_github=True,
            npm_fetcher=lambda _u, _h: _micromark_math_manifest(
                version="4.0.0", katex_dep="^0.19.0"
            ),
            now=now,
        )
        md_dep = recheck.render_markdown(report_dep)
        self.assertIn("- Dependency field: `dependencies`", md_dep)
        self.assertIn("- Declared `dependencies.katex`: `^0.19.0`", md_dep)
        self.assertIn("- Target KaTeX version: `0.19.1`", md_dep)
        self.assertIn("**PR #508 KaTeX override retirable**: `True`", md_dep)

        report_peer = recheck.run_recheck(
            skip_github=True,
            npm_fetcher=lambda _u, _h: _micromark_math_manifest(
                version="4.1.0", katex_dep=None, peer_katex="^0.16.0 || ^0.19.0"
            ),
            now=now,
        )
        md_peer = recheck.render_markdown(report_peer)
        self.assertIn("- Dependency field: `peerDependencies`", md_peer)
        self.assertIn("- Declared `peerDependencies.katex`: `^0.16.0 || ^0.19.0`", md_peer)

    def test_partial_outage_is_fail_safe_and_writes_outputs(self) -> None:
        now = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)

        def npm_down(_url: str, _headers: dict[str, str]) -> dict[str, object]:
            raise TimeoutError("registry timed out")

        def gh_ok(_url: str, _headers: dict[str, str]) -> list[dict[str, object]]:
            return [
                {
                    "number": 77,
                    "title": "Hold | line1\nline2",
                    "html_url": "https://github.com/edithatogo/repository-standards/issues/77",
                    "created_at": "2026-04-01T00:00:00Z",
                    "updated_at": "2026-04-01T00:00:00Z",
                    "labels": [{"name": "external-hold"}],
                }
            ]

        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "out.json"
            md_path = Path(tmpdir) / "out.md"
            rc = recheck.main(
                [
                    "--repo",
                    "edithatogo/repository-standards",
                    "--stale-days",
                    "14",
                    "--katex-target",
                    "0.18.2",
                    "--json-out",
                    str(json_path),
                    "--markdown-out",
                    str(md_path),
                ],
                npm_fetcher=npm_down,
                github_fetcher=gh_ok,
                now=now,
            )
            self.assertEqual(rc, 0)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["overall_status"], "partial_error")
            self.assertEqual(payload["probes"]["npm_katex_readiness"]["status"], "error")
            self.assertFalse(payload["probes"]["npm_katex_readiness"]["override_retirable"])
            self.assertEqual(payload["probes"]["github_external_holds"]["status"], "ok")
            self.assertEqual(
                payload["probes"]["github_external_holds"]["external_hold_count"],
                1,
            )

            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("`partial_error`", md_text)
            self.assertIn("Hold \\| line1 line2", md_text)
            self.assertIn("TimeoutError", md_text)

    def test_skip_flags_and_stdout_rendering(self) -> None:
        now = datetime(2026, 6, 15, 12, 0, 0, tzinfo=UTC)
        called = False

        def must_not_call(_url: str, _headers: dict[str, str]) -> object:
            nonlocal called
            called = True
            raise AssertionError("Fetcher should not be invoked when skipped")

        buf = io.StringIO()
        original_stdout = recheck.sys.stdout
        try:
            recheck.sys.stdout = buf
            rc = recheck.main(
                ["--skip-npm", "--skip-github"],
                npm_fetcher=must_not_call,
                github_fetcher=must_not_call,
                now=now,
            )
        finally:
            recheck.sys.stdout = original_stdout

        self.assertEqual(rc, 0)
        self.assertFalse(called)
        output = buf.getvalue()
        self.assertIn("`skipped`", output)
        self.assertIn("--skip-npm", output)
        self.assertIn("--skip-github", output)

    def test_cli_rejects_invalid_arguments(self) -> None:
        for bad_argv in (
            ["--repo", "not-a-repo"],
            ["--stale-days", "-5"],
            ["--stale-days", "abc"],
            ["--katex-target", "invalid"],
        ):
            with self.subTest(argv=bad_argv):
                err_buf = io.StringIO()
                original_stderr = recheck.sys.stderr
                try:
                    recheck.sys.stderr = err_buf
                    with self.assertRaises(SystemExit) as ctx:
                        recheck.main(bad_argv + ["--skip-npm", "--skip-github"])
                finally:
                    recheck.sys.stderr = original_stderr
                self.assertEqual(ctx.exception.code, 2)


class ExternalHoldWorkflowContractTests(unittest.TestCase):
    def test_workflow_pins_triggers_permissions_and_zizmor_safety(self) -> None:
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        for pin in EXPECTED_WORKFLOW_PINS:
            self.assertIn(pin, raw)

        self.assertIn("cron: '17 9 * * 1'", raw)
        self.assertIn("workflow_dispatch:", raw)
        self.assertIn("stale_days:", raw)
        self.assertIn("group: external-hold-recheck", raw)
        self.assertIn("cancel-in-progress: false", raw)
        self.assertIn("runs-on: ubuntu-latest", raw)
        self.assertIn("timeout-minutes: 15", raw)
        self.assertIn("egress-policy: audit", raw)
        self.assertIn("persist-credentials: false", raw)
        self.assertIn("python-version: '3.13'", raw)
        self.assertIn("issues: read", raw)
        self.assertNotIn("issues: write", raw)
        self.assertNotIn("contents: write", raw)
        self.assertIn("if: always()", raw)
        self.assertIn('>> "$GITHUB_STEP_SUMMARY"', raw)
        self.assertIn("STALE_DAYS: ${{ inputs.stale_days || '30' }}", raw)

        # Ensure every uses: line is pinned to a 40-char lowercase hex SHA.
        uses_matches = re.findall(r"^\s*-?\s*uses:\s*([^\s#]+)", raw, re.MULTILINE)
        self.assertEqual(len(uses_matches), 4)
        for ref in uses_matches:
            self.assertRegex(ref, r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}$")

        # Ensure no ${{ ... }} expression appears inside any run: block.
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
