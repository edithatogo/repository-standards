"""Offline stdlib unit tests for scripts/_github_api.py and Wave 4 client integration."""

from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import unittest
import urllib.error

SCRIPTS_DIR = str(Path(__file__).resolve().parents[1] / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import _github_api as gapi  # noqa: E402
import issue_label_triage as ilt  # noqa: E402
import pr_automerge_guard as guard  # noqa: E402
import stale_branch_audit as sba  # noqa: E402


class FakeResponse:
    def __init__(
        self,
        body: bytes | str,
        *,
        status: int = 200,
        headers: dict[str, str] | None = None,
    ) -> None:
        self._body = body.encode("utf-8") if isinstance(body, str) else body
        self.status = status
        self.headers = headers or {}

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            return self._body
        return self._body[:size]

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False


def make_http_error(
    url: str,
    code: int,
    reason: str = "Error",
    *,
    headers: dict[str, str] | None = None,
    body: bytes = b"",
) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        url,
        code,
        reason,
        headers or {},
        io.BytesIO(body),
    )


class TokenAndRedactionTests(unittest.TestCase):
    def test_resolve_github_token_precedence_and_trimming(self) -> None:
        env = {"GITHUB_TOKEN": "  ghp_primary_123456  ", "GH_TOKEN": "ghp_secondary_654321"}
        self.assertEqual(gapi.resolve_github_token(environ=env), "ghp_primary_123456")
        self.assertEqual(
            gapi.resolve_github_token("  explicit_tok  ", environ=env),
            "explicit_tok",
        )
        self.assertEqual(
            gapi.resolve_github_token(environ={"GITHUB_TOKEN": "   ", "GH_TOKEN": "ghp_fallback_123"}),
            "ghp_fallback_123",
        )
        self.assertIsNone(gapi.resolve_github_token(environ={}))

    def test_redact_secrets_masks_explicit_and_github_token_patterns(self) -> None:
        secret = "custom-secret/token+value"
        encoded = "custom-secret%2Ftoken%2Bvalue"
        sample = (
            f"Authorization: Bearer {secret}; url=https://api.github.com/?t={encoded} "
            "ghp_AbCdEf1234567890 github_pat_11ABCDEFGH_0123456789"
        )
        redacted = gapi.redact_secrets(sample, token=secret)
        self.assertNotIn(secret, redacted)
        self.assertNotIn(encoded, redacted)
        self.assertNotIn("ghp_AbCdEf1234567890", redacted)
        self.assertNotIn("github_pat_11ABCDEFGH_0123456789", redacted)
        self.assertIn("[REDACTED]", redacted)

    def test_error_and_client_repr_redact_tokens(self) -> None:
        secret = "ghp_SUPER_SECRET_TOKEN_999999"
        err = gapi.GitHubAPIError(
            f"HTTP 403 failed with {secret}",
            status=403,
            url=f"https://api.github.com/repos/o/r?access_token={secret}",
            token=secret,
        )
        self.assertEqual(err.status, 403)
        self.assertNotIn(secret, err.message)
        self.assertNotIn(secret, str(err))
        self.assertNotIn(secret, err.url)

        client = gapi.GitHubAPIClient(token=secret)
        self.assertNotIn(secret, repr(client))
        self.assertIn("authenticated=True", repr(client))


