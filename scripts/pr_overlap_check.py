#!/usr/bin/env python3
"""Deterministic, fail-closed path-ownership and PR-overlap analyzer.

Operationalizes AGENTS.md's single-writer-per-overlapping-path rule:
- Accepts either local/offline JSON snapshots of open PR file lists
  (``--prs-json``) or read-only live GitHub REST API snapshots
  (``--repo owner/repo`` with explicit timeout and ``GITHUB_TOKEN``/``GH_TOKEN``),
  plus optional candidate file lists (``--candidate-files`` or
  ``--git-diff-base``).
- Computes exact pairwise file-path intersections (and directory-prefix
  ownership overlaps at path-component boundaries) across open PRs and
  candidate changes.
- Fails closed with exit code 2 when ``--fail-on-overlap`` is passed and
  overlaps exist (or on malformed input, boolean-as-int, bad PR numbers,
  path traversal, or truncated provider output).
- Computes deterministic greedy graph-coloring maximal conflict-free parallel
  waves so an orchestrator or multi-agent runner knows immediately which
  PRs/workstreams can execute or merge in parallel.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import tempfile
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_TIMEOUT_SECONDS = 30
MAX_TIMEOUT_SECONDS = 120
MAX_INPUT_BYTES = 8 * 1024 * 1024
MAX_PRS = 500
MAX_FILES_PER_PR = 3000
MAX_PAGES = 30

GITHUB_API_ORIGIN = "https://api.github.com"
REPO_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
GIT_REF_FORBIDDEN_RE = re.compile(r"[\s\x00-\x1f\x7f~^:?*\[\]\\]")
LINK_NEXT_RE = re.compile(r'<([^>]+)>;\s*rel="next"')

AUTHORITY_READONLY = {
    "write_authorized": False,
    "merge_authorized": False,
    "external_state_mutated": False,
}


class OverlapCheckError(ValueError):
    """Raised when inputs, paths, or provider responses violate fail-closed rules."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse HTTP redirects so credentials never follow off-origin targets."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(
            req.full_url,
            code,
            "redirects are refused by fail-closed GitHub API transport",
            headers,
            fp,
        )


@dataclass(frozen=True)
class PullRequestFiles:
    number: int
    files: tuple[str, ...]
    title: str = ""
    head_ref: str = ""
    base_ref: str = ""
    head_sha: str = ""
    draft: bool = False
    workstream: str = ""

    @property
    def node_id(self) -> str:
        return f"PR#{self.number}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.node_id,
            "number": self.number,
            "title": self.title,
            "head_ref": self.head_ref,
            "base_ref": self.base_ref,
            "head_sha": self.head_sha,
            "draft": self.draft,
            "workstream": self.workstream,
            "file_count": len(self.files),
            "files": list(self.files),
        }


@dataclass(frozen=True)
class PairwiseOverlap:
    left: str
    right: str
    shared_paths: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "left": self.left,
            "right": self.right,
            "shared_count": len(self.shared_paths),
            "shared_paths": list(self.shared_paths),
        }


@dataclass(frozen=True)
class ParallelWave:
    wave_number: int
    members: tuple[str, ...]
    files_touched_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "wave_number": self.wave_number,
            "member_count": len(self.members),
            "members": list(self.members),
            "files_touched_count": self.files_touched_count,
            "conflict_free": True,
        }


def is_strict_int(value: Any) -> bool:
    """Return True iff value is an int and NOT a bool."""
    return isinstance(value, int) and not isinstance(value, bool)


def validate_pr_number(value: Any) -> int:
    """Validate a GitHub PR number strictly, rejecting booleans and non-ints."""
    if not is_strict_int(value) or not (1 <= value < 2**63):
        raise OverlapCheckError(f"invalid PR number (must be positive int, not bool): {value!r}")
    return value


