#!/usr/bin/env python3
"""Central estate-wide PR auto-merge, rebase, and thread-resolution script."""
import json
import os
import re
import sys
import urllib.error
import urllib.request

API = "https://api.github.com"
GRAPHQL = "https://api.github.com/graphql"
TRUSTED_BOTS = {"dependabot[bot]", "app/dependabot", "renovate[bot]", "app/renovate", "github-actions[bot]"}
REVIEW_BOTS = {"amazon-q-developer", "amazon-q-developer[bot]", "github-actions[bot]", "chatgpt-codex-connector[bot]"}


def gh_request(url, token, method="GET", payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "edithatogo-estate-pr-automerge",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} on {method} {url}: {err_body[:300]}") from exc


def gql(token, query, variables=None):
    res = gh_request(GRAPHQL, token, method="POST", payload={"query": query, "variables": variables or {}})
    if res.get("errors"):
        raise RuntimeError(f"GraphQL errors: {res['errors']}")
    return res["data"]


def list_public_repos(token, owner):
    repos, page = [], 1
    while True:
        batch = gh_request(f"{API}/users/{owner}/repos?type=public&per_page=100&page={page}&sort=full_name", token)
        if not batch:
            break
        repos.extend(r for r in batch if not r.get("archived") and not r.get("disabled"))
        if len(batch) < 100:
            break
        page += 1
    return repos


def dep_key(title):
    m = re.match(r"^(?:build\(deps[^)]*\)|chore\(deps[^)]*\)):\s*bump\s+([^\s]+)", title, re.I)
    return m.group(1).lower() if m else None


def process_repo(token, owner, repo, apply_mode, stats):
    name = repo["name"]
    if not repo.get("allow_auto_merge"):
        if apply_mode:
            gh_request(f"{API}/repos/{owner}/{name}", token, method="PATCH", payload={"allow_auto_merge": True})
            stats["auto_merge_enabled_repos"] += 1
        else:
            print(f"[dry-run] Would enable allow_auto_merge on {owner}/{name}")

    q = """
    query($owner: String!, $name: String!) {
      repository(owner: $owner, name: $name) {
        pullRequests(states: OPEN, first: 50, orderBy: {field: CREATED_AT, direction: DESC}) {
          nodes {
            id
            number
            title
            isDraft
            mergeable
            mergeStateStatus
            headRefOid
            autoMergeRequest { enabledAt }
            author { login }
            comments(last: 3) { nodes { body author { login } } }
            reviewThreads(first: 30) {
              nodes {
                id
                isResolved
                isOutdated
                comments(first: 1) { nodes { author { login } } }
              }
            }
          }
        }
      }
    }
    """
    prs = gql(token, q, {"owner": owner, "name": name})["repository"]["pullRequests"]["nodes"]
    if not prs:
        return

    # 1. Close superseded dependency PRs (never close by age)
    by_dep = {}
    for pr in prs:
        author = (pr.get("author") or {}).get("login", "")
        key = dep_key(pr["title"])
        if key and author in TRUSTED_BOTS:
            by_dep.setdefault(key, []).append(pr)
    superseded_ids = set()
    for key, group in by_dep.items():
        if len(group) > 1:
            group.sort(key=lambda p: p["number"], reverse=True)
            newest = group[0]["number"]
            for old_pr in group[1:]:
                superseded_ids.add(old_pr["number"])
                if apply_mode:
                    gh_request(
                        f"{API}/repos/{owner}/{name}/issues/{old_pr['number']}/comments",
                        token,
                        method="POST",
                        payload={"body": f"Closing as superseded by #{newest}."},
                    )
                    gh_request(
                        f"{API}/repos/{owner}/{name}/pulls/{old_pr['number']}",
                        token,
                        method="PATCH",
                        payload={"state": "closed"},
                    )
                    stats["superseded_closed"] += 1
                else:
                    print(f"[dry-run] Would close superseded {owner}/{name}#{old_pr['number']} (replaced by #{newest})")

    for pr in prs:
        num = pr["number"]
        if num in superseded_ids or pr["isDraft"]:
            continue
        stats["prs_checked"] += 1
        author = (pr.get("author") or {}).get("login", "")

        # 2. Trigger @dependabot rebase / recreate on conflicting dependency PRs
        if pr["mergeable"] == "CONFLICTING" and author in {"dependabot[bot]", "app/dependabot", "dependabot"}:
            last_comment = (pr["comments"]["nodes"][-1]["body"] if pr["comments"]["nodes"] else "").strip()
            cmd = "@dependabot recreate" if last_comment == "@dependabot rebase" else "@dependabot rebase"
            if last_comment != cmd:
                if apply_mode:
                    gh_request(f"{API}/repos/{owner}/{name}/issues/{num}/comments", token, method="POST", payload={"body": cmd})
                    stats["rebases_triggered"] += 1
                else:
                    print(f"[dry-run] Would comment '{cmd}' on {owner}/{name}#{num}")
            continue

        # 3. Resolve outdated automated bot review threads
        for thread in pr["reviewThreads"]["nodes"]:
            if not thread["isResolved"] and thread["isOutdated"]:
                t_author = ((thread["comments"]["nodes"] or [{}])[0].get("author") or {}).get("login", "")
                if t_author in REVIEW_BOTS:
                    if apply_mode:
                        gql(token, "mutation($id: ID!) { resolveReviewThread(input: {threadId: $id}) { thread { id } } }", {"id": thread["id"]})
                        stats["threads_resolved"] += 1
                    else:
                        print(f"[dry-run] Would resolve outdated bot thread on {owner}/{name}#{num}")

        # 4. Auto-approve trusted/own PRs and enable auto-merge or merge if clean
        if author == owner or author in TRUSTED_BOTS:
            if apply_mode:
                try:
                    gh_request(f"{API}/repos/{owner}/{name}/pulls/{num}/reviews", token, method="POST", payload={"event": "APPROVE"})
                    stats["approved"] += 1
                except RuntimeError:
                    pass  # Own PR or already approved
                if not pr["autoMergeRequest"] and pr["mergeable"] == "MERGEABLE":
                    try:
                        gql(
                            token,
                            "mutation($id: ID!) { enablePullRequestAutoMerge(input: {pullRequestId: $id, mergeMethod: SQUASH}) { pullRequest { id } } }",
                            {"id": pr["id"]},
                        )
                        stats["auto_merge_enabled_prs"] += 1
                    except RuntimeError:
                        pass
                if pr["mergeable"] == "MERGEABLE" and pr["mergeStateStatus"] == "CLEAN":
                    try:
                        gh_request(
                            f"{API}/repos/{owner}/{name}/pulls/{num}/merge",
                            token,
                            method="PUT",
                            payload={"merge_method": "squash", "sha": pr["headRefOid"]},
                        )
                        stats["merged"] += 1
                    except RuntimeError:
                        pass
            else:
                print(f"[dry-run] Would evaluate approve/auto-merge/merge for {owner}/{name}#{num} ({pr['mergeStateStatus']})")