class LinkAndRetryAfterParsingTests(unittest.TestCase):
    def test_parse_next_link_handles_multiple_rels_and_missing(self) -> None:
        header = (
            '<https://api.github.com/repos/o/r/issues?page=1>; rel="prev", '
            '<https://api.github.com/repos/o/r/issues?page=3>; rel="next", '
            '<https://api.github.com/repos/o/r/issues?page=9>; rel="last"'
        )
        self.assertEqual(
            gapi.parse_next_link(header),
            "https://api.github.com/repos/o/r/issues?page=3",
        )
        self.assertEqual(
            gapi.parse_next_link('<https://api.github.com/items?a=1,2&page=2>; rel="next prev"'),
            "https://api.github.com/items?a=1,2&page=2",
        )
        self.assertIsNone(
            gapi.parse_next_link('<https://api.github.com/repos/o/r/issues?page=1>; rel="prev"')
        )
        self.assertIsNone(gapi.parse_next_link(""))
        self.assertIsNone(gapi.parse_next_link(None))

    def test_parse_retry_after_seconds_http_date_and_clamping(self) -> None:
        self.assertEqual(gapi.parse_retry_after("5"), 5.0)
        self.assertEqual(gapi.parse_retry_after("0"), 0.0)
        self.assertEqual(gapi.parse_retry_after("-3"), 0.0)
        self.assertEqual(gapi.parse_retry_after("999", max_seconds=30.0), 30.0)
        # HTTP-date 12 seconds after fixed reference timestamp (2026-12-16T12:00:00Z = 1797422400)
        self.assertEqual(
            gapi.parse_retry_after("Wed, 16 Dec 2026 12:00:12 GMT", now=1797422400.0),
            12.0,
        )
        self.assertIsNone(gapi.parse_retry_after("not-a-valid-header"))
        self.assertIsNone(gapi.parse_retry_after(None))


