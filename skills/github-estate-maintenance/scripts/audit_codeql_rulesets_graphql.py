#!/usr/bin/env python3
"""100%-GraphQL read-only audit of CodeQL Default Setup vs stale ruleset/BP check names."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


def is_stale_codeql_context(ctx: str, default_langs: set[str]) -> bool:
    """Return True if ctx looks like a custom/stale CodeQL check rather than default setup."""
    if ctx == "CodeQL":
        return False
    m = re.fullmatch(r"Analyze \(([^)]+)\)", ctx)
    if m:
        return bool(default_langs) and m.group(1) not in default_langs
    low = ctx.lower()
    return "analyze" in low or "codeql" in low



def fetch_remaining_contexts(owner: str, repo_name: str, cursor: str) -> list[dict[str, Any]]:
    """Fetch remaining statusCheckRollup context pages for a repo default branch."""
    query = """
    query($owner: String!, $name: String!, $cursor: String!) {
      repository(owner: $owner, name: $name) {
        defaultBranchRef {
          target {
            ... on Commit {
              statusCheckRollup {
                contexts(first: 50, after: $cursor) {
                  pageInfo { hasNextPage endCursor }
                  nodes {
                    ... on CheckRun { name }
                    ... on StatusContext { context }
                  }
                }
              }
            }
          }
        }
      }
    }
    """
    nodes: list[dict[str, Any]] = []
    cur: str | None = cursor
    while cur:
        payload = {"query": query, "variables": {"owner": owner, "name": repo_name, "cursor": cur}}
        res = subprocess.run(
            ["gh", "api", "graphql", "--input", "-"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(f"GraphQL context pagination failed for {repo_name}: {res.stderr.strip()}")
        parsed = json.loads(res.stdout)
        if parsed.get("errors"):
            raise RuntimeError(f"GraphQL context pagination errors for {repo_name}: {parsed['errors']}")
        ctx_conn = (
            ((((parsed.get("data") or {}).get("repository") or {}).get("defaultBranchRef") or {}).get("target") or {}).get(
                "statusCheckRollup"
            )
            or {}
        ).get("contexts") or {}
        nodes.extend(ctx_conn.get("nodes") or [])
        pi = ctx_conn.get("pageInfo") or {}
        if not pi.get("hasNextPage"):
            break
        cur = pi.get("endCursor")
        if not cur:
            raise RuntimeError(f"Incomplete context pagination for {repo_name} (missing endCursor)")
    return nodes


def fetch_repos_graphql(owner: str) -> list[dict[str, Any]]:
    query = """
    query($owner: String!, $cursor: String) {
      user(login: $owner) {
        repositories(first: 50, after: $cursor, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
          pageInfo { hasNextPage endCursor }
          nodes {
            id
            name
            isArchived
            defaultBranchRef {
              name
              target {
                ... on Commit {
                  statusCheckRollup {
                    contexts(first: 50) {
                      pageInfo { hasNextPage endCursor }
                      nodes {
                        ... on CheckRun { name }
                        ... on StatusContext { context }
                      }
                    }
                  }
                }
              }
            }
            rulesets(first: 20) {
              nodes {
                id
                databaseId
                name
                enforcement
                rules(first: 30) {
                  nodes {
                    type
                    parameters {
                      ... on RequiredStatusChecksParameters {
                        requiredStatusChecks { context integrationId }
                      }
                    }
                  }
                }
              }
            }
            branchProtectionRules(first: 10) {
              nodes {
                id
                pattern
                requiredStatusCheckContexts
              }
            }
          }
        }
      }
    }
    """
    repos: list[dict[str, Any]] = []
    cursor: str | None = None
    while True:
        payload = {"query": query, "variables": {"owner": owner, "cursor": cursor}}
        res = subprocess.run(
            ["gh", "api", "graphql", "--input", "-"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(f"GraphQL query failed: {res.stderr.strip()}")
        parsed = json.loads(res.stdout)
        if parsed.get("errors"):
            raise RuntimeError(f"GraphQL errors: {parsed['errors']}")
        conn = ((parsed.get("data") or {}).get("user") or {}).get("repositories")
        if not conn or type(conn) is not dict:
            raise RuntimeError("Missing repositories connection in GraphQL response")
        page_nodes = conn.get("nodes") or []
        for rnode in page_nodes:
            rollup = ((rnode.get("defaultBranchRef") or {}).get("target") or {}).get("statusCheckRollup") or {}
            ctx_conn = rollup.get("contexts") or {}
            ctx_pi = ctx_conn.get("pageInfo") or {}
            if ctx_pi.get("hasNextPage"):
                end_cur = ctx_pi.get("endCursor")
                if not end_cur:
                    raise RuntimeError(f"Incomplete context pagination for {rnode.get('name')} (missing endCursor)")
                extra = fetch_remaining_contexts(owner, rnode["name"], end_cur)
                ctx_conn.setdefault("nodes", []).extend(extra)
                ctx_pi["hasNextPage"] = False
        repos.extend(page_nodes)
        page_info = conn.get("pageInfo") or {}
        if not page_info.get("hasNextPage"):
            break
        cursor = page_info.get("endCursor")
        if not cursor:
            raise RuntimeError("Incomplete repository pagination (missing endCursor)")
    return repos


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", default="edithatogo")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    repos = fetch_repos_graphql(args.owner)
    mismatches: list[dict[str, Any]] = []

    for r in repos:
        if r["isArchived"] or not r.get("defaultBranchRef"):
            continue
        rollup = (
            (r["defaultBranchRef"].get("target") or {}).get("statusCheckRollup")
        ) or {}
        ctxs_on_default = {
            (c.get("name") or c.get("context") or "")
            for c in ((rollup.get("contexts") or {}).get("nodes") or [])
            if c
        }
        default_langs = {
            m.group(1)
            for c in ctxs_on_default
            if (m := re.fullmatch(r"Analyze \(([^)]+)\)", c))
        }
        found: list[dict[str, Any]] = []
        for rs in r["rulesets"]["nodes"]:
            if rs["enforcement"] != "ACTIVE":
                continue
            for rule in rs["rules"]["nodes"]:
                if rule["type"] == "REQUIRED_STATUS_CHECKS":
                    for chk in (rule.get("parameters") or {}).get(
                        "requiredStatusChecks"
                    ) or []:
                        if is_stale_codeql_context(chk["context"], default_langs):
                            found.append(
                                {
                                    "source": "ruleset",
                                    "id": rs["id"],
                                    "database_id": rs["databaseId"],
                                    "name": rs["name"],
                                    "context": chk["context"],
                                }
                            )
        for bp in r["branchProtectionRules"]["nodes"]:
            for ctx in bp.get("requiredStatusCheckContexts") or []:
                if is_stale_codeql_context(ctx, default_langs):
                    found.append(
                        {
                            "source": "branch_protection",
                            "id": bp["id"],
                            "pattern": bp["pattern"],
                            "context": ctx,
                        }
                    )
        if found:
            mismatches.append(
                {
                    "repo": f"{args.owner}/{r['name']}",
                    "default_langs": sorted(default_langs),
                    "findings": found,
                }
            )
            print(
                f"MISMATCH: {args.owner}/{r['name']} langs={sorted(default_langs)} -> {found}"
            )

    if args.out:
        args.out.write_text(json.dumps(mismatches, indent=2) + "\n", encoding="utf-8")
    print(f"Total repos with stale/custom CodeQL checks: {len(mismatches)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
