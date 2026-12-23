#!/usr/bin/env python3
"""Central estate-wide PR auto-merge, rebase, and thread-resolution script."""

import json
import os
import posixpath
import re
import sys
import time
import urllib.error
import urllib.request

from pr_automerge_guard import (
    ENABLE_AUTOMERGE_MUTATION,
    REQUIRED_LABEL,
    evaluate_pull_request,
    live_branch_matches,
)

API = "https://api.github.com"
GRAPHQL = "https://api.github.com/graphql"
TRUSTED_BOTS = {
    "dependabot", "dependabot[bot]", "app/dependabot",
    "renovate", "renovate[bot]", "app/renovate",
    "github-actions", "github-actions[bot]",
}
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
    for attempt in range(2):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read().decode("utf-8")
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            if attempt == 0 and exc.code in {502, 503, 504}:
                time.sleep(2)
                continue
            raise RuntimeError(f"HTTP {exc.code} on {method} {url}: {err_body[:300]}") from exc


def gql(token, query, variables=None):
    res = gh_request(GRAPHQL, token, method="POST", payload={"query": query, "variables": variables or {}})
    if res.get("errors"):
        raise RuntimeError(f"GraphQL errors: {res['errors']}")
    return res["data"]


def list_repos(token, owner, *, include_private=False):
    repos, page = [], 1
    while True:
        if include_private:
            url = f"{API}/user/repos?affiliation=owner&per_page=100&page={page}&sort=full_name"
        else:
            url = f"{API}/users/{owner}/repos?type=public&per_page=100&page={page}&sort=full_name"
        batch = gh_request(url, token)
        if not batch:
            break
        repos.extend(
            r for r in batch
            if (r.get("owner") or {}).get("login", owner).lower() == owner.lower()
            and not r.get("archived") and not r.get("disabled")
        )
        if len(batch) < 100:
            break
        page += 1
    return repos


def list_public_repos(token, owner):
    return list_repos(token, owner, include_private=False)


def dep_update_info(pr):
    title = pr.get("title", "")
    m = re.match(
        r"^(?:(?:build|chore|fix)\(deps[^)]*\):\s*)?(?:bump\s+([^\s]+)(?:\s+from\s+[^\s]+)?\s+to\s+([^\s]+)|update\s+(?:dependency\s+)?([^\s]+)(?:\s+action)?\s+to\s+([^\s]+))",
        title,
        re.I,
    )
    if not m:
        return None
    pkg = (m.group(1) or m.group(3)).lower()
    target_ver = (m.group(2) or m.group(4)).lstrip("v")
    if pkg in {"the", "all"} or not target_ver:
        return None
    base_ref = pr.get("baseRefName")
    file_nodes = (pr.get("files") or {}).get("nodes") or []
    if not base_ref or not file_nodes:
        return None
    dirs = tuple(sorted({posixpath.dirname(f["path"]) for f in file_nodes if f.get("path")}))
    if not dirs:
        return None
    return (pkg, base_ref, dirs), target_ver


def _already_approved_head(pr, owner):
    if pr.get("reviewDecision") == "APPROVED":
        return True
    head_oid = pr.get("headRefOid")
    for review in ((pr.get("latestReviews") or {}).get("nodes") or []):
        if (
            review.get("state") == "APPROVED"
            and (review.get("author") or {}).get("login") == owner
            and (review.get("commit") or {}).get("oid") == head_oid
        ):
            return True
    return False


def _repo_label(owner, repo):
    return f"{owner}/[private]" if repo.get("private") else f"{owner}/{repo['name']}"


def _pr_label(owner, repo, number):
    return f"{owner}/[private]" if repo.get("private") else f"{owner}/{repo['name']}#{number}"


def _live_base_ref_matches(pr, expected_branch):
    """Verify PR targets expected branch with a valid tip OID without failing on stale baseRefOid."""
    if pr.get("baseRefName") != expected_branch:
        return False
    ref = pr.get("baseRef")
    if not isinstance(ref, dict) or ref.get("prefix") != "refs/heads/" or ref.get("name") != expected_branch:
        return False
    target = ref.get("target")
    oid = target.get("oid") if isinstance(target, dict) else None
    return isinstance(oid, str) and bool(re.fullmatch(r"[0-9a-f]{40}", oid)) and oid != "0" * 40


