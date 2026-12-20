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


def fetch_repos_graphql(owner: str) -> list[dict[str, Any]]:
    query = f"""
    {{
      user(login: "{owner}") {{
        repositories(first: 100, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {{
          nodes {{
            id
            name
            isArchived
            defaultBranchRef {{
              name
              target {{
                ... on Commit {{
                  statusCheckRollup {{
                    contexts(first: 50) {{
                      nodes {{
                        ... on CheckRun {{ name }}
                        ... on StatusContext {{ context }}
                      }}
                    }}
                  }}
                }}
              }}
            }}
            rulesets(first: 20) {{
              nodes {{
                id
                databaseId
                name
                enforcement
                rules(first: 30) {{
                  nodes {{
                    type
                    parameters {{
                      ... on RequiredStatusChecksParameters {{
                        requiredStatusChecks {{ context integrationId }}
                      }}
                    }}
                  }}
                }}
              }}
            }}
            branchProtectionRules(first: 10) {{
              nodes {{
                id
                pattern
                requiredStatusCheckContexts
              }}
            }}
          }}
        }}
      }}
    }}
    """
    res = subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={query}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"GraphQL query failed: {res.stderr.strip()}")
    return json.loads(res.stdout)["data"]["user"]["repositories"]["nodes"]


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
