#!/usr/bin/env python3
"""Paginated 100%-GraphQL sweep to merge eligible CLEAN public PRs and optionally enable auto-merge."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

TRUSTED_BOTS = frozenset(
    {
        "dependabot",
        "dependabot[bot]",
        "app/dependabot",
        "renovate",
        "renovate[bot]",
        "app/renovate",
        "github-actions",
        "github-actions[bot]",
    }
)
REQUIRED_LABEL = "automerge"
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def gql(query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"query": query}
    if variables:
        payload["variables"] = variables
    res = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return {"errors": [{"message": (res.stderr or res.stdout).strip()[:300]}]}
    return json.loads(res.stdout)


def select_merge_method(repo: dict[str, Any]) -> str:
    if repo.get("squashMergeAllowed"):
        return "SQUASH"
    if repo.get("mergeCommitAllowed"):
        return "MERGE"
    return "REBASE"


def _live_branch_matches(pr: dict[str, Any], field: str) -> bool:
    ref = pr.get(field)
    name = pr.get(field + "Name")
    oid = pr.get(field + "Oid")
    return (
        type(name) is str
        and bool(name.strip())
        and type(oid) is str
        and bool(SHA_RE.fullmatch(oid))
        and oid != "0" * 40
        and type(ref) is dict
        and ref.get("prefix") == "refs/heads/"
        and ref.get("name") == name
        and type(ref.get("target")) is dict
        and ref["target"].get("oid") == oid
    )


def evaluate_eligibility(
    repo: dict[str, Any],
    pr: dict[str, Any],
    owner: str,
    required_label: str = REQUIRED_LABEL,
) -> tuple[bool, list[str]]:
    """Fail-closed PR eligibility check matching estate_pr_automerge.py policy."""
    reasons: list[str] = []
    if pr.get("state") != "OPEN":
        reasons.append("state_not_open")
    if pr.get("isDraft") is not False:
        reasons.append("pr_is_draft")
    if pr.get("isCrossRepository") is not False:
        reasons.append("cross_repository_pr")

    default_branch = (repo.get("defaultBranchRef") or {}).get("name")
    if not default_branch or pr.get("baseRefName") != default_branch:
        reasons.append("base_branch_mismatch")

    if not _live_branch_matches(pr, "baseRef"):
        reasons.append("base_tip_unverified")
    if not _live_branch_matches(pr, "headRef"):
        reasons.append("head_tip_unverified")

    threads_conn = pr.get("reviewThreads")
    if (
        type(threads_conn) is not dict
        or type(threads_conn.get("pageInfo")) is not dict
        or threads_conn["pageInfo"].get("hasNextPage") is not False
        or type(threads_conn.get("nodes")) is not list
        or not all(
            type(t) is dict and type(t.get("isResolved")) is bool
            for t in threads_conn["nodes"]
        )
    ):
        reasons.append("review_threads_unverified")
    elif any(t["isResolved"] is False for t in threads_conn["nodes"]):
        reasons.append("unresolved_review_threads")

    author_login = (pr.get("author") or {}).get("login")
    if author_login == owner:
        labels_conn = pr.get("labels")
        if (
            type(labels_conn) is not dict
            or type(labels_conn.get("pageInfo")) is not dict
            or type(labels_conn["pageInfo"].get("hasNextPage")) is not bool
            or type(labels_conn.get("nodes")) is not list
            or not all(
                type(n) is dict and type(n.get("name")) is str
                for n in labels_conn["nodes"]
            )
        ):
            reasons.append("labels_unverified")
        else:
            label_names = {n["name"].strip().lower() for n in labels_conn["nodes"]}
            if required_label.lower() not in label_names:
                if labels_conn["pageInfo"]["hasNextPage"] is True:
                    reasons.append("labels_truncated")
                else:
                    reasons.append("missing_automerge_label")
    elif author_login not in TRUSTED_BOTS:
        reasons.append("author_not_owner_or_trusted_bot")

    return len(reasons) == 0, reasons


def fetch_public_repos(owner: str, page_size: int) -> list[dict[str, Any]]:
    query = """
    query($owner: String!, $pageSize: Int!, $cursor: String) {
      user(login: $owner) {
        repositories(first: $pageSize, after: $cursor, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
          pageInfo { hasNextPage endCursor }
          nodes {
            name
            isArchived
            autoMergeAllowed
            squashMergeAllowed
            mergeCommitAllowed
            rebaseMergeAllowed
            defaultBranchRef { name }
            pullRequests(states: OPEN, first: 50) {
              totalCount
              pageInfo { hasNextPage endCursor }
              nodes {
                id
                number
                state
                title
                isDraft
                isCrossRepository
                baseRefName
                baseRefOid
                baseRef { name prefix target { oid } }
                headRefName
                headRefOid
                headRef { name prefix target { oid } }
                mergeable
                mergeStateStatus
                author { login }
                labels(first: 50) {
                  pageInfo { hasNextPage }
                  nodes { name }
                }
                reviewThreads(first: 100) {
                  pageInfo { hasNextPage }
                  nodes { isResolved }
                }
                autoMergeRequest { enabledAt }
              }
            }
          }
        }
      }
    }
    """
    cursor: str | None = None
    repos: list[dict[str, Any]] = []
    while True:
        resp = gql(query, {"owner": owner, "pageSize": page_size, "cursor": cursor})
        if "errors" in resp and not resp.get("data"):
            raise RuntimeError(f"GraphQL query failed: {resp['errors']}")
        page = resp["data"]["user"]["repositories"]
        for rnode in page["nodes"]:
            pr_conn = rnode.get("pullRequests") or {}
            pr_pi = pr_conn.get("pageInfo") or {}
            if pr_pi.get("hasNextPage") and pr_pi.get("endCursor"):
                extra = fetch_remaining_repo_prs(owner, rnode["name"], pr_pi["endCursor"])
                pr_conn.setdefault("nodes", []).extend(extra)
                pr_pi["hasNextPage"] = False
        repos.extend(page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    return repos



PR_NODE_FIELDS = """
  id
  number
  state
  title
  isDraft
  isCrossRepository
  baseRefName
  baseRefOid
  baseRef { name prefix target { oid } }
  headRefName
  headRefOid
  headRef { name prefix target { oid } }
  mergeable
  mergeStateStatus
  author { login }
  labels(first: 50) {
    pageInfo { hasNextPage }
    nodes { name }
  }
  reviewThreads(first: 100) {
    pageInfo { hasNextPage }
    nodes { isResolved }
  }
  autoMergeRequest { enabledAt }