def process_repo(token, owner, repo, apply_mode, stats, *, skip_private_rebases=True, update_behind=False):
    name = repo["name"]
    if repo.get("open_issues_count") == 0:
        return

    q = """
    query($owner: String!, $name: String!) {
      repository(owner: $owner, name: $name) {
        autoMergeAllowed
        pullRequests(states: OPEN, first: 50, orderBy: {field: CREATED_AT, direction: DESC}) {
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
            headRef { name prefix target { oid } }
            mergeable
            mergeStateStatus
            headRefOid
            autoMergeRequest { enabledAt mergeMethod }
            reviewDecision
            latestReviews(first: 20) {
              nodes { state author { login } commit { oid } }
            }
            author { login }
            labels(first: 50) {
              pageInfo { hasNextPage }
              nodes { name }
            }
            files(first: 20) {
              nodes { path }
            }
            comments(last: 3) { nodes { body author { login } } }
            reviewThreads(first: 100) {
              pageInfo { hasNextPage }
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
    repo_data = gql(token, q, {"owner": owner, "name": name})["repository"]
    prs = repo_data["pullRequests"]["nodes"]
    if not prs:
        return
    if not repo_data.get("autoMergeAllowed"):
        if apply_mode:
            gh_request(f"{API}/repos/{owner}/{name}", token, method="PATCH", payload={"allow_auto_merge": True})
            stats["auto_merge_enabled_repos"] += 1
        else:
            print(f"[dry-run] Would enable allow_auto_merge on {_repo_label(owner, repo)}")

    # 1. Close superseded dependency PRs (matching dependency, base branch, and manifest directory scope)
    by_dep = {}
    for pr in prs:
        author = (pr.get("author") or {}).get("login", "")
        if author not in TRUSTED_BOTS:
            continue
        info = dep_update_info(pr)
        if info:
            scope_key, target_ver = info
            by_dep.setdefault(scope_key, []).append((pr, target_ver))
    superseded_ids = set()
    for group in by_dep.values():
        if len(group) > 1:
            group.sort(key=lambda item: item[0]["number"], reverse=True)
            newest_pr, newest_ver = group[0]
            newest = newest_pr["number"]
            for old_pr, old_ver in group[1:]:
                if not newest_ver or not old_ver:
                    continue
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
                    print(f"[dry-run] Would close superseded {_pr_label(owner, repo, old_pr['number'])}")

    for pr in prs:
        num = pr["number"]
        if num in superseded_ids or pr["isDraft"]:
            continue
        stats["prs_checked"] += 1
        author = (pr.get("author") or {}).get("login", "")

        # 2. Trigger @dependabot rebase / recreate on conflicting dependency PRs
        if pr["mergeable"] == "CONFLICTING" and author in {"dependabot[bot]", "app/dependabot", "dependabot"}:
            if repo.get("private") and skip_private_rebases:
                continue
            last_comment = (pr["comments"]["nodes"][-1]["body"] if pr["comments"]["nodes"] else "").strip()
            cmd = "@dependabot recreate" if last_comment == "@dependabot rebase" else "@dependabot rebase"
            if last_comment != cmd:
                if apply_mode:
                    gh_request(f"{API}/repos/{owner}/{name}/issues/{num}/comments", token, method="POST", payload={"body": cmd})
                    stats["rebases_triggered"] += 1
                else:
                    print(f"[dry-run] Would comment '{cmd}' on {_pr_label(owner, repo, num)}")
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
                        print(f"[dry-run] Would resolve outdated bot thread on {_pr_label(owner, repo, num)}")

        # 4. Auto-approve trusted/own PRs and enable auto-merge or merge if clean
        default_branch = repo.get("default_branch") or "main"
        if name == "repository-standards" or author == owner:
            if name != "repository-standards" and pr.get("mergeStateStatus") == "BEHIND":
                labels_conn = pr.get("labels") or {}
                label_names = {
                    (node.get("name") or "").strip().lower()
                    for node in (labels_conn.get("nodes") or [])
                    if isinstance(node, dict)
                }
                threads_info = pr.get("reviewThreads") or {}
                unresolved = any(not t["isResolved"] for t in threads_info.get("nodes") or [])
                if (
                    not _live_base_ref_matches(pr, default_branch)
                    or not live_branch_matches(pr, "headRef")
                    or pr.get("isCrossRepository") is not False
                    or (labels_conn.get("pageInfo") or {}).get("hasNextPage")
                    or REQUIRED_LABEL.lower() not in label_names
                    or (threads_info.get("pageInfo") or {}).get("hasNextPage")
                    or unresolved
                ):
                    continue
            else:
                decision, _ = evaluate_pull_request(pr, expected_owner=owner, base_branch=default_branch)
                if not decision["eligible"]:
                    continue
        elif author in TRUSTED_BOTS:
            if (
                pr.get("mergeStateStatus") not in ("CLEAN", "BLOCKED", "BEHIND")
                or not _live_base_ref_matches(pr, default_branch)
                or not live_branch_matches(pr, "headRef")
            ):
                continue
            threads_info = pr.get("reviewThreads") or {}
            if (threads_info.get("pageInfo") or {}).get("hasNextPage"):
                continue
            unresolved = any(not t["isResolved"] for t in threads_info.get("nodes") or [])
            if pr.get("isCrossRepository") is not False or unresolved:
                continue
        else:
            continue

        if apply_mode:
            if not _already_approved_head(pr, owner):
                try:
                    gh_request(f"{API}/repos/{owner}/{name}/pulls/{num}/reviews", token, method="POST", payload={"event": "APPROVE", "commit_id": pr["headRefOid"]})
                    stats["approved"] += 1
                except RuntimeError:
                    pass  # Own PR or already approved
            if not pr["autoMergeRequest"] and pr["mergeable"] == "MERGEABLE":
                try:
                    gql(
                        token,
                        ENABLE_AUTOMERGE_MUTATION,
                        {"pullRequestId": pr["id"], "expectedHeadOid": pr["headRefOid"]},
                    )
                    stats["auto_merge_enabled_prs"] += 1
                except RuntimeError:
                    pass
            if (
                update_behind
                and not (repo.get("private") and skip_private_rebases)
                and pr["mergeable"] == "MERGEABLE"
                and pr["mergeStateStatus"] == "BEHIND"
            ):
                try:
                    gh_request(
                        f"{API}/repos/{owner}/{name}/pulls/{num}/update-branch",
                        token,
                        method="PUT",
                        payload={"expected_head_sha": pr["headRefOid"]},
                    )
                    stats["branches_updated"] = stats.get("branches_updated", 0) + 1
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
            print(f"[dry-run] Would evaluate approve/auto-merge/merge for {_pr_label(owner, repo, num)} ({pr['mergeStateStatus']})")


def rollout_callers(token, owner, repos, apply_mode, stats):
    caller_path = ".github/workflows/reconcile-prs.yml"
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
            print(f"[dry-run] Would open rollout PR for {_repo_label(owner, repo)}")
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
    include_private = os.environ.get("INCLUDE_PRIVATE", "false").lower() == "true"
    skip_private_rebases = os.environ.get("SKIP_PRIVATE_REBASES", "true").lower() != "false"
    update_behind = os.environ.get("UPDATE_BEHIND_PRS", "true").lower() != "false"
    repo_limit = int(os.environ.get("REPO_LIMIT", "0") or "0")
    run_number = int(os.environ.get("RUN_NUMBER", "0") or "0")

    repos = list_repos(token, owner, include_private=include_private)
    if repos:
        offset = run_number % len(repos)
        repos = repos[offset:] + repos[:offset]
    if repo_limit > 0:
        repos = repos[:repo_limit]

    stats = {
        "repos": len(repos), "prs_checked": 0, "auto_merge_enabled_repos": 0,
        "superseded_closed": 0, "rebases_triggered": 0, "threads_resolved": 0,
        "approved": 0, "auto_merge_enabled_prs": 0, "branches_updated": 0, "merged": 0, "rollout_candidates": 0,
    }
    for repo in repos:
        try:
            process_repo(token, owner, repo, apply_mode, stats, skip_private_rebases=skip_private_rebases, update_behind=update_behind)
        except Exception as exc:
            if repo.get("private"):
                print(f"Warning on {_repo_label(owner, repo)}: {type(exc).__name__}", file=sys.stderr)
            else:
                print(f"Warning on {_repo_label(owner, repo)}: {exc}", file=sys.stderr)
            msg = str(exc).lower()
            if "rate_limited" in msg or "rate limit" in msg:
                print("Stopping sweep early due to API rate limit.", file=sys.stderr)
                break
    if do_rollout:
        rollout_callers(token, owner, repos, apply_mode, stats)
    print("Estate PR Auto-Merge Summary:", json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
