"""Shared pure-stdlib GitHub REST/GraphQL client with retry, pagination, and secret redaction.

Zero third-party dependencies. Designed for deterministic offline unit testing
via injectable ``opener`` and ``sleep`` callables while enforcing explicit
timeouts, bounded exponential backoff, ``Retry-After`` handling, and strict
token redaction on all raised errors.
"""

from __future__ import annotations

from datetime import timezone
from email.utils import parsedate_to_datetime
import json
import os
import re
import socket
import time
from typing import Any, Callable, Mapping, Sequence
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_API_BASE = "https://api.github.com"
API_VERSION = "2022-11-28"
DEFAULT_TIMEOUT_SECONDS = 30
DEFAULT_MAX_RETRIES = 3
DEFAULT_BACKOFF_BASE_SECONDS = 0.5
DEFAULT_MAX_RETRY_AFTER_SECONDS = 60.0
DEFAULT_USER_AGENT = "repository-standards-github-api/1"

RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 502, 503, 504})
ALLOWED_API_HOSTS: frozenset[str] = frozenset({"api.github.com"})
REPO_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

_LINK_ENTRY_RE = re.compile(r"<([^>]+)>([^<]*)")
_REL_PARAM_RE = re.compile(r';\s*rel=(?:"([^"]+)"|([^\s;,]+))', re.IGNORECASE)
_GH_TOKEN_RE = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{6,}|github_pat_[A-Za-z0-9_]{10,})\b")
_AUTH_HEADER_RE = re.compile(r"(?i)(Authorization\s*:\s*(?:Bearer|token)\s+)([^\s,;]+)")
_BEARER_TOKEN_RE = re.compile(r"(?i)\b((?:Bearer|token)\s+)(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+)")
_MAX_ERROR_BODY_BYTES = 4096


def validate_repo_slug(repo: str) -> str:
    """Validate a GitHub ``owner/name`` repository slug."""
    if not isinstance(repo, str) or not REPO_SLUG_RE.fullmatch(repo):
        raise ValueError(f"Invalid repository slug (expected owner/name): {repo!r}")
    owner, name = repo.split("/", 1)
    if owner in {".", ".."} or name in {".", ".."}:
        raise ValueError(f"Invalid repository slug: {repo!r}")
    return repo