class GitHubAPIClientTransportTests(unittest.TestCase):
    def test_default_headers_and_timeout_propagation(self) -> None:
        captured: list[tuple[dict[str, str], float, str, bytes | None]] = []

        def fake_opener(req, timeout):
            captured.append((dict(req.header_items()), timeout, req.get_method(), req.data))
            return FakeResponse(json.dumps({"ok": True}))

        client = gapi.GitHubAPIClient(
            token="ghp_test_token_123456",
            timeout=17.5,
            opener=fake_opener,
            sleep=lambda _s: None,
        )
        result = client.request_json("POST", "/repos/o/r/labels", payload={"name": "tooling"})
        self.assertEqual(result, {"ok": True})
        self.assertEqual(len(captured), 1)
        headers, timeout, method, data = captured[0]
        lower_headers = {k.lower(): v for k, v in headers.items()}
        self.assertEqual(method, "POST")
        self.assertEqual(timeout, 17.5)
        self.assertEqual(lower_headers["accept"], "application/vnd.github+json")
        self.assertEqual(lower_headers["x-github-api-version"], gapi.API_VERSION)
        self.assertEqual(lower_headers["authorization"], "Bearer ghp_test_token_123456")
        self.assertEqual(lower_headers["content-type"], "application/json")
        self.assertEqual(json.loads(data.decode("utf-8")), {"name": "tooling"})

        # Per-call timeout override and default 30s timeout
        default_timeouts: list[float] = []
        default_client = gapi.GitHubAPIClient(
            opener=lambda _req, timeout: (default_timeouts.append(timeout), FakeResponse(b"{}"))[1],
            sleep=lambda _s: None,
        )
        default_client.request_json("GET", "/rate_limit")
        default_client.request_json("GET", "/rate_limit", timeout=12)
        self.assertEqual(default_timeouts, [30.0, 12.0])

    def test_retries_on_transient_status_codes_with_exponential_backoff(self) -> None:
        for status_code in (429, 502, 503, 504):
            with self.subTest(status=status_code):
                attempts = 0
                sleeps: list[float] = []

                def fake_opener(req, timeout):
                    nonlocal attempts
                    attempts += 1
                    if attempts <= 2:
                        raise make_http_error(req.full_url, status_code, "Transient")
                    return FakeResponse(json.dumps({"recovered": True}))

                client = gapi.GitHubAPIClient(
                    max_retries=3,
                    backoff_base=0.5,
                    opener=fake_opener,
                    sleep=sleeps.append,
                )
                data = client.request_json("GET", "/repos/o/r")
                self.assertEqual(data, {"recovered": True})
                self.assertEqual(attempts, 3)
                self.assertEqual(sleeps, [0.5, 1.0])

    def test_429_honors_retry_after_and_populates_error_when_exhausted(self) -> None:
        sleeps: list[float] = []
        attempts = 0

        def fake_opener_recovers(req, timeout):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise make_http_error(
                    req.full_url,
                    429,
                    "Too Many Requests",
                    headers={"Retry-After": "7"},
                    body=b'{"message": "rate limit exceeded"}',
                )
            return FakeResponse(json.dumps({"ok": True}))

        client = gapi.GitHubAPIClient(
            max_retries=2,
            backoff_base=0.5,
            opener=fake_opener_recovers,
            sleep=sleeps.append,
        )
        self.assertEqual(client.request_json("GET", "/repos/o/r"), {"ok": True})
        self.assertEqual(sleeps, [7.0])

        # Exhausted 429 retries surface retry_after and status on GitHubAPIError.
        sleeps_exhausted: list[float] = []

        def fake_opener_always_429(req, timeout):
            raise make_http_error(
                req.full_url,
                429,
                "Too Many Requests",
                headers={"Retry-After": "9"},
                body=b'{"message": "secondary rate limit"}',
            )

        client2 = gapi.GitHubAPIClient(
            max_retries=1,
            opener=fake_opener_always_429,
            sleep=sleeps_exhausted.append,
        )
        with self.assertRaises(gapi.GitHubAPIError) as ctx:
            client2.request_json("GET", "/repos/o/r")
        self.assertEqual(sleeps_exhausted, [9.0])
        self.assertEqual(ctx.exception.status, 429)
        self.assertEqual(ctx.exception.retry_after, 9.0)
        self.assertIn("429", ctx.exception.message)

    def test_retries_on_urlerror_and_fails_cleanly_when_exhausted(self) -> None:
        sleeps: list[float] = []
        attempts = 0

        def flaky_opener(_req, timeout):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise urllib.error.URLError("temporary dns glitch")
            return FakeResponse(b'{"status": "ok"}')

        client = gapi.GitHubAPIClient(
            max_retries=2,
            backoff_base=0.25,
            opener=flaky_opener,
            sleep=sleeps.append,
        )
        self.assertEqual(client.request_json("GET", "/repos/o/r"), {"status": "ok"})
        self.assertEqual(sleeps, [0.25])

        sleeps2: list[float] = []
        always_down = gapi.GitHubAPIClient(
            token="ghp_secret_in_err_9999",
            max_retries=2,
            backoff_base=0.25,
            opener=lambda _req, timeout: (_ for _ in ()).throw(
                urllib.error.URLError("dial failed ghp_secret_in_err_9999")
            ),
            sleep=sleeps2.append,
        )
        with self.assertRaises(gapi.GitHubAPIError) as ctx:
            always_down.request_json("GET", "/repos/o/r")
        self.assertEqual(sleeps2, [0.25, 0.5])
        self.assertIsNone(ctx.exception.status)
        self.assertEqual(ctx.exception.error_code, "network_error")
        self.assertNotIn("ghp_secret_in_err_9999", ctx.exception.message)

    def test_non_retryable_4xx_fails_immediately_without_sleep(self) -> None:
        for code in (400, 401, 403, 404, 422):
            with self.subTest(status=code):
                attempts = 0
                sleeps: list[float] = []
                secret = "ghp_DO_NOT_LEAK_4XX_TOKEN"

                def fake_opener(req, timeout):
                    nonlocal attempts
                    attempts += 1
                    raise make_http_error(
                        req.full_url,
                        code,
                        f"Client Error {secret}",
                        body=json.dumps({"message": f"Denied {secret}"}).encode("utf-8"),
                    )

                client = gapi.GitHubAPIClient(
                    token=secret,
                    max_retries=3,
                    opener=fake_opener,
                    sleep=sleeps.append,
                )
                with self.assertRaises(gapi.GitHubAPIError) as ctx:
                    client.request_json("GET", "/repos/o/r")
                self.assertEqual(attempts, 1)
                self.assertEqual(sleeps, [])
                self.assertEqual(ctx.exception.status, code)
                self.assertNotIn(secret, ctx.exception.message)
                self.assertNotIn(secret, str(ctx.exception))

    def test_get_paginated_follows_link_headers_and_blocks_cross_origin_or_loops(self) -> None:
        pages = {
            "https://api.github.com/repos/o/r/issues?per_page=2": FakeResponse(
                json.dumps([{"number": 1}, {"number": 2}]),
                headers={
                    "Link": '<https://api.github.com/repos/o/r/issues?per_page=2&page=2>; rel="next"'
                },
            ),
            "https://api.github.com/repos/o/r/issues?per_page=2&page=2": FakeResponse(
                json.dumps([{"number": 3}]),
                headers={
                    "Link": '<https://api.github.com/repos/o/r/issues?per_page=2>; rel="prev"'
                },
            ),
        }
        client = gapi.GitHubAPIClient(
            opener=lambda req, timeout: pages[req.full_url],
            sleep=lambda _s: None,
        )
        items = client.get_paginated("/repos/o/r/issues?per_page=2")
        self.assertEqual([i["number"] for i in items], [1, 2, 3])

        # Cross-origin Link header is rejected fail-closed.
        cross_origin_client = gapi.GitHubAPIClient(
            token="ghp_keep_private_123456",
            opener=lambda _req, timeout: FakeResponse(
                b"[]",
                headers={"Link": '<https://evil.example/steal?page=2>; rel="next"'},
            ),
            sleep=lambda _s: None,
        )
        with self.assertRaises(gapi.GitHubAPIError) as ctx:
            cross_origin_client.get_paginated("/repos/o/r/issues")
        self.assertEqual(ctx.exception.error_code, "cross_origin_next_link")

        # Loop in Link header is detected.
        loop_client = gapi.GitHubAPIClient(
            opener=lambda req, timeout: FakeResponse(
                b"[]",
                headers={"Link": f'<{req.full_url}>; rel="next"'},
            ),
            sleep=lambda _s: None,
        )
        with self.assertRaises(gapi.GitHubAPIError) as ctx_loop:
            loop_client.get_paginated("/repos/o/r/issues")
        self.assertEqual(ctx_loop.exception.error_code, "pagination_loop")

    def test_graphql_success_errors_redaction_and_strict_json(self) -> None:
        secret = "ghp_GQL_SECRET_123456"

        def ok_opener(req, timeout):
            payload = json.loads(req.data.decode("utf-8"))
            self.assertEqual(req.full_url, "https://api.github.com/graphql")
            self.assertEqual(payload["variables"], {"owner": "o"})
            return FakeResponse(json.dumps({"data": {"viewer": {"login": "o"}}}))

        client = gapi.GitHubAPIClient(token=secret, opener=ok_opener, sleep=lambda _s: None)
        self.assertEqual(client.graphql("query($owner:String!){viewer{login}}", {"owner": "o"}), {"viewer": {"login": "o"}})

        # GraphQL error array raises GitHubAPIError with redacted message and errors.
        err_client = gapi.GitHubAPIClient(
            token=secret,
            opener=lambda _req, timeout: FakeResponse(
                json.dumps({"data": None, "errors": [{"message": f"bad query {secret}"}]})
            ),
            sleep=lambda _s: None,
        )
        with self.assertRaises(gapi.GitHubAPIError) as ctx:
            err_client.graphql("query { bad }")
        self.assertEqual(ctx.exception.error_code, "graphql_errors")
        self.assertNotIn(secret, ctx.exception.message)
        self.assertIsNotNone(ctx.exception.errors)
        self.assertNotIn(secret, ctx.exception.errors[0]["message"])

        # Strict JSON rejects duplicate keys and oversized payloads.
        strict_client = gapi.GitHubAPIClient(
            token=secret,
            strict_json=True,
            max_response_bytes=32,
            opener=lambda _req, timeout: FakeResponse(b'{"data": {}, "data": {}}'),
            sleep=lambda _s: None,
        )
        with self.assertRaises(gapi.GitHubAPIError) as ctx_dup:
            strict_client.graphql("query { viewer { login } }")
        self.assertEqual(ctx_dup.exception.error_code, "invalid_json_response")

        oversized_client = gapi.GitHubAPIClient(
            token=secret,
            max_response_bytes=16,
            opener=lambda _req, timeout: FakeResponse(b'{"data": {"x": "' + b"a" * 50 + b'"}}'),
            sleep=lambda _s: None,
        )
        with self.assertRaises(gapi.GitHubAPIError) as ctx_big:
            oversized_client.graphql("query { viewer { login } }")
        self.assertEqual(ctx_big.exception.error_code, "response_too_large")


