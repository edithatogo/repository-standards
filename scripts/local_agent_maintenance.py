#!/usr/bin/env python3
"""Deterministic router, guardrail wrapper, and diff validator for local-only agentic maintenance.

Pure Python standard library at import time (`yaml` is imported lazily when loading
YAML configs and `minisweagent` is imported lazily inside `run_agent()` only) so
policy-gate isolated test runs succeed without third-party agent packages.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import importlib
import ipaddress
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlparse


@dataclass(frozen=True)
class ModelTierSpec:
    tier: str
    model_repo: str
    model_file: str
    model_alias: str
    max_steps: int


MODEL_TIERS: dict[str, ModelTierSpec] = {
    "accurate": ModelTierSpec(
        tier="accurate",
        model_repo="unsloth/Qwen3.5-9B-MTP-GGUF",
        model_file="Qwen3.5-9B-Q4_K_M.gguf",
        model_alias="qwen3.5-9b-mtp",
        max_steps=6,
    ),
    "fast": ModelTierSpec(
        tier="fast",
        model_repo="unsloth/Qwen3.5-4B-MTP-GGUF",
        model_file="Qwen3.5-4B-Q4_K_M.gguf",
        model_alias="qwen3.5-4b-mtp",
        max_steps=12,
    ),
}

FAST_TASK_TYPES: frozenset[str] = frozenset({"docs", "triage", "changelog", "lint"})
ACCURATE_TASK_TYPES: frozenset[str] = frozenset(
    {"fix", "ci-repair", "merge-conflict", "maintenance"}
)

COMMENT_COMMANDS: dict[str, tuple[str, str]] = {
    "/agent-docs": ("docs", "fast"),
    "/agent-triage": ("triage", "fast"),
    "/agent-lint": ("lint", "fast"),
    "/agent-fix": ("fix", "accurate"),
}

ALLOWED_AUTHOR_ASSOCIATIONS: frozenset[str] = frozenset(
    {"OWNER", "MEMBER", "COLLABORATOR"}
)

ALLOWED_RUNNERS: frozenset[str] = frozenset(
    {"ubuntu-latest", "ubuntu-24.04", "ubuntu-24.04-arm"}
)

DEFAULT_PROTECTED_PATHS: tuple[str, ...] = (
    ".github/workflows/**",
    ".github/actions/**",
    "*.py[co]",
    "SECURITY.md",
    "CODEOWNERS",
)

DEFAULT_BLOCKED_COMMAND_PATTERNS: tuple[str, ...] = (
    r"\brm\s+(?:-[A-Za-z]*r[A-Za-z]*\s+-[A-Za-z]*f[A-Za-z]*|-[A-Za-z]*f[A-Za-z]*\s+-[A-Za-z]*r[A-Za-z]*|-[A-Za-z]*(?:rf|fr)[A-Za-z]*)\s+(?:/(?:\s|$|\*)|~(?:\s|/|$)|\*|\.\.(?:\s|/|$))",
    r"\bgit\s+push\b",
    r"\bgit\s+reset\s+--hard\b",
    r"\bgit\s+clean\s+-[A-Za-z]*f",
    r"\bmkfs(?:\.[A-Za-z0-9_+-]+)?\b",
    r"\bdd\s+if=",
    r"\bchmod\s+-R\s+777\s+/",
    r":\(\)\s*\{\s*:\|:&\s*\}\s*;\s*:",
    r"\bgh\s+(?:pr|api|issue)\b",
    r"\b(?:ssh|scp|sftp|nc|ncat|socat)\b",
)

STRIPPED_ENV_VARS: tuple[str, ...] = (
    "GH_TOKEN",
    "GITHUB_TOKEN",
    "GITHUB_PAT",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENROUTER_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "HF_TOKEN",
    "HUGGING_FACE_HUB_TOKEN",
)

FORBIDDEN_CLOUD_HOST_SUBSTRINGS: tuple[str, ...] = (
    "openai.com",
    "anthropic.com",
    "generativelanguage.googleapis.com",
    "openrouter.ai",
    "api.githubcopilot.com",
    "groq.com",
    "mistral.ai",
    "cohere.com",
    "together.xyz",
    "fireworks.ai",
)

DEFAULT_LOOPBACK_ENDPOINT = "http://127.0.0.1:8080/v1"
DEFAULT_MAX_CHANGED_FILES = 25
DEFAULT_MAX_DIFF_LINES = 800

_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})
_URL_RE = re.compile(r"https?://[^\s'\"`<>|;&)]+", re.IGNORECASE)
_NETWORK_CMD_RE = re.compile(
    r"\b(?:curl|wget|http|https|aria2c|fetch)\b|urllib\.request|http\.client|requests\.",
    re.IGNORECASE,
)
_SAFE_SLUG_RE = re.compile(r"[^a-z0-9]+")
_BRANCH_RE = re.compile(r"^agent/maintenance-[a-z0-9-]+$")
_COMMENT_CMD_RE = re.compile(
    r"^\s*(/agent-(?:fix|docs|triage|lint))(?:\s+(.*))?$"
)
_SECRET_SUFFIX_RE = re.compile(r"(?:_TOKEN|_API_KEY|_SECRET)$")
_SAFE_ENV_ALLOW_SUFFIXES: frozenset[str] = frozenset({"MAX_TOKENS"})


def _is_loopback_host(host: str | None) -> bool:
    if not host:
        return False
    lowered = host.strip().lower()
    if lowered == "localhost":
        return True
    try:
        ip = ipaddress.ip_address(lowered)
    except ValueError:
        return False
    return ip.is_loopback


def validate_loopback_endpoint(url: str) -> str:
    """Allow strictly loopback HTTP(S) endpoints; refuse cloud and non-loopback hosts."""
    if not isinstance(url, str):
        raise TypeError(f"Invalid model endpoint URL: {url!r}")
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"Invalid model endpoint URL: {url!r}")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Credentials in model endpoint URL are forbidden")
    host = parsed.hostname.lower()
    for banned in FORBIDDEN_CLOUD_HOST_SUBSTRINGS:
        if host == banned or host.endswith("." + banned):
            raise ValueError(f"Cloud LLM endpoint refused by zero-cloud policy: {host}")
    if not _is_loopback_host(host):
        raise ValueError(f"Non-loopback endpoint refused by zero-cloud policy: {host}")
    return cleaned


def parse_comment_command(body: str | None) -> tuple[str, str] | None:
    """Extract (/agent-*, extra_prompt) from the first non-empty line of a comment."""
    if not isinstance(body, str):
        return None
    lines = body.splitlines()
    for idx, line in enumerate(lines):
        if not line.strip():
            continue
        match = _COMMENT_CMD_RE.match(line)
        if not match:
            return None
        command = match.group(1)
        first_extra = (match.group(2) or "").strip()
        tail_lines = [part.rstrip() for part in lines[idx + 1 :]]
        parts = [p for p in (first_extra, "\n".join(tail_lines).strip()) if p]
        return command, "\n".join(parts)
    return None


def _sanitize_slug(value: str, fallback: str) -> str:
    cleaned = _SAFE_SLUG_RE.sub("-", value.strip().lower()).strip("-")
    return cleaned[:40] or fallback


def _build_branch_name(task_type: str, run_id: str, default_branch: str) -> str:
    task_slug = _sanitize_slug(task_type, "maintenance")
    run_slug = _sanitize_slug(run_id, "local")
    branch = f"agent/maintenance-{task_slug}-{run_slug}"
    if not _BRANCH_RE.fullmatch(branch):
        raise ValueError(f"Generated unsafe branch name: {branch!r}")
    if branch in {"main", default_branch}:
        raise ValueError(f"Refusing default branch as maintenance target: {branch!r}")
    return branch


def _skip_result(
    reason: str,
    *,
    runner_os: str,
    base_ref: str,
    open_maintenance_pr_url: str = "",
    open_maintenance_branch: str = "",
) -> dict[str, object]:
    spec = MODEL_TIERS["accurate"]
    return {
        "should_run": False,
        "skip_reason": reason,
        "model_tier": spec.tier,
        "model_repo": spec.model_repo,
        "model_file": spec.model_file,
        "model_alias": spec.model_alias,
        "max_steps": spec.max_steps,
        "task_type": "",
        "task_prompt": "",
        "base_ref": base_ref,
        "branch_name": "",
        "runner_os": runner_os,
        "issue_number": "",
        "open_maintenance_pr_url": open_maintenance_pr_url,
        "open_maintenance_branch": open_maintenance_branch,
    }


def _active_result(
    spec: ModelTierSpec,
    *,
    task_type: str,
    task_prompt: str,
    base_ref: str,
    branch_name: str,
    runner_os: str,
    issue_number: str = "",
    open_maintenance_pr_url: str = "",
    open_maintenance_branch: str = "",
) -> dict[str, object]:
    return {
        "should_run": True,
        "skip_reason": "",
        "model_tier": spec.tier,
        "model_repo": spec.model_repo,
        "model_file": spec.model_file,
        "model_alias": spec.model_alias,
        "max_steps": spec.max_steps,
        "task_type": task_type,
        "task_prompt": task_prompt,
        "base_ref": base_ref,
        "branch_name": branch_name,
        "runner_os": runner_os,
        "issue_number": issue_number,
        "open_maintenance_pr_url": open_maintenance_pr_url,
        "open_maintenance_branch": open_maintenance_branch,
    }


def route_model_tier(
    *,
    event_name: str,
    repository: str = "",
    actor: str = "",
    sender_type: str = "",
    default_branch: str = "main",
    head_repo: str = "",
    head_ref: str = "",
    base_ref: str = "",
    comment_body: str = "",
    author_association: str = "",
    task_type: str = "auto",
    task_prompt: str = "",
    runner_os: str = "ubuntu-latest",
    inactivity_days: int = 90,
    days_since_last_push: int | None = None,
    repo_archived: bool = False,
    has_open_maintenance_pr: bool = False,
    open_maintenance_pr_url: str = "",
    open_maintenance_branch: str = "",
    dry_run: bool = False,
    run_id: str = "manual",
    issue_number: str = "",
    issue_title: str = "",
    auto_enabled: bool = True,
) -> dict[str, object]:
    """Deterministically route a GitHub event to Qwen3.5-9B (accurate) or 4B (fast) MTP."""
    effective_runner = runner_os.strip() or "ubuntu-latest"
    if effective_runner not in ALLOWED_RUNNERS:
        raise ValueError(
            f"Unsupported runner_os {effective_runner!r}; allowed: {sorted(ALLOWED_RUNNERS)}"
        )
    effective_default = default_branch.strip() or "main"
    effective_base = base_ref.strip() or effective_default
    actor_clean = actor.strip()
    sender_clean = sender_type.strip()
    head_ref_clean = head_ref.strip()
    existing_pr_url = open_maintenance_pr_url.strip()
    existing_branch = open_maintenance_branch.strip()

    # Bot-loop suppression applies across all event types.
    if (
        actor_clean == "github-actions[bot]"
        or actor_clean.endswith("[bot]")
        or sender_clean == "Bot"
        or head_ref_clean.startswith("agent/maintenance-")
    ):
        return _skip_result(
            "bot_loop_guard", runner_os=effective_runner, base_ref=effective_base
        )

    event = event_name.strip()
    requested_task = task_type.strip().lower()

    if event == "pull_request":
        if not auto_enabled:
            return _skip_result(
                "auto_triggers_disabled",
                runner_os=effective_runner,
                base_ref=effective_base,
            )
        if repository and head_repo.strip().casefold() != repository.strip().casefold():
            return _skip_result(
                "fork_pr_refused", runner_os=effective_runner, base_ref=effective_base
            )
        if not head_repo.strip() and repository:
            return _skip_result(
                "fork_pr_refused", runner_os=effective_runner, base_ref=effective_base
            )
        if has_open_maintenance_pr and not dry_run:
            return _skip_result(
                "open_maintenance_pr_exists",
                runner_os=effective_runner,
                base_ref=effective_base,
                open_maintenance_pr_url=existing_pr_url,
                open_maintenance_branch=existing_branch,
            )
        selected_task = requested_task if requested_task in FAST_TASK_TYPES else "triage"
        branch = _build_branch_name(selected_task, run_id, effective_default)
        return _active_result(
            MODEL_TIERS["fast"],
            task_type=selected_task,
            task_prompt=task_prompt.strip(),
            base_ref=effective_base,
            branch_name=branch,
            runner_os=effective_runner,
            issue_number=issue_number.strip(),
            open_maintenance_pr_url=existing_pr_url,
            open_maintenance_branch=existing_branch,
        )

    if event == "issue_comment":
        parsed = parse_comment_command(comment_body)
        if parsed is None:
            return _skip_result(
                "no_agent_command", runner_os=effective_runner, base_ref=effective_base
            )
        if author_association.strip().upper() not in ALLOWED_AUTHOR_ASSOCIATIONS:
            return _skip_result(
                "unauthorized_comment_author",
                runner_os=effective_runner,
                base_ref=effective_base,
            )
        if has_open_maintenance_pr and not dry_run:
            return _skip_result(
                "open_maintenance_pr_exists",
                runner_os=effective_runner,
                base_ref=effective_base,
                open_maintenance_pr_url=existing_pr_url,
                open_maintenance_branch=existing_branch,
            )
        command, extra_prompt = parsed
        mapped_task, tier_name = COMMENT_COMMANDS[command]
        clean_issue_number = issue_number.strip()
        clean_title = " ".join(issue_title.split())[:200]
        combined_prompt = "\n".join(
            part for part in (task_prompt.strip(), extra_prompt.strip()) if part
        )
        if not combined_prompt:
            if clean_issue_number and clean_title:
                combined_prompt = (
                    f"Execute explicit {command} ({mapped_task}) maintenance request "
                    f"for issue #{clean_issue_number}: {clean_title}"
                )
            elif clean_issue_number:
                combined_prompt = (
                    f"Execute explicit {command} ({mapped_task}) maintenance request "
                    f"for issue #{clean_issue_number}."
                )
            elif clean_title:
                combined_prompt = (
                    f"Execute explicit {command} ({mapped_task}) maintenance request: "
                    f"{clean_title}"
                )
            else:
                combined_prompt = (
                    f"Execute explicit {command} ({mapped_task}) maintenance request."
                )
        branch = _build_branch_name(mapped_task, run_id, effective_default)
        return _active_result(
            MODEL_TIERS[tier_name],
            task_type=mapped_task,
            task_prompt=combined_prompt,
            base_ref=effective_base,
            branch_name=branch,
            runner_os=effective_runner,
            issue_number=clean_issue_number,
            open_maintenance_pr_url=existing_pr_url,
            open_maintenance_branch=existing_branch,
        )

    if event == "schedule":
        if not auto_enabled:
            return _skip_result(
                "auto_triggers_disabled",
                runner_os=effective_runner,
                base_ref=effective_base,
            )
        if repo_archived:
            return _skip_result(
                "repository_archived",
                runner_os=effective_runner,
                base_ref=effective_base,
            )
        if has_open_maintenance_pr and not dry_run:
            return _skip_result(
                "open_maintenance_pr_exists",
                runner_os=effective_runner,
                base_ref=effective_base,
                open_maintenance_pr_url=existing_pr_url,
                open_maintenance_branch=existing_branch,
            )
        if (
            days_since_last_push is not None
            and inactivity_days > 0
            and days_since_last_push > inactivity_days
        ):
            return _skip_result(
                "repository_inactive",
                runner_os=effective_runner,
                base_ref=effective_base,
            )
        selected_task = (
            requested_task if requested_task in ACCURATE_TASK_TYPES else "maintenance"
        )
        branch = _build_branch_name(selected_task, run_id, effective_default)
        return _active_result(
            MODEL_TIERS["accurate"],
            task_type=selected_task,
            task_prompt=task_prompt.strip(),
            base_ref=effective_default,
            branch_name=branch,
            runner_os=effective_runner,
            open_maintenance_pr_url=existing_pr_url,
            open_maintenance_branch=existing_branch,
        )

    if event in {"workflow_call", "workflow_dispatch"}:
        if has_open_maintenance_pr and not dry_run:
            return _skip_result(
                "open_maintenance_pr_exists",
                runner_os=effective_runner,
                base_ref=effective_base,
                open_maintenance_pr_url=existing_pr_url,
                open_maintenance_branch=existing_branch,
            )
        if requested_task in FAST_TASK_TYPES:
            selected_task = requested_task
            tier_name = "fast"
        elif requested_task in ACCURATE_TASK_TYPES:
            selected_task = requested_task
            tier_name = "accurate"
        elif requested_task in {"", "auto"}:
            selected_task = "fix"
            tier_name = "accurate"
        else:
            raise ValueError(f"Unsupported task_type: {task_type!r}")
        branch = _build_branch_name(selected_task, run_id, effective_default)
        return _active_result(
            MODEL_TIERS[tier_name],
            task_type=selected_task,
            task_prompt=task_prompt.strip(),
            base_ref=effective_base,
            branch_name=branch,
            runner_os=effective_runner,
            issue_number=issue_number.strip(),
            open_maintenance_pr_url=existing_pr_url,
            open_maintenance_branch=existing_branch,
        )

    return _skip_result(
        f"unsupported_event:{event or 'empty'}",
        runner_os=effective_runner,
        base_ref=effective_base,
    )


def check_command_allowed(
    command: str,
    blocked_patterns: Sequence[str] = DEFAULT_BLOCKED_COMMAND_PATTERNS,
) -> tuple[bool, str]:
    """Block destructive shell commands and any external network requests."""
    if not isinstance(command, str):
        return False, "command must be a string"
    for pattern in blocked_patterns:
        if re.search(pattern, command, re.IGNORECASE):
            return False, f"blocked by guardrail pattern: {pattern}"
    if _NETWORK_CMD_RE.search(command):
        urls = _URL_RE.findall(command)
        if not urls and re.search(r"\b(?:curl|wget)\b", command, re.IGNORECASE):
            return False, "network command without explicit loopback URL blocked"
        for raw_url in urls:
            parsed = urlparse(raw_url)
            if not _is_loopback_host(parsed.hostname):
                return (
                    False,
                    f"external network host refused by zero-cloud policy: {parsed.hostname or raw_url}",
                )
    return True, ""


def build_sanitized_env(
    base_env: Mapping[str, str],
    extra_env: Mapping[str, str] | None = None,
    *,
    stripped_keys: Sequence[str] = STRIPPED_ENV_VARS,
) -> dict[str, str]:
    """Remove GitHub tokens, cloud API keys, and secret-shaped env vars."""
    blocked_upper = {key.upper() for key in stripped_keys}
    sanitized: dict[str, str] = {}
    for key, value in base_env.items():
        upper = key.upper()
        if upper in blocked_upper:
            continue
        if upper not in _SAFE_ENV_ALLOW_SUFFIXES and _SECRET_SUFFIX_RE.search(upper):
            continue
        sanitized[key] = value
    if extra_env:
        for key, value in extra_env.items():
            upper = key.upper()
            if upper in blocked_upper:
                continue
            if upper not in _SAFE_ENV_ALLOW_SUFFIXES and _SECRET_SUFFIX_RE.search(upper):
                continue
            sanitized[key] = str(value)
    return sanitized


def _matches_protected_path(rel_path: str, patterns: Sequence[str]) -> bool:
    normalized = rel_path.replace("\\", "/").lstrip("./")
    pure = PurePosixPath(normalized)
    for pattern in patterns:
        pat = pattern.replace("\\", "/").lstrip("./")
        if pat.endswith("/**"):
            prefix = pat[:-3].rstrip("/")
            if normalized == prefix or normalized.startswith(prefix + "/"):
                return True
        if fnmatch.fnmatchcase(normalized, pat) or fnmatch.fnmatchcase(pure.name, pat):
            return True
    return False


def _git(repo_dir: Path, args: Sequence[str], *, env: Mapping[str, str] | None = None) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(repo_dir), *args],
        capture_output=True,
        env=dict(env) if env is not None else None,
        check=False,
        timeout=30,
    )


def _parse_status_porcelain_z(raw: bytes) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    tokens = raw.split(b"\0")
    idx = 0
    while idx < len(tokens):
        token = tokens[idx]
        idx += 1
        if not token:
            continue
        decoded = os.fsdecode(token)
        if len(decoded) < 4:
            continue
        status = decoded[:2]
        path = decoded[3:]
        entries.append((status, path))
        if ("R" in status or "C" in status) and idx < len(tokens):
            old_path = os.fsdecode(tokens[idx])
            idx += 1
            if old_path:
                entries.append((status, old_path))
    return entries


def validate_candidate_diff(
    repo_dir: Path,
    *,
    protected_paths: Sequence[str] = DEFAULT_PROTECTED_PATHS,
    max_changed_files: int = DEFAULT_MAX_CHANGED_FILES,
    max_diff_lines: int = DEFAULT_MAX_DIFF_LINES,
    patch_out: Path | None = None,
) -> dict[str, object]:
    """Validate candidate working-tree changes fail-closed and optionally emit a binary patch."""
    repo_root = repo_dir.resolve()
    violations: list[str] = []

    status_proc = _git(repo_root, ["status", "--porcelain=v1", "-z", "--untracked-files=all"])
    if status_proc.returncode != 0:
        raise RuntimeError(
            f"git status failed: {os.fsdecode(status_proc.stderr).strip()}"
        )

    entries = _parse_status_porcelain_z(status_proc.stdout)
    changed_paths: list[str] = []
    seen_paths: set[str] = set()
    for status, rel_path in entries:
        normalized = rel_path.replace("\\", "/")
        if normalized in seen_paths:
            continue
        seen_paths.add(normalized)
        changed_paths.append(normalized)
        parts = PurePosixPath(normalized).parts
        if ".." in parts or normalized.startswith("/"):
            violations.append(f"path_traversal:{normalized}")
            continue
        if _matches_protected_path(normalized, protected_paths):
            violations.append(f"protected_path:{normalized}")
        candidate = repo_root / normalized
        if candidate.is_symlink():
            violations.append(f"symlink_not_allowed:{normalized}")
        elif status == "??" and candidate.exists() and not candidate.is_file():
            violations.append(f"unsupported_untracked_type:{normalized}")

    if not changed_paths:
        return {
            "valid": False,
            "reason": "empty_diff",
            "changed_files": [],
            "changed_file_count": 0,
            "diff_line_count": 0,
            "patch_sha256": "",
            "violations": ["empty_diff"],
        }

    # Build the complete diff against HEAD in a temporary index so the repo index stays untouched.
    with tempfile.TemporaryDirectory(prefix="maint-index-") as tmpdir:
        tmp_index = Path(tmpdir) / "index"
        env = dict(os.environ, GIT_INDEX_FILE=str(tmp_index))
        read_tree = _git(repo_root, ["read-tree", "HEAD"], env=env)
        if read_tree.returncode != 0:
            raise RuntimeError(
                f"git read-tree HEAD failed: {os.fsdecode(read_tree.stderr).strip()}"
            )
        add_proc = _git(repo_root, ["add", "-A"], env=env)
        if add_proc.returncode != 0:
            raise RuntimeError(
                f"git add -A (temp index) failed: {os.fsdecode(add_proc.stderr).strip()}"
            )

        ls_proc = _git(repo_root, ["diff", "--cached", "--raw", "-z", "HEAD"], env=env)
        if ls_proc.returncode != 0:
            raise RuntimeError(
                f"git diff --raw failed: {os.fsdecode(ls_proc.stderr).strip()}"
            )
        raw_tokens = [os.fsdecode(t) for t in ls_proc.stdout.split(b"\0") if t]
        for token in raw_tokens:
            if token.startswith(":"):
                fields = token[1:].split()
                if len(fields) >= 2:
                    new_mode = fields[1]
                    if new_mode == "120000":
                        violations.append("symlink_mode_in_diff")
                    elif new_mode == "160000":
                        violations.append("submodule_gitlink_in_diff")

        check_proc = _git(repo_root, ["diff", "--cached", "--check", "HEAD"], env=env)
        if check_proc.returncode != 0:
            violations.append("git_diff_check_failed")

        numstat_proc = _git(repo_root, ["diff", "--cached", "--numstat", "HEAD"], env=env)
        if numstat_proc.returncode != 0:
            raise RuntimeError(
                f"git diff --numstat failed: {os.fsdecode(numstat_proc.stderr).strip()}"
            )
        total_lines = 0
        for line in os.fsdecode(numstat_proc.stdout).splitlines():
            parts = line.split("\t", 2)
            if len(parts) != 3:
                continue
            added, deleted, _ = parts
            if added.isdigit():
                total_lines += int(added)
            if deleted.isdigit():
                total_lines += int(deleted)

        patch_proc = _git(
            repo_root,
            ["diff", "--cached", "--binary", "--no-ext-diff", "HEAD"],
            env=env,
        )
        if patch_proc.returncode != 0:
            raise RuntimeError(
                f"git diff --binary failed: {os.fsdecode(patch_proc.stderr).strip()}"
            )
        patch_bytes = patch_proc.stdout

    if len(changed_paths) > max_changed_files:
        violations.append(
            f"too_many_changed_files:{len(changed_paths)}>{max_changed_files}"
        )
    if total_lines > max_diff_lines:
        violations.append(f"diff_too_large:{total_lines}>{max_diff_lines}")
    if not patch_bytes:
        violations.append("empty_patch_bytes")

    unique_violations = sorted(set(violations))
    patch_sha256 = hashlib.sha256(patch_bytes).hexdigest() if patch_bytes else ""
    valid = not unique_violations
    if valid and patch_out is not None:
        patch_out.parent.mkdir(parents=True, exist_ok=True)
        patch_out.write_bytes(patch_bytes)

    return {
        "valid": valid,
        "reason": "" if valid else unique_violations[0],
        "changed_files": sorted(changed_paths),
        "changed_file_count": len(changed_paths),
        "diff_line_count": total_lines,
        "patch_sha256": patch_sha256,
        "violations": unique_violations,
    }


def _load_yaml_config(config_path: Path) -> dict[str, Any]:
    yaml_mod = importlib.import_module("yaml")
    data = yaml_mod.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError(f"Agent config must be a YAML mapping: {config_path}")
    return data


def _extract_guardrails(config: Mapping[str, Any]) -> dict[str, Any]:
    raw = config.get("guardrails")
    section = raw if isinstance(raw, dict) else {}

    def extend(key: str, baseline: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(dict.fromkeys((*baseline, *(section.get(key) or ()))))

    return {
        "blocked_command_patterns": extend("blocked_command_patterns", DEFAULT_BLOCKED_COMMAND_PATTERNS),
        "stripped_env_vars": extend("stripped_env_vars", STRIPPED_ENV_VARS),
        "protected_paths": extend("protected_paths", DEFAULT_PROTECTED_PATHS),
        "max_changed_files": min(
            DEFAULT_MAX_CHANGED_FILES, int(section.get("max_changed_files", DEFAULT_MAX_CHANGED_FILES))
        ),
        "max_diff_lines": min(DEFAULT_MAX_DIFF_LINES, int(section.get("max_diff_lines", DEFAULT_MAX_DIFF_LINES))),
    }


def _extract_exit_status(exit_info: object) -> str:
    """Read exit_status from DefaultAgent.run() mapping (v3.1.0 returns extra directly)."""
    if not isinstance(exit_info, Mapping):
        return "unknown"
    direct = exit_info.get("exit_status")
    if isinstance(direct, str) and direct.strip():
        return direct.strip()
    nested = exit_info.get("extra")
    if isinstance(nested, Mapping):
        nested_status = nested.get("exit_status")
        if isinstance(nested_status, str) and nested_status.strip():
            return nested_status.strip()
    return "unknown"


def _run_bash(
    command: str,
    cwd: str,
    env: dict[str, str],
    timeout: int,
) -> subprocess.CompletedProcess[str]:
    """Run an agent command explicitly under Bash and kill its process group on timeout."""
    bash_executable = shutil.which("bash") or "/bin/bash"
    process = subprocess.Popen(
        [bash_executable, "-c", command],
        text=True,
        cwd=cwd,
        env=env,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=os.name == "posix",
    )
    try:
        stdout, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
        stdout, _ = process.communicate()
        raise subprocess.TimeoutExpired(command, timeout, output=stdout) from None
    return subprocess.CompletedProcess(command, process.returncode, stdout=stdout)


def run_agent(
    *,
    config_path: Path,
    endpoint: str,
    model_alias: str,
    max_steps: int,
    repo_name: str,
    cwd: Path,
    task: str,
    receipt_out: Path | None = None,
    submission_check: Callable[[], bool] | None = None,
) -> dict[str, object]:
    """Execute bounded mini-swe-agent against a verified local loopback llama-server.

    A trusted caller may require its output contract before submission. Rejected
    submissions continue within this invocation's original step budget. This
    predicate does not replace independent result verification or authorization.
    """
    safe_endpoint = validate_loopback_endpoint(endpoint)
    if max_steps < 1 or max_steps > 50:
        raise ValueError(f"max_steps out of allowed bounds (1..50): {max_steps}")
    if submission_check is not None and not callable(submission_check):
        raise ValueError("submission_check must be callable")

    config = _load_yaml_config(config_path)
    guardrails = _extract_guardrails(config)
    agent_cfg = dict(config.get("agent") or {})
    model_cfg = dict(config.get("model") or {})
    env_cfg = dict(config.get("environment") or {})

    # Lazy import keeps policy-gate stdlib/policy isolation clean.
    local_mod = importlib.import_module("minisweagent.environments.local")
    model_mod = importlib.import_module("minisweagent.models.litellm_textbased_model")
    default_agent_mod = importlib.import_module("minisweagent.agents.default")
    exceptions_mod = importlib.import_module("minisweagent.exceptions")

    base_env_cls = local_mod.LocalEnvironment
    blocked_patterns = guardrails["blocked_command_patterns"]
    stripped_keys = guardrails["stripped_env_vars"]
    extra_env = dict(env_cfg.get("env") or {})
    cwd_str = str(cwd.resolve())
    guardrail_blocks: list[dict[str, str]] = []
    submission_rejection_count = 0
    submission_check_passed = False
    # A command attempt can fail before a process starts. These bounded counters
    # describe observed results without claiming native execution or retaining output.
    action_diagnostics = {"attempted": 0, "command_attempted": 0, "unsuccessful_result": 0, "timed_out": 0}

    class GuardedLocalEnvironment(base_env_cls):  # type: ignore[misc,valid-type]
        def _check_finished(self, output: dict[str, Any]) -> None:
            nonlocal submission_rejection_count, submission_check_passed
            try:
                super()._check_finished(output)
            except exceptions_mod.Submitted:
                if submission_check is None:
                    raise
                try:
                    accepted = submission_check() is True
                except Exception:  # The trusted output validator fails closed.
                    accepted = False
                if accepted:
                    submission_check_passed = True
                    raise
                submission_rejection_count += 1
                # An ordinary observation lets the existing agent continue. It
                # neither resets n_calls nor records a command-guardrail breach.
                output.clear()
                output.update(
                    output="Task output contract is not satisfied. Create or correct the required "
                    "result file, then submit again within the remaining steps.\n",
                    returncode=1,
                    exception_info="submission_contract_unsatisfied",
                )

        def execute(
            self, action: dict[str, Any], cwd: str = "", *, timeout: int | None = None
        ) -> dict[str, Any]:
            action_diagnostics["attempted"] += 1
            command = str(action.get("command", ""))
            # Defense-in-depth if a consumer config still outputs the bare submission token.
            if command.strip() == "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT":
                output = {
                    "output": "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\n",
                    "returncode": 0,
                    "exception_info": "",
                }
                self._check_finished(output)
                return output
            allowed, reason = check_command_allowed(command, blocked_patterns)
            if not allowed:
                guardrail_blocks.append({"reason": reason, "command": command[:240]})
                return {
                    "output": f"BLOCKED by local-agentic-maintenance guardrail: {reason}\n",
                    "returncode": 126,
                    "exception_info": reason,
                }
            target_cwd = cwd or self.config.cwd or os.getcwd()
            sanitized_env = build_sanitized_env(
                os.environ,
                extra_env | dict(self.config.env),
                stripped_keys=stripped_keys,
            )
            action_diagnostics["command_attempted"] += 1
            try:
                result = _run_bash(
                    command,
                    target_cwd,
                    sanitized_env,
                    timeout or self.config.timeout,
                )
                output = {
                    "output": result.stdout,
                    "returncode": result.returncode,
                    "exception_info": "",
                }
            except Exception as exc:  # noqa: BLE001
                if isinstance(exc, subprocess.TimeoutExpired):
                    action_diagnostics["timed_out"] += 1
                raw_output = getattr(exc, "output", None)
                text_output = (
                    raw_output.decode("utf-8", errors="replace")
                    if isinstance(raw_output, bytes)
                    else (raw_output or "")
                )
                output = {
                    "output": text_output,
                    "returncode": -1,
                    "exception_info": f"Command execution failed: {exc}",
                    "extra": {"exception_type": type(exc).__name__, "exception": str(exc)},
                }
            if output["returncode"] != 0:
                action_diagnostics["unsuccessful_result"] += 1
            self._check_finished(output)
            return output

        def get_template_vars(self, **kwargs: Any) -> dict[str, Any]:
            return {
                "cwd": self.config.cwd or cwd_str,
                "repo_name": repo_name,
                "max_steps": max_steps,
                **kwargs,
            }

    model_kwargs = dict(model_cfg.get("model_kwargs") or {})
    model_kwargs["api_base"] = safe_endpoint
    model_kwargs["api_key"] = "local-only-no-cloud"
    model_cfg["model_kwargs"] = model_kwargs
    model_cfg["model_name"] = f"openai/{model_alias}"
    model_cfg["cost_tracking"] = "ignore_errors"
    model_cfg.pop("model_class", None)

    agent_cfg["step_limit"] = max_steps
    agent_cfg["cost_limit"] = 0.0
    agent_cfg.pop("agent_class", None)
    agent_cfg.pop("mode", None)
    agent_cfg.pop("confirm_exit", None)

    env_timeout = int(env_cfg.get("timeout", 60))
    model = model_mod.LitellmTextbasedModel(**model_cfg)
    env = GuardedLocalEnvironment(cwd=cwd_str, env=extra_env, timeout=env_timeout)
    agent = default_agent_mod.DefaultAgent(model, env, **agent_cfg)

    try:
        exit_info = agent.run(
            task,
            max_steps=max_steps,
            repo_name=repo_name,
            cwd=cwd_str,
        )
    except Exception:
        if receipt_out is not None:
            try:
                # Never let an earlier successful receipt describe this failure.
                receipt_out.unlink(missing_ok=True)
                steps_used = getattr(agent, "n_calls", None)
                if (
                    type(max_steps) is int
                    and type(steps_used) is int and 0 <= steps_used <= max_steps
                    and len(guardrail_blocks) <= 50 and submission_rejection_count <= 50
                ):
                    # The existing schema has no exception status or unknown-count
                    # value. Retain only known compatible counts, without command,
                    # model, endpoint, exception or report content.
                    failure_receipt: dict[str, object] = {
                        "schema_version": 1,
                        "status": "unknown",
                        "completed_cleanly": False,
                        "max_steps": max_steps,
                        "steps_used": steps_used,
                        "guardrail_block_count": len(guardrail_blocks),
                        "submission_check_enabled": submission_check is not None,
                        "submission_check_passed": submission_check_passed,
                        "submission_rejection_count": submission_rejection_count,
                    }
                    if action_diagnostics["attempted"] <= steps_used:
                        failure_receipt["action_diagnostics"] = action_diagnostics
                    receipt_out.parent.mkdir(parents=True, exist_ok=True)
                    receipt_out.write_text(
                        json.dumps(failure_receipt, indent=2) + "\n", encoding="utf-8"
                    )
            except Exception:
                # Observation failure must not replace the original agent failure.
                pass
        raise
    status = _extract_exit_status(exit_info)
    receipt: dict[str, object] = {
        "schema_version": 1,
        "status": status,
        "completed_cleanly": status == "Submitted",
        "model_alias": model_alias,
        "endpoint": safe_endpoint,
        "max_steps": max_steps,
        "steps_used": int(getattr(agent, "n_calls", 0)),
        "guardrail_block_count": len(guardrail_blocks),
        "guardrail_blocks": guardrail_blocks,
        "submission_check_enabled": submission_check is not None,
        "submission_check_passed": submission_check_passed,
        "submission_rejection_count": submission_rejection_count,
        "action_diagnostics": action_diagnostics,
    }
    if receipt_out is not None:
        receipt_out.parent.mkdir(parents=True, exist_ok=True)
        receipt_out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


def write_github_output(path: Path, values: Mapping[str, object]) -> None:
    """Write single- and multi-line key/value pairs safely to GITHUB_OUTPUT."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        for key, raw_value in values.items():
            if isinstance(raw_value, bool):
                value = "true" if raw_value else "false"
            elif raw_value is None:
                value = ""
            else:
                value = str(raw_value)
            if "\n" in value or "\r" in value:
                delimiter = f"EOF_{secrets.token_hex(8)}"
                while delimiter in value:
                    delimiter = f"EOF_{secrets.token_hex(8)}"
                handle.write(f"{key}<<{delimiter}\n{value}\n{delimiter}\n")
            else:
                handle.write(f"{key}={value}\n")