"""


def fetch_remaining_repo_prs(owner: str, repo_name: str, cursor: str) -> list[dict[str, Any]]:
    """Fetch remaining open PR pages for a repository with >50 open PRs."""
    query = f"""
    query($owner: String!, $name: String!, $cursor: String!) {{
      repository(owner: $owner, name: $name) {{
        pullRequests(states: OPEN, first: 50, after: $cursor) {{
          pageInfo {{ hasNextPage endCursor }}
          nodes {{ {PR_NODE_FIELDS} }}
        }}
      }}
    }}
    """
    nodes: list[dict[str, Any]] = []
    cur: str | None = cursor
    while cur:
        resp = gql(query, {"owner": owner, "name": repo_name, "cursor": cur})
        if "errors" in resp and not resp.get("data"):
            raise RuntimeError(f"GraphQL PR pagination failed for {repo_name}: {resp['errors']}")
        conn = (resp.get("data") or {}).get("repository", {}).get("pullRequests") or {}
        nodes.extend(conn.get("nodes") or [])
        pi = conn.get("pageInfo") or {}
        cur = pi.get("endCursor") if pi.get("hasNextPage") else None
    return nodes


def refresh_pr(owner: str, repo_name: str, number: int) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Re-fetch repo default branch/auto-merge and PR fields immediately before mutation."""
    query = f"""
    query($owner: String!, $name: String!, $number: Int!) {{
      repository(owner: $owner, name: $name) {{
        autoMergeAllowed
        squashMergeAllowed
        mergeCommitAllowed
        rebaseMergeAllowed
        defaultBranchRef {{ name }}
        pullRequest(number: $number) {{ {PR_NODE_FIELDS} }}
      }}
    }}
    """
    resp = gql(query, {"owner": owner, "name": repo_name, "number": number})
    if "errors" in resp and not resp.get("data"):
        return None, None
    repo = (resp.get("data") or {}).get("repository")
    if not isinstance(repo, dict):
        return None, None
    return repo, repo.get("pullRequest")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", default="edithatogo")
    parser.add_argument("--page-size", type=int, default=15)
    parser.add_argument("--label", default=REQUIRED_LABEL)
    parser.add_argument("--apply", action="store_true", help="Actually merge eligible CLEAN PRs")
    parser.add_argument(
        "--enable-automerge",
        action="store_true",
        help="Enable auto-merge on eligible MERGEABLE PRs",
    )
    parser.add_argument(
        "--out", type=Path, default=None, help="Optional JSON receipt output path"
    )
    args = parser.parse_args(argv)

    repos = fetch_public_repos(args.owner, args.page_size)
    active = [r for r in repos if not r["isArchived"]]
    total_before = sum(r["pullRequests"]["totalCount"] for r in active)

    clean_candidates: list[dict[str, Any]] = []
    merged: list[dict[str, Any]] = []
    merge_errors: list[dict[str, Any]] = []
    auto_enabled: list[dict[str, Any]] = []
    auto_skipped = 0
    ineligible_skipped = 0

    for r in active:
        rname = r["name"]
        method = select_merge_method(r)
        for p in r["pullRequests"]["nodes"]:
            if p["isDraft"]:
                continue
            eligible, _reasons = evaluate_eligibility(r, p, args.owner, args.label)
            if not eligible:
                ineligible_skipped += 1
                continue
            if p["mergeStateStatus"] == "CLEAN":
                entry = {
                    "repo": rname,
                    "number": p["number"],
                    "method": method,
                    "title": p["title"][:80],
                }
                clean_candidates.append(entry)
                if not args.apply:
                    print(
                        f"[DRY-RUN] WOULD MERGE {rname}#{p['number']} ({method}): {entry['title']}"
                    )
                    continue
                fresh_repo, fresh_pr = refresh_pr(args.owner, rname, p["number"])
                if not fresh_repo or not fresh_pr:
                    ineligible_skipped += 1
                    continue
                ok_now, _ = evaluate_eligibility(fresh_repo, fresh_pr, args.owner, args.label)
                if not ok_now or fresh_pr.get("mergeStateStatus") != "CLEAN":
                    ineligible_skipped += 1
                    continue
                res = gql(
                    "mutation($id: ID!, $m: PullRequestMergeMethod!, $oid: GitObjectID!) { "
                    "mergePullRequest(input: {pullRequestId: $id, mergeMethod: $m, expectedHeadOid: $oid}) { "
                    "pullRequest { number state mergeCommit { oid } } } }",
                    {"id": fresh_pr["id"], "m": select_merge_method(fresh_repo), "oid": fresh_pr["headRefOid"]},
                )
                if "errors" in res:
                    merge_errors.append(
                        {**entry, "error": res["errors"][0].get("message")}
                    )
                else:
                    mc = res["data"]["mergePullRequest"]["pullRequest"]
                    merged.append(
                        {**entry, "oid": (mc.get("mergeCommit") or {}).get("oid")}
                    )
                    print(f"MERGED {rname}#{p['number']} ({method}): {entry['title']}")
            elif (
                args.apply
                and args.enable_automerge
                and r.get("autoMergeAllowed") is True
                and p["mergeable"] == "MERGEABLE"
                and not p.get("autoMergeRequest")
            ):
                fresh_repo, fresh_pr = refresh_pr(args.owner, rname, p["number"])
                if not fresh_repo or not fresh_pr:
                    auto_skipped += 1
                    continue
                ok_now, _ = evaluate_eligibility(fresh_repo, fresh_pr, args.owner, args.label)
                if (
                    not ok_now
                    or fresh_repo.get("autoMergeAllowed") is not True
                    or fresh_pr.get("mergeable") != "MERGEABLE"
                    or fresh_pr.get("autoMergeRequest")
                ):
                    auto_skipped += 1
                    continue
                res = gql(
                    "mutation($id: ID!, $m: PullRequestMergeMethod!, $oid: GitObjectID!) { "
                    "enablePullRequestAutoMerge(input: {pullRequestId: $id, mergeMethod: $m, expectedHeadOid: $oid}) { "
                    "pullRequest { number autoMergeRequest { enabledAt } } } }",
                    {"id": fresh_pr["id"], "m": select_merge_method(fresh_repo), "oid": fresh_pr["headRefOid"]},
                )
                if "errors" in res:
                    auto_skipped += 1
                else:
                    auto_enabled.append(
                        {"repo": rname, "number": p["number"], "method": method}
                    )

    receipt = {
        "mode": "apply" if args.apply else "dry-run",
        "owner": args.owner,
        "active_repos": len(active),
        "total_open_public_prs_before": total_before,
        "ineligible_skipped": ineligible_skipped,
        "clean_candidates_count": len(clean_candidates),
        "merged_count": len(merged),
        "merged": merged,
        "merge_errors": merge_errors,
        "auto_merge_enabled_count": len(auto_enabled),
        "auto_merge_enabled": auto_enabled,
        "auto_merge_skipped": auto_skipped,
    }
    if args.out:
        args.out.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(
        f"DONE mode={receipt['mode']} active_repos={len(active)} before={total_before} "
        f"ineligible_skipped={ineligible_skipped} clean={len(clean_candidates)} merged={len(merged)} "
        f"merge_errors={len(merge_errors)} auto_enabled={len(auto_enabled)} auto_skipped={auto_skipped}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