class Wave4ClientDelegationTests(unittest.TestCase):
    def test_wave4_clients_inherit_shared_retries_and_pagination(self) -> None:
        # 1. GitHubIssueClient retries transient 503 and paginates via Link header.
        sleeps_ilt: list[float] = []
        calls_ilt = 0

        def ilt_opener(req, timeout):
            nonlocal calls_ilt
            calls_ilt += 1
            if calls_ilt == 1:
                raise make_http_error(req.full_url, 503, "Service Unavailable")
            if "page=2" not in req.full_url:
                return FakeResponse(
                    json.dumps([{"name": "scorecard"}]),
                    headers={"Link": f'<{req.full_url}&page=2>; rel="next"'},
                )
            return FakeResponse(json.dumps([{"name": "tooling"}]))

        issue_client = ilt.GitHubIssueClient(
            "edithatogo/repository-standards",
            token="ghp_test_ilt_123456",
            opener=ilt_opener,
            sleep=sleeps_ilt.append,
        )
        self.assertEqual(issue_client.list_repo_labels(), ["scorecard", "tooling"])
        self.assertEqual(len(sleeps_ilt), 1)

        # 2. GitHubBranchClient handles 404 via GitHubAPIError cleanly.
        branch_client = sba.GitHubBranchClient(
            "edithatogo/repository-standards",
            token="ghp_test_sba_123456",
            opener=lambda req, timeout: (_ for _ in ()).throw(
                make_http_error(req.full_url, 404, "Not Found")
            ),
            sleep=lambda _s: None,
        )
        self.assertIsNone(branch_client.get_branch("gone-branch"))

        # 3. GitHubGraphQLClient retries read-only queries on 502 but never retries mutations.
        sleeps_gql: list[float] = []
        read_attempts = 0

        def gql_read_opener(req, timeout):
            nonlocal read_attempts
            read_attempts += 1
            if read_attempts == 1:
                raise make_http_error(req.full_url, 502, "Bad Gateway")
            return FakeResponse(json.dumps({"data": {"repository": {"nameWithOwner": "o/r"}}}))

        gql_client = guard.GitHubGraphQLClient(
            "ghp_test_gql_123456",
            allow_mutations=True,
            opener=gql_read_opener,
            sleep=sleeps_gql.append,
        )
        data = gql_client.execute(guard.OPEN_PRS_QUERY, {"owner": "o", "repo": "r", "cursor": None})
        self.assertEqual(data["repository"]["nameWithOwner"], "o/r")
        self.assertEqual(read_attempts, 2)
        self.assertEqual(len(sleeps_gql), 1)

        mut_attempts = 0
        mut_sleeps: list[float] = []

        def gql_mut_opener(req, timeout):
            nonlocal mut_attempts
            mut_attempts += 1
            raise make_http_error(req.full_url, 503, "Service Unavailable")

        gql_mut_client = guard.GitHubGraphQLClient(
            "ghp_test_gql_123456",
            allow_mutations=True,
            opener=gql_mut_opener,
            sleep=mut_sleeps.append,
        )
        with self.assertRaises(guard.GuardAPIError) as ctx_mut:
            gql_mut_client.execute(guard.ENABLE_AUTOMERGE_MUTATION, {"pullRequestId": "PR_1"})
        self.assertEqual(ctx_mut.exception.code, "http_503_error")
        self.assertEqual(mut_attempts, 1)
        self.assertEqual(mut_sleeps, [])


if __name__ == "__main__":
    unittest.main()