def _parse_bool(raw: str | None) -> bool:
    return (raw or "").strip().lower() in {"1", "true", "yes"}


def _days_since_iso(iso_timestamp: str | None) -> int | None:
    if not iso_timestamp or not iso_timestamp.strip():
        return None
    normalized = iso_timestamp.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    delta = datetime.now(UTC) - dt
    return max(0, delta.days)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    route = sub.add_parser("route", help="Route GitHub event to accurate (9B) or fast (4B) MTP tier")
    route.add_argument("--event-name", default=os.environ.get("ROUTE_EVENT_NAME", ""))
    route.add_argument("--repository", default=os.environ.get("ROUTE_REPOSITORY", ""))
    route.add_argument("--actor", default=os.environ.get("ROUTE_ACTOR", ""))
    route.add_argument("--sender-type", default=os.environ.get("ROUTE_SENDER_TYPE", ""))
    route.add_argument("--default-branch", default=os.environ.get("ROUTE_DEFAULT_BRANCH", "main"))
    route.add_argument("--head-repo", default=os.environ.get("ROUTE_HEAD_REPO", ""))
    route.add_argument("--head-ref", default=os.environ.get("ROUTE_HEAD_REF", ""))
    route.add_argument("--base-ref", default=os.environ.get("ROUTE_BASE_REF", ""))
    route.add_argument("--comment-body", default=os.environ.get("ROUTE_COMMENT_BODY", ""))
    route.add_argument("--author-association", default=os.environ.get("ROUTE_AUTHOR_ASSOCIATION", ""))
    route.add_argument("--task-type", default=os.environ.get("ROUTE_TASK_TYPE", "auto"))
    route.add_argument("--task-prompt", default=os.environ.get("ROUTE_TASK_PROMPT", ""))
    route.add_argument("--runner-os", default=os.environ.get("ROUTE_RUNNER_OS", "ubuntu-latest"))
    route.add_argument("--inactivity-days", type=int, default=int(os.environ.get("ROUTE_INACTIVITY_DAYS", "90") or "90"))
    route.add_argument("--last-pushed-at", default=os.environ.get("ROUTE_LAST_PUSHED_AT", ""))
    route.add_argument("--repo-archived", default=os.environ.get("ROUTE_REPO_ARCHIVED", "false"))
    route.add_argument("--has-open-maintenance-pr", default=os.environ.get("ROUTE_HAS_OPEN_MAINTENANCE_PR", "false"))
    route.add_argument("--open-maintenance-pr-url", default=os.environ.get("ROUTE_OPEN_MAINTENANCE_PR_URL", ""))
    route.add_argument("--open-maintenance-branch", default=os.environ.get("ROUTE_OPEN_MAINTENANCE_BRANCH", ""))
    route.add_argument("--dry-run", default=os.environ.get("ROUTE_DRY_RUN", "false"))
    route.add_argument("--run-id", default=os.environ.get("ROUTE_RUN_ID", "manual"))
    route.add_argument("--issue-number", default=os.environ.get("ROUTE_ISSUE_NUMBER", ""))
    route.add_argument("--issue-title", default=os.environ.get("ROUTE_ISSUE_TITLE", ""))
    route.add_argument("--auto-enabled", default=os.environ.get("ROUTE_AUTO_ENABLED", "true"))
    route.add_argument("--github-output", type=Path, default=None)

    run_cmd = sub.add_parser("run", help="Run bounded mini-swe-agent against local llama-server")
    run_cmd.add_argument("--config", type=Path, required=True)
    run_cmd.add_argument("--endpoint", default=DEFAULT_LOOPBACK_ENDPOINT)
    run_cmd.add_argument("--model-alias", required=True)
    run_cmd.add_argument("--max-steps", type=int, required=True)
    run_cmd.add_argument("--repo-name", required=True)
    run_cmd.add_argument("--cwd", type=Path, default=Path("."))
    run_cmd.add_argument("--task-file", type=Path, required=True)
    run_cmd.add_argument("--receipt-out", type=Path, default=None)

    check = sub.add_parser("check-diff", help="Validate candidate working-tree diff and emit patch")
    check.add_argument("--repo-dir", type=Path, default=Path("."))
    check.add_argument("--config", type=Path, default=None)
    check.add_argument("--patch-out", type=Path, default=None)
    check.add_argument("--json-out", type=Path, default=None)

    output = sub.add_parser("check-output", help="Validate an offline typed semantic outcome")
    output.add_argument("--proposal", required=True)
    output.add_argument("--binding", required=True)
    output.add_argument("--repo-dir", required=True)
    output.add_argument("--verification")

    native = sub.add_parser("triage-native", help="Prepare or evaluate a bound native saved decision")
    native.add_argument("stage", choices=("prepare", "evaluate"))
    native.add_argument("--snapshot", required=True)
    native.add_argument("--identity", required=True)
    native.add_argument("--fresh-snapshot")
    native.add_argument("--saved-response")

    assets = sub.add_parser("reranker-assets", help="Inspect the pinned reranker manifest and local bytes")
    assets.add_argument("--asset-dir")
    assets.add_argument("--metadata-only", action="store_true")

    rerank = sub.add_parser("triage-rerank", help="Prepare or evaluate saved duplicate-relevance scores")
    rerank.add_argument("stage", choices=("prepare", "evaluate"))
    rerank.add_argument("--snapshot", required=True)
    rerank.add_argument("--fresh-snapshot", required=True)
    rerank.add_argument("--decision-response", required=True)
    backend = rerank.add_mutually_exclusive_group()
    backend.add_argument("--decision-model")
    backend.add_argument("--native-identity")
    rerank.add_argument("--rerank-response")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "check-output":
        from local_semantic_output import main as output_main

        arguments = ["--proposal", args.proposal, "--binding", args.binding,
                     "--repo-dir", args.repo_dir]
        if args.verification is not None:
            arguments.extend(["--verification", args.verification])
        return output_main(arguments)

    if args.command == "triage-rerank":
        from issue_triage_rerank import main as rerank_main

        if (args.stage == "evaluate") != (args.rerank_response is not None):
            parser.error("--rerank-response is required only for triage-rerank evaluate")
        arguments = [args.stage, "--snapshot", args.snapshot,
                     "--fresh-snapshot", args.fresh_snapshot,
                     "--decision-response", args.decision_response]
        if args.decision_model is not None:
            arguments.extend(["--decision-model", args.decision_model])
        if args.native_identity is not None:
            arguments.extend(["--native-identity", args.native_identity])
        if args.rerank_response is not None:
            arguments.extend(["--rerank-response", args.rerank_response])
        return rerank_main(arguments)

    if args.command == "triage-native":
        from issue_triage_native import main as native_main

        arguments = [args.stage, "--snapshot", args.snapshot, "--identity", args.identity]
        if args.fresh_snapshot is not None:
            arguments.extend(["--fresh-snapshot", args.fresh_snapshot])
        if args.saved_response is not None:
            arguments.extend(["--saved-response", args.saved_response])
        return native_main(arguments)

    if args.command == "reranker-assets":
        from issue_reranker_assets import main as assets_main

        arguments = []
        if args.asset_dir is not None:
            arguments.extend(["--asset-dir", args.asset_dir])
        if args.metadata_only:
            arguments.append("--metadata-only")
        return assets_main(arguments)

    if args.command == "route":
        days_since_push = _days_since_iso(args.last_pushed_at)
        result = route_model_tier(
            event_name=args.event_name,
            repository=args.repository,
            actor=args.actor,
            sender_type=args.sender_type,
            default_branch=args.default_branch,
            head_repo=args.head_repo,
            head_ref=args.head_ref,
            base_ref=args.base_ref,
            comment_body=args.comment_body,
            author_association=args.author_association,
            task_type=args.task_type,
            task_prompt=args.task_prompt,
            runner_os=args.runner_os,
            inactivity_days=args.inactivity_days,
            days_since_last_push=days_since_push,
            repo_archived=_parse_bool(args.repo_archived),
            has_open_maintenance_pr=_parse_bool(args.has_open_maintenance_pr),
            open_maintenance_pr_url=args.open_maintenance_pr_url,
            open_maintenance_branch=args.open_maintenance_branch,
            dry_run=_parse_bool(args.dry_run),
            run_id=args.run_id,
            issue_number=args.issue_number,
            issue_title=args.issue_title,
            auto_enabled=_parse_bool(args.auto_enabled),
        )
        if result.get("skip_reason") == "open_maintenance_pr_exists":
            existing_url = str(result.get("open_maintenance_pr_url", "")).strip()
            existing_branch = str(result.get("open_maintenance_branch", "")).strip()
            detail = existing_url or existing_branch or "an open agent/maintenance-* PR"
            print(f"::notice::Holding maintenance request; existing candidate open: {detail}")
        if args.github_output is not None:
            write_github_output(args.github_output, result)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0

    if args.command == "run":
        task = args.task_file.read_text(encoding="utf-8")
        receipt = run_agent(
            config_path=args.config,
            endpoint=args.endpoint,
            model_alias=args.model_alias,
            max_steps=args.max_steps,
            repo_name=args.repo_name,
            cwd=args.cwd,
            task=task,
            receipt_out=args.receipt_out,
        )
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return 0 if receipt["completed_cleanly"] is True else 1

    if args.command == "check-diff":
        if args.config is not None and args.config.is_file():
            guardrails = _extract_guardrails(_load_yaml_config(args.config))
            result = validate_candidate_diff(
                args.repo_dir,
                protected_paths=guardrails["protected_paths"],
                max_changed_files=guardrails["max_changed_files"],
                max_diff_lines=guardrails["max_diff_lines"],
                patch_out=args.patch_out,
            )
        else:
            result = validate_candidate_diff(args.repo_dir, patch_out=args.patch_out)
        if args.json_out is not None:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result["valid"] else 1

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
