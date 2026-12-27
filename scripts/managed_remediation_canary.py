#!/usr/bin/env python3
"""Fail-closed canary PR-creation and rollback helper for managed-remediation.yml.

Pure stdlib. Operates strictly on public, non-fork, non-archived repositories
owned by the expected owner, creating only draft canary PRs under the
``automation/managed-remediation-canary/`` prefix and rolling them back only
when prefix, same-repository, marker, non-merged, and live head SHA all match.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

API_BASE = "https://api.github.com"
BRANCH_PREFIX = "automation/managed-remediation-canary/"
DEFAULT_CANARY_PATH = ".github/managed-remediation-canary.json"
DEFAULT_OWNER = "edithatogo"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
REQUEST_TIMEOUT_SECONDS = 20

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
OWNER_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
KEY_RE = re.compile(r"^[0-9a-f]{16}$")
BRANCH_RE = re.compile(r"^automation/managed-remediation-canary/([0-9a-f]{16})$")
SAFE_CANARY_PATH_RE = re.compile(
    r"^(?:\.github/managed-remediation-canary(?:-[a-z0-9-]+)?\.json"
    r"|docs/managed-remediation-canary(?:-[a-z0-9-]+)?\.json)$"
)
MARKER_RE = re.compile(r"<!--\s*managed-remediation-canary:([0-9a-f]{16})\s*-->")


class CanaryError(ValueError):
    """Fixed reason code only; never embeds response bodies or credentials."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        raise CanaryError("http_redirect_refused")


def _require(condition: object, reason: str) -> None:
    if not condition:
        raise CanaryError(reason)


def validate_repo(repo: str) -> str:
    _require(isinstance(repo, str) and REPO_RE.fullmatch(repo) is not None, "invalid_repository")
    owner, name = repo.split("/", 1)
    _require(owner not in {".", ".."} and name not in {".", ".."}, "invalid_repository")
    return repo


def validate_owner(owner: str) -> str:
    _require(
        isinstance(owner, str) and OWNER_RE.fullmatch(owner) is not None and owner not in {".", ".."},
        "invalid_owner",
    )
    return owner


def validate_sha40(sha: str, reason: str = "invalid_sha") -> str:
    _require(isinstance(sha, str) and SHA40_RE.fullmatch(sha) is not None, reason)
    return sha


def validate_canary_path(rel_path: str) -> str:
    _require(
        isinstance(rel_path, str)
        and "\\" not in rel_path
        and "\x00" not in rel_path
        and SAFE_CANARY_PATH_RE.fullmatch(rel_path) is not None,
        "invalid_canary_path",
    )
    return rel_path


def validate_pr_number(raw: int | str) -> int:
    if isinstance(raw, bool):
        raise CanaryError("invalid_pr_number")
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise CanaryError("invalid_pr_number") from exc
    _require(value > 0 and str(value) == str(raw).strip(), "invalid_pr_number")
    return value