def rollout_callers(token, owner, repos, apply_mode, stats):
    caller_path = ".github/workflows/reconcile-prs.yml"
    caller_content = (
        "name: Reconcile PRs\n"
        "on:\n"
        "  pull_request:\n"
        "  schedule:\n"
        "    - cron: '19 */6 * * *'\n"
        "jobs:\n"
        "  reconcile:\n"
        "    uses: edithatogo/repository-standards/.github/workflows/reusable-merge-conflict-reconcile.yml@main\n"
    )
    import base64
    encoded = base64.b64encode(caller_content.encode("utf-8")).decode("ascii")
    for repo in repos:
        name = repo["name"]
        if name == "repository-standards":
            continue
        try:
            gh_request(f"{API}/repos/{owner}/{name}/contents/{caller_path}", token)
            continue
        except RuntimeError:
            pass
        if not apply_mode:
            print(f"[dry-run] Would open rollout PR for {owner}/{name}")
            continue
        # Opt-in rollout placeholder: requires contents:write PAT
        stats["rollout_candidates"] += 1


def main():
    token = os.environ.get("GH_TOKEN", "").strip()
    if not token:
        print("GH_PAT is not configured yet; skipping estate PR automation.")
        return 0
    owner = os.environ.get("PR_OWNER", "edithatogo")
    apply_mode = os.environ.get("APPLY_MODE", "false").lower() == "true"
    do_rollout = os.environ.get("ROLLOUT_CALLERS", "false").lower() == "true"
    repo_limit = int(os.environ.get("REPO_LIMIT", "0") or "0")
    run_number = int(os.environ.get("RUN_NUMBER", "0") or "0")

    repos = list_public_repos(token, owner)
    if repos:
        offset = run_number % len(repos)
        repos = repos[offset:] + repos[:offset]
    if repo_limit > 0:
        repos = repos[:repo_limit]

    stats = {
        "repos": len(repos), "prs_checked": 0, "auto_merge_enabled_repos": 0,
        "superseded_closed": 0, "rebases_triggered": 0, "threads_resolved": 0,
        "approved": 0, "auto_merge_enabled_prs": 0, "merged": 0, "rollout_candidates": 0,
    }
    for repo in repos:
        try:
            process_repo(token, owner, repo, apply_mode, stats)
        except Exception as exc:
            print(f"Warning on {owner}/{repo['name']}: {exc}", file=sys.stderr)
    if do_rollout:
        rollout_callers(token, owner, repos, apply_mode, stats)
    print("Estate PR Auto-Merge Summary:", json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
