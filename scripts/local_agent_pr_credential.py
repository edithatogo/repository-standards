#!/usr/bin/env python3
"""Mint and revoke single-repository PR-writer App tokens for local maintenance.

Uses a dedicated GitHub App distinct from the read-only estate audit App.
The App holds only contents:write, pull_requests:write, and implicit
metadata:read. Every local patch, digest, branch, and diff guardrail is
enforced before minting a token, remote metadata and refs are rechecked
before pushing (never --force), and the token is always revoked on exit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import re
import shlex
import signal
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

try:
    import estate_audit_credential as _audit
except ModuleNotFoundError:
    _SCRIPT_DIR = str(Path(__file__).resolve().parent)
    _ORIGINAL_PATH = sys.path[:]
    sys.path.insert(0, _SCRIPT_DIR)
    try:
        import estate_audit_credential as _audit
    finally:
        sys.path[:] = _ORIGINAL_PATH

AppAPI = _audit.AppAPI
AppHTTPError = _audit.AppHTTPError
AppScope = _audit.AppScope
CredentialError = _audit.CredentialError
owner_matches = _audit.owner_matches
read_permissions = _audit.read_permissions
sign_jwt = _audit.sign_jwt
valid_token = _audit.valid_token
verify_token = _audit.verify_token

PR_WRITER_PERMISSIONS = {
    "contents": "write",
    "metadata": "read",
    "pull_requests": "write",
}
SENSITIVE_ENV = (
    "LOCAL_AGENT_PR_APP_PRIVATE_KEY",
    "ESTATE_AUDIT_APP_PRIVATE_KEY",
    "ESTATE_AUDIT_TOKEN",
    "ESTATE_AUDIT_REPOSITORY_IDS",
    "GH_PAT",
    "GH_TOKEN",
    "GITHUB_TOKEN",
)
BRANCH_PATTERN = re.compile(r"^agent/maintenance-[a-z0-9-]+$")
BASE_BRANCH_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
OWNER_PATTERN = re.compile(r"^[A-Za-z0-9-]{1,39}$")
REPO_PATTERN = re.compile(r"^[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}$")
NUMERIC_ID_PATTERN = re.compile(r"^[1-9][0-9]{0,18}$")
SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")

PROTECTED_PREFIXES = (".github/workflows/", ".github/actions/")
PROTECTED_FILES = frozenset({"SECURITY.md", "CODEOWNERS", ".github/CODEOWNERS"})
PROTECTED_FILES_LOWER = frozenset(item.lower() for item in PROTECTED_FILES)
FORBIDDEN_MODES = frozenset({"120000", "160000"})

MAX_PATCH_BYTES = 1024 * 1024
DEFAULT_MAX_CHANGED_FILES = 25
DEFAULT_MAX_DIFF_LINES = 800
MAX_TITLE_LEN = 200
MAX_BODY_LEN = 16384
MAX_PRIVATE_KEY_LEN = 16384
MAX_GH_RESPONSE_BYTES = 1024 * 1024

BOT_NAME = "github-actions[bot]"
BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"


def _sanitized_env(base_env: dict[str, str] | None = None, *, token: str | None = None) -> dict[str, str]:
    source = os.environ if base_env is None else base_env
    env = {key: value for key, value in source.items() if key not in SENSITIVE_ENV}
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = "/dev/null"
    env["LANG"] = "C"
    if token is not None:
        env["GH_TOKEN"] = token
    return env


def _git_command(git_executable: str, *args: str, credential_helper: str | None = None) -> list[str]:
    cmd = [git_executable, "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false"]
    if credential_helper is not None:
        cmd.extend(["-c", f"credential.helper={credential_helper}"])
    cmd.extend(args)
    return cmd


def _credential_helper(gh_executable: str) -> str:
    if gh_executable == "gh":
        return "!gh auth git-credential"
    return f"!{shlex.quote(gh_executable)} auth git-credential"


def _run_subprocess(
    cmd: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    input_bytes: bytes | None = None,
    timeout: int = 60,
    error_code: str,
) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(
            cmd,
            cwd=str(cwd),
            env=env,
            input=input_bytes,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise CredentialError(error_code) from None


def _strict_json_object(raw: bytes, error_code: str) -> dict[str, Any]:
    if len(raw) > MAX_GH_RESPONSE_BYTES:
        raise CredentialError(error_code)
    try:
        value = json.loads(
            raw,
            object_pairs_hook=_audit.unique_object,
            parse_constant=_audit.reject_constant,
        )
    except (ValueError, UnicodeError, RecursionError, CredentialError):
        raise CredentialError(error_code) from None
    if not isinstance(value, dict):
        raise CredentialError(error_code)
    return value


def is_protected_path(rel_path: str) -> bool:
    """Return True if rel_path is unsafe or matches a protected repository path."""
    if not rel_path or "\x00" in rel_path or "\\" in rel_path or rel_path.startswith("/"):
        return True
    raw_parts = rel_path.split("/")
    if any(part in ("", ".", "..") for part in raw_parts):
        return True
    normalized = posixpath.normpath(rel_path)
    if normalized in ("", ".", "..") or normalized.startswith(("/", "../")):
        return True
    lower = normalized.lower()
    if lower in PROTECTED_FILES_LOWER:
        return True
    return any(lower.startswith(prefix) for prefix in PROTECTED_PREFIXES)


def parse_pr_writer_scope(env: dict[str, str], secrets: dict[str, str]) -> tuple[AppScope, str, int]:
    """Parse and strictly validate single-repository PR-writer App settings."""
    app_id_raw = env.get("LOCAL_AGENT_PR_APP_ID", "")
    installation_id_raw = env.get("LOCAL_AGENT_PR_APP_INSTALLATION_ID", "")
    if not NUMERIC_ID_PATTERN.fullmatch(app_id_raw) or not NUMERIC_ID_PATTERN.fullmatch(installation_id_raw):
        raise CredentialError("pr_writer_identity_unconfigured")
    app_id = int(app_id_raw)
    installation_id = int(installation_id_raw)

    if (
        env.get("ESTATE_AUDIT_APP_ID", "") == app_id_raw
        or env.get("ESTATE_AUDIT_INSTALLATION_ID", "") == installation_id_raw
    ):
        raise CredentialError("pr_writer_app_reuses_audit_identity")

    repository = env.get("GITHUB_REPOSITORY", "")
    repo_id_raw = env.get("GITHUB_REPOSITORY_ID", "")
    if (
        not REPO_PATTERN.fullmatch(repository)
        or repository.split("/", 1)[1] in {".", ".."}
        or not NUMERIC_ID_PATTERN.fullmatch(repo_id_raw)
    ):
        raise CredentialError("pr_writer_repository_invalid")
    repo_id = int(repo_id_raw)

    repo_owner = repository.split("/", 1)[0]
    owner = env.get("LOCAL_AGENT_PR_OWNER") or repo_owner
    if not OWNER_PATTERN.fullmatch(owner) or repo_owner.casefold() != owner.casefold():
        raise CredentialError("pr_writer_owner_mismatch")

    selection = env.get("LOCAL_AGENT_PR_APP_INSTALLATION_SELECTION", "")
    if selection == "":
        selection = "selected"
    if selection not in ("selected", "all"):
        raise CredentialError("pr_writer_installation_selection_invalid")

    private_key = secrets.get("LOCAL_AGENT_PR_APP_PRIVATE_KEY", "")
    if not private_key or len(private_key) > MAX_PRIVATE_KEY_LEN:
        raise CredentialError("pr_writer_key_unconfigured")

    scope = AppScope(
        app_id=app_id,
        installation_id=installation_id,
        owner=owner,
        repository_ids=(repo_id,),
        private_key=private_key,
        installation_selection=selection,
    )
    return scope, repository, repo_id


def verify_pr_writer_identity(api: Any, jwt: str, scope: AppScope) -> None:
    """Verify the App and installation match exact least-privilege PR-writer permissions."""
    app = api.request("GET", "/app", jwt, 200)
    if (
        not isinstance(app, dict)
        or type(app.get("id")) is not int
        or app["id"] != scope.app_id
        or not owner_matches(app.get("owner"), scope.owner)
        or not read_permissions(app.get("permissions"), PR_WRITER_PERMISSIONS)
    ):
        raise CredentialError("pr_writer_app_identity_mismatch")

    installation = api.request("GET", f"/app/installations/{scope.installation_id}", jwt, 200)
    if (
        not isinstance(installation, dict)
        or type(installation.get("id")) is not int
        or installation["id"] != scope.installation_id
        or type(installation.get("app_id")) is not int
        or installation["app_id"] != scope.app_id
        or not owner_matches(installation.get("account"), scope.owner)
        or installation.get("suspended_at", "missing") is not None
        or installation.get("repository_selection") != scope.installation_selection
        or not read_permissions(installation.get("permissions"), PR_WRITER_PERMISSIONS)
    ):
        raise CredentialError("pr_writer_app_installation_mismatch")


@contextmanager
def pr_writer_token(
    scope: AppScope,
    repository: str,
    *,
    allow_private: bool = False,
    api: Any = None,
    signer: Any = None,
    now: datetime | None = None,
) -> Iterator[str]:
    """Mint a short-lived single-repository PR-writer token and always revoke it."""
    if len(scope.repository_ids) != 1 or not REPO_PATTERN.fullmatch(repository):
        raise CredentialError("pr_writer_repository_invalid")
    current_time = datetime.now(UTC) if now is None else now
    api_client = AppAPI() if api is None else api
    jwt = (sign_jwt if signer is None else signer)(scope, current_time)
    verify_pr_writer_identity(api_client, jwt, scope)

    reply = api_client.request(
        "POST",
        f"/app/installations/{scope.installation_id}/access_tokens",
        jwt,
        201,
        payload={
            "repository_ids": [scope.repository_ids[0]],
            "permissions": dict(PR_WRITER_PERMISSIONS),
        },
    )
    if not isinstance(reply, dict) or not valid_token(reply.get("token")):
        raise CredentialError("pr_writer_token_invalid")

    token = reply["token"]
    try:
        verify_token(reply, scope, current_time, PR_WRITER_PERMISSIONS)
        row = reply["repositories"][0]
        full_name = row.get("full_name")
        if not isinstance(full_name, str) or full_name.casefold() != repository.casefold():
            raise CredentialError("pr_writer_token_repository_mismatch")
        if not allow_private and row.get("private") is not False:
            raise CredentialError("pr_writer_private_repository_refused")
        yield token
    finally:
        try:
            api_client.request("DELETE", "/installation/token", token, 204)
        except AppHTTPError:
            raise
        except CredentialError:
            raise CredentialError("pr_writer_token_revocation_failed") from None


def validate_patch_bytes(patch_bytes: bytes, expected_patch_sha256: str) -> None:
    """Validate patch payload size bounds and exact SHA-256 digest."""
    if not SHA256_PATTERN.fullmatch(expected_patch_sha256):
        raise CredentialError("pr_writer_patch_digest_invalid")
    if not patch_bytes:
        raise CredentialError("pr_writer_patch_empty")
    if len(patch_bytes) > MAX_PATCH_BYTES:
        raise CredentialError("pr_writer_patch_too_large")
    actual = hashlib.sha256(patch_bytes).hexdigest()
    if actual != expected_patch_sha256:
        raise CredentialError("pr_writer_patch_digest_mismatch")


def _read_regular_patch(patch_file: Path) -> bytes:
    if patch_file.is_symlink() or not patch_file.is_file():
        raise CredentialError("pr_writer_patch_invalid")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(patch_file), flags)
    except OSError:
        raise CredentialError("pr_writer_patch_invalid") from None
    try:
        with os.fdopen(fd, "rb") as handle:
            data = handle.read(MAX_PATCH_BYTES + 1)
    except OSError:
        raise CredentialError("pr_writer_patch_invalid") from None
    if len(data) > MAX_PATCH_BYTES:
        raise CredentialError("pr_writer_patch_too_large")
    return data


def _validate_pr_inputs(
    *,
    branch_name: str,
    base_branch: str,
    expected_remote_ref: str | None = None,
    default_branch: str | None,
    expected_base_sha: str,
    expected_patch_sha256: str,
    title: str,
    body: str,
    max_changed_files: int,
    max_diff_lines: int,
) -> tuple[str, str]:
    if not BRANCH_PATTERN.fullmatch(branch_name):
        raise CredentialError("pr_writer_branch_invalid")
    if (
        not BASE_BRANCH_PATTERN.fullmatch(base_branch)
        or ".." in base_branch
        or base_branch.endswith(("/", ".lock"))
    ):
        raise CredentialError("pr_writer_base_branch_invalid")
    remote_ref = base_branch if not expected_remote_ref else expected_remote_ref
    if (
        not BASE_BRANCH_PATTERN.fullmatch(remote_ref)
        or ".." in remote_ref
        or remote_ref.endswith(("/", ".lock"))
    ):
        raise CredentialError("pr_writer_base_branch_invalid")
    if (
        branch_name == base_branch
        or branch_name == remote_ref
        or (default_branch is not None and branch_name == default_branch)
    ):
        raise CredentialError("pr_writer_branch_invalid")
    if not SHA_PATTERN.fullmatch(expected_base_sha):
        raise CredentialError("pr_writer_base_sha_invalid")
    if not SHA256_PATTERN.fullmatch(expected_patch_sha256):
        raise CredentialError("pr_writer_patch_digest_invalid")
    stripped_title = title.strip()
    if not stripped_title or len(stripped_title) > MAX_TITLE_LEN or "\n" in stripped_title or "\r" in stripped_title:
        raise CredentialError("pr_writer_title_invalid")
    if len(body) > MAX_BODY_LEN:
        raise CredentialError("pr_writer_body_too_large")
    if not 1 <= max_changed_files <= DEFAULT_MAX_CHANGED_FILES or not 1 <= max_diff_lines <= DEFAULT_MAX_DIFF_LINES:
        raise CredentialError("pr_writer_diff_limit_invalid")
    return stripped_title, remote_ref


def _reset_worktree(repo_dir: Path, expected_base_sha: str, env: dict[str, str], git_executable: str) -> None:
    _run_subprocess(
        _git_command(git_executable, "reset", "--hard", expected_base_sha),
        cwd=repo_dir,
        env=env,
        error_code="pr_writer_reset_failed",
    )


def validate_and_commit_patch(
    repo_dir: Path,
    patch_file: Path,
    expected_base_sha: str,
    expected_patch_sha256: str,
    *,
    max_changed_files: int = DEFAULT_MAX_CHANGED_FILES,
    max_diff_lines: int = DEFAULT_MAX_DIFF_LINES,
    git_executable: str = "git",
) -> str:
    """Validate patch digest, worktree state, staged diff guardrails, and commit locally."""
    if not SHA_PATTERN.fullmatch(expected_base_sha):
        raise CredentialError("pr_writer_base_sha_invalid")
    if not 1 <= max_changed_files <= DEFAULT_MAX_CHANGED_FILES or not 1 <= max_diff_lines <= DEFAULT_MAX_DIFF_LINES:
        raise CredentialError("pr_writer_diff_limit_invalid")

    patch_bytes = _read_regular_patch(patch_file)
    validate_patch_bytes(patch_bytes, expected_patch_sha256)
    resolved_patch = patch_file.resolve()
    env = _sanitized_env()

    head_res = _run_subprocess(
        _git_command(git_executable, "rev-parse", "HEAD"),
        cwd=repo_dir,
        env=env,
        error_code="pr_writer_git_unavailable",
    )
    if head_res.returncode != 0 or head_res.stdout.decode("utf-8", "replace").strip() != expected_base_sha:
        raise CredentialError("pr_writer_base_sha_mismatch")

    status_res = _run_subprocess(
        _git_command(git_executable, "status", "--porcelain"),
        cwd=repo_dir,
        env=env,
        error_code="pr_writer_git_unavailable",
    )
    if status_res.returncode != 0 or status_res.stdout.strip():
        raise CredentialError("pr_writer_dirty_worktree")

    apply_res = _run_subprocess(
        _git_command(git_executable, "apply", "--index", "--", str(resolved_patch)),
        cwd=repo_dir,
        env=env,
        error_code="pr_writer_patch_apply_failed",
    )
    if apply_res.returncode != 0:
        raise CredentialError("pr_writer_patch_apply_failed")

    try:
        raw_res = _run_subprocess(
            _git_command(git_executable, "diff", "--cached", "--raw", "--no-renames", "-z"),
            cwd=repo_dir,
            env=env,
            error_code="pr_writer_git_unavailable",
        )
        if raw_res.returncode != 0:
            raise CredentialError("pr_writer_git_unavailable")
        tokens = raw_res.stdout.split(b"\x00")
        if tokens and tokens[-1] == b"":
            tokens.pop()
        if not tokens or len(tokens) % 2 != 0:
            raise CredentialError("pr_writer_patch_empty")

        changed_files: list[str] = []
        for idx in range(0, len(tokens), 2):
            meta = tokens[idx].decode("ascii", "strict") if tokens[idx].startswith(b":") else ""
            parts = meta[1:].split(" ")
            if len(parts) != 5:
                raise CredentialError("pr_writer_patch_invalid")
            old_mode, new_mode = parts[0], parts[1]
            if old_mode in FORBIDDEN_MODES or new_mode in FORBIDDEN_MODES:
                raise CredentialError("pr_writer_forbidden_file_mode")
            rel_path = tokens[idx + 1].decode("utf-8", "strict")
            if is_protected_path(rel_path):
                raise CredentialError("pr_writer_protected_path_blocked")
            changed_files.append(rel_path)

        if len(changed_files) > max_changed_files:
            raise CredentialError("pr_writer_diff_too_large")

        numstat_res = _run_subprocess(
            _git_command(git_executable, "diff", "--cached", "--numstat", "--no-renames", "-z"),
            cwd=repo_dir,
            env=env,
            error_code="pr_writer_git_unavailable",
        )
        if numstat_res.returncode != 0:
            raise CredentialError("pr_writer_git_unavailable")
        total_lines = 0
        for entry in numstat_res.stdout.split(b"\x00"):
            if not entry:
                continue
            cols = entry.split(b"\t", 2)
            if len(cols) != 3 or cols[0] == b"-" or cols[1] == b"-":
                raise CredentialError("pr_writer_diff_too_large")
            try:
                total_lines += int(cols[0]) + int(cols[1])
            except ValueError:
                raise CredentialError("pr_writer_patch_invalid") from None
        if total_lines > max_diff_lines:
            raise CredentialError("pr_writer_diff_too_large")

        check_res = _run_subprocess(
            _git_command(git_executable, "diff", "--cached", "--check"),
            cwd=repo_dir,
            env=env,
            error_code="pr_writer_git_unavailable",
        )
        if check_res.returncode != 0:
            raise CredentialError("pr_writer_diff_check_failed")
    except (CredentialError, UnicodeError):
        _reset_worktree(repo_dir, expected_base_sha, env, git_executable)
        raise

    commit_res = _run_subprocess(
        _git_command(
            git_executable,
            "-c",
            f"user.name={BOT_NAME}",
            "-c",
            f"user.email={BOT_EMAIL}",
            "commit",
            "--no-verify",
            "-m",
            "chore(maintenance): local agentic candidate",
        ),
        cwd=repo_dir,
        env=env,
        error_code="pr_writer_commit_failed",
    )
    if commit_res.returncode != 0:
        _reset_worktree(repo_dir, expected_base_sha, env, git_executable)
        raise CredentialError("pr_writer_commit_failed")

    sha_res = _run_subprocess(
        _git_command(git_executable, "rev-parse", "HEAD"),
        cwd=repo_dir,
        env=env,
        error_code="pr_writer_git_unavailable",
    )
    commit_sha = sha_res.stdout.decode("ascii", "replace").strip()
    if sha_res.returncode != 0 or not SHA_PATTERN.fullmatch(commit_sha):
        raise CredentialError("pr_writer_commit_failed")
    return commit_sha


def _verify_live_repo(
    gh_executable: str,
    repo_dir: Path,
    env: dict[str, str],
    repository: str,
    repo_id: int,
    owner: str,
    *,
    allow_private: bool,
) -> None:
    res = _run_subprocess(
        [gh_executable, "api", f"repos/{repository}"],
        cwd=repo_dir,
        env=env,
        error_code="pr_writer_live_repo_mismatch",
    )
    if res.returncode != 0:
        raise CredentialError("pr_writer_live_repo_mismatch")
    meta = _strict_json_object(res.stdout, "pr_writer_live_repo_mismatch")
    meta_owner = meta.get("owner")
    full_name = meta.get("full_name")
    if (
        type(meta.get("id")) is not int
        or meta["id"] != repo_id
        or not isinstance(full_name, str)
        or full_name.casefold() != repository.casefold()
        or not owner_matches(meta_owner, owner)
        or meta.get("archived") is not False
        or meta.get("disabled") is not False
        or meta.get("has_pull_requests") is not True
        or (not allow_private and meta.get("private") is not False)
    ):
        raise CredentialError("pr_writer_live_repo_mismatch")


def publish_pr(
    scope: AppScope,
    repository: str,
    repo_id: int,
    *,
    repo_dir: Path,
    patch_file: Path,
    expected_base_sha: str,
    expected_patch_sha256: str,
    base_branch: str,
    branch_name: str,
    title: str,
    body: str,
    expected_remote_ref: str | None = None,
    default_branch: str | None = None,
    max_changed_files: int = DEFAULT_MAX_CHANGED_FILES,
    max_diff_lines: int = DEFAULT_MAX_DIFF_LINES,
    allow_private: bool = False,
    api: Any = None,
    signer: Any = None,
    now: datetime | None = None,
    git_executable: str = "git",
    gh_executable: str = "gh",
) -> dict[str, Any]:
    """Validate locally, commit, mint a scoped token, recheck remote refs, push, and open a PR."""
    clean_title, remote_ref = _validate_pr_inputs(
        branch_name=branch_name,
        base_branch=base_branch,
        expected_remote_ref=expected_remote_ref,
        default_branch=default_branch,
        expected_base_sha=expected_base_sha,
        expected_patch_sha256=expected_patch_sha256,
        title=title,
        body=body,
        max_changed_files=max_changed_files,
        max_diff_lines=max_diff_lines,
    )
    commit_sha = validate_and_commit_patch(
        repo_dir,
        patch_file,
        expected_base_sha,
        expected_patch_sha256,
        max_changed_files=max_changed_files,
        max_diff_lines=max_diff_lines,
        git_executable=git_executable,
    )

    helper = _credential_helper(gh_executable)
    with pr_writer_token(
        scope,
        repository,
        allow_private=allow_private,
        api=api,
        signer=signer,
        now=now,
    ) as token:
        child_env = _sanitized_env(token=token)
        _verify_live_repo(
            gh_executable,
            repo_dir,
            child_env,
            repository,
            repo_id,
            scope.owner,
            allow_private=allow_private,
        )

        ls_res = _run_subprocess(
            _git_command(
                git_executable,
                "ls-remote",
                "--refs",
                "origin",
                f"refs/heads/{remote_ref}",
                f"refs/heads/{branch_name}",
                credential_helper=helper,
            ),
            cwd=repo_dir,
            env=child_env,
            error_code="pr_writer_remote_ref_conflict",
        )
        if ls_res.returncode != 0:
            raise CredentialError("pr_writer_remote_ref_conflict")
        lines = [line for line in ls_res.stdout.decode("utf-8", "replace").splitlines() if line]
        expected_lines = [f"{expected_base_sha}\trefs/heads/{remote_ref}"]
        if lines != expected_lines:
            raise CredentialError("pr_writer_remote_ref_conflict")

        push_res = _run_subprocess(
            _git_command(
                git_executable,
                "push",
                "origin",
                f"HEAD:refs/heads/{branch_name}",
                credential_helper=helper,
            ),
            cwd=repo_dir,
            env=child_env,
            timeout=120,
            error_code="pr_writer_push_failed",
        )
        if push_res.returncode != 0:
            raise CredentialError("pr_writer_push_failed")

        pr_res = _run_subprocess(
            [
                gh_executable,
                "pr",
                "create",
                "--repo",
                repository,
                "--base",
                base_branch,
                "--head",
                branch_name,
                "--title",
                clean_title,
                "--body-file",
                "-",
            ],
            cwd=repo_dir,
            env=child_env,
            input_bytes=body.encode("utf-8"),
            timeout=60,
            error_code="pr_writer_pr_create_failed",
        )
        pr_lines = [line.strip() for line in pr_res.stdout.decode("utf-8", "replace").splitlines() if line.strip()]
        pr_url = pr_lines[-1] if pr_lines else ""
        if pr_res.returncode != 0 or not pr_url.startswith("https://github.com/"):
            raise CredentialError("pr_writer_pr_create_failed")

    return {
        "status": "created",
        "repository": repository,
        "base_branch": base_branch,
        "branch": branch_name,
        "commit_sha": commit_sha,
        "patch_sha256": expected_patch_sha256,
        "pr_url": pr_url,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Dedicated PR-writer App credential helper")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check-config", help="Mint, verify, and immediately revoke a scoped token")
    check.add_argument("--allow-private", action="store_true", help="Permit private target repositories")

    pub = sub.add_parser("publish", help="Validate patch, push branch, and open PR with scoped App token")
    pub.add_argument("--repo-dir", required=True)
    pub.add_argument("--patch-file", required=True)
    pub.add_argument("--expected-base-sha", required=True)
    pub.add_argument("--expected-patch-sha256", required=True)
    pub.add_argument("--base-branch", required=True)
    pub.add_argument("--expected-remote-ref")
    pub.add_argument("--branch-name", required=True)
    pub.add_argument("--title", required=True)
    body_group = pub.add_mutually_exclusive_group()
    body_group.add_argument("--body", default="")
    body_group.add_argument("--body-file")
    pub.add_argument("--default-branch")
    pub.add_argument("--max-changed-files", type=int, default=DEFAULT_MAX_CHANGED_FILES)
    pub.add_argument("--max-diff-lines", type=int, default=DEFAULT_MAX_DIFF_LINES)
    pub.add_argument("--allow-private", action="store_true")
    return parser


def run(
    argv: list[str],
    env: dict[str, str],
    *,
    api: Any = None,
    signer: Any = None,
    now: datetime | None = None,
    git_executable: str = "git",
    gh_executable: str = "gh",
) -> int:
    secrets = {key: env.pop(key, "") for key in SENSITIVE_ENV}
    if env.get("GITHUB_ACTIONS") not in (None, "", "true"):
        raise CredentialError("pr_writer_invalid_environment")

    args = _build_parser().parse_args(argv)
    scope, repository, repo_id = parse_pr_writer_scope(env, secrets)

    if args.command == "check-config":
        with pr_writer_token(
            scope,
            repository,
            allow_private=args.allow_private,
            api=api,
            signer=signer,
            now=now,
        ):
            pass
        print(
            json.dumps(
                {
                    "status": "verified",
                    "repository": repository,
                    "repository_id": repo_id,
                    "app_id": scope.app_id,
                    "installation_id": scope.installation_id,
                    "permissions": dict(PR_WRITER_PERMISSIONS),
                }
            )
        )
        return 0

    body = args.body
    if args.body_file is not None:
        body_path = Path(args.body_file)
        if body_path.is_symlink() or not body_path.is_file():
            raise CredentialError("pr_writer_body_invalid")
        try:
            body_bytes = body_path.read_bytes()
        except OSError:
            raise CredentialError("pr_writer_body_invalid") from None
        if len(body_bytes) > MAX_BODY_LEN:
            raise CredentialError("pr_writer_body_too_large")
        try:
            body = body_bytes.decode("utf-8")
        except UnicodeError:
            raise CredentialError("pr_writer_body_invalid") from None

    result = publish_pr(
        scope,
        repository,
        repo_id,
        repo_dir=Path(args.repo_dir),
        patch_file=Path(args.patch_file),
        expected_base_sha=args.expected_base_sha,
        expected_patch_sha256=args.expected_patch_sha256,
        base_branch=args.base_branch,
        expected_remote_ref=args.expected_remote_ref,
        branch_name=args.branch_name,
        title=args.title,
        body=body,
        default_branch=args.default_branch,
        max_changed_files=args.max_changed_files,
        max_diff_lines=args.max_diff_lines,
        allow_private=args.allow_private,
        api=api,
        signer=signer,
        now=now,
        git_executable=git_executable,
        gh_executable=gh_executable,
    )
    print(json.dumps(result))
    return 0


def _interrupted(signum: int, frame: Any) -> None:
    raise CredentialError("pr_writer_interrupted")


def main(argv: list[str] | None = None) -> int:
    previous = {sig: signal.signal(sig, _interrupted) for sig in (signal.SIGINT, signal.SIGTERM)}
    env = dict(os.environ)
    try:
        return run(sys.argv[1:] if argv is None else argv, env)
    except CredentialError as error:
        print(json.dumps({"error": str(error)}))
        return 2
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    raise SystemExit(main())
