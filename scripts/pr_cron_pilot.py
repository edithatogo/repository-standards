#!/usr/bin/env python3
"""Observe a fixed public canary set. This module has no mutation path."""

import argparse
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import quote

from pr_integration_plan import MAX_INPUT_BYTES, MAX_PRS, SHA, load_observations, plan

PILOT_REPOS = (
    "edithatogo/repository-standards",
    "edithatogo/api-standards-conformance",
    "edithatogo/growth-chart-app",
)
FIELDS = (
    "number,isDraft,isCrossRepository,baseRefName,baseRefOid,headRefOid,labels,"
    "reviewDecision,mergeable,mergeStateStatus,statusCheckRollup"
)
MAX_EXACT = 5
REVIEW_QUERY = """
query($owner:String!, $repo:String!, $number:Int!) {
  repository(owner:$owner, name:$repo) { pullRequest(number:$number) {
    headRefOid baseRefOid state isDraft mergeable mergeStateStatus reviewDecision
    reviewThreads(first:50) { pageInfo {hasNextPage} nodes {isResolved} }
  }}
}
"""


def gh(*args):
    """Only listing and API reads are accepted; GraphQL is one fixed query."""
    allowed = (
        args[:2] == ("pr", "list")
        or args[:3] == ("api", "--method", "GET")
        or (args[:3] == ("api", "graphql", "-f")
            and len(args) >= 4 and args[3] == f"query={REVIEW_QUERY}")
    )
    if not allowed:
        raise ValueError("unexpected command")
    p = subprocess.run(["gh", *args], capture_output=True, check=True, timeout=35,
                       env={**os.environ, "GH_HOST": "github.com", "GH_PROMPT_DISABLED": "1"})
    if len(p.stdout) > MAX_INPUT_BYTES:
        raise ValueError("provider response too large")
    return p.stdout


def get(path):
    return json.loads(gh("api", "--method", "GET", "--hostname", "github.com", path))


def inspect(repo, base, row):
    h, b = row["head_sha"], row["base_sha"]
    owner, name = repo.split("/")
    if get(f"repos/{repo}/branches/{quote(base, safe='')}")["commit"]["sha"] != b:
        return "target_changed"
    pr = json.loads(gh("api", "graphql", "-f", f"query={REVIEW_QUERY}",
                       "-f", f"owner={owner}", "-f", f"repo={name}",
                       "-F", f"number={row['number']}"))["data"]["repository"]["pullRequest"]
    if (pr["headRefOid"], pr["baseRefOid"]) != (h, b) or pr["state"] != "OPEN":
        return "revision_changed"
    t = pr["reviewThreads"]
    if (pr["isDraft"] is not False or pr["reviewDecision"] not in (None, "APPROVED")
            or t["pageInfo"]["hasNextPage"] is not False
            or not all(x["isResolved"] is True for x in t["nodes"])):
        return "review_or_hold"
    if pr["mergeable"] != "MERGEABLE":
        return "mergeability_changed"
    compare = get(f"repos/{repo}/compare/{b}...{h}")
    if compare["base_commit"]["sha"] != b or type(compare["behind_by"]) is not int:
        return "comparison_unverified"
    if compare["behind_by"] > 0:
        return "refresh_needs_receiving_ci_review"
    if (pr["mergeStateStatus"] != "CLEAN"
            or row["disposition"] != "inspect_merge_candidate"):
        return "provider_guard_not_clear"
    return "candidate_requires_policy_check"


def snapshot(repo):
    if repo not in PILOT_REPOS:
        raise ValueError("repository outside public pilot")
    meta = get(f"repos/{repo}")
    if (meta["full_name"].casefold() != repo or meta["private"] is not False
            or meta["visibility"] != "public" or meta["archived"] is not False):
        raise ValueError("repository not readable public canary")
    base = meta["default_branch"]
    rows = load_observations(gh("pr", "list", "--repo", repo, "--state", "open",
                                "--limit", str(MAX_PRS + 1), "--json", FIELDS))
    report = plan(rows, base)
    remaining = MAX_EXACT
    for row in report["pull_requests"]:
        if row["disposition"] not in ("inspect_merge_candidate", "inspect_base_update"):
            continue
        if meta.get("delete_branch_on_merge") is not False or meta.get("allow_squash_merge") is not True:
            row["exact_disposition"] = "branch_preservation_or_squash_unverified"
        elif remaining == 0:
            row["exact_disposition"] = "inspection_budget"
        else:
            remaining -= 1
            row["exact_disposition"] = inspect(repo, base, row)
    report["repository"] = repo
    return report


def run(revision, *, home_only=False):
    if not SHA.fullmatch(revision):
        raise ValueError("invalid scanner revision")
    results, incomplete = [], []
    for repo in (PILOT_REPOS[:1] if home_only else PILOT_REPOS):
        try:
            results.append(snapshot(repo))
        except (subprocess.SubprocessError, ValueError, KeyError, TypeError, OSError):
            # Provider exceptions can contain private metadata or credentials.
            incomplete.append(repo)
    return {"schema_version": 1, "mode": "plan_only", "write_authorized": False,
            "scanner_revision": revision, "repositories": results,
            "incomplete_repositories": incomplete}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--home-only", action="store_true",
                        help="Observe only the repository that owns this workflow")
    args = parser.parse_args()
    report = run(args.revision, home_only=args.home_only)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Read-only canaries: {len(report['repositories'])} complete, "
          f"{len(report['incomplete_repositories'])} incomplete; no GitHub writes.")
    return bool(report["incomplete_repositories"])


if __name__ == "__main__":
    raise SystemExit(main())