def build_canary_key(repository: str, base_branch: str, base_sha: str, path: str) -> str:
    digest = hashlib.sha256(
        json.dumps(
            {
                "base_branch": base_branch,
                "base_sha": base_sha,
                "path": path,
                "repository": repository.lower(),
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    return digest[:16]


def build_canary_payload(
    *,
    repository: str,
    repository_id: int,
    base_branch: str,
    base_sha: str,
    path: str,
    operation_key: str,
) -> bytes:
    doc = {
        "schema_version": 1,
        "canary": "managed-remediation-canary",
        "operation_key": operation_key,
        "repository": repository,
        "repository_id": repository_id,
        "base_branch": base_branch,
        "base_sha": base_sha,
        "path": path,
        "rollback_branch": f"{BRANCH_PREFIX}{operation_key}",
        "automerge_eligible": False,
        "write_authorized": False,
    }
    return (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _marker(operation_key: str) -> str:
    return f"<!-- managed-remediation-canary:{operation_key} -->"


class GitHubClient:
    """Minimal HTTPS-only GitHub REST client that refuses redirects and caps responses."""

    def __init__(self, token: str) -> None:
        self._token = token.strip()
        self._opener = urllib.request.build_opener(_NoRedirect())

    def request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        allow_404: bool = False,
    ) -> tuple[int, Any]:
        _require(path.startswith("/repos/"), "invalid_api_path")
        url = f"{API_BASE}{path}"
        parsed = urllib.parse.urlsplit(url)
        _require(parsed.scheme == "https" and parsed.netloc == "api.github.com", "invalid_api_url")
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "repository-standards-managed-remediation-canary/1",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        data: bytes | None = None
        if payload is not None:
            data = json.dumps(payload, sort_keys=True).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self._opener.open(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
                status = resp.status
                raw = resp.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as exc:
            try:
                status = exc.code
            finally:
                exc.close()
            if status == 404 and allow_404:
                return 404, None
            raise CanaryError(f"github_http_{status}") from None
        except CanaryError:
            raise
        except (urllib.error.URLError, TimeoutError, OSError):
            raise CanaryError("github_transport_error") from None
        _require(len(raw) <= MAX_RESPONSE_BYTES, "github_response_too_large")
        if not raw:
            return status, None
        try:
            return status, json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise CanaryError("github_invalid_json") from None


RequestFn = Callable[..., tuple[int, Any]]


def _verify_public_owned_repo(request: RequestFn, repo: str, expected_owner: str) -> dict[str, Any]:
    status, meta = request("GET", f"/repos/{repo}")
    _require(status == 200 and isinstance(meta, dict), "repo_metadata_unavailable")
    _require(isinstance(meta.get("full_name"), str) and meta["full_name"].lower() == repo.lower(), "repo_name_mismatch")
    _require(isinstance(meta.get("id"), int) and not isinstance(meta["id"], bool) and meta["id"] > 0, "repo_id_invalid")
    owner = meta.get("owner")
    _require(isinstance(owner, dict) and isinstance(owner.get("login"), str), "repo_owner_invalid")
    _require(owner["login"].lower() == expected_owner.lower(), "repo_owner_mismatch")
    _require(meta.get("private") is False, "private_repo_refused")
    _require(meta.get("archived") is False, "archived_repo_refused")
    _require(meta.get("fork") is False, "fork_repo_refused")
    default_branch = meta.get("default_branch")
    _require(isinstance(default_branch, str) and bool(default_branch.strip()), "default_branch_invalid")
    return meta


def _reconcile_branch_cleanup(
    request: RequestFn,
    repo: str,
    branch: str,
    expected_sha: str,
) -> tuple[str, str | None]:
    quoted_branch = urllib.parse.quote(branch, safe="/")
    try:
        status, ref = request("GET", f"/repos/{repo}/git/ref/heads/{quoted_branch}", allow_404=True)
        if status == 404:
            return "absent", None
        if (
            status != 200
            or not isinstance(ref, dict)
            or not isinstance(ref.get("object"), dict)
            or ref["object"].get("sha") != expected_sha
        ):
            return "drifted", "canary_ref_drifted"
        del_status, _ = request("DELETE", f"/repos/{repo}/git/refs/heads/{quoted_branch}")
        if del_status in (200, 204):
            return "deleted", None
        return "error", "canary_branch_delete_failed"
    except CanaryError as rb_exc:
        return "error", str(rb_exc)


def _delete_branch_if_matches(request: RequestFn, repo: str, branch: str, expected_sha: str) -> bool:
    outcome, _ = _reconcile_branch_cleanup(request, repo, branch, expected_sha)
    return outcome == "deleted"


def apply_canary(
    request: RequestFn,
    *,
    repository: str,
    expected_base_sha: str,
    path: str = DEFAULT_CANARY_PATH,
    expected_owner: str = DEFAULT_OWNER,
    dry_run: bool = False,
    allow_update: bool = False,
    expected_blob_sha: str | None = None,
) -> dict[str, Any]:
    repo = validate_repo(repository)
    owner = validate_owner(expected_owner)
    base_sha = validate_sha40(expected_base_sha, "invalid_expected_base_sha")
    canary_path = validate_canary_path(path)
    if allow_update:
        validate_sha40(expected_blob_sha or "", "invalid_expected_blob_sha")
    elif expected_blob_sha:
        raise CanaryError("expected_blob_sha_without_allow_update")

    meta = _verify_public_owned_repo(request, repo, owner)
    canonical_repo = meta["full_name"]
    repo_id = meta["id"]
    base_branch = meta["default_branch"]

    quoted_base = urllib.parse.quote(base_branch, safe="/")
    ref_status, base_ref = request("GET", f"/repos/{canonical_repo}/git/ref/heads/{quoted_base}")
    _require(ref_status == 200 and isinstance(base_ref, dict), "base_ref_unavailable")
    base_obj = base_ref.get("object")
    _require(
        isinstance(base_obj, dict) and base_obj.get("type") == "commit" and base_obj.get("sha") == base_sha,
        "base_sha_mismatch",
    )

    operation_key = build_canary_key(canonical_repo, base_branch, base_sha, canary_path)
    branch = f"{BRANCH_PREFIX}{operation_key}"
    quoted_branch = urllib.parse.quote(branch, safe="/")

    existing_ref_status, _ = request("GET", f"/repos/{canonical_repo}/git/ref/heads/{quoted_branch}", allow_404=True)
    _require(existing_ref_status == 404, "canary_branch_already_exists")

    quoted_path = urllib.parse.quote(canary_path, safe="/")
    file_status, existing_file = request(
        "GET",
        f"/repos/{canonical_repo}/contents/{quoted_path}?ref={base_sha}",
        allow_404=True,
    )
    if allow_update:
        _require(
            file_status == 200
            and isinstance(existing_file, dict)
            and existing_file.get("sha") == expected_blob_sha,
            "existing_blob_sha_mismatch",
        )
    else:
        _require(file_status == 404, "canary_path_already_exists")

    owner_login = meta["owner"]["login"]
    head_filter = urllib.parse.quote(f"{owner_login}:{branch}", safe="")
    pulls_status, open_prs = request(
        "GET",
        f"/repos/{canonical_repo}/pulls?state=open&base={quoted_base}&head={head_filter}&per_page=100",
    )
    _require(pulls_status == 200 and isinstance(open_prs, list), "open_prs_unavailable")
    for pr in open_prs:
        head = pr.get("head") if isinstance(pr, dict) else None
        if isinstance(head, dict) and head.get("ref") == branch:
            raise CanaryError("canary_pr_already_exists")

    content_bytes = build_canary_payload(
        repository=canonical_repo,
        repository_id=repo_id,
        base_branch=base_branch,
        base_sha=base_sha,
        path=canary_path,
        operation_key=operation_key,
    )
    content_sha256 = hashlib.sha256(content_bytes).hexdigest()
    marker = _marker(operation_key)

    receipt: dict[str, Any] = {
        "schema_version": 1,
        "action": "apply",
        "repository": canonical_repo,
        "repository_id": repo_id,
        "base_branch": base_branch,
        "base_sha": base_sha,
        "branch": branch,
        "path": canary_path,
        "operation_key": operation_key,
        "marker": marker,
        "content_sha256": content_sha256,
        "draft": True,
        "automerge_eligible": False,
        "write_authorized": not bool(dry_run),
        "dry_run": bool(dry_run),
    }

    if dry_run:
        receipt["outcome"] = "dry_run"
        receipt["pr_number"] = None
        receipt["commit_sha"] = None
        return receipt

    def _attempt_rollback(expected_sha: str) -> tuple[bool, str | None]:
        cleanup_status, rb_err = _reconcile_branch_cleanup(request, canonical_repo, branch, expected_sha)
        return cleanup_status == "deleted", rb_err

    # Step 1: Create canary branch at exact expected_base_sha.
    try:
        create_ref_status, _ = request(
            "POST",
            f"/repos/{canonical_repo}/git/refs",
            {"ref": f"refs/heads/{branch}", "sha": base_sha},
        )
        _require(create_ref_status == 201, "canary_branch_create_failed")
    except CanaryError as exc:
        cleanup_status, rb_err = _reconcile_branch_cleanup(request, canonical_repo, branch, base_sha)
        receipt["error"] = "canary_branch_create_failed"
        receipt["error_detail"] = str(exc)
        receipt["rollback_branch_deleted"] = cleanup_status == "deleted"
        if cleanup_status == "deleted":
            receipt["outcome"] = "rolled_back_on_branch_create_error"
        elif cleanup_status == "absent":
            receipt["outcome"] = "branch_create_failed"
            receipt["rollback_branch_absent"] = True
        else:
            receipt["outcome"] = "branch_create_error_rollback_incomplete"
            if rb_err is not None:
                receipt["rollback_error"] = rb_err
        return receipt

    expected_commit_message = f"chore(canary): managed-remediation canary {operation_key}"

    def _reconcile_commit_cleanup() -> tuple[str, str | None, str | None]:
        try:
            ref_status, ref = request(
                "GET", f"/repos/{canonical_repo}/git/ref/heads/{quoted_branch}", allow_404=True
            )
            if ref_status == 404:
                return "absent", None, None
            obj = ref.get("object") if ref_status == 200 and isinstance(ref, dict) else None
            live_sha = obj.get("sha") if isinstance(obj, dict) else None
            if not isinstance(live_sha, str) or SHA40_RE.fullmatch(live_sha) is None:
                return "drifted", "canary_ref_drifted", None
            if live_sha == base_sha:
                status, err = _reconcile_branch_cleanup(request, canonical_repo, branch, base_sha)
                return status, err, live_sha
            c_status, commit_obj = request("GET", f"/repos/{canonical_repo}/git/commits/{live_sha}")
            parents = commit_obj.get("parents") if c_status == 200 and isinstance(commit_obj, dict) else None
            parent_shas = [p.get("sha") for p in parents if isinstance(p, dict)] if isinstance(parents, list) else []
            live_msg = commit_obj.get("message") if isinstance(commit_obj, dict) else None
            if parent_shas != [base_sha] or live_msg != expected_commit_message:
                return "drifted", "canary_ref_drifted", live_sha
            f_status, f_obj = request(
                "GET",
                f"/repos/{canonical_repo}/contents/{quoted_path}?ref={live_sha}",
                allow_404=True,
            )
            if f_status != 200 or not isinstance(f_obj, dict) or f_obj.get("encoding") != "base64":
                return "drifted", "canary_ref_drifted", live_sha
            try:
                raw_b64 = str(f_obj.get("content", "")).replace("\n", "")
                live_bytes = base64.b64decode(raw_b64.encode("ascii"), validate=True)
            except (ValueError, UnicodeEncodeError):
                return "drifted", "canary_ref_drifted", live_sha
            if hashlib.sha256(live_bytes).hexdigest() != content_sha256:
                return "drifted", "canary_ref_drifted", live_sha
            status, err = _reconcile_branch_cleanup(request, canonical_repo, branch, live_sha)
            return status, err, live_sha
        except CanaryError as rb_exc:
            return "error", str(rb_exc), None

    # Step 2: Commit deterministic canary file on the canary branch.
    put_payload: dict[str, Any] = {
        "message": expected_commit_message,
        "content": base64.b64encode(content_bytes).decode("ascii"),
        "branch": branch,
    }
    if allow_update and expected_blob_sha:
        put_payload["sha"] = expected_blob_sha
    try:
        put_status, put_res = request("PUT", f"/repos/{canonical_repo}/contents/{quoted_path}", put_payload)
        _require(
            put_status in (200, 201)
            and isinstance(put_res, dict)
            and isinstance(put_res.get("commit"), dict)
            and SHA40_RE.fullmatch(str(put_res["commit"].get("sha", ""))) is not None,
            "canary_commit_failed",
        )
        commit_sha = put_res["commit"]["sha"]
    except CanaryError as exc:
        cleanup_status, rb_err, live_sha = _reconcile_commit_cleanup()
        receipt["rollback_branch_deleted"] = cleanup_status == "deleted"
        receipt["error"] = "canary_commit_failed"
        receipt["error_detail"] = str(exc)
        if live_sha is not None and live_sha != base_sha:
            receipt["commit_sha"] = live_sha
        if cleanup_status == "deleted":
            receipt["outcome"] = "rolled_back_on_commit_error"
        elif cleanup_status == "absent":
            receipt["outcome"] = "commit_error_branch_absent"
            receipt["rollback_branch_absent"] = True
        else:
            receipt["outcome"] = "commit_error_rollback_incomplete"
            if rb_err is not None:
                receipt["rollback_error"] = rb_err
        return receipt

    # Step 3: Open draft canary PR with rollback marker.
    pr_body = "\n".join(
        [
            marker,
            "",
            "Automated **draft** canary PR created by `managed-remediation.yml`.",
            "",
            f"- **Operation key:** `{operation_key}`",
            f"- **Base branch / SHA:** `{base_branch}` @ `{base_sha}`",
            f"- **Canary branch:** `{branch}` @ `{commit_sha}`",
            f"- **File:** `{canary_path}` (`sha256:{content_sha256}`)",
            "",
            "To roll back, dispatch `managed-remediation.yml` with `mode=canary_rollback`, `apply=true`, and this PR number.",
            "Do not auto-merge this canary PR.",
        ]
    )
    try:
        pr_status, pr_res = request(
            "POST",
            f"/repos/{canonical_repo}/pulls",
            {
                "title": expected_commit_message,
                "head": branch,
                "base": base_branch,
                "body": pr_body,
                "draft": True,
            },
        )
        _require(
            pr_status == 201
            and isinstance(pr_res, dict)
            and type(pr_res.get("number")) is int
            and pr_res["number"] > 0,
            "canary_pr_create_failed",
        )
    except CanaryError as exc:
        try:
            r_status, existing_prs = request(
                "GET",
                f"/repos/{canonical_repo}/pulls?state=open&base={quoted_base}&head={head_filter}&per_page=100",
            )
            if r_status == 200 and isinstance(existing_prs, list):
                for existing in existing_prs:
                    if (
                        isinstance(existing, dict)
                        and type(existing.get("number")) is int
                        and existing["number"] > 0
                        and MARKER_RE.findall(str(existing.get("body") or "")) == [operation_key]
                    ):
                        receipt["outcome"] = "canary_pr_opened"
                        receipt["commit_sha"] = commit_sha
                        receipt["pr_number"] = existing["number"]
                        receipt["pr_url"] = existing.get("html_url")
                        receipt["reconciled_after_error"] = True
                        return receipt
        except CanaryError:
            pass
        rolled_back, rb_err = _attempt_rollback(commit_sha)
        receipt["outcome"] = "rolled_back_on_pr_error" if rolled_back else "pr_error_rollback_incomplete"
        receipt["commit_sha"] = commit_sha
        receipt["rollback_branch_deleted"] = rolled_back
        receipt["error"] = "canary_pr_create_failed"
        receipt["error_detail"] = str(exc)
        if rb_err is not None:
            receipt["rollback_error"] = rb_err
        return receipt

    receipt["outcome"] = "canary_pr_opened"
    receipt["commit_sha"] = commit_sha
    receipt["pr_number"] = pr_res["number"]
    receipt["pr_url"] = pr_res.get("html_url")
    return receipt


def rollback_canary(
    request: RequestFn,
    *,
    repository: str,
    pr_number: int,
    expected_owner: str = DEFAULT_OWNER,
    expected_head_sha: str | None = None,
) -> dict[str, Any]:
    repo = validate_repo(repository)
    owner = validate_owner(expected_owner)
    number = validate_pr_number(pr_number)
    pinned_head = validate_sha40(expected_head_sha, "invalid_expected_head_sha") if expected_head_sha else None

    meta = _verify_public_owned_repo(request, repo, owner)
    canonical_repo = meta["full_name"]
    repo_id = meta["id"]

    pr_status, pr = request("GET", f"/repos/{canonical_repo}/pulls/{number}")
    _require(pr_status == 200 and isinstance(pr, dict), "canary_pr_not_found")
    _require(pr.get("merged") is False and pr.get("merged_at") is None, "cannot_rollback_merged_pr")
    pr_state = pr.get("state")
    _require(pr_state in {"open", "closed"}, "canary_pr_state_invalid")

    head = pr.get("head")
    _require(isinstance(head, dict), "canary_pr_head_invalid")
    head_repo = head.get("repo")
    _require(isinstance(head_repo, dict) and head_repo.get("id") == repo_id, "canary_pr_fork_refused")
    branch = head.get("ref")
    _require(isinstance(branch, str), "canary_branch_prefix_mismatch")
    match = BRANCH_RE.fullmatch(branch)
    _require(match is not None, "canary_branch_prefix_mismatch")
    operation_key = match.group(1)

    head_sha = validate_sha40(str(head.get("sha", "")), "canary_head_sha_invalid")
    if pinned_head is not None:
        _require(head_sha == pinned_head, "canary_head_sha_mismatch")

    body = pr.get("body") or ""
    _require(isinstance(body, str), "canary_marker_mismatch")
    markers = MARKER_RE.findall(body)
    _require(markers == [operation_key], "canary_marker_mismatch")

    receipt: dict[str, Any] = {
        "schema_version": 1,
        "action": "rollback",
        "repository": canonical_repo,
        "repository_id": repo_id,
        "pr_number": number,
        "pr_closed": False,
        "branch": branch,
        "operation_key": operation_key,
        "head_sha": head_sha,
        "branch_deleted": False,
        "branch_already_absent": False,
    }

    if pr_state == "open":
        patch_status, patched = request(
            "PATCH",
            f"/repos/{canonical_repo}/pulls/{number}",
            {"state": "closed"},
        )
        _require(
            patch_status == 200 and isinstance(patched, dict) and patched.get("state") == "closed",
            "canary_pr_close_failed",
        )
        receipt["pr_closed"] = True

    quoted_branch = urllib.parse.quote(branch, safe="/")
    try:
        ref_status, ref = request("GET", f"/repos/{canonical_repo}/git/ref/heads/{quoted_branch}", allow_404=True)
        if ref_status == 404:
            receipt["branch_already_absent"] = True
        else:
            _require(ref_status == 200 and isinstance(ref, dict), "canary_ref_unavailable")
            obj = ref.get("object")
            _require(isinstance(obj, dict) and obj.get("sha") == head_sha, "canary_ref_drifted")
            del_status, _ = request("DELETE", f"/repos/{canonical_repo}/git/refs/heads/{quoted_branch}")
            _require(del_status in (200, 204), "canary_branch_delete_failed")
            receipt["branch_deleted"] = True
    except CanaryError as exc:
        receipt["outcome"] = "rollback_incomplete"
        receipt["error"] = str(exc)
        return receipt

    receipt["outcome"] = "canary_rolled_back"
    return receipt


def _write_receipt(path: Path | None, receipt: dict[str, Any]) -> None:
    text = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(text, end="")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Managed remediation canary PR writer and rollback")
    sub = parser.add_subparsers(dest="command", required=True)

    p_apply = sub.add_parser("apply", help="Create or dry-run a draft canary PR")
    p_apply.add_argument("--repo", required=True)
    p_apply.add_argument("--expected-base-sha", required=True)
    p_apply.add_argument("--path", default=DEFAULT_CANARY_PATH)
    p_apply.add_argument("--expected-owner", default=DEFAULT_OWNER)
    p_apply.add_argument("--dry-run", action="store_true")
    p_apply.add_argument("--allow-update", action="store_true")
    p_apply.add_argument("--expected-blob-sha")
    p_apply.add_argument("--output", type=Path)

    p_rb = sub.add_parser("rollback", help="Close a canary PR and delete its canary branch")
    p_rb.add_argument("--repo", required=True)
    p_rb.add_argument("--pr-number", required=True)
    p_rb.add_argument("--expected-owner", default=DEFAULT_OWNER)
    p_rb.add_argument("--expected-head-sha")
    p_rb.add_argument("--output", type=Path)

    args = parser.parse_args(argv)
    token = (os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()
    if not token and not (args.command == "apply" and args.dry_run):
        _write_receipt(args.output, {"schema_version": 1, "outcome": "held", "reason": "missing_token"})
        return 2

    client = GitHubClient(token)
    try:
        if args.command == "apply":
            receipt = apply_canary(
                client.request,
                repository=args.repo,
                expected_base_sha=args.expected_base_sha,
                path=args.path,
                expected_owner=args.expected_owner,
                dry_run=bool(args.dry_run),
                allow_update=bool(args.allow_update),
                expected_blob_sha=args.expected_blob_sha,
            )
            _write_receipt(args.output, receipt)
            return 0 if receipt["outcome"] in {"dry_run", "canary_pr_opened"} else 2
        receipt = rollback_canary(
            client.request,
            repository=args.repo,
            pr_number=validate_pr_number(args.pr_number),
            expected_owner=args.expected_owner,
            expected_head_sha=args.expected_head_sha,
        )
        _write_receipt(args.output, receipt)
        return 0 if receipt["outcome"] == "canary_rolled_back" else 2
    except CanaryError as exc:
        _write_receipt(args.output, {"schema_version": 1, "outcome": "held", "reason": str(exc)})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
