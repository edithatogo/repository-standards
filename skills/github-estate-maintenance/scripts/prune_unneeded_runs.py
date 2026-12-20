#!/usr/bin/env python3
"""Safely prune unneeded active/queued Actions runs under the 20-job free-tier cap."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

DEFAULT_REPOS = [
    "innovate",
    "searchright",
    "kairos",
    "rac-conformance",
    "open_social_data",
    "substack-cli-ts",
    "reimbursement-atlas",
    "pelican-bench",
    "voiage",
    "rcagent",
    "michelin-nz",
    "global-family-justice-data",
    "archive-govt-nz",
    "careops",
    "tobac",
    "rare-venomics",
    "rareburden-commons",
    "nlp-policy-nz",
    "CallTrack",
    "repository-standards",
    "osf-cli-go",
    "foi-process",
]

PROTECTED_WORKFLOWS = {
    "repository-standards": {
        "Estate PR automerge",
        "Auto-Update PRs",
        "Estate merge conflict reconciliation",
    }
}


def classify_run(
    repo: str,
    status: str,
    run: dict[str, Any],
    open_branches: set[str],
) -> str | None:
    """Return a cancellation reason string if safe to cancel, else None."""
    name = run.get("name") or ""
    event = run.get("event") or ""
    head_branch = run.get("head_branch") or ""

    if name in PROTECTED_WORKFLOWS.get(repo, set()):
        return None
    if status == "queued" and name == "Offline AI security":
        return "stuck_self_hosted_offline_ai_security"
    if (
        event == "workflow_run"
        and name == "Merge conflict reconciliation"
        and repo != "repository-standards"
    ):
        return "downstream_workflow_run_cascade"
    if (
        event == "push"
        and head_branch not in ("main", "master")
        and (name == "Agent Skill Conformance" or head_branch in open_branches)
    ):
        return "duplicate_feature_branch_push"
    if event == "pull_request" and head_branch and head_branch not in open_branches:
        return "merged_or_closed_pr_run"
    return None


def open_pr_branches(owner: str, repo: str) -> set[str]:
    """Return all open PR head branch names, raising RuntimeError if lookup fails."""
    branches: set[str] = set()
    cursor: str | None = None
    query = """
    query($owner: String!, $repo: String!, $cursor: String) {
      repository(owner: $owner, name: $repo) {
        pullRequests(states: OPEN, first: 100, after: $cursor) {
          pageInfo { hasNextPage endCursor }
          nodes { headRefName }
        }
      }
    }
    """
    while True:
        payload = {
            "query": query,
            "variables": {"owner": owner, "repo": repo, "cursor": cursor},
        }
        res = subprocess.run(
            ["gh", "api", "graphql", "--input", "-"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(
                f"open PR lookup failed for {owner}/{repo}: {(res.stderr or res.stdout).strip()[:200]}"
            )
        parsed = json.loads(res.stdout)
        if parsed.get("errors"):
            raise RuntimeError(
                f"open PR GraphQL errors for {owner}/{repo}: {parsed['errors']}"
            )
        repo_data = (parsed.get("data") or {}).get("repository")
        if not repo_data or type(repo_data) is not dict:
            raise RuntimeError(f"repository unavailable for {owner}/{repo}")
        pr_conn = repo_data.get("pullRequests")
        if not pr_conn or type(pr_conn) is not dict:
            raise RuntimeError(f"pullRequests unavailable for {owner}/{repo}")
        for n in pr_conn.get("nodes") or []:
            if n and n.get("headRefName"):
                branches.add(n["headRefName"])
        page_info = pr_conn.get("pageInfo") or {}
        if not page_info.get("hasNextPage"):
            break
        cursor = page_info.get("endCursor")
        if not cursor:
            raise RuntimeError(f"incomplete open PR pagination for {owner}/{repo}")
    return branches


def gh_get_runs(owner: str, repo: str, status: str) -> list[dict[str, Any]]:
    res = subprocess.run(
        [
            "gh",
            "api",
            f"repos/{owner}/{repo}/actions/runs?status={status}&per_page=100",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return []
    return json.loads(res.stdout).get("workflow_runs") or []


def cancel_run(owner: str, repo: str, run_id: int) -> bool:
    res = subprocess.run(
        [
            "gh",
            "api",
            "-X",
            "POST",
            f"repos/{owner}/{repo}/actions/runs/{run_id}/cancel",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return res.returncode == 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", default="edithatogo")
    parser.add_argument("--repos", nargs="*", default=DEFAULT_REPOS)
    parser.add_argument(
        "--apply", action="store_true", help="Actually cancel matched runs"
    )
    parser.add_argument(
        "--out", type=Path, default=None, help="Optional JSON receipt output path"
    )
    args = parser.parse_args(argv)

    reason_counts: Counter[str] = Counter()
    repo_counts: Counter[str] = Counter()
    actions: list[dict[str, Any]] = []
    errors = 0

    for repo in args.repos:
        try:
            open_branches = open_pr_branches(args.owner, repo)
        except RuntimeError as exc:
            errors += 1
            print(f"SKIP {args.owner}/{repo}: {exc}", file=sys.stderr)
            continue
        for status in ("in_progress", "queued"):
            for run in gh_get_runs(args.owner, repo, status):
                reason = classify_run(repo, status, run, open_branches)
                if not reason:
                    continue
                if args.apply and not cancel_run(args.owner, repo, run["id"]):
                    errors += 1
                    continue
                reason_counts[reason] += 1
                repo_counts[repo] += 1
                actions.append(
                    {
                        "repo": repo,
                        "id": run["id"],
                        "name": run.get("name"),
                        "status": status,
                        "event": run.get("event"),
                        "head_branch": run.get("head_branch"),
                        "reason": reason,
                    }
                )

    receipt = {
        "mode": "apply" if args.apply else "dry-run",
        "total": sum(reason_counts.values()),
        "errors": errors,
        "counts_by_reason": dict(reason_counts),
        "counts_by_repo": dict(repo_counts.most_common()),
        "actions": actions,
    }
    if args.out:
        args.out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"DONE mode={receipt['mode']} total={receipt['total']} errors={errors}")
    print("By reason:", receipt["counts_by_reason"])
    print("By repo:", receipt["counts_by_repo"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
