#!/usr/bin/env python3
"""Paginated 100%-GraphQL sweep to merge CLEAN public PRs and optionally enable auto-merge."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any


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


def fetch_public_repos(owner: str, page_size: int) -> list[dict[str, Any]]:
    cursor: str | None = None
    repos: list[dict[str, Any]] = []
    while True:
        after = f', after: "{cursor}"' if cursor else ""
        q = f"""
        {{
          user(login: "{owner}") {{
            repositories(first: {page_size}, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER{after}) {{
              pageInfo {{ hasNextPage endCursor }}
              nodes {{
                name
                isArchived
                squashMergeAllowed
                mergeCommitAllowed
                rebaseMergeAllowed
                pullRequests(states: OPEN, first: 50) {{
                  totalCount
                  nodes {{
                    id
                    number
                    title
                    isDraft
                    mergeable
                    mergeStateStatus
                    autoMergeRequest {{ enabledAt }}
                  }}
                }}
              }}
            }}
          }}
        }}
        """
        resp = gql(q)
        if "errors" in resp and not resp.get("data"):
            raise RuntimeError(f"GraphQL query failed: {resp['errors']}")
        page = resp["data"]["user"]["repositories"]
        repos.extend(page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    return repos


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", default="edithatogo")
    parser.add_argument("--page-size", type=int, default=15)
    parser.add_argument("--apply", action="store_true", help="Actually merge CLEAN PRs")
    parser.add_argument(
        "--enable-automerge",
        action="store_true",
        help="Enable auto-merge on MERGEABLE PRs",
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

    for r in active:
        rname = r["name"]
        method = select_merge_method(r)
        for p in r["pullRequests"]["nodes"]:
            if p["isDraft"]:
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
                res = gql(
                    "mutation($id: ID!, $m: PullRequestMergeMethod!) { "
                    "mergePullRequest(input: {pullRequestId: $id, mergeMethod: $m}) { "
                    "pullRequest { number state mergeCommit { oid } } } }",
                    {"id": p["id"], "m": method},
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
                and p["mergeable"] == "MERGEABLE"
                and not p.get("autoMergeRequest")
            ):
                res = gql(
                    "mutation($id: ID!, $m: PullRequestMergeMethod!) { "
                    "enablePullRequestAutoMerge(input: {pullRequestId: $id, mergeMethod: $m}) { "
                    "pullRequest { number autoMergeRequest { enabledAt } } } }",
                    {"id": p["id"], "m": method},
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
        f"clean={len(clean_candidates)} merged={len(merged)} merge_errors={len(merge_errors)} "
        f"auto_enabled={len(auto_enabled)} auto_skipped={auto_skipped}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