def validate_timeout(value: Any) -> float:
    """Validate network/process timeout strictly, rejecting booleans and non-finite values."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise OverlapCheckError(f"timeout must be a positive number (not bool): {value!r}")
    if not math.isfinite(value) or not (0 < value <= MAX_TIMEOUT_SECONDS):
        raise OverlapCheckError(
            f"timeout must be in (0, {MAX_TIMEOUT_SECONDS}]; got {value!r}"
        )
    return float(value)


def validate_repo_slug(repo: Any) -> str:
    """Validate an owner/repo slug strictly."""
    if not isinstance(repo, str) or not REPO_SLUG_RE.fullmatch(repo):
        raise OverlapCheckError(f"invalid repository slug (expected owner/repo): {repo!r}")
    owner, name = repo.split("/", 1)
    if owner in (".", "..") or name in (".", "..") or ".." in owner or ".." in name:
        raise OverlapCheckError(f"unsafe repository slug: {repo!r}")
    return repo


def validate_candidate_id(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise OverlapCheckError(f"invalid candidate id: {value!r}")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise OverlapCheckError("candidate id contains control characters")
    if re.fullmatch(r"PR#\d+", value):
        raise OverlapCheckError(f"candidate id must not collide with PR#<n>: {value!r}")
    return value.strip()


def validate_git_ref(ref: Any) -> str:
    if not isinstance(ref, str) or not ref or len(ref) > 256:
        raise OverlapCheckError(f"invalid git ref: {ref!r}")
    if ref.startswith("-") or ref.startswith("/") or ref.endswith("/") or ref.endswith("."):
        raise OverlapCheckError(f"unsafe git ref: {ref!r}")
    if ".." in ref or "//" in ref or "@{" in ref or GIT_REF_FORBIDDEN_RE.search(ref):
        raise OverlapCheckError(f"unsafe git ref: {ref!r}")
    return ref


def normalize_repo_path(raw: Any, *, allow_prefix: bool = True) -> str:
    """Validate a repository-relative POSIX path, rejecting traversal and unsafe syntax."""
    if not isinstance(raw, str) or not raw or not raw.strip() or len(raw) > 1024:
        raise OverlapCheckError(f"invalid repository path: {raw!r}")
    if raw != raw.strip():
        raise OverlapCheckError(f"path must not have leading/trailing whitespace: {raw!r}")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise OverlapCheckError(f"path contains control characters: {raw!r}")
    if raw.startswith("/") or "\\" in raw or ":" in raw or any(ch in raw for ch in "*?[]"):
        raise OverlapCheckError(f"unsafe repository path: {raw!r}")

    is_prefix = raw.endswith("/")
    if is_prefix and not allow_prefix:
        raise OverlapCheckError(f"directory prefix not permitted here: {raw!r}")
    body = raw[:-1] if is_prefix else raw
    if not body:
        raise OverlapCheckError(f"empty repository path: {raw!r}")

    parts = body.split("/")
    for part in parts:
        if part in ("", ".", "..", ".git"):
            raise OverlapCheckError(f"path traversal or forbidden segment {part!r} in {raw!r}")
    return body + ("/" if is_prefix else "")


def load_strict_json_bytes(raw: bytes, label: str) -> Any:
    if not isinstance(raw, bytes) or not raw:
        raise OverlapCheckError(f"{label}: empty JSON payload")
    if len(raw) > MAX_INPUT_BYTES:
        raise OverlapCheckError(f"{label}: payload exceeds {MAX_INPUT_BYTES} bytes")

    def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, val in pairs:
            if key in result:
                raise OverlapCheckError(f"{label}: duplicate JSON key {key!r}")
            result[key] = val
        return result

    def _reject_constant(token: str) -> Any:
        raise OverlapCheckError(f"{label}: non-finite JSON constant {token!r}")

    try:
        return json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_no_duplicate_keys,
            parse_constant=_reject_constant,
        )
    except OverlapCheckError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise OverlapCheckError(f"{label}: invalid JSON ({exc})") from None


def _parse_pr_files_list(raw_files: Any, pr_number: int) -> tuple[str, ...]:
    if not isinstance(raw_files, list):
        raise OverlapCheckError(f"PR #{pr_number}: files must be a list")
    if len(raw_files) > MAX_FILES_PER_PR:
        raise OverlapCheckError(
            f"PR #{pr_number}: file count ({len(raw_files)}) exceeds bounded limit ({MAX_FILES_PER_PR})"
        )
    paths: set[str] = set()
    for item in raw_files:
        if isinstance(item, str):
            paths.add(normalize_repo_path(item))
        elif isinstance(item, dict):
            if "filename" not in item:
                raise OverlapCheckError(f"PR #{pr_number}: file object missing 'filename'")
            paths.add(normalize_repo_path(item["filename"]))
            if "previous_filename" in item and item["previous_filename"] is not None:
                paths.add(normalize_repo_path(item["previous_filename"]))
        else:
            raise OverlapCheckError(f"PR #{pr_number}: unsupported file entry {item!r}")
    return tuple(sorted(paths))


def _optional_str(entry: dict[str, Any], *keys: str, pr_number: int) -> str:
    for key in keys:
        if key in entry and entry[key] is not None:
            val = entry[key]
            if not isinstance(val, str) or len(val) > 2048:
                raise OverlapCheckError(f"PR #{pr_number}: field {key!r} must be a string")
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in val):
                raise OverlapCheckError(f"PR #{pr_number}: field {key!r} contains control characters")
            return val
    return ""


def parse_prs_payload(
    payload: Any,
    *,
    exclude_prs: set[int] | None = None,
) -> list[PullRequestFiles]:
    """Parse and strictly validate an offline PR list or wrapper snapshot."""
    if isinstance(payload, list):
        raw_list = payload
    elif isinstance(payload, dict):
        has_pr = "pull_requests" in payload
        has_open = "open_prs" in payload
        if has_pr == has_open:
            raise OverlapCheckError(
                "PR JSON object must contain exactly one of 'pull_requests' or 'open_prs'"
            )
        raw_list = payload["pull_requests"] if has_pr else payload["open_prs"]
        if not isinstance(raw_list, list):
            raise OverlapCheckError("PR snapshot container must be a list")
    else:
        raise OverlapCheckError("PR JSON root must be a list or wrapper object")

    if len(raw_list) > MAX_PRS:
        raise OverlapCheckError(f"PR count ({len(raw_list)}) exceeds bounded maximum ({MAX_PRS})")

    excluded: set[int] = set()
    if exclude_prs is not None:
        for num in exclude_prs:
            excluded.add(validate_pr_number(num))

    seen_numbers: set[int] = set()
    records: list[PullRequestFiles] = []

    for idx, entry in enumerate(raw_list):
        if not isinstance(entry, dict):
            raise OverlapCheckError(f"PR entry [{idx}] must be a JSON object")
        number = validate_pr_number(entry.get("number"))
        if number in seen_numbers:
            raise OverlapCheckError(f"duplicate PR number: {number}")
        seen_numbers.add(number)

        files = _parse_pr_files_list(entry.get("files"), number)

        draft_val = False
        for dkey in ("draft", "isDraft"):
            if dkey in entry and entry[dkey] is not None:
                if type(entry[dkey]) is not bool:
                    raise OverlapCheckError(f"PR #{number}: {dkey!r} must be a boolean")
                draft_val = entry[dkey]
                break

        record = PullRequestFiles(
            number=number,
            files=files,
            title=_optional_str(entry, "title", pr_number=number),
            head_ref=_optional_str(entry, "head_ref", "headRefName", "branch", pr_number=number),
            base_ref=_optional_str(entry, "base_ref", "baseRefName", pr_number=number),
            head_sha=_optional_str(entry, "head_sha", "headRefOid", pr_number=number),
            draft=draft_val,
            workstream=_optional_str(entry, "workstream", "package_id", pr_number=number),
        )
        if number not in excluded:
            records.append(record)

    records.sort(key=lambda r: r.number)
    return records


def load_prs_from_json(
    path: Path,
    *,
    exclude_prs: set[int] | None = None,
) -> list[PullRequestFiles]:
    """Load and validate an offline PR file-list snapshot from disk."""
    if path.is_symlink():
        raise OverlapCheckError(f"refusing to read symlink: {path}")
    if not path.exists() or not path.is_file():
        raise OverlapCheckError(f"PR snapshot file not found: {path}")
    with path.open("rb") as handle:
        raw = handle.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        raise OverlapCheckError(f"PR snapshot exceeds {MAX_INPUT_BYTES} bytes")
    payload = load_strict_json_bytes(raw, str(path.name))
    return parse_prs_payload(payload, exclude_prs=exclude_prs)


def _github_get_json(
    opener: Any,
    url: str,
    *,
    token: str | None,
    timeout: float,
) -> tuple[Any, str]:
    if not url.startswith(f"{GITHUB_API_ORIGIN}/repos/"):
        raise OverlapCheckError("refusing non-GitHub API URL")
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "repository-standards-pr-overlap-check/1",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with opener.open(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            if status != 200:
                raise OverlapCheckError(f"GitHub API returned unexpected HTTP {status}")
            raw = resp.read(MAX_INPUT_BYTES + 1)
            if len(raw) > MAX_INPUT_BYTES:
                raise OverlapCheckError("GitHub API response exceeds byte budget")
            link_header = resp.headers.get("Link", "") if resp.headers else ""
    except urllib.error.HTTPError as exc:
        raise OverlapCheckError(f"GitHub API HTTP error {exc.code}: {exc.reason}") from None
    except urllib.error.URLError as exc:
        raise OverlapCheckError(f"GitHub API transport error: {exc.reason}") from None
    except TimeoutError:
        raise OverlapCheckError(f"GitHub API request timed out after {timeout}s") from None
    except OSError as exc:
        raise OverlapCheckError(f"GitHub API socket error: {exc}") from None

    return load_strict_json_bytes(raw, "github_api"), link_header


def _has_next_page(link_header: str) -> bool:
    return LINK_NEXT_RE.search(link_header or "") is not None


def fetch_open_prs_github(
    repo: str,
    *,
    token: str | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    base_branch: str | None = None,
    exclude_prs: set[int] | None = None,
    max_prs: int = MAX_PRS,
    opener: Any | None = None,
) -> list[PullRequestFiles]:
    """Fetch open PR file lists read-only from the GitHub REST API with strict timeout."""
    slug = validate_repo_slug(repo)
    valid_timeout = validate_timeout(timeout)
    if not is_strict_int(max_prs) or not (1 <= max_prs <= MAX_PRS):
        raise OverlapCheckError(f"max_prs must be an integer in [1, {MAX_PRS}]")

    excluded: set[int] = set()
    if exclude_prs is not None:
        for num in exclude_prs:
            excluded.add(validate_pr_number(num))

    if base_branch is not None:
        if not isinstance(base_branch, str) or not base_branch.strip() or len(base_branch) > 256:
            raise OverlapCheckError(f"invalid base_branch: {base_branch!r}")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in base_branch):
            raise OverlapCheckError("base_branch contains control characters")

    effective_token = token
    if effective_token is None:
        effective_token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or None

    http_opener = opener
    if http_opener is None:
        context = ssl.create_default_context()
        http_opener = urllib.request.build_opener(
            _NoRedirect(),
            urllib.request.HTTPSHandler(context=context),
        )

    pr_stubs: list[dict[str, Any]] = []
    seen_numbers: set[int] = set()

    for page in range(1, MAX_PAGES + 1):
        params = {"state": "open", "per_page": "100", "page": str(page)}
        if base_branch is not None:
            params["base"] = base_branch
        query = urllib.parse.urlencode(params)
        url = f"{GITHUB_API_ORIGIN}/repos/{slug}/pulls?{query}"
        data, link = _github_get_json(
            http_opener, url, token=effective_token, timeout=valid_timeout
        )
        if not isinstance(data, list):
            raise OverlapCheckError("GitHub pulls API returned non-list payload")
        for item in data:
            if not isinstance(item, dict):
                raise OverlapCheckError("GitHub pulls API returned non-object PR entry")
            num = validate_pr_number(item.get("number"))
            if num in seen_numbers:
                raise OverlapCheckError(f"GitHub pulls API returned duplicate PR #{num}")
            seen_numbers.add(num)
            pr_stubs.append(item)
            if len(pr_stubs) > max_prs:
                raise OverlapCheckError(
                    f"open PR count exceeds bounded limit ({max_prs}); refusing partial view"
                )
        if not _has_next_page(link):
            break
        if page == MAX_PAGES:
            raise OverlapCheckError("open PR pagination exceeded maximum page limit")

    records: list[PullRequestFiles] = []
    for stub in pr_stubs:
        number = stub["number"]
        if number in excluded:
            continue

        file_entries: list[Any] = []
        for page in range(1, MAX_PAGES + 1):
            url = f"{GITHUB_API_ORIGIN}/repos/{slug}/pulls/{number}/files?per_page=100&page={page}"
            data, link = _github_get_json(
                http_opener, url, token=effective_token, timeout=valid_timeout
            )
            if not isinstance(data, list):
                raise OverlapCheckError(f"PR #{number}: GitHub files API returned non-list")
            file_entries.extend(data)
            if len(file_entries) > MAX_FILES_PER_PR:
                raise OverlapCheckError(f"PR #{number}: file count exceeds {MAX_FILES_PER_PR}")
            if page == MAX_PAGES and (_has_next_page(link) or len(data) == 100):
                raise OverlapCheckError(
                    f"PR #{number}: file list may be truncated at GitHub pagination cap ({MAX_PAGES} pages)"
                )
            if not _has_next_page(link):
                break

        changed_files_decl = stub.get("changed_files")
        if changed_files_decl is not None:
            if not is_strict_int(changed_files_decl) or changed_files_decl < 0:
                raise OverlapCheckError(f"PR #{number}: invalid changed_files metadata")
            if changed_files_decl > len(file_entries):
                raise OverlapCheckError(
                    f"PR #{number}: fetched {len(file_entries)} files but PR declares {changed_files_decl}"
                )
        files = _parse_pr_files_list(file_entries, number)
        head_obj = stub.get("head") if isinstance(stub.get("head"), dict) else {}
        base_obj = stub.get("base") if isinstance(stub.get("base"), dict) else {}
        draft_raw = stub.get("draft", False)
        if type(draft_raw) is not bool:
            raise OverlapCheckError(f"PR #{number}: draft field must be boolean")

        title = stub.get("title", "")
        if not isinstance(title, str):
            title = ""
        title = "".join(ch if ord(ch) >= 32 and ord(ch) != 127 else " " for ch in title)[:512]

        head_ref = head_obj.get("ref") if isinstance(head_obj.get("ref"), str) else ""
        base_ref = base_obj.get("ref") if isinstance(base_obj.get("ref"), str) else ""
        head_sha = head_obj.get("sha") if isinstance(head_obj.get("sha"), str) else ""
        records.append(PullRequestFiles(
            number=number,
            files=files,
            title=title,
            head_ref=head_ref[:256],
            base_ref=base_ref[:256],
            head_sha=head_sha[:64],
            draft=draft_raw,
        ))

    records.sort(key=lambda r: r.number)
    return records


def _parse_git_name_status_z(output: bytes) -> list[str]:
    """Parse ``git diff --name-status -z`` output, including both sides of renames."""
    if not output:
        return []
    tokens = [tok.decode("utf-8", errors="strict") for tok in output.split(b"\x00")]
    if tokens and tokens[-1] == "":
        tokens.pop()
    paths: set[str] = set()
    idx = 0
    total = len(tokens)
    while idx < total:
        status = tokens[idx]
        idx += 1
        if not status:
            continue
        code = status[0]
        if code in ("R", "C"):
            if idx + 1 >= total:
                raise OverlapCheckError("malformed git diff --name-status -z rename entry")
            paths.add(normalize_repo_path(tokens[idx], allow_prefix=False))
            paths.add(normalize_repo_path(tokens[idx + 1], allow_prefix=False))
            idx += 2
        else:
            if idx >= total:
                raise OverlapCheckError("malformed git diff --name-status -z entry")
            paths.add(normalize_repo_path(tokens[idx], allow_prefix=False))
            idx += 1
    return sorted(paths)


def collect_git_diff_files(
    base_ref: str,
    *,
    repo_dir: Path,
    include_untracked: bool = False,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> list[str]:
    """Collect changed files relative to merge-base(base_ref, HEAD) without shell execution."""
    valid_ref = validate_git_ref(base_ref)
    valid_timeout = validate_timeout(timeout)
    if not repo_dir.exists() or not repo_dir.is_dir():
        raise OverlapCheckError(f"repository directory does not exist: {repo_dir}")

    try:
        mb_proc = subprocess.run(
            ["git", "-C", str(repo_dir), "merge-base", valid_ref, "HEAD"],
            capture_output=True,
            timeout=valid_timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise OverlapCheckError(f"git merge-base timed out after {valid_timeout}s") from None
    except OSError as exc:
        raise OverlapCheckError(f"unable to invoke git: {exc}") from None

    if mb_proc.returncode != 0:
        err = mb_proc.stderr.decode("utf-8", errors="replace").strip()
        raise OverlapCheckError(f"git merge-base {valid_ref} HEAD failed: {err}")
    merge_base = mb_proc.stdout.decode("utf-8", errors="strict").strip()
    if not re.fullmatch(r"[0-9a-f]{40,64}", merge_base):
        raise OverlapCheckError(f"unexpected git merge-base output: {merge_base!r}")

    try:
        diff_proc = subprocess.run(
            ["git", "-C", str(repo_dir), "diff", "--name-status", "-z", merge_base, "--"],
            capture_output=True,
            timeout=valid_timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise OverlapCheckError(f"git diff timed out after {valid_timeout}s") from None
    if diff_proc.returncode != 0:
        err = diff_proc.stderr.decode("utf-8", errors="replace").strip()
        raise OverlapCheckError(f"git diff failed: {err}")

    files = set(_parse_git_name_status_z(diff_proc.stdout))

    if include_untracked:
        try:
            ls_proc = subprocess.run(
                ["git", "-C", str(repo_dir), "ls-files", "--others", "--exclude-standard", "-z"],
                capture_output=True,
                timeout=valid_timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise OverlapCheckError(f"git ls-files timed out after {valid_timeout}s") from None
        if ls_proc.returncode != 0:
            err = ls_proc.stderr.decode("utf-8", errors="replace").strip()
            raise OverlapCheckError(f"git ls-files failed: {err}")
        for raw_tok in ls_proc.stdout.split(b"\x00"):
            if raw_tok:
                files.add(normalize_repo_path(raw_tok.decode("utf-8", errors="strict"), allow_prefix=False))

    return sorted(files)


def _ancestor_paths(path: str) -> tuple[str, ...]:
    """Return component-boundary ancestor paths for file-vs-directory conflict checks.

    For concrete file ``a/b/c.txt``, returns ``("a", "a/b")``.
    For directory prefix ``a/b/``, returns ``("a", "a/b")`` so a concrete file
    ``a/b`` is flagged as conflicting with directory ``a/b/``.
    """
    is_prefix = path.endswith("/")
    bare = path[:-1] if is_prefix else path
    parts = bare.split("/")
    limit = len(parts) if is_prefix else len(parts) - 1
    if limit <= 0:
        return ()
    ancestors: list[str] = []
    acc = parts[0]
    ancestors.append(acc)
    for part in parts[1:limit]:
        acc = f"{acc}/{part}"
        ancestors.append(acc)
    return tuple(ancestors)


def compute_path_intersection(files_a: tuple[str, ...], files_b: tuple[str, ...]) -> tuple[str, ...]:
    """Compute exact intersections, directory-prefix overlaps, and file-vs-directory conflicts."""
    exact_a = {p for p in files_a if not p.endswith("/")}
    exact_b = {p for p in files_b if not p.endswith("/")}
    pref_a = [p for p in files_a if p.endswith("/")]
    pref_b = [p for p in files_b if p.endswith("/")]

    shared: set[str] = set(exact_a & exact_b)
    if pref_a:
        for pref in pref_a:
            for item in files_b:
                if item == pref or item.startswith(pref):
                    shared.add(item)
    if pref_b:
        for pref in pref_b:
            for item in files_a:
                if item == pref or item.startswith(pref):
                    shared.add(item)

    # Detect Git tree file-versus-directory conflicts at component boundaries
    # (e.g. concrete file `config` vs `config/default.json` or `config/`).
    if exact_a:
        for item in files_b:
            for anc in _ancestor_paths(item):
                if anc in exact_a:
                    shared.add(anc)
                    shared.add(item)
    if exact_b:
        for item in files_a:
            for anc in _ancestor_paths(item):
                if anc in exact_b:
                    shared.add(anc)
                    shared.add(item)

    return tuple(sorted(shared))


def compute_parallel_waves(
    node_order: list[str],
    adjacency: dict[str, set[str]],
    files_by_node: dict[str, tuple[str, ...]],
) -> list[ParallelWave]:
    """Compute deterministic conflict-free parallel waves via Welsh-Powell greedy coloring.

    Vertices are colored in descending degree order (canonical tie-breaking) to
    keep the wave count minimal/near-optimal on trees, paths, stars, and sparse
    conflict graphs. Resulting independent-set color classes are then ordered by
    descending wave size (tie-broken canonically) so the widest conflict-free
    parallel wave executes first.
    """
    if not node_order:
        return []

    rank_index = {node_id: idx for idx, node_id in enumerate(node_order)}
    coloring_order = sorted(
        node_order,
        key=lambda nid: (-len(adjacency[nid]), rank_index[nid]),
    )

    color_classes: list[list[str]] = []
    node_color: dict[str, int] = {}

    for node_id in coloring_order:
        neighbor_colors = {
            node_color[nbr] for nbr in adjacency[node_id] if nbr in node_color
        }
        assigned = 0
        while assigned in neighbor_colors:
            assigned += 1
        node_color[node_id] = assigned
        if assigned == len(color_classes):
            color_classes.append([node_id])
        else:
            color_classes[assigned].append(node_id)

    # Sort members canonically inside each color class and verify independence.
    canonical_classes: list[tuple[str, ...]] = []
    for members in color_classes:
        ordered = tuple(sorted(members, key=lambda nid: rank_index[nid]))
        for i, left in enumerate(ordered):
            for right in ordered[i + 1 :]:
                if right in adjacency[left]:
                    raise OverlapCheckError(
                        f"internal coloring invariant failed: {left} conflicts with {right}"
                    )
        canonical_classes.append(ordered)

    # Schedule largest parallel waves first, tie-broken by canonical member ranks.
    canonical_classes.sort(
        key=lambda grp: (-len(grp), tuple(rank_index[m] for m in grp))
    )

    waves: list[ParallelWave] = []
    for wave_idx, members in enumerate(canonical_classes, start=1):
        union_files: set[str] = set()
        for member in members:
            union_files.update(files_by_node[member])
        waves.append(ParallelWave(
            wave_number=wave_idx,
            members=members,
            files_touched_count=len(union_files),
        ))
    return waves


def analyze_overlaps(
    prs: list[PullRequestFiles],
    *,
    candidate_files: list[str] | None = None,
    candidate_id: str = "candidate",
    source: str = "offline_json",
) -> dict[str, Any]:
    """Compute pairwise intersections, overlapping writers, and parallel waves."""
    sorted_prs = sorted(prs, key=lambda pr: pr.number)
    seen_nums: set[int] = set()
    for pr in sorted_prs:
        validate_pr_number(pr.number)
        if pr.number in seen_nums:
            raise OverlapCheckError(f"duplicate PR number: {pr.number}")
        seen_nums.add(pr.number)

    node_order: list[str] = [pr.node_id for pr in sorted_prs]
    files_by_node: dict[str, tuple[str, ...]] = {
        pr.node_id: tuple(sorted({normalize_repo_path(p) for p in pr.files}))
        for pr in sorted_prs
    }

    has_candidate = candidate_files is not None
    normalized_candidate: tuple[str, ...] = ()
    effective_candidate_id: str | None = None
    if has_candidate:
        effective_candidate_id = validate_candidate_id(candidate_id)
        normalized_candidate = tuple(sorted({normalize_repo_path(p) for p in candidate_files}))
        node_order.append(effective_candidate_id)
        files_by_node[effective_candidate_id] = normalized_candidate

    adjacency: dict[str, set[str]] = {nid: set() for nid in node_order}
    overlaps: list[PairwiseOverlap] = []
    overlapping_writers_by_path: dict[str, set[str]] = {}

    for i, left_id in enumerate(node_order):
        left_files = files_by_node[left_id]
        for right_id in node_order[i + 1 :]:
            shared = compute_path_intersection(left_files, files_by_node[right_id])
            if shared:
                adjacency[left_id].add(right_id)
                adjacency[right_id].add(left_id)
                overlaps.append(PairwiseOverlap(
                    left=left_id,
                    right=right_id,
                    shared_paths=shared,
                ))
                for path in shared:
                    overlapping_writers_by_path.setdefault(path, set()).update((left_id, right_id))

    rank_index = {nid: idx for idx, nid in enumerate(node_order)}
    writers_map = {
        path: sorted(writers, key=lambda nid: rank_index[nid])
        for path, writers in sorted(overlapping_writers_by_path.items())
    }

    candidate_overlaps = [
        ov for ov in overlaps
        if effective_candidate_id is not None
        and (ov.left == effective_candidate_id or ov.right == effective_candidate_id)
    ]

    waves = compute_parallel_waves(node_order, adjacency, files_by_node)
    max_wave_size = max((len(w.members) for w in waves), default=0)

    return {
        "schema_version": 1,
        "source": source,
        "authority": dict(AUTHORITY_READONLY),
        "summary": {
            "open_pr_count": len(sorted_prs),
            "candidate_included": has_candidate,
            "total_nodes": len(node_order),
            "overlap_pair_count": len(overlaps),
            "overlapping_path_count": len(writers_map),
            "candidate_overlap_count": len(candidate_overlaps),
            "has_overlaps": len(overlaps) > 0,
            "has_candidate_overlaps": len(candidate_overlaps) > 0,
            "wave_count": len(waves),
            "max_parallel_wave_size": max_wave_size,
        },
        "pull_requests": [pr.to_dict() for pr in sorted_prs],
        "candidate": (
            {
                "id": effective_candidate_id,
                "file_count": len(normalized_candidate),
                "files": list(normalized_candidate),
            }
            if has_candidate
            else None
        ),
        "pairwise_overlaps": [ov.to_dict() for ov in overlaps],
        "candidate_overlaps": [ov.to_dict() for ov in candidate_overlaps],
        "overlapping_writers_by_path": writers_map,
        "parallel_waves": [w.to_dict() for w in waves],
    }


def _md_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def render_markdown(report: dict[str, Any]) -> str:
    """Render deterministic Markdown overlap and parallel-wave report."""
    s = report["summary"]
    lines = [
        "# PR Path-Ownership and Overlap Analysis",
        "",
        "Read-only deterministic conflict analysis. No write or merge authority is granted.",
        "",
        f"- Nodes analyzed: **{s['total_nodes']}** "
        f"(open PRs: **{s['open_pr_count']}**, candidate included: **{s['candidate_included']}**)",
        f"- Overlaps detected: **{s['overlap_pair_count']}** conflicting pair(s) across "
        f"**{s['overlapping_path_count']}** overlapping path(s) "
        f"(candidate conflicts: **{s['candidate_overlap_count']}**)",
        f"- Conflict-free parallel waves: **{s['wave_count']}** "
        f"(max wave parallelism: **{s['max_parallel_wave_size']}**)",
        "",
    ]

    if report["pairwise_overlaps"]:
        lines.extend([
            "## Pairwise Overlaps",
            "",
            "| Left | Right | Shared Count | Shared Paths |",
            "| --- | --- | ---: | --- |",
        ])
        for ov in report["pairwise_overlaps"]:
            paths = ", ".join(f"`{_md_escape(p)}`" for p in ov["shared_paths"])
            lines.append(
                f"| `{_md_escape(ov['left'])}` | `{_md_escape(ov['right'])}` | "
                f"{ov['shared_count']} | {paths} |"
            )
        lines.append("")
    else:
        lines.extend([
            "## Pairwise Overlaps",
            "",
            "No overlapping file paths detected across analyzed PRs/workstreams.",
            "",
        ])

    if report["parallel_waves"]:
        lines.extend([
            "## Conflict-Free Parallel Waves",
            "",
            "| Wave | Parallelism | Files Touched | Members |",
            "| ---: | ---: | ---: | --- |",
        ])
        for wave in report["parallel_waves"]:
            members = ", ".join(f"`{_md_escape(m)}`" for m in wave["members"])
            lines.append(
                f"| {wave['wave_number']} | {wave['member_count']} | "
                f"{wave['files_touched_count']} | {members} |"
            )
        lines.append("")

    return "\n".join(lines)


def _path_within(candidate: Path, ancestor: Path) -> bool:
    try:
        candidate.relative_to(ancestor)
        return True
    except ValueError:
        return False


def _canonical_target_path(target: Path) -> Path:
    if target.is_symlink():
        raise OverlapCheckError(f"refusing to write through symlink: {target}")
    if target.exists() and target.is_dir():
        raise OverlapCheckError(f"refusing to write output to directory: {target}")
    parent = target.parent
    if not parent.exists() or not parent.is_dir():
        raise OverlapCheckError(f"output parent directory does not exist: {parent}")
    return parent.resolve(strict=True) / target.name


def _aliases_path(target: Path, target_real: Path, protected: Path) -> bool:
    try:
        if protected.exists():
            protected_real = protected.resolve(strict=True)
        elif protected.parent.exists():
            protected_real = protected.parent.resolve(strict=True) / protected.name
        else:
            protected_real = protected.resolve(strict=False)
    except OSError:
        return False
    if target_real == protected_real:
        return True
    if target.exists() and protected.exists():
        try:
            return os.path.samefile(target, protected)
        except OSError:
            return False
    return False


def validate_output_destination(
    target: Path,
    *,
    prs_json_path: Path | None = None,
    repo_dir: Path | None = None,
    analyzed_paths: list[str] | None = None,
) -> Path:
    """Fail closed if report output would overwrite input snapshots or analyzed sources."""
    target_real = _canonical_target_path(target)

    if prs_json_path is not None and _aliases_path(target, target_real, prs_json_path):
        raise OverlapCheckError(
            f"refusing to overwrite --prs-json input snapshot with report output: {target}"
        )

    if repo_dir is not None and repo_dir.exists() and repo_dir.is_dir():
        repo_real = repo_dir.resolve(strict=True)
        if _path_within(target_real, repo_real / ".git"):
            raise OverlapCheckError(f"refusing to write report output inside .git directory: {target}")

        for rel in analyzed_paths or ():
            if not rel:
                continue
            if rel.endswith("/"):
                dir_candidate = repo_real / rel.rstrip("/")
                if _path_within(target_real, dir_candidate):
                    raise OverlapCheckError(
                        f"refusing to write report output inside analyzed directory path {rel!r}: {target}"
                    )
            else:
                file_candidate = repo_real / rel
                if _aliases_path(target, target_real, file_candidate):
                    raise OverlapCheckError(
                        f"refusing to overwrite analyzed repository path {rel!r} with report output: {target}"
                    )

    return target_real


def _atomic_write_text(target: Path, content: str) -> None:
    _canonical_target_path(target)
    parent = target.parent
    fd, tmp_name = tempfile.mkstemp(prefix=".pr_overlap_", suffix=".tmp", dir=str(parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Analyze file-path ownership overlaps across open PRs and candidate "
            "changes, and compute greedy conflict-free parallel execution/merge waves."
        )
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--prs-json",
        type=Path,
        default=None,
        help="Path to offline/local JSON snapshot of open PR file lists.",
    )
    source.add_argument(
        "--repo",
        type=str,
        default=None,
        help="GitHub owner/repo slug to fetch open PR file lists read-only via REST API.",
    )
    parser.add_argument(
        "--base-branch",
        type=str,
        default=None,
        help="Optional target base branch filter when querying --repo.",
    )
    parser.add_argument(
        "--exclude-pr",
        action="append",
        type=int,
        default=None,
        help="Optional PR number to exclude from overlap evaluation (repeatable).",
    )
    parser.add_argument(
        "--candidate-files",
        nargs="+",
        action="extend",
        default=None,
        help="Optional explicit repository-relative candidate file paths.",
    )
    parser.add_argument(
        "--git-diff-base",
        type=str,
        default=None,
        help="Optional Git ref (e.g. origin/main) to derive candidate files from merge-base diff.",
    )
    parser.add_argument(
        "--repo-dir",
        type=Path,
        default=Path("."),
        help="Git repository directory for --git-diff-base (default: current directory).",
    )
    parser.add_argument(
        "--include-untracked",
        action="store_true",
        help="When using --git-diff-base, also include untracked non-ignored files.",
    )
    parser.add_argument(
        "--candidate-id",
        type=str,
        default="candidate",
        help="Identifier label for candidate changes (default: candidate).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"Explicit timeout in seconds for network/git calls (default: {DEFAULT_TIMEOUT_SECONDS}).",
    )
    parser.add_argument(
        "--fail-on-overlap",
        action="store_true",
        help="Exit with code 2 when any path overlap is detected.",
    )
    parser.add_argument(
        "--candidate-only",
        action="store_true",
        help="With --fail-on-overlap, fail only when the candidate itself overlaps an open PR.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="json",
        help="Output format (default: json).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional output file path (defaults to stdout).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        timeout = validate_timeout(args.timeout)
        exclude_set = set(args.exclude_pr) if args.exclude_pr else None
        if exclude_set is not None:
            for num in exclude_set:
                validate_pr_number(num)

        if args.candidate_only and args.candidate_files is None and args.git_diff_base is None:
            raise OverlapCheckError(
                "--candidate-only requires --candidate-files or --git-diff-base"
            )

        if args.prs_json is not None:
            prs = load_prs_from_json(args.prs_json, exclude_prs=exclude_set)
            source_label = "offline_json"
        else:
            prs = fetch_open_prs_github(
                args.repo,
                timeout=timeout,
                base_branch=args.base_branch,
                exclude_prs=exclude_set,
            )
            source_label = f"github_api:{validate_repo_slug(args.repo)}"

        candidate_files: list[str] | None = None
        if args.candidate_files is not None or args.git_diff_base is not None:
            combined: list[str] = []
            if args.candidate_files is not None:
                combined.extend(args.candidate_files)
            if args.git_diff_base is not None:
                combined.extend(
                    collect_git_diff_files(
                        args.git_diff_base,
                        repo_dir=args.repo_dir,
                        include_untracked=args.include_untracked,
                        timeout=timeout,
                    )
                )
            candidate_files = combined

        report = analyze_overlaps(
            prs,
            candidate_files=candidate_files,
            candidate_id=args.candidate_id,
            source=source_label,
        )

        if args.format == "markdown":
            rendered = render_markdown(report)
        else:
            rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"

        if args.output is not None:
            analyzed_paths: list[str] = []
            for pr in prs:
                analyzed_paths.extend(pr.files)
            if candidate_files is not None:
                analyzed_paths.extend(normalize_repo_path(p) for p in candidate_files)
            validate_output_destination(
                args.output,
                prs_json_path=args.prs_json,
                repo_dir=args.repo_dir,
                analyzed_paths=analyzed_paths,
            )
            _atomic_write_text(args.output, rendered)
        else:
            sys.stdout.write(rendered)

        if args.fail_on_overlap:
            if args.candidate_only:
                if report["summary"]["has_candidate_overlaps"]:
                    return 2
            elif report["summary"]["has_overlaps"]:
                return 2
        return 0
    except OverlapCheckError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
