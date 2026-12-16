#!/usr/bin/env python3
"""Deterministic stale branch audit and gated sweeper.

Pure stdlib Python tool supporting offline fixture evaluation (--fixture-json)
and live GitHub REST API mode (--repo).

Classification categories for non-default branches:
- keep_protected: branch is protected or in the explicit allowlist.
- keep_active_pr: branch is the head or base of an open pull request.
- keep_recent: branch last commit age is strictly below max_age_days.
- prune_merged_or_ephemeral: unprotected, non-allowlisted, no active PR,
  age >= max_age_days, and either merged into default_branch
  (compare status identical/behind with ahead_by == 0) or matching an
  ephemeral prefix (automation/conflict-canary/).
- review_stale_unmerged: stale branch with unmerged commits or unknown
  merge/timestamp state; never deleted by default --prune unless
  --include-unmerged is explicitly passed and timestamp age is confirmed.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import socket
import sys
from typing import Any, Mapping, Sequence
import urllib.error
import urllib.parse
import urllib.request

SCHEMA_VERSION = "1.0"
DEFAULT_MAX_AGE_DAYS = 30
DEFAULT_ALLOWLIST: frozenset[str] = frozenset(
    {
        "main",
        "automation/merge-conflicts-state",
    }
)
DEFAULT_EPHEMERAL_PREFIXES: tuple[str, ...] = (
    "automation/conflict-canary/",
)
MERGED_COMPARE_STATUSES: frozenset[str] = frozenset({"identical", "behind"})
CLASSIFICATIONS: tuple[str, ...] = (
    "keep_protected",
    "keep_active_pr",
    "keep_recent",
    "prune_merged_or_ephemeral",
    "review_stale_unmerged",
)

_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_NEXT_LINK_RE = re.compile(r'<([^>]+)>;\s*rel="next"')
_HTTP_TIMEOUT_S = 30


@dataclass(frozen=True)
class BranchInput:
    name: str
    sha: str
    protected: bool
    committed_at: str | None = None
    compare_status: str | None = None
    ahead_by: int | None = None
    behind_by: int | None = None


@dataclass(frozen=True)
class OpenPRInput:
    number: int
    head_ref: str
    base_ref: str
    same_repo: bool = True


@dataclass(frozen=True)
class BranchAuditRecord:
    name: str
    sha: str
    protected: bool
    allowlisted: bool
    ephemeral: bool
    active_pr_numbers: tuple[int, ...]
    committed_at: str | None
    age_days: float | None
    compare_status: str | None
    ahead_by: int | None
    behind_by: int | None
    classification: str
    reason: str
    eligible_default_prune: bool
    eligible_unmerged_prune: bool

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["active_pr_numbers"] = list(self.active_pr_numbers)
        return payload


def validate_repo_slug(repo: str) -> str:
    if not isinstance(repo, str) or not _REPO_RE.fullmatch(repo):
        raise ValueError(f"Invalid repository slug (expected owner/name): {repo!r}")
    owner, name = repo.split("/", 1)
    if owner in {".", ".."} or name in {".", ".."}:
        raise ValueError(f"Invalid repository slug: {repo!r}")
    return repo


def parse_max_age_days(raw: str | int) -> int:
    if isinstance(raw, bool):
        raise ValueError("max_age_days must be a non-negative integer, not bool")
    if isinstance(raw, int):
        value = raw
    elif isinstance(raw, str) and re.fullmatch(r"\d+", raw.strip()):
        value = int(raw.strip())
    else:
        raise ValueError(f"max_age_days must be a non-negative integer, got {raw!r}")
    if value < 0 or value > 36500:
        raise ValueError(f"max_age_days out of supported bounds [0, 36500]: {value}")
    return value


def parse_iso8601_utc(value: str | None) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def is_ephemeral_branch(
    branch_name: str,
    ephemeral_prefixes: Sequence[str] = DEFAULT_EPHEMERAL_PREFIXES,
) -> bool:
    return any(branch_name.startswith(prefix) for prefix in ephemeral_prefixes)


def is_merged_into_default(compare_status: str | None, ahead_by: int | None) -> bool:
    if compare_status not in MERGED_COMPARE_STATUSES:
        return False
    if ahead_by is not None and ahead_by > 0:
        return False
    return True


def build_active_pr_map(open_prs: Sequence[OpenPRInput]) -> dict[str, tuple[int, ...]]:
    refs: dict[str, set[int]] = {}
    for pr in open_prs:
        if pr.base_ref:
            refs.setdefault(pr.base_ref, set()).add(pr.number)
        if pr.same_repo and pr.head_ref:
            refs.setdefault(pr.head_ref, set()).add(pr.number)
    return {ref: tuple(sorted(nums)) for ref, nums in refs.items()}


def classify_branch(
    branch: BranchInput,
    *,
    default_branch: str,
    now: datetime,
    max_age_days: int,
    active_pr_map: Mapping[str, Sequence[int]],
    allowlist: frozenset[str] = DEFAULT_ALLOWLIST,
    ephemeral_prefixes: Sequence[str] = DEFAULT_EPHEMERAL_PREFIXES,
) -> BranchAuditRecord:
    effective_allowlist = allowlist | {default_branch}
    allowlisted = branch.name in effective_allowlist
    ephemeral = is_ephemeral_branch(branch.name, ephemeral_prefixes)
    pr_numbers = tuple(sorted(active_pr_map.get(branch.name, ())))

    committed_dt = parse_iso8601_utc(branch.committed_at)
    age_days: float | None = None
    if committed_dt is not None:
        age_days = round((now - committed_dt).total_seconds() / 86400.0, 2)

    if branch.protected or allowlisted:
        reasons: list[str] = []
        if branch.protected:
            reasons.append("protected branch")
        if allowlisted:
            reasons.append("explicitly allowlisted")
        return BranchAuditRecord(
            name=branch.name,
            sha=branch.sha,
            protected=branch.protected,
            allowlisted=allowlisted,
            ephemeral=ephemeral,
            active_pr_numbers=pr_numbers,
            committed_at=branch.committed_at,
            age_days=age_days,
            compare_status=branch.compare_status,
            ahead_by=branch.ahead_by,
            behind_by=branch.behind_by,
            classification="keep_protected",
            reason="; ".join(reasons),
            eligible_default_prune=False,
            eligible_unmerged_prune=False,
        )

    if pr_numbers:
        pr_label = ", ".join(f"#{n}" for n in pr_numbers)
        return BranchAuditRecord(
            name=branch.name,
            sha=branch.sha,
            protected=branch.protected,
            allowlisted=False,
            ephemeral=ephemeral,
            active_pr_numbers=pr_numbers,
            committed_at=branch.committed_at,
            age_days=age_days,
            compare_status=branch.compare_status,
            ahead_by=branch.ahead_by,
            behind_by=branch.behind_by,
            classification="keep_active_pr",
            reason=f"referenced by open PR {pr_label}",
            eligible_default_prune=False,
            eligible_unmerged_prune=False,
        )

    if age_days is None:
        return BranchAuditRecord(
            name=branch.name,
            sha=branch.sha,
            protected=branch.protected,
            allowlisted=False,
            ephemeral=ephemeral,
            active_pr_numbers=(),
            committed_at=branch.committed_at,
            age_days=None,
            compare_status=branch.compare_status,
            ahead_by=branch.ahead_by,
            behind_by=branch.behind_by,
            classification="review_stale_unmerged",
            reason="missing or unparseable commit timestamp (fail-closed)",
            eligible_default_prune=False,
            eligible_unmerged_prune=False,
        )

    if age_days < max_age_days:
        return BranchAuditRecord(
            name=branch.name,
            sha=branch.sha,
            protected=branch.protected,
            allowlisted=False,
            ephemeral=ephemeral,
            active_pr_numbers=(),
            committed_at=branch.committed_at,
            age_days=age_days,
            compare_status=branch.compare_status,
            ahead_by=branch.ahead_by,
            behind_by=branch.behind_by,
            classification="keep_recent",
            reason=f"age {age_days:.2f}d < threshold {max_age_days}d",
            eligible_default_prune=False,
            eligible_unmerged_prune=False,
        )

    merged = is_merged_into_default(branch.compare_status, branch.ahead_by)
    if merged or ephemeral:
        if merged and ephemeral:
            reason = (
                f"ephemeral and merged ({branch.compare_status}) with "
                f"age {age_days:.2f}d >= {max_age_days}d"
            )
        elif merged:
            reason = (
                f"merged into {default_branch} ({branch.compare_status}) with "
                f"age {age_days:.2f}d >= {max_age_days}d"
            )
        else:
            reason = f"ephemeral prefix with age {age_days:.2f}d >= {max_age_days}d"
        return BranchAuditRecord(
            name=branch.name,
            sha=branch.sha,
            protected=branch.protected,
            allowlisted=False,
            ephemeral=ephemeral,
            active_pr_numbers=(),
            committed_at=branch.committed_at,
            age_days=age_days,
            compare_status=branch.compare_status,
            ahead_by=branch.ahead_by,
            behind_by=branch.behind_by,
            classification="prune_merged_or_ephemeral",
            reason=reason,
            eligible_default_prune=True,
            eligible_unmerged_prune=True,
        )

    status_desc = branch.compare_status or "unknown"
    ahead_desc = f", ahead_by={branch.ahead_by}" if branch.ahead_by is not None else ""
    return BranchAuditRecord(
        name=branch.name,
        sha=branch.sha,
        protected=branch.protected,
        allowlisted=False,
        ephemeral=False,
        active_pr_numbers=(),
        committed_at=branch.committed_at,
        age_days=age_days,
        compare_status=branch.compare_status,
        ahead_by=branch.ahead_by,
        behind_by=branch.behind_by,
        classification="review_stale_unmerged",
        reason=(
            f"stale unmerged branch (status={status_desc}{ahead_desc}, "
            f"age {age_days:.2f}d >= {max_age_days}d)"
        ),
        eligible_default_prune=False,
        eligible_unmerged_prune=True,
    )


def can_delete_record(
    record: BranchAuditRecord,
    *,
    default_branch: str,
    max_age_days: int,
    allowlist: frozenset[str],
    active_pr_map: Mapping[str, Sequence[int]],
    include_unmerged: bool,
) -> bool:
    """Defense-in-depth invariant check executed immediately before any deletion."""
    if record.name == default_branch:
        return False
    if record.protected or record.allowlisted or record.name in allowlist:
        return False
    if record.active_pr_numbers or record.name in active_pr_map:
        return False
    if record.age_days is None or record.age_days < max_age_days:
        return False
    if record.classification == "prune_merged_or_ephemeral":
        return record.eligible_default_prune
    if include_unmerged and record.classification == "review_stale_unmerged":
        return record.eligible_unmerged_prune
    return False


def audit_branches(
    *,
    repository: str,
    default_branch: str,
    branches: Sequence[BranchInput],
    open_prs: Sequence[OpenPRInput],
    now: datetime,
    max_age_days: int = DEFAULT_MAX_AGE_DAYS,
    allowlist: frozenset[str] = DEFAULT_ALLOWLIST,
    ephemeral_prefixes: Sequence[str] = DEFAULT_EPHEMERAL_PREFIXES,
    include_unmerged: bool = False,
) -> tuple[list[BranchAuditRecord], list[BranchAuditRecord]]:
    """Classify all non-default branches and return (records, prune_candidates)."""
    active_pr_map = build_active_pr_map(open_prs)
    effective_allowlist = allowlist | {default_branch}
    records: list[BranchAuditRecord] = []
    for branch in sorted(branches, key=lambda b: b.name):
        if branch.name == default_branch:
            continue
        records.append(
            classify_branch(
                branch,
                default_branch=default_branch,
                now=now,
                max_age_days=max_age_days,
                active_pr_map=active_pr_map,
                allowlist=effective_allowlist,
                ephemeral_prefixes=ephemeral_prefixes,
            )
        )
    prune_candidates = [
        rec
        for rec in records
        if can_delete_record(
            rec,
            default_branch=default_branch,
            max_age_days=max_age_days,
            allowlist=effective_allowlist,
            active_pr_map=active_pr_map,
            include_unmerged=include_unmerged,
        )
    ]
    return records, prune_candidates


def _escape_md(text: str) -> str:
    cleaned = re.sub(r"[\r\n\t]+", " ", text)
    return cleaned.replace("|", "\\|").replace("`", "\\`")


def render_markdown(report: Mapping[str, Any]) -> str:
    counts = report["counts"]
    lines = [
        f"# Stale Branch Audit: `{report['repository']}`",
        "",
        f"- **Evaluated at (UTC):** `{report['evaluated_at']}`",
        f"- **Default branch:** `{report['default_branch']}`",
        f"- **Max age threshold:** `{report['max_age_days']}` days",
        f"- **Mode:** `{report['mode']}` (dry_run=`{report['dry_run']}`, include_unmerged=`{report['include_unmerged']}`)",
        f"- **Non-default branches audited:** `{counts['total_non_default']}`",
        "",
        "## Classification Summary",
        "",
        "| Classification | Count |",
        "| --- | ---: |",
    ]
    for category in CLASSIFICATIONS:
        lines.append(f"| `{category}` | {counts[category]} |")

    lines.extend(
        [
            "",
            f"## Prune Candidates ({len(report['prune_candidates'])})",
            "",
        ]
    )
    if report["prune_candidates"]:
        lines.append("| Branch | Classification | Age (days) | Compare | Reason |")
        lines.append("| --- | --- | ---: | --- | --- |")
        for rec in report["prune_candidates"]:
            age = "unknown" if rec["age_days"] is None else f"{rec['age_days']:.1f}"
            cmp_status = rec["compare_status"] or "n/a"
            lines.append(
                f"| `{_escape_md(rec['name'])}` | `{rec['classification']}` | "
                f"{age} | `{_escape_md(cmp_status)}` | {_escape_md(rec['reason'])} |"
            )
    else:
        lines.append("No branches eligible for pruning under current criteria.")

    review_records = [
        rec for rec in report["branches"] if rec["classification"] == "review_stale_unmerged"
    ]
    lines.extend(
        [
            "",
            f"## Stale Unmerged Branches Requiring Review ({len(review_records)})",
            "",
        ]
    )
    if review_records:
        lines.append("| Branch | Age (days) | Compare | Ahead | Reason |")
        lines.append("| --- | ---: | --- | ---: | --- |")
        for rec in review_records:
            age = "unknown" if rec["age_days"] is None else f"{rec['age_days']:.1f}"
            ahead = "n/a" if rec["ahead_by"] is None else str(rec["ahead_by"])
            cmp_status = rec["compare_status"] or "unknown"
            lines.append(
                f"| `{_escape_md(rec['name'])}` | {age} | `{_escape_md(cmp_status)}` | "
                f"{ahead} | {_escape_md(rec['reason'])} |"
            )
    else:
        lines.append("None.")

    if report["pruned"]:
        lines.extend(["", f"## Pruned Branches ({len(report['pruned'])})", ""])
        for item in report["pruned"]:
            lines.append(f"- `{_escape_md(item['name'])}` ({item['status']})")

    skipped_reval = report.get("skipped_on_revalidation") or []
    if skipped_reval:
        lines.extend(["", f"## Skipped on Revalidation ({len(skipped_reval)})", ""])
        lines.append("| Branch | Reason | Expected SHA | Observed SHA | Detail |")
        lines.append("| --- | --- | --- | --- | --- |")
        for item in skipped_reval:
            exp_sha = str(item.get("expected_sha") or "n/a")[:12]
            obs_sha = str(item.get("observed_sha") or "n/a")[:12]
            lines.append(
                f"| `{_escape_md(str(item.get('name', '')))}` | "
                f"`{_escape_md(str(item.get('reason', '')))}` | "
                f"`{_escape_md(exp_sha)}` | `{_escape_md(obs_sha)}` | "
                f"{_escape_md(str(item.get('detail', '')))} |"
            )

    if report["errors"]:
        lines.extend(["", f"## Errors ({len(report['errors'])})", ""])
        for err in report["errors"]:
            lines.append(
                f"- `{_escape_md(str(err.get('branch', '')))}`: {_escape_md(str(err.get('error', '')))}"
            )

    lines.append("")
    return "\n".join(lines)


class GitHubBranchClient:
    """Minimal stdlib GitHub REST client; never logs or prints credentials."""

    def __init__(self, repo: str, token: str | None = None, api_base: str = "https://api.github.com") -> None:
        self.repo = validate_repo_slug(repo)
        self._token = token
        self.api_base = api_base.rstrip("/")

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "repository-standards-stale-branch-audit",
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return headers

    def _request_json(self, url: str, method: str = "GET") -> tuple[Any, dict[str, str]]:
        req = urllib.request.Request(url, headers=self._headers(), method=method)
        with urllib.request.urlopen(req, timeout=_HTTP_TIMEOUT_S) as resp:
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            raw = resp.read()
            if not raw:
                return None, resp_headers
            return json.loads(raw.decode("utf-8")), resp_headers

    def _get_paginated(self, path: str) -> list[dict[str, Any]]:
        url: str | None = f"{self.api_base}{path}"
        items: list[dict[str, Any]] = []
        while url:
            data, headers = self._request_json(url)
            if not isinstance(data, list):
                raise RuntimeError(f"Expected JSON list from GitHub API path {path}")
            items.extend(item for item in data if isinstance(item, dict))
            link = headers.get("link", "")
            match = _NEXT_LINK_RE.search(link)
            url = match.group(1) if match else None
        return items

    def get_default_branch(self) -> str:
        data, _ = self._request_json(f"{self.api_base}/repos/{self.repo}")
        default_branch = data.get("default_branch") if isinstance(data, dict) else None
        if not isinstance(default_branch, str) or not default_branch:
            raise RuntimeError(f"Unable to determine default_branch for {self.repo}")
        return default_branch

    def list_branches(self) -> list[dict[str, Any]]:
        return self._get_paginated(f"/repos/{self.repo}/branches?per_page=100")

    def list_open_prs(self) -> list[OpenPRInput]:
        raw_prs = self._get_paginated(f"/repos/{self.repo}/pulls?state=open&per_page=100")
        prs: list[OpenPRInput] = []
        for item in raw_prs:
            number = item.get("number")
            head = item.get("head") or {}
            base = item.get("base") or {}
            head_ref = str(head.get("ref") or "")
            base_ref = str(base.get("ref") or "")
            head_repo = head.get("repo")
            head_full_name = head_repo.get("full_name") if isinstance(head_repo, dict) else None
            same_repo = head_full_name is None or head_full_name.lower() == self.repo.lower()
            if isinstance(number, int):
                prs.append(
                    OpenPRInput(
                        number=number,
                        head_ref=head_ref,
                        base_ref=base_ref,
                        same_repo=same_repo,
                    )
                )
        return prs

    def get_commit_timestamp(self, sha: str) -> str | None:
        if not sha:
            return None
        encoded_sha = urllib.parse.quote(sha, safe="")
        try:
            data, _ = self._request_json(f"{self.api_base}/repos/{self.repo}/commits/{encoded_sha}")
        except urllib.error.HTTPError:
            return None
        if not isinstance(data, dict):
            return None
        commit = data.get("commit")
        if not isinstance(commit, dict):
            return None
        committer = commit.get("committer") or {}
        author = commit.get("author") or {}
        date_str = committer.get("date") or author.get("date")
        return date_str if isinstance(date_str, str) else None

    def get_branch(self, branch_name: str) -> dict[str, Any] | None:
        encoded = urllib.parse.quote(branch_name, safe="")
        try:
            data, _ = self._request_json(f"{self.api_base}/repos/{self.repo}/branches/{encoded}")
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise
        if not isinstance(data, dict):
            raise RuntimeError(f"Unexpected payload for branch {branch_name!r}")
        return data

    def list_open_prs_for_branch(self, branch_name: str) -> list[OpenPRInput]:
        owner = self.repo.split("/", 1)[0]
        head_q = urllib.parse.quote(f"{owner}:{branch_name}", safe="")
        base_q = urllib.parse.quote(branch_name, safe="")
        head_raw = self._get_paginated(
            f"/repos/{self.repo}/pulls?state=open&head={head_q}&per_page=100"
        )
        base_raw = self._get_paginated(
            f"/repos/{self.repo}/pulls?state=open&base={base_q}&per_page=100"
        )
        by_number: dict[int, OpenPRInput] = {}
        for item in (*head_raw, *base_raw):
            number = item.get("number")
            if not isinstance(number, int):
                continue
            head = item.get("head") or {}
            base = item.get("base") or {}
            head_ref = str(head.get("ref") or "")
            base_ref = str(base.get("ref") or "")
            head_repo = head.get("repo")
            head_full_name = head_repo.get("full_name") if isinstance(head_repo, dict) else None
            same_repo = head_full_name is None or head_full_name.lower() == self.repo.lower()
            by_number[number] = OpenPRInput(
                number=number,
                head_ref=head_ref,
                base_ref=base_ref,
                same_repo=same_repo,
            )
        return [by_number[n] for n in sorted(by_number)]

    def compare_branch(
        self,
        default_branch: str,
        branch_name: str,
        *,
        raise_on_error: bool = False,
    ) -> tuple[str | None, int | None, int | None]:
        base_q = urllib.parse.quote(default_branch, safe="")
        head_q = urllib.parse.quote(branch_name, safe="")
        try:
            data, _ = self._request_json(
                f"{self.api_base}/repos/{self.repo}/compare/{base_q}...{head_q}"
            )
        except urllib.error.HTTPError:
            if raise_on_error:
                raise
            return None, None, None
        if not isinstance(data, dict):
            return None, None, None
        status = data.get("status") if isinstance(data.get("status"), str) else None
        ahead = data.get("ahead_by") if isinstance(data.get("ahead_by"), int) else None
        behind = data.get("behind_by") if isinstance(data.get("behind_by"), int) else None
        return status, ahead, behind

    def delete_branch(self, branch_name: str) -> None:
        ref_path = urllib.parse.quote(branch_name, safe="/")
        url = f"{self.api_base}/repos/{self.repo}/git/refs/heads/{ref_path}"
        self._request_json(url, method="DELETE")


def load_fixture(path: Path) -> tuple[str, str, datetime | None, list[BranchInput], list[OpenPRInput]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Fixture JSON root must be an object")
    repository = str(raw.get("repository", "edithatogo/repository-standards"))
    default_branch = str(raw.get("default_branch", "main"))
    fixture_now = parse_iso8601_utc(raw.get("now"))

    open_prs: list[OpenPRInput] = []
    for item in raw.get("open_prs", []):
        if not isinstance(item, dict):
            continue
        if "head" in item and isinstance(item["head"], dict):
            head_ref = str(item["head"].get("ref") or "")
            head_repo = item["head"].get("repo")
            head_full_name = head_repo.get("full_name") if isinstance(head_repo, dict) else None
            same_repo = head_full_name is None or head_full_name.lower() == repository.lower()
            base_ref = str((item.get("base") or {}).get("ref") or "")
        else:
            head_ref = str(item.get("head_ref") or "")
            base_ref = str(item.get("base_ref") or "")
            same_repo = bool(item.get("same_repo", True))
        open_prs.append(
            OpenPRInput(
                number=int(item["number"]),
                head_ref=head_ref,
                base_ref=base_ref,
                same_repo=same_repo,
            )
        )

    branches: list[BranchInput] = []
    for item in raw.get("branches", []):
        if not isinstance(item, dict):
            continue
        branches.append(
            BranchInput(
                name=str(item["name"]),
                sha=str(item.get("sha", "")),
                protected=bool(item.get("protected", False)),
                committed_at=item.get("committed_at"),
                compare_status=item.get("compare_status"),
                ahead_by=item.get("ahead_by"),
                behind_by=item.get("behind_by"),
            )
        )
    return repository, default_branch, fixture_now, branches, open_prs


def fetch_live_inputs(
    client: GitHubBranchClient,
    *,
    now: datetime,
    max_age_days: int,
    allowlist: frozenset[str],
    ephemeral_prefixes: Sequence[str],
) -> tuple[str, list[BranchInput], list[OpenPRInput]]:
    default_branch = client.get_default_branch()
    raw_branches = client.list_branches()
    open_prs = client.list_open_prs()
    active_pr_map = build_active_pr_map(open_prs)
    effective_allowlist = allowlist | {default_branch}

    branches: list[BranchInput] = []
    for raw in raw_branches:
        name = str(raw.get("name") or "")
        if not name:
            continue
        sha = str((raw.get("commit") or {}).get("sha") or "")
        protected = bool(raw.get("protected", False))
        if name == default_branch or protected or name in effective_allowlist or name in active_pr_map:
            branches.append(BranchInput(name=name, sha=sha, protected=protected))
            continue

        committed_at = client.get_commit_timestamp(sha)
        committed_dt = parse_iso8601_utc(committed_at)
        age_days = (now - committed_dt).total_seconds() / 86400.0 if committed_dt is not None else None

        compare_status: str | None = None
        ahead_by: int | None = None
        behind_by: int | None = None
        if age_days is not None and age_days >= max_age_days:
            compare_status, ahead_by, behind_by = client.compare_branch(default_branch, name)

        branches.append(
            BranchInput(
                name=name,
                sha=sha,
                protected=protected,
                committed_at=committed_at,
                compare_status=compare_status,
                ahead_by=ahead_by,
                behind_by=behind_by,
            )
        )
    return default_branch, branches, open_prs


def revalidate_live_candidate(
    client: GitHubBranchClient,
    candidate: BranchAuditRecord,
    *,
    default_branch: str,
    allowlist: frozenset[str],
    include_unmerged: bool,
) -> tuple[bool, dict[str, Any] | None, dict[str, Any] | None]:
    """Re-fetch live branch, PR, and merge state immediately before deletion.

    Fails closed on any state drift (changed head SHA, newly opened PR,
    newly enabled protection, or unmerged compare status) or API/network error.
    """
    if candidate.name == default_branch or candidate.name in allowlist:
        return (
            False,
            {
                "name": candidate.name,
                "reason": "allowlisted_or_default",
                "expected_sha": candidate.sha,
                "observed_sha": None,
                "detail": "branch is default or explicitly allowlisted",
            },
            None,
        )

    try:
        live_branch = client.get_branch(candidate.name)
    except urllib.error.HTTPError as exc:
        err_msg = f"revalidation branch check HTTP {exc.code}: {exc.reason}"
        return (
            False,
            {
                "name": candidate.name,
                "reason": "revalidation_error",
                "expected_sha": candidate.sha,
                "observed_sha": None,
                "detail": err_msg,
            },
            {"branch": candidate.name, "error": err_msg},
        )
    except (OSError, RuntimeError) as exc:
        err_msg = f"revalidation branch check error: {type(exc).__name__}"
        return (
            False,
            {
                "name": candidate.name,
                "reason": "revalidation_error",
                "expected_sha": candidate.sha,
                "observed_sha": None,
                "detail": err_msg,
            },
            {"branch": candidate.name, "error": err_msg},
        )

    if live_branch is None:
        return (
            False,
            {
                "name": candidate.name,
                "reason": "branch_not_found",
                "expected_sha": candidate.sha,
                "observed_sha": None,
                "detail": "branch no longer exists on remote",
            },
            None,
        )

    live_protected = bool(live_branch.get("protected", False))
    live_sha = str((live_branch.get("commit") or {}).get("sha") or "")
    if live_protected:
        return (
            False,
            {
                "name": candidate.name,
                "reason": "branch_protected",
                "expected_sha": candidate.sha,
                "observed_sha": live_sha or None,
                "detail": "branch became protected before deletion",
            },
            None,
        )

    if not candidate.sha or not live_sha or live_sha != candidate.sha:
        return (
            False,
            {
                "name": candidate.name,
                "reason": "head_sha_changed",
                "expected_sha": candidate.sha or None,
                "observed_sha": live_sha or None,
                "detail": "live branch head SHA differs from audited SHA",
            },
            None,
        )

    try:
        live_prs = client.list_open_prs_for_branch(candidate.name)
    except urllib.error.HTTPError as exc:
        err_msg = f"revalidation open PR check HTTP {exc.code}: {exc.reason}"
        return (
            False,
            {
                "name": candidate.name,
                "reason": "revalidation_error",
                "expected_sha": candidate.sha,
                "observed_sha": live_sha,
                "detail": err_msg,
            },
            {"branch": candidate.name, "error": err_msg},
        )
    except (OSError, RuntimeError) as exc:
        err_msg = f"revalidation open PR check error: {type(exc).__name__}"
        return (
            False,
            {
                "name": candidate.name,
                "reason": "revalidation_error",
                "expected_sha": candidate.sha,
                "observed_sha": live_sha,
                "detail": err_msg,
            },
            {"branch": candidate.name, "error": err_msg},
        )

    active_live_pr_nums = sorted(
        {
            pr.number
            for pr in live_prs
            if pr.base_ref == candidate.name or (pr.same_repo and pr.head_ref == candidate.name)
        }
    )
    if active_live_pr_nums:
        pr_label = ", ".join(f"#{n}" for n in active_live_pr_nums)
        return (
            False,
            {
                "name": candidate.name,
                "reason": "open_pr_appeared",
                "expected_sha": candidate.sha,
                "observed_sha": live_sha,
                "detail": f"open PR references branch: {pr_label}",
            },
            None,
        )

    if not candidate.ephemeral and not include_unmerged:
        try:
            live_status, live_ahead, _ = client.compare_branch(
                default_branch, candidate.name, raise_on_error=True
            )
        except urllib.error.HTTPError as exc:
            err_msg = f"revalidation compare check HTTP {exc.code}: {exc.reason}"
            return (
                False,
                {
                    "name": candidate.name,
                    "reason": "revalidation_error",
                    "expected_sha": candidate.sha,
                    "observed_sha": live_sha,
                    "detail": err_msg,
                },
                {"branch": candidate.name, "error": err_msg},
            )
        except (OSError, RuntimeError) as exc:
            err_msg = f"revalidation compare check error: {type(exc).__name__}"
            return (
                False,
                {
                    "name": candidate.name,
                    "reason": "revalidation_error",
                    "expected_sha": candidate.sha,
                    "observed_sha": live_sha,
                    "detail": err_msg,
                },
                {"branch": candidate.name, "error": err_msg},
            )

        if not is_merged_into_default(live_status, live_ahead):
            return (
                False,
                {
                    "name": candidate.name,
                    "reason": "compare_status_not_merged",
                    "expected_sha": candidate.sha,
                    "observed_sha": live_sha,
                    "detail": f"live compare status is {live_status or 'unknown'} (ahead_by={live_ahead})",
                },
                None,
            )

    return True, None, None


def build_report(
    *,
    repository: str,
    default_branch: str,
    now: datetime,
    max_age_days: int,
    mode: str,
    dry_run: bool,
    include_unmerged: bool,
    allowlist: frozenset[str],
    ephemeral_prefixes: Sequence[str],
    records: Sequence[BranchAuditRecord],
    prune_candidates: Sequence[BranchAuditRecord],
    pruned: Sequence[dict[str, Any]],
    skipped_on_revalidation: Sequence[dict[str, Any]] = (),
    errors: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    counts: dict[str, int] = {category: 0 for category in CLASSIFICATIONS}
    for rec in records:
        counts[rec.classification] = counts.get(rec.classification, 0) + 1
    counts["total_non_default"] = len(records)
    counts["prune_candidates"] = len(prune_candidates)
    counts["pruned"] = len(pruned)
    counts["skipped_on_revalidation"] = len(skipped_on_revalidation)

    return {
        "schema_version": SCHEMA_VERSION,
        "repository": repository,
        "default_branch": default_branch,
        "evaluated_at": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "max_age_days": max_age_days,
        "mode": mode,
        "dry_run": dry_run,
        "include_unmerged": include_unmerged,
        "allowlist": sorted(allowlist | {default_branch}),
        "ephemeral_prefixes": list(ephemeral_prefixes),
        "counts": counts,
        "branches": [rec.to_dict() for rec in records],
        "prune_candidates": [rec.to_dict() for rec in prune_candidates],
        "pruned": list(pruned),
        "skipped_on_revalidation": list(skipped_on_revalidation),
        "errors": list(errors),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Audit and optionally prune stale GitHub repository branches."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--fixture-json",
        type=Path,
        help="Offline JSON fixture file for deterministic branch audit testing.",
    )
    source.add_argument(
        "--repo",
        help="GitHub repository slug (owner/name) for live REST API mode.",
    )
    parser.add_argument(
        "--max-age-days",
        default=str(DEFAULT_MAX_AGE_DAYS),
        help=f"Minimum age in days before branch pruning eligibility (default: {DEFAULT_MAX_AGE_DAYS}).",
    )
    parser.add_argument(
        "--allowlist",
        action="append",
        default=[],
        help="Additional branch name to protect from pruning (repeatable).",
    )
    parser.add_argument(
        "--now",
        default=None,
        help="Override UTC timestamp (ISO-8601) for deterministic evaluation.",
    )
    parser.add_argument(
        "--prune",
        action="store_true",
        help="Delete eligible prune_merged_or_ephemeral branches (default is dry-run).",
    )
    parser.add_argument(
        "--include-unmerged",
        action="store_true",
        help="With --prune, also delete confirmed stale review_stale_unmerged branches.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Write machine-readable JSON audit report to this path.",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=None,
        help="Write human-readable Markdown summary to this path.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    socket.setdefaulttimeout(_HTTP_TIMEOUT_S)
    parser = build_parser()
    args = parser.parse_args(argv)

    max_age_days = parse_max_age_days(args.max_age_days)
    allowlist = DEFAULT_ALLOWLIST | frozenset(name.strip() for name in args.allowlist if name.strip())
    explicit_now = parse_iso8601_utc(args.now) if args.now else None
    if args.now and explicit_now is None:
        parser.error(f"Invalid --now ISO-8601 timestamp: {args.now!r}")

    pruned: list[dict[str, Any]] = []
    skipped_on_revalidation: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    client: GitHubBranchClient | None = None

    if args.fixture_json is not None:
        mode = "fixture"
        repository, default_branch, fixture_now, branches, open_prs = load_fixture(args.fixture_json)
        now = explicit_now or fixture_now or datetime.now(timezone.utc)
    else:
        mode = "live"
        repository = validate_repo_slug(args.repo)
        now = explicit_now or datetime.now(timezone.utc)
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if args.prune and not token:
            raise SystemExit("ERROR: --prune in live mode requires GH_TOKEN or GITHUB_TOKEN")
        client = GitHubBranchClient(repository, token=token)
        default_branch, branches, open_prs = fetch_live_inputs(
            client,
            now=now,
            max_age_days=max_age_days,
            allowlist=allowlist,
            ephemeral_prefixes=DEFAULT_EPHEMERAL_PREFIXES,
        )

    records, prune_candidates = audit_branches(
        repository=repository,
        default_branch=default_branch,
        branches=branches,
        open_prs=open_prs,
        now=now,
        max_age_days=max_age_days,
        allowlist=allowlist,
        ephemeral_prefixes=DEFAULT_EPHEMERAL_PREFIXES,
        include_unmerged=args.include_unmerged,
    )

    active_pr_map = build_active_pr_map(open_prs)
    effective_allowlist = allowlist | {default_branch}

    if args.prune:
        for candidate in prune_candidates:
            if not can_delete_record(
                candidate,
                default_branch=default_branch,
                max_age_days=max_age_days,
                allowlist=effective_allowlist,
                active_pr_map=active_pr_map,
                include_unmerged=args.include_unmerged,
            ):
                continue
            if mode == "fixture":
                pruned.append(
                    {
                        "name": candidate.name,
                        "classification": candidate.classification,
                        "status": "deleted_fixture",
                    }
                )
            elif client is not None:
                ok_to_delete, skip_entry, reval_error = revalidate_live_candidate(
                    client,
                    candidate,
                    default_branch=default_branch,
                    allowlist=effective_allowlist,
                    include_unmerged=args.include_unmerged,
                )
                if not ok_to_delete:
                    if skip_entry is not None:
                        skipped_on_revalidation.append(skip_entry)
                    if reval_error is not None:
                        errors.append(reval_error)
                    continue
                try:
                    client.delete_branch(candidate.name)
                    pruned.append(
                        {
                            "name": candidate.name,
                            "sha": candidate.sha,
                            "classification": candidate.classification,
                            "status": "deleted",
                        }
                    )
                except urllib.error.HTTPError as exc:
                    errors.append(
                        {
                            "branch": candidate.name,
                            "error": f"HTTP {exc.code}: {exc.reason}",
                        }
                    )
                except OSError as exc:
                    errors.append(
                        {
                            "branch": candidate.name,
                            "error": f"network error: {type(exc).__name__}",
                        }
                    )

    report = build_report(
        repository=repository,
        default_branch=default_branch,
        now=now,
        max_age_days=max_age_days,
        mode=mode,
        dry_run=not args.prune,
        include_unmerged=args.include_unmerged,
        allowlist=effective_allowlist,
        ephemeral_prefixes=DEFAULT_EPHEMERAL_PREFIXES,
        records=records,
        prune_candidates=prune_candidates,
        pruned=pruned,
        skipped_on_revalidation=skipped_on_revalidation,
        errors=errors,
    )
    markdown = render_markdown(report)

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    if args.markdown_out is not None:
        args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_out.write_text(markdown, encoding="utf-8")

    if args.json_out is None and args.markdown_out is None:
        sys.stdout.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    else:
        counts = report["counts"]
        sys.stdout.write(
            f"Audited {counts['total_non_default']} non-default branches "
            f"(prune_candidates={counts['prune_candidates']}, pruned={counts['pruned']}, "
            f"skipped_on_revalidation={counts['skipped_on_revalidation']}, "
            f"review_stale_unmerged={counts['review_stale_unmerged']}, errors={len(errors)})\n"
        )

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