def validate_api_url(
    url: str,
    *,
    allowed_hosts: frozenset[str] | None = ALLOWED_API_HOSTS,
) -> str:
    """Validate a GitHub API URL against HTTPS and optional host allowlist."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("disallowed_api_url")
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("disallowed_api_url")
    if parsed.username or parsed.password:
        raise ValueError("disallowed_api_url")
    if allowed_hosts is not None and parsed.hostname not in allowed_hosts:
        raise ValueError("disallowed_api_url")
    return url


def resolve_github_token(
    explicit_token: str | None = None,
    *,
    env_vars: Sequence[str] = ("GITHUB_TOKEN", "GH_TOKEN"),
    environ: Mapping[str, str] | None = None,
) -> str | None:
    """Resolve a GitHub token from an explicit value or environment variables.

    Checks ``GITHUB_TOKEN`` then ``GH_TOKEN`` by default. Never logs or prints
    credentials.
    """
    if isinstance(explicit_token, str) and explicit_token.strip():
        return explicit_token.strip()
    source = os.environ if environ is None else environ
    for var_name in env_vars:
        if not var_name:
            continue
        candidate = source.get(var_name)
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def redact_secrets(text: str, token: str | None = None) -> str:
    """Redact an explicit token and standard GitHub credential patterns from text."""
    if not isinstance(text, str):
        text = str(text)
    redacted = text
    if isinstance(token, str):
        stripped = token.strip()
        if stripped:
            redacted = redacted.replace(stripped, "[REDACTED]")
            quoted = urllib.parse.quote(stripped, safe="")
            if quoted and quoted != stripped:
                redacted = redacted.replace(quoted, "[REDACTED]")
    redacted = _AUTH_HEADER_RE.sub(r"\1[REDACTED]", redacted)
    redacted = _BEARER_TOKEN_RE.sub(r"\1[REDACTED]", redacted)
    redacted = _GH_TOKEN_RE.sub("[REDACTED]", redacted)
    return redacted


def strict_json_loads(raw: bytes | str, *, max_bytes: int | None = None) -> Any:
    """Parse JSON strictly, rejecting duplicate object keys and non-finite numbers."""
    if isinstance(raw, bytes):
        if max_bytes is not None and len(raw) > max_bytes:
            raise ValueError("response_too_large")
        text = raw.decode("utf-8")
    elif isinstance(raw, str):
        if max_bytes is not None and len(raw.encode("utf-8")) > max_bytes:
            raise ValueError("response_too_large")
        text = raw
    else:
        raise ValueError("invalid_json_input")

    def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError("duplicate_json_key")
            obj[key] = value
        return obj

    def _reject_nonfinite(_token: str) -> Any:
        raise ValueError("nonfinite_json_number")

    return json.loads(
        text,
        object_pairs_hook=_no_duplicate_keys,
        parse_constant=_reject_nonfinite,
    )


def parse_next_link(link_header: str | None) -> str | None:
    """Extract the ``rel="next"`` URL from an HTTP ``Link`` header."""
    if not link_header or not isinstance(link_header, str):
        return None
    for match in _LINK_ENTRY_RE.finditer(link_header):
        candidate_url = match.group(1).strip()
        params = match.group(2)
        for rel_match in _REL_PARAM_RE.finditer(params):
            rel_val = rel_match.group(1) or rel_match.group(2) or ""
            if "next" in rel_val.lower().split():
                return candidate_url or None
    return None


def parse_retry_after(
    value: str | None,
    *,
    now: float | None = None,
    max_seconds: float = DEFAULT_MAX_RETRY_AFTER_SECONDS,
) -> float | None:
    """Parse an HTTP ``Retry-After`` header (seconds or HTTP-date) into delay seconds."""
    if not value or not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    try:
        seconds = float(text)
    except ValueError:
        try:
            dt = parsedate_to_datetime(text)
        except (TypeError, ValueError, IndexError):
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        ref_now = time.time() if now is None else float(now)
        seconds = dt.timestamp() - ref_now
    if seconds != seconds or seconds == float("inf") or seconds == float("-inf"):
        return None
    return max(0.0, min(seconds, max_seconds))


def _redact_value(value: Any, token: str | None) -> Any:
    """Recursively redact secrets in strings without altering container/value shapes."""
    if isinstance(value, str):
        return redact_secrets(value, token)
    if type(value) is list:
        return [_redact_value(item, token) for item in value]
    if type(value) is tuple:
        return tuple(_redact_value(item, token) for item in value)
    if type(value) is dict:
        return {
            (redact_secrets(key, token) if isinstance(key, str) else key): _redact_value(
                val, token
            )
            for key, val in value.items()
        }
    return value


class GitHubAPIError(RuntimeError):
    """Structured GitHub API error carrying redacted diagnostics."""

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        url: str = "",
        retry_after: float | None = None,
        token: str | None = None,
        errors: Any = None,
        error_code: str | None = None,
    ) -> None:
        self.status = status
        self.url = redact_secrets(url, token) if url else ""
        self.message = redact_secrets(message, token)
        self.retry_after = retry_after
        self.errors = _redact_value(errors, token)
        self.error_code = error_code
        super().__init__(self.message)


class GitHubAPIClient:
    """Pure-stdlib GitHub REST and GraphQL client with bounded retries."""

    def __init__(
        self,
        token: str | None = None,
        *,
        api_base: str = DEFAULT_API_BASE,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = DEFAULT_MAX_RETRIES,
        backoff_base: float = DEFAULT_BACKOFF_BASE_SECONDS,
        max_retry_after: float = DEFAULT_MAX_RETRY_AFTER_SECONDS,
        user_agent: str = DEFAULT_USER_AGENT,
        allowed_hosts: frozenset[str] | None = None,
        max_response_bytes: int | None = None,
        strict_json: bool = False,
        opener: Callable[..., Any] | None = None,
        sleep: Callable[[float], Any] | None = None,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if max_retries < 0:
            raise ValueError("max_retries must be non-negative")
        if backoff_base < 0:
            raise ValueError("backoff_base must be non-negative")
        if max_retry_after < 0:
            raise ValueError("max_retry_after must be non-negative")
        if max_response_bytes is not None and max_response_bytes <= 0:
            raise ValueError("max_response_bytes must be positive")

        cleaned_base = api_base.rstrip("/")
        if allowed_hosts is not None:
            validate_api_url(cleaned_base, allowed_hosts=allowed_hosts)
        else:
            parsed = urllib.parse.urlsplit(cleaned_base)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ValueError("disallowed_api_url")
            if parsed.username or parsed.password:
                raise ValueError("disallowed_api_url")

        self._token = token.strip() if isinstance(token, str) and token.strip() else None
        self.api_base = cleaned_base
        self.timeout = float(timeout)
        self.max_retries = int(max_retries)
        self.backoff_base = float(backoff_base)
        self.max_retry_after = float(max_retry_after)
        self.user_agent = user_agent
        self._allowed_hosts = allowed_hosts
        self._max_response_bytes = max_response_bytes
        self._strict_json = bool(strict_json)
        self._opener = opener or urllib.request.urlopen
        self._sleep = sleep or time.sleep

        base_parts = urllib.parse.urlsplit(self.api_base)
        self._base_origin = (base_parts.scheme, base_parts.netloc.lower())

    def __repr__(self) -> str:
        return (
            f"GitHubAPIClient(api_base={self.api_base!r}, "
            f"authenticated={self._token is not None}, timeout={self.timeout!r})"
        )

    def headers(self, *, extra_headers: Mapping[str, str] | None = None) -> dict[str, str]:
        result = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": self.user_agent,
        }
        if self._token:
            result["Authorization"] = f"Bearer {self._token}"
        if extra_headers:
            result.update(extra_headers)
        return result

    def resolve_url(self, path_or_url: str) -> str:
        if path_or_url.startswith(("http://", "https://")):
            url = path_or_url
        else:
            suffix = path_or_url if path_or_url.startswith("/") else f"/{path_or_url}"
            url = f"{self.api_base}{suffix}"
        if self._allowed_hosts is not None:
            validate_api_url(url, allowed_hosts=self._allowed_hosts)
        else:
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ValueError("disallowed_api_url")
            if parsed.username or parsed.password:
                raise ValueError("disallowed_api_url")
        return url

    def _backoff_delay(self, attempt: int) -> float:
        return min(self.backoff_base * (2 ** attempt), self.max_retry_after)

    @staticmethod
    def _extract_headers(obj: Any) -> dict[str, str]:
        raw_headers = getattr(obj, "headers", None)
        if raw_headers is not None and hasattr(raw_headers, "items"):
            return {str(k).lower(): str(v) for k, v in raw_headers.items()}
        return {}

    def _read_error_snippet(self, exc: urllib.error.HTTPError) -> str:
        try:
            body_bytes = exc.read(_MAX_ERROR_BODY_BYTES) if hasattr(exc, "read") else b""
        except Exception:
            body_bytes = b""
        finally:
            try:
                exc.close()
            except Exception:
                pass
        if not body_bytes:
            return ""
        text = body_bytes.decode("utf-8", errors="replace").strip()
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict) and isinstance(parsed.get("message"), str):
                return parsed["message"]
        except ValueError:
            pass
        return text[:200]

    def request_json(
        self,
        method: str,
        path_or_url: str,
        payload: Any = None,
        *,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
        strict_json: bool | None = None,
        max_response_bytes: int | None = None,
        expected_statuses: frozenset[int] | None = None,
        return_headers: bool = False,
    ) -> Any:
        """Send an HTTP request and decode a JSON response with bounded retries."""
        url = self.resolve_url(path_or_url)
        effective_timeout = self.timeout if timeout is None else float(timeout)
        if effective_timeout <= 0:
            raise ValueError("timeout must be positive")
        retries = self.max_retries if max_retries is None else int(max_retries)
        if retries < 0:
            raise ValueError("max_retries must be non-negative")
        use_strict_json = self._strict_json if strict_json is None else bool(strict_json)
        byte_limit = self._max_response_bytes if max_response_bytes is None else max_response_bytes

        req_headers = self.headers(extra_headers=headers)
        body: bytes | None = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")

        for attempt in range(retries + 1):
            req = urllib.request.Request(
                url,
                data=body,
                headers=req_headers,
                method=method.upper(),
            )
            try:
                with self._opener(req, timeout=effective_timeout) as resp:
                    status = getattr(resp, "status", None)
                    if status is None:
                        status = getattr(resp, "code", 200)
                    resp_headers = self._extract_headers(resp)
                    if byte_limit is not None:
                        raw = resp.read(byte_limit + 1)
                    else:
                        raw = resp.read()
            except urllib.error.HTTPError as exc:
                status_code = getattr(exc, "code", None)
                err_headers = self._extract_headers(exc)
                retry_after = parse_retry_after(
                    err_headers.get("retry-after"),
                    max_seconds=self.max_retry_after,
                )
                reason = str(getattr(exc, "reason", "") or "")
                detail = self._read_error_snippet(exc)
                if status_code in RETRYABLE_STATUS_CODES and attempt < retries:
                    delay = retry_after if retry_after is not None else self._backoff_delay(attempt)
                    self._sleep(delay)
                    continue
                msg_parts = [f"HTTP {status_code}"]
                if reason:
                    msg_parts.append(reason)
                if detail and detail != reason:
                    msg_parts.append(detail)
                raise GitHubAPIError(
                    ": ".join(msg_parts),
                    status=status_code,
                    url=url,
                    retry_after=retry_after,
                    token=self._token,
                    error_code=f"http_{status_code}_error" if status_code is not None else "http_error",
                ) from None
            except urllib.error.URLError as exc:
                if attempt < retries:
                    self._sleep(self._backoff_delay(attempt))
                    continue
                is_timeout = isinstance(exc.reason, (TimeoutError, socket.timeout))
                raise GitHubAPIError(
                    f"Network error contacting GitHub API: {exc.reason}",
                    status=None,
                    url=url,
                    token=self._token,
                    error_code="request_timeout" if is_timeout else "network_error",
                ) from None
            except (TimeoutError, socket.timeout):
                if attempt < retries:
                    self._sleep(self._backoff_delay(attempt))
                    continue
                raise GitHubAPIError(
                    f"Request timed out after {effective_timeout}s",
                    status=None,
                    url=url,
                    token=self._token,
                    error_code="request_timeout",
                ) from None
            except OSError as exc:
                raise GitHubAPIError(
                    f"Transport OS error: {type(exc).__name__}",
                    status=None,
                    url=url,
                    token=self._token,
                    error_code="transport_os_error",
                ) from None

            status_int = int(status)
            status_ok = (
                status_int in expected_statuses
                if expected_statuses is not None
                else (200 <= status_int < 300)
            )
            if not status_ok:
                retry_after = parse_retry_after(
                    resp_headers.get("retry-after"),
                    max_seconds=self.max_retry_after,
                )
                if status_int in RETRYABLE_STATUS_CODES and attempt < retries:
                    delay = retry_after if retry_after is not None else self._backoff_delay(attempt)
                    self._sleep(delay)
                    continue
                raise GitHubAPIError(
                    f"Unexpected HTTP status {status_int}",
                    status=status_int,
                    url=url,
                    retry_after=retry_after,
                    token=self._token,
                    error_code=f"http_{status_int}_unexpected",
                )

            if byte_limit is not None and len(raw) > byte_limit:
                raise GitHubAPIError(
                    f"GitHub API response exceeded {byte_limit} bytes",
                    status=int(status),
                    url=url,
                    token=self._token,
                    error_code="response_too_large",
                )

            if not raw:
                parsed: Any = None
            else:
                try:
                    if use_strict_json:
                        parsed = strict_json_loads(raw, max_bytes=byte_limit)
                    else:
                        parsed = json.loads(raw.decode("utf-8"))
                except (ValueError, UnicodeDecodeError) as exc:
                    raise GitHubAPIError(
                        f"Invalid JSON response: {exc}",
                        status=int(status),
                        url=url,
                        token=self._token,
                        error_code="invalid_json_response",
                    ) from None

            if return_headers:
                return parsed, resp_headers
            return parsed

        raise GitHubAPIError(
            "Exhausted retry budget",
            status=None,
            url=url,
            token=self._token,
            error_code="retry_exhausted",
        )

    def get_paginated(
        self,
        path: str,
        *,
        max_pages: int | None = None,
        page_fetcher: Callable[[str], tuple[Any, dict[str, str]]] | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch all pages of a GitHub REST list endpoint via ``Link`` headers."""
        if max_pages is not None and max_pages < 1:
            raise ValueError("max_pages must be positive")
        fetcher = (
            page_fetcher
            if page_fetcher is not None
            else (lambda page_url: self.request_json("GET", page_url, return_headers=True))
        )

        url: str | None = self.resolve_url(path)
        items: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        pages_fetched = 0

        while url:
            if url in seen_urls:
                raise GitHubAPIError(
                    "Detected pagination loop in Link header",
                    status=None,
                    url=url,
                    token=self._token,
                    error_code="pagination_loop",
                )
            seen_urls.add(url)
            if max_pages is not None and pages_fetched >= max_pages:
                raise GitHubAPIError(
                    f"Pagination exceeded max_pages={max_pages}",
                    status=None,
                    url=url,
                    token=self._token,
                    error_code="max_pages_exceeded",
                )

            data, resp_headers = fetcher(url)
            pages_fetched += 1
            if not isinstance(data, list):
                raise GitHubAPIError(
                    f"Expected JSON list from GitHub API path {path}",
                    status=None,
                    url=url,
                    token=self._token,
                    error_code="invalid_list_payload",
                )
            items.extend(item for item in data if isinstance(item, dict))

            next_url = parse_next_link(resp_headers.get("link"))
            if next_url is not None:
                parsed_next = urllib.parse.urlsplit(next_url)
                if (parsed_next.scheme, parsed_next.netloc.lower()) != self._base_origin:
                    raise GitHubAPIError(
                        "Refusing cross-origin pagination Link URL",
                        status=None,
                        url=next_url,
                        token=self._token,
                        error_code="cross_origin_next_link",
                    )
                self.resolve_url(next_url)
            url = next_url

        return items

    def graphql(
        self,
        query: str,
        variables: Mapping[str, Any] | None = None,
        *,
        graphql_url: str | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
        strict_json: bool | None = None,
        max_response_bytes: int | None = None,
    ) -> dict[str, Any]:
        """Execute a GitHub GraphQL query or mutation and return its ``data`` mapping."""
        if graphql_url is not None:
            target_url = self.resolve_url(graphql_url)
        elif self.api_base.endswith("/graphql"):
            target_url = self.api_base
        else:
            target_url = self.resolve_url("/graphql")

        payload = self.request_json(
            "POST",
            target_url,
            payload={"query": query, "variables": dict(variables or {})},
            timeout=timeout,
            max_retries=max_retries,
            strict_json=strict_json,
            max_response_bytes=max_response_bytes,
            expected_statuses=frozenset({200}),
            return_headers=False,
        )

        if type(payload) is not dict:
            raise GitHubAPIError(
                "Invalid GraphQL payload (expected JSON object)",
                status=200,
                url=target_url,
                token=self._token,
                error_code="invalid_graphql_payload",
            )

        raw_errors = payload.get("errors")
        if raw_errors:
            messages = (
                [
                    err["message"]
                    for err in raw_errors
                    if type(err) is dict and type(err.get("message")) is str and err["message"]
                ]
                if type(raw_errors) is list
                else []
            )
            summary = "; ".join(messages) if messages else "GraphQL operation returned errors"
            raise GitHubAPIError(
                summary,
                status=200,
                url=target_url,
                token=self._token,
                errors=raw_errors,
                error_code="graphql_errors",
            )

        data = payload.get("data")
        if type(data) is not dict:
            raise GitHubAPIError(
                "Missing GraphQL data object",
                status=200,
                url=target_url,
                token=self._token,
                error_code="missing_graphql_data",
            )
        return data
