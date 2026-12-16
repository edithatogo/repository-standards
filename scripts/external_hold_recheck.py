#!/usr/bin/env python3
"""Weekly read-only external-hold re-checker.

Pure Python 3.11+ standard library, read-only, and fail-safe on individual
probe outages with explicit status reporting.

Probes:
  1. npm KaTeX dependency readiness (`micromark-extension-math/latest`):
     inspects `dependencies.katex` first (falling back to
     `peerDependencies.katex` only if absent) and conservatively evaluates
     whether the declared range satisfies the active KaTeX override version
     from `templates/docs/package.json` (default ``0.19.1``), signaling whether PR #508's KaTeX override can be retired.
  2. GitHub `external-hold` & unlabeled open issues audit:
     paginates open repository issues (filtering out pull requests), summarizes
     `external-hold` age/staleness and review readiness, and reports the
     unlabeled open non-PR issue backlog.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HTTP_TIMEOUT_SECONDS = 30
socket.setdefaulttimeout(HTTP_TIMEOUT_SECONDS)

SCHEMA_VERSION = "1.0"
DEFAULT_REPO = "edithatogo/repository-standards"
DEFAULT_STALE_DAYS = 30
DEFAULT_KATEX_TARGET = "0.19.1"
DEFAULT_PACKAGE_JSON_PATH = (
    Path(__file__).resolve().parents[1] / "templates" / "docs" / "package.json"
)
NPM_PACKAGE_NAME = "micromark-extension-math"
NPM_LATEST_URL = f"https://registry.npmjs.org/{NPM_PACKAGE_NAME}/latest"
GITHUB_API_BASE = "https://api.github.com"
EXTERNAL_HOLD_LABEL = "external-hold"
MAX_GITHUB_PAGES = 50
GITHUB_PER_PAGE = 100
USER_AGENT = "repository-standards-external-hold-recheck/1.0"

_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_SEMVER_FULL_RE = re.compile(
    r"^v?(?P<major>0|[1-9][0-9]*)\.(?P<minor>0|[1-9][0-9]*)\.(?P<patch>0|[1-9][0-9]*)"
    r"(?:-(?P<pre>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+(?P<build>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)
_PARTIAL_VERSION_RE = re.compile(
    r"^v?(?P<major>0|[1-9][0-9]*|[xX*])"
    r"(?:\.(?P<minor>0|[1-9][0-9]*|[xX*])"
    r"(?:\.(?P<patch>0|[1-9][0-9]*|[xX*])"
    r"(?:-(?P<pre>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+(?P<build>[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?)?)?$"
)
_COMPARATOR_RE = re.compile(r"^(?P<op><=|>=|<|>|=|\^|~)?(?P<ver>.+)$")
_LINK_NEXT_RE = re.compile(r'<([^>]+)>\s*;\s*[^,]*rel="next"')
_OVERRIDE_PREFIX_RE = re.compile(r"^(?:<=|>=|<|>|=|\^|~)\s*")


@dataclass(frozen=True)
class FetchResponse:
    """Normalized HTTP JSON payload plus response headers."""

    payload: Any
    headers: dict[str, str]


Fetcher = Callable[[str, dict[str, str]], Any]


@dataclass(frozen=True)
class SemVer:
    """Parsed semantic version with full SemVer 2.0.0 ordering."""

    major: int
    minor: int
    patch: int
    prerelease: tuple[int | str, ...] = ()

    def _compare_key(self, other: SemVer) -> int:
        base_self = (self.major, self.minor, self.patch)
        base_other = (other.major, other.minor, other.patch)
        if base_self != base_other:
            return -1 if base_self < base_other else 1
        if not self.prerelease and not other.prerelease:
            return 0
        if not self.prerelease:
            return 1
        if not other.prerelease:
            return -1
        for left, right in zip(self.prerelease, other.prerelease):
            if left == right:
                continue
            if isinstance(left, int) and isinstance(right, int):
                return -1 if left < right else 1
            if isinstance(left, int):
                return -1
            if isinstance(right, int):
                return 1
            return -1 if left < right else 1
        if len(self.prerelease) == len(other.prerelease):
            return 0
        return -1 if len(self.prerelease) < len(other.prerelease) else 1

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._compare_key(other) < 0

    def __le__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._compare_key(other) <= 0

    def __gt__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._compare_key(other) > 0

    def __ge__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._compare_key(other) >= 0

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._compare_key(other) == 0


@dataclass(frozen=True)
class PrimitiveComparator:
    """Single normalized semver inequality comparator."""

    op: str
    version: SemVer

    def matches(self, target: SemVer) -> bool:
        if self.op == "=":
            return target == self.version
        if self.op == ">=":
            return target >= self.version
        if self.op == ">":
            return target > self.version
        if self.op == "<=":
            return target <= self.version
        if self.op == "<":
            return target < self.version
        raise ValueError(f"Unsupported primitive comparator operator: {self.op!r}")


def _parse_prerelease(raw: str | None) -> tuple[int | str, ...]:
    if not raw:
        return ()
    parts: list[int | str] = []
    for ident in raw.split("."):
        if ident.isdigit():
            if len(ident) > 1 and ident.startswith("0"):
                raise ValueError(
                    f"Numeric prerelease identifier has leading zero: {ident!r}"
                )
            parts.append(int(ident))
        else:
            parts.append(ident)
    return tuple(parts)


def parse_semver(version_str: str) -> SemVer:
    """Parse a strict MAJOR.MINOR.PATCH semantic version."""
    text = version_str.strip()
    match = _SEMVER_FULL_RE.fullmatch(text)
    if not match:
        raise ValueError(f"Invalid semantic version: {version_str!r}")
    return SemVer(
        major=int(match.group("major")),
        minor=int(match.group("minor")),
        patch=int(match.group("patch")),
        prerelease=_parse_prerelease(match.group("pre")),
    )


def _is_wildcard(token: str | None) -> bool:
    return token is None or token in {"x", "X", "*"}


def _parse_partial(
    ver_str: str,
) -> tuple[int | None, int | None, int | None, tuple[int | str, ...]]:
    match = _PARTIAL_VERSION_RE.fullmatch(ver_str)
    if not match:
        raise ValueError(f"Invalid version token: {ver_str!r}")
    raw_major = match.group("major")
    raw_minor = match.group("minor")
    raw_patch = match.group("patch")
    raw_pre = match.group("pre")

    major = None if _is_wildcard(raw_major) else int(raw_major)
    minor = None if _is_wildcard(raw_minor) else int(raw_minor)
    patch = None if _is_wildcard(raw_patch) else int(raw_patch)

    if major is None and (minor is not None or patch is not None):
        raise ValueError(f"Wildcard major with concrete minor/patch: {ver_str!r}")
    if minor is None and patch is not None:
        raise ValueError(f"Wildcard minor with concrete patch: {ver_str!r}")
    if raw_pre is not None and (major is None or minor is None or patch is None):
        raise ValueError(f"Prerelease requires full major.minor.patch: {ver_str!r}")

    return major, minor, patch, _parse_prerelease(raw_pre)


def _expand_comparator_token(token: str) -> list[PrimitiveComparator]:
    """Expand one npm comparator token into primitive inequalities."""
    if token in {"*", "x", "X"}:
        return [PrimitiveComparator(">=", SemVer(0, 0, 0))]

    match = _COMPARATOR_RE.fullmatch(token)
    if not match:
        raise ValueError(f"Unparseable comparator token: {token!r}")

    op = match.group("op") or ""
    ver_str = match.group("ver")
    major, minor, patch, pre = _parse_partial(ver_str)

    if op == "^":
        if major is None:
            return [PrimitiveComparator(">=", SemVer(0, 0, 0))]
        if minor is None:
            return [
                PrimitiveComparator(">=", SemVer(major, 0, 0)),
                PrimitiveComparator("<", SemVer(major + 1, 0, 0)),
            ]
        if patch is None:
            upper = (
                SemVer(major + 1, 0, 0) if major > 0 else SemVer(0, minor + 1, 0)
            )
            return [
                PrimitiveComparator(">=", SemVer(major, minor, 0)),
                PrimitiveComparator("<", upper),
            ]
        lower = SemVer(major, minor, patch, pre)
        if major > 0:
            upper = SemVer(major + 1, 0, 0)
        elif minor > 0:
            upper = SemVer(0, minor + 1, 0)
        else:
            upper = SemVer(0, 0, patch + 1)
        return [
            PrimitiveComparator(">=", lower),
            PrimitiveComparator("<", upper),
        ]

    if op == "~":
        if major is None:
            return [PrimitiveComparator(">=", SemVer(0, 0, 0))]
        if minor is None:
            return [
                PrimitiveComparator(">=", SemVer(major, 0, 0)),
                PrimitiveComparator("<", SemVer(major + 1, 0, 0)),
            ]
        patch_num = 0 if patch is None else patch
        return [
            PrimitiveComparator(">=", SemVer(major, minor, patch_num, pre)),
            PrimitiveComparator("<", SemVer(major, minor + 1, 0)),
        ]

    if op in {"", "="}:
        if major is None:
            return [PrimitiveComparator(">=", SemVer(0, 0, 0))]
        if minor is None:
            return [
                PrimitiveComparator(">=", SemVer(major, 0, 0)),
                PrimitiveComparator("<", SemVer(major + 1, 0, 0)),
            ]
        if patch is None:
            return [
                PrimitiveComparator(">=", SemVer(major, minor, 0)),
                PrimitiveComparator("<", SemVer(major, minor + 1, 0)),
            ]
        return [PrimitiveComparator("=", SemVer(major, minor, patch, pre))]

    if op == ">=":
        if major is None:
            return [PrimitiveComparator(">=", SemVer(0, 0, 0))]
        return [PrimitiveComparator(">=", SemVer(major, minor or 0, patch or 0, pre))]

    if op == ">":
        if major is None:
            return [PrimitiveComparator("<", SemVer(0, 0, 0))]
        if minor is None:
            return [PrimitiveComparator(">=", SemVer(major + 1, 0, 0))]
        if patch is None:
            return [PrimitiveComparator(">=", SemVer(major, minor + 1, 0))]
        return [PrimitiveComparator(">", SemVer(major, minor, patch, pre))]

    if op == "<=":
        if major is None:
            return [PrimitiveComparator(">=", SemVer(0, 0, 0))]
        if minor is None:
            return [PrimitiveComparator("<", SemVer(major + 1, 0, 0))]
        if patch is None:
            return [PrimitiveComparator("<", SemVer(major, minor + 1, 0))]
        return [PrimitiveComparator("<=", SemVer(major, minor, patch, pre))]

    if op == "<":
        if major is None:
            return [PrimitiveComparator("<", SemVer(0, 0, 0))]
        return [PrimitiveComparator("<", SemVer(major, minor or 0, patch or 0, pre))]

    raise ValueError(f"Unsupported comparator operator: {op!r}")


def _parse_comparator_set(raw_set: str) -> list[PrimitiveComparator]:
    """Parse one AND-joined comparator set (including optional hyphen range)."""
    text = raw_set.strip()
    if not text:
        raise ValueError("Empty comparator set in semver range")

    if " - " in text:
        parts = text.split(" - ")
        if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
            raise ValueError(f"Malformed hyphen range: {raw_set!r}")
        left_tok, right_tok = parts[0].strip(), parts[1].strip()
        if any(ch.isspace() for ch in left_tok) or any(ch.isspace() for ch in right_tok):
            raise ValueError(f"Malformed hyphen range bounds: {raw_set!r}")
        left_cmp = _expand_comparator_token(f">={left_tok}")
        right_cmp = _expand_comparator_token(f"<={right_tok}")
        return left_cmp + right_cmp

    normalized = re.sub(r"(<=|>=|<|>|=|\^|~)\s+", r"\1", text)
    tokens = normalized.split()
    if not tokens:
        raise ValueError("Empty comparator set in semver range")

    comparators: list[PrimitiveComparator] = []
    for tok in tokens:
        comparators.extend(_expand_comparator_token(tok))
    return comparators


def evaluate_semver_range(
    range_spec: str | None,
    target_version: str,
) -> tuple[bool, str | None]:
    """Conservatively evaluate whether ``target_version`` satisfies ``range_spec``.

    Returns ``(satisfied, parse_warning)``. Any missing, empty, or unparseable
    comparator set fails closed with ``(False, "<reason>")``.
    """
    target = parse_semver(target_version)
    if range_spec is None:
        return False, "katex dependency range is not declared"
    if not isinstance(range_spec, str) or not range_spec.strip():
        return False, "katex dependency range is empty or non-string"

    raw_sets = range_spec.split("||")
    parsed_sets: list[list[PrimitiveComparator]] = []
    for raw_set in raw_sets:
        try:
            parsed_sets.append(_parse_comparator_set(raw_set))
        except ValueError as exc:
            return False, f"Unparseable semver range {range_spec!r}: {exc}"

    for comp_set in parsed_sets:
        if target.prerelease:
            matching_pre_tuple = any(
                comp.version.prerelease
                and (comp.version.major, comp.version.minor, comp.version.patch)
                == (target.major, target.minor, target.patch)
                for comp in comp_set
            )
            if not matching_pre_tuple:
                continue
        if all(comp.matches(target) for comp in comp_set):
            return True, None
    return False, None


def _sanitize_error(message: str, token: str | None = None) -> str:
    cleaned = message
    if token:
        cleaned = cleaned.replace(token, "[REDACTED]")
    return cleaned


def default_http_fetcher(url: str, headers: dict[str, str]) -> FetchResponse:
    """Perform a bounded read-only HTTP GET request returning JSON and headers."""
    socket.setdefaulttimeout(HTTP_TIMEOUT_SECONDS)
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise ValueError(f"Refusing non-HTTPS URL: {url!r}")
    request = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
        raw_bytes = response.read()
        resp_headers = {k.lower(): v for k, v in response.headers.items()}
    payload = json.loads(raw_bytes.decode("utf-8"))
    return FetchResponse(payload=payload, headers=resp_headers)


def _call_fetcher(fetcher: Fetcher, url: str, headers: dict[str, str]) -> FetchResponse:
    result = fetcher(url, headers)
    if isinstance(result, FetchResponse):
        return FetchResponse(
            payload=result.payload,
            headers={str(k).lower(): str(v) for k, v in result.headers.items()},
        )
    if (
        isinstance(result, tuple)
        and len(result) == 2
        and isinstance(result[1], dict)
    ):
        return FetchResponse(
            payload=result[0],
            headers={str(k).lower(): str(v) for k, v in result[1].items()},
        )
    return FetchResponse(payload=result, headers={})


def _extract_next_link(headers: dict[str, str]) -> str | None:
    link_header = headers.get("link")
    if not link_header:
        return None
    match = _LINK_NEXT_RE.search(link_header)
    if not match:
        return None
    next_url = match.group(1)
    parsed = urllib.parse.urlparse(next_url)
    if parsed.scheme != "https" or parsed.netloc != "api.github.com":
        raise ValueError(f"Unexpected pagination host in Link header: {next_url!r}")
    return next_url


def _parse_iso_utc(raw: str) -> datetime:
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _whole_days_since(then: datetime, now: datetime) -> int:
    delta = now - then
    return max(0, int(delta.total_seconds() // 86400))


def _extract_katex_spec(mapping: Any) -> tuple[bool, str | None]:
    if not isinstance(mapping, dict) or "katex" not in mapping:
        return False, None
    raw_value = mapping["katex"]
    if raw_value is None:
        return True, None
    return True, raw_value if isinstance(raw_value, str) else str(raw_value)


def resolve_katex_target_from_package_json(
    package_json_path: Path | str = DEFAULT_PACKAGE_JSON_PATH,
    *,
    fallback: str = DEFAULT_KATEX_TARGET,
) -> str:
    """Derive the active KaTeX override version from ``templates/docs/package.json``.

    Inspects ``overrides["micromark-extension-math"]["katex"]`` first and
    ``overrides["katex"]`` second. Accepts either an exact semver string
    (e.g. ``"0.19.1"``) or a single prefixed semver constraint (e.g.
    ``"^0.19.1"`` / ``">=0.19.1"``). Falls back cleanly to ``fallback`` if the
    file or override is absent or unparseable.
    """
    parse_semver(fallback)
    path = Path(package_json_path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return fallback

    if not isinstance(payload, dict):
        return fallback
    overrides = payload.get("overrides")
    if not isinstance(overrides, dict):
        return fallback

    raw_spec: Any = None
    pkg_override = overrides.get(NPM_PACKAGE_NAME)
    if isinstance(pkg_override, dict) and "katex" in pkg_override:
        raw_spec = pkg_override["katex"]
    elif isinstance(overrides.get("katex"), str):
        raw_spec = overrides["katex"]

    if not isinstance(raw_spec, str) or not raw_spec.strip():
        return fallback

    candidate = _OVERRIDE_PREFIX_RE.sub("", raw_spec.strip())
    try:
        parse_semver(candidate)
    except ValueError:
        return fallback
    return candidate


def probe_npm_katex_readiness(
    *,
    katex_target: str | None = None,
    fetcher: Fetcher = default_http_fetcher,
    package_url: str = NPM_LATEST_URL,
    package_json_path: Path | str = DEFAULT_PACKAGE_JSON_PATH,
) -> dict[str, Any]:
    """Probe npm registry for micromark-extension-math KaTeX dependency range.

    Checks ``dependencies.katex`` first (matching the published package
    manifest structure) and falls back to ``peerDependencies.katex`` only when
    ``dependencies.katex`` is absent.
    """
    resolved_target = (
        katex_target
        if katex_target is not None
        else resolve_katex_target_from_package_json(package_json_path)
    )
    parse_semver(resolved_target)
    headers = {
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }
    try:
        response = _call_fetcher(fetcher, package_url, headers)
        payload = response.payload
        if not isinstance(payload, dict):
            raise TypeError("npm registry payload is not a JSON object")
        version = payload.get("version")
        if not isinstance(version, str) or not version.strip():
            raise ValueError("npm registry payload missing non-empty 'version'")

        has_dep_katex, deps_katex = _extract_katex_spec(payload.get("dependencies"))
        has_peer_katex, peer_katex = _extract_katex_spec(
            payload.get("peerDependencies")
        )

        dependency_field: str | None
        active_range: str | None
        if has_dep_katex:
            dependency_field = "dependencies"
            active_range = deps_katex
        elif has_peer_katex:
            dependency_field = "peerDependencies"
            active_range = peer_katex
        else:
            dependency_field = None
            active_range = None

        retirable, parse_warning = evaluate_semver_range(active_range, resolved_target)
        return {
            "status": "ok",
            "package": NPM_PACKAGE_NAME,
            "url": package_url,
            "latest_version": version.strip(),
            "dependency_field": dependency_field,
            "katex_range": active_range,
            "dependencies_katex": deps_katex,
            "peer_dependencies_katex": peer_katex,
            "katex_target": resolved_target,
            "override_retirable": retirable,
            "parse_warning": parse_warning,
            "error": None,
        }
    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        return {
            "status": "error",
            "package": NPM_PACKAGE_NAME,
            "url": package_url,
            "latest_version": None,
            "dependency_field": None,
            "katex_range": None,
            "dependencies_katex": None,
            "peer_dependencies_katex": None,
            "katex_target": resolved_target,
            "override_retirable": False,
            "parse_warning": None,
            "error": _sanitize_error(f"{type(exc).__name__}: {exc}"),
        }


def _extract_label_names(raw_labels: Any) -> list[str]:
    if not isinstance(raw_labels, list):
        return []
    names: list[str] = []
    for item in raw_labels:
        if isinstance(item, dict):
            name = item.get("name")
            if isinstance(name, str) and name.strip():
                names.append(name.strip())
        elif isinstance(item, str) and item.strip():
            names.append(item.strip())
    return sorted(names)


def probe_github_external_holds(
    *,
    repo: str = DEFAULT_REPO,
    stale_days_threshold: int = DEFAULT_STALE_DAYS,
    fetcher: Fetcher = default_http_fetcher,
    now: datetime | None = None,
    token: str | None = None,
) -> dict[str, Any]:
    """Audit open `external-hold` and unlabeled non-PR issues via GitHub REST API."""
    if not _REPO_RE.fullmatch(repo):
        raise ValueError(f"Invalid GitHub repository slug: {repo!r}")
    if stale_days_threshold < 0:
        raise ValueError(
            f"stale_days_threshold must be >= 0, got {stale_days_threshold}"
        )

    reference_now = (now or datetime.now(UTC)).astimezone(UTC)
    auth_token = (
        token
        if token is not None
        else (os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()
    )
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": USER_AGENT,
    }
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"

    all_items: list[dict[str, Any]] = []
    pages_fetched = 0
    page = 1
    next_url: str | None = (
        f"{GITHUB_API_BASE}/repos/{repo}/issues"
        f"?state=open&per_page={GITHUB_PER_PAGE}&page={page}"
    )

    try:
        while next_url is not None:
            if pages_fetched >= MAX_GITHUB_PAGES:
                raise ValueError(
                    f"Pagination exceeded safety cap of {MAX_GITHUB_PAGES} pages"
                )
            response = _call_fetcher(fetcher, next_url, headers)
            pages_fetched += 1
            payload = response.payload
            if not isinstance(payload, list):
                raise TypeError("GitHub issues API payload is not a JSON list")
            for item in payload:
                if not isinstance(item, dict):
                    raise TypeError("GitHub issues API element is not a JSON object")
                all_items.append(item)

            if "link" in response.headers:
                next_url = _extract_next_link(response.headers)
            elif len(payload) == GITHUB_PER_PAGE:
                page += 1
                next_url = (
                    f"{GITHUB_API_BASE}/repos/{repo}/issues"
                    f"?state=open&per_page={GITHUB_PER_PAGE}&page={page}"
                )
            else:
                next_url = None

        external_hold_issues: list[dict[str, Any]] = []
        unlabeled_issues: list[dict[str, Any]] = []
        open_issue_count = 0
        pull_requests_filtered = 0

        for item in all_items:
            if "pull_request" in item:
                pull_requests_filtered += 1
                continue
            open_issue_count += 1

            number = item.get("number")
            title = str(item.get("title") or "")
            url = str(item.get("html_url") or item.get("url") or "")
            created_at = str(item.get("created_at") or "")
            updated_at = str(item.get("updated_at") or created_at)

            created_dt = _parse_iso_utc(created_at)
            updated_dt = _parse_iso_utc(updated_at)
            age_days = _whole_days_since(created_dt, reference_now)
            stale_days = _whole_days_since(updated_dt, reference_now)
            labels = _extract_label_names(item.get("labels"))
            label_lowers = {label.lower() for label in labels}

            if EXTERNAL_HOLD_LABEL in label_lowers:
                external_hold_issues.append(
                    {
                        "number": number,
                        "title": title,
                        "url": url,
                        "created_at": created_at,
                        "updated_at": updated_at,
                        "age_days": age_days,
                        "stale_days": stale_days,
                        "needs_review": stale_days >= stale_days_threshold,
                        "labels": labels,
                    }
                )
            if len(labels) == 0:
                unlabeled_issues.append(
                    {
                        "number": number,
                        "title": title,
                        "url": url,
                        "created_at": created_at,
                        "updated_at": updated_at,
                        "age_days": age_days,
                        "stale_days": stale_days,
                    }
                )

        external_hold_issues.sort(
            key=lambda row: (-int(row["stale_days"]), int(row["number"] or 0))
        )
        unlabeled_issues.sort(key=lambda row: int(row["number"] or 0))
        needs_review_count = sum(
            1 for row in external_hold_issues if row["needs_review"]
        )

        return {
            "status": "ok",
            "repo": repo,
            "stale_days_threshold": stale_days_threshold,
            "pages_fetched": pages_fetched,
            "open_issue_count": open_issue_count,
            "pull_requests_filtered": pull_requests_filtered,
            "external_hold_count": len(external_hold_issues),
            "external_hold_needs_review_count": needs_review_count,
            "external_hold_issues": external_hold_issues,
            "unlabeled_count": len(unlabeled_issues),
            "unlabeled_issues": unlabeled_issues,
            "error": None,
        }
    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        return {
            "status": "error",
            "repo": repo,
            "stale_days_threshold": stale_days_threshold,
            "pages_fetched": pages_fetched,
            "open_issue_count": 0,
            "pull_requests_filtered": 0,
            "external_hold_count": 0,
            "external_hold_needs_review_count": 0,
            "external_hold_issues": [],
            "unlabeled_count": 0,
            "unlabeled_issues": [],
            "error": _sanitize_error(f"{type(exc).__name__}: {exc}", auth_token),
        }


def run_recheck(
    *,
    repo: str = DEFAULT_REPO,
    stale_days: int = DEFAULT_STALE_DAYS,
    katex_target: str | None = None,
    skip_npm: bool = False,
    skip_github: bool = False,
    npm_fetcher: Fetcher = default_http_fetcher,
    github_fetcher: Fetcher = default_http_fetcher,
    now: datetime | None = None,
    token: str | None = None,
    package_json_path: Path | str = DEFAULT_PACKAGE_JSON_PATH,
) -> dict[str, Any]:
    """Execute enabled read-only probes and build the structured report."""
    if not _REPO_RE.fullmatch(repo):
        raise ValueError(f"Invalid --repo value: {repo!r}")
    if stale_days < 0:
        raise ValueError(f"--stale-days must be >= 0, got {stale_days}")
    resolved_target = (
        katex_target
        if katex_target is not None
        else resolve_katex_target_from_package_json(package_json_path)
    )
    parse_semver(resolved_target)

    reference_now = (now or datetime.now(UTC)).astimezone(UTC)

    if skip_npm:
        npm_result: dict[str, Any] = {
            "status": "skipped",
            "package": NPM_PACKAGE_NAME,
            "url": NPM_LATEST_URL,
            "latest_version": None,
            "dependency_field": None,
            "katex_range": None,
            "dependencies_katex": None,
            "peer_dependencies_katex": None,
            "katex_target": resolved_target,
            "override_retirable": False,
            "parse_warning": None,
            "error": None,
        }
    else:
        npm_result = probe_npm_katex_readiness(
            katex_target=resolved_target,
            fetcher=npm_fetcher,
            package_json_path=package_json_path,
        )

    if skip_github:
        github_result: dict[str, Any] = {
            "status": "skipped",
            "repo": repo,
            "stale_days_threshold": stale_days,
            "pages_fetched": 0,
            "open_issue_count": 0,
            "pull_requests_filtered": 0,
            "external_hold_count": 0,
            "external_hold_needs_review_count": 0,
            "external_hold_issues": [],
            "unlabeled_count": 0,
            "unlabeled_issues": [],
            "error": None,
        }
    else:
        github_result = probe_github_external_holds(
            repo=repo,
            stale_days_threshold=stale_days,
            fetcher=github_fetcher,
            now=reference_now,
            token=token,
        )

    probe_statuses = [npm_result["status"], github_result["status"]]
    active_statuses = [status for status in probe_statuses if status != "skipped"]
    if not active_statuses:
        overall_status = "skipped"
    elif all(status == "ok" for status in active_statuses):
        overall_status = "ok"
    elif all(status == "error" for status in active_statuses):
        overall_status = "error"
    else:
        overall_status = "partial_error"

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": reference_now.isoformat().replace("+00:00", "Z"),
        "repo": repo,
        "stale_days_threshold": stale_days,
        "katex_target": resolved_target,
        "overall_status": overall_status,
        "probes": {
            "npm_katex_readiness": npm_result,
            "github_external_holds": github_result,
        },
    }


def _md_escape(text: str) -> str:
    return " ".join(text.replace("|", "\\|").splitlines()).strip()


def render_markdown(report: dict[str, Any]) -> str:
    """Render a deterministic Markdown summary suitable for GITHUB_STEP_SUMMARY."""
    npm = report["probes"]["npm_katex_readiness"]
    gh = report["probes"]["github_external_holds"]

    lines: list[str] = [
        "# Weekly External-Hold Re-Check",
        "",
        f"- **Repository**: `{report['repo']}`",
        f"- **Generated (UTC)**: `{report['generated_at']}`",
        f"- **Overall status**: `{report['overall_status']}`",
        "",
        "## Probe 1: npm KaTeX dependency readiness",
        "",
    ]

    if npm["status"] == "skipped":
        lines.append("- Status: `skipped` (`--skip-npm`)")
    elif npm["status"] == "error":
        lines.append("- Status: `error` (fail-safe; override remains retained)")
        lines.append(f"- Error: `{_md_escape(str(npm['error']))}`")
    else:
        dep_field = npm.get("dependency_field")
        if dep_field:
            declared_line = f"- Declared `{dep_field}.katex`: `{npm['katex_range']}`"
        else:
            declared_line = "- Declared KaTeX range: `none`"
        lines.extend(
            [
                "- Status: `ok`",
                f"- Package: `{npm['package']}@{npm['latest_version']}`",
                f"- Dependency field: `{dep_field or 'none'}`",
                declared_line,
                f"- Target KaTeX version: `{npm['katex_target']}`",
                f"- **PR #508 KaTeX override retirable**: `{npm['override_retirable']}`",
            ]
        )
        if npm.get("parse_warning"):
            lines.append(
                f"- Parse warning (fail-closed): `{_md_escape(str(npm['parse_warning']))}`"
            )

    lines.extend(
        [
            "",
            "## Probe 2: GitHub `external-hold` and unlabeled open issues",
            "",
        ]
    )

    if gh["status"] == "skipped":
        lines.append("- Status: `skipped` (`--skip-github`)")
    elif gh["status"] == "error":
        lines.append("- Status: `error`")
        lines.append(f"- Error: `{_md_escape(str(gh['error']))}`")
    else:
        lines.extend(
            [
                f"- Status: `ok` (pages fetched: {gh['pages_fetched']})",
                (
                    f"- Open non-PR issues scanned: {gh['open_issue_count']} "
                    f"(pull requests excluded: {gh['pull_requests_filtered']})"
                ),
                (
                    f"- Open `external-hold` issues: {gh['external_hold_count']} "
                    f"(needs review at >= {gh['stale_days_threshold']} stale days: "
                    f"{gh['external_hold_needs_review_count']})"
                ),
                f"- Open unlabeled non-PR issues: {gh['unlabeled_count']}",
            ]
        )

        if gh["external_hold_issues"]:
            lines.extend(
                [
                    "",
                    "### `external-hold` issues",
                    "",
                    "| Issue | Title | Age (days) | Stale (days) | Needs Review |",
                    "| --- | --- | ---: | ---: | --- |",
                ]
            )
            for row in gh["external_hold_issues"]:
                issue_ref = (
                    f"[#{row['number']}]({row['url']})"
                    if row["url"]
                    else f"#{row['number']}"
                )
                lines.append(
                    f"| {issue_ref} | {_md_escape(row['title'])} | "
                    f"{row['age_days']} | {row['stale_days']} | "
                    f"{'yes' if row['needs_review'] else 'no'} |"
                )

        if gh["unlabeled_issues"]:
            lines.extend(
                [
                    "",
                    "### Unlabeled open non-PR issues",
                    "",
                    "| Issue | Title | Age (days) | Stale (days) |",
                    "| --- | --- | ---: | ---: |",
                ]
            )
            for row in gh["unlabeled_issues"]:
                issue_ref = (
                    f"[#{row['number']}]({row['url']})"
                    if row["url"]
                    else f"#{row['number']}"
                )
                lines.append(
                    f"| {issue_ref} | {_md_escape(row['title'])} | "
                    f"{row['age_days']} | {row['stale_days']} |"
                )

    lines.append("")
    return "\n".join(lines)


def _write_text_file(path_str: str, content: str) -> None:
    target = Path(path_str)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def _non_negative_int(raw: str) -> int:
    text = raw.strip()
    if not re.fullmatch(r"[0-9]+", text):
        raise argparse.ArgumentTypeError(
            f"must be a non-negative integer, got {raw!r}"
        )
    return int(text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Read-only weekly external-hold re-checker for npm KaTeX "
            "dependency readiness and GitHub open issue audits."
        )
    )
    parser.add_argument(
        "--repo",
        default=DEFAULT_REPO,
        help=f"GitHub owner/repo slug (default: {DEFAULT_REPO})",
    )
    parser.add_argument(
        "--stale-days",
        type=_non_negative_int,
        default=DEFAULT_STALE_DAYS,
        help=(
            "Stale threshold in days for external-hold review "
            f"(default: {DEFAULT_STALE_DAYS})"
        ),
    )
    parser.add_argument(
        "--katex-target",
        default=None,
        help=(
            "Target KaTeX semantic version (default: derived from "
            f"templates/docs/package.json override, fallback {DEFAULT_KATEX_TARGET})"
        ),
    )
    parser.add_argument(
        "--json-out",
        default=None,
        help="Optional output path for structured JSON report",
    )
    parser.add_argument(
        "--markdown-out",
        default=None,
        help="Optional output path for Markdown summary report",
    )
    parser.add_argument(
        "--skip-npm",
        action="store_true",
        help="Skip the npm registry KaTeX dependency probe",
    )
    parser.add_argument(
        "--skip-github",
        action="store_true",
        help="Skip the GitHub open issues audit probe",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    npm_fetcher: Fetcher = default_http_fetcher,
    github_fetcher: Fetcher = default_http_fetcher,
    now: datetime | None = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if not _REPO_RE.fullmatch(args.repo):
        parser.error(f"Invalid --repo value: {args.repo!r}")
    resolved_katex_target = (
        args.katex_target
        if args.katex_target is not None
        else resolve_katex_target_from_package_json()
    )
    try:
        parse_semver(resolved_katex_target)
    except ValueError as exc:
        parser.error(f"Invalid --katex-target value: {exc}")

    report = run_recheck(
        repo=args.repo,
        stale_days=args.stale_days,
        katex_target=resolved_katex_target,
        skip_npm=args.skip_npm,
        skip_github=args.skip_github,
        npm_fetcher=npm_fetcher,
        github_fetcher=github_fetcher,
        now=now,
    )
    markdown = render_markdown(report)

    if args.json_out:
        _write_text_file(
            args.json_out,
            json.dumps(report, indent=2, sort_keys=False) + "\n",
        )
    if args.markdown_out:
        _write_text_file(args.markdown_out, markdown)
    if not args.json_out and not args.markdown_out:
        sys.stdout.write(markdown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
