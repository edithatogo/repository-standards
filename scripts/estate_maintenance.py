#!/usr/bin/env python3
"""Central estate-wide GitHub maintenance streams using GH_PAT."""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

API = "https://api.github.com"


def gh_request(url, token, method="GET", payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "edithatogo-estate-maintenance",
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
        raise RuntimeError(f"HTTP {exc.code} on {method} {url}: {err_body[:240]}") from exc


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


def clean_merged_branches(token, owner, repo, apply_mode, stats):
    name = repo["name"]
    default_branch = repo.get("default_branch", "main")
    if not repo.get("delete_branch_on_merge"):
        if apply_mode:
            gh_request(f"{API}/repos/{owner}/{name}", token, method="PATCH", payload={"delete_branch_on_merge": True})
        stats["delete_on_merge_enabled"] += 1
    branches = gh_request(f"{API}/repos/{owner}/{name}/branches?per_page=100", token)
    for br in branches:
        bname = br["name"]
        if bname == default_branch or br.get("protected"):
            continue
        prs = gh_request(f"{API}/repos/{owner}/{name}/pulls?state=closed&head={owner}:{bname}&per_page=5", token)
        if prs and all(p.get("merged_at") for p in prs):
            if apply_mode:
                try:
                    gh_request(f"{API}/repos/{owner}/{name}/git/refs/heads/{bname}", token, method="DELETE")
                    stats["branches_deleted"] += 1
                except RuntimeError:
                    pass
            else:
                stats["branches_deleted"] += 1


def triage_security_alerts(token, owner, repo, stats):
    name = repo["name"]
    for kind, endpoint in [
        ("dependabot", f"{API}/repos/{owner}/{name}/dependabot/alerts?state=open&per_page=100"),
        ("code_scanning", f"{API}/repos/{owner}/{name}/code-scanning/alerts?state=open&per_page=100"),
        ("secret_scanning", f"{API}/repos/{owner}/{name}/secret-scanning/alerts?state=open&per_page=100"),
    ]:
        try:
            alerts = gh_request(endpoint, token)
        except RuntimeError:
            continue
        for alert in alerts:
            sev = (
                alert.get("security_advisory", {}).get("severity")
                or alert.get("rule", {}).get("security_severity_level")
                or "high"
            ).lower()
            stats["security_alerts"][kind][sev] = stats["security_alerts"][kind].get(sev, 0) + 1


def audit_repo_drift(token, owner, repo, apply_mode, stats):
    name = repo["name"]
    default_branch = repo.get("default_branch", "main")
    drift = []
    if not repo.get("allow_auto_merge"):
        drift.append("allow_auto_merge=false")
        if apply_mode:
            gh_request(f"{API}/repos/{owner}/{name}", token, method="PATCH", payload={"allow_auto_merge": True})
    if not repo.get("delete_branch_on_merge"):
        drift.append("delete_branch_on_merge=false")
    try:
        prot = gh_request(f"{API}/repos/{owner}/{name}/branches/{default_branch}/protection", token)
        if not prot.get("required_signatures", {}).get("enabled"):
            drift.append("signed_commits=false")
    except RuntimeError:
        drift.append("no_branch_protection")
    if drift:
        stats["drift_repos"][name] = drift


def triage_issues(token, owner, repo, apply_mode, stats):
    name = repo["name"]
    issues = gh_request(f"{API}/repos/{owner}/{name}/issues?state=open&per_page=50", token)
    closed_prs = gh_request(f"{API}/repos/{owner}/{name}/pulls?state=closed&per_page=30", token)
    open_prs = gh_request(f"{API}/repos/{owner}/{name}/pulls?state=open&per_page=30", token)

    for issue in issues:
        if "pull_request" in issue:
            continue
        num = issue["number"]
        title_l = issue["title"].lower()
        labels = {lbl["name"].lower() for lbl in issue.get("labels", [])}
        if not labels:
            new_lbl = "security" if "security" in title_l or "cve" in title_l else ("ci" if "ci" in title_l or "workflow" in title_l else "triage")
            if apply_mode:
                try:
                    gh_request(f"{API}/repos/{owner}/{name}/issues/{num}/labels", token, method="POST", payload={"labels": [new_lbl]})
                    stats["issues_labeled"] += 1
                except RuntimeError:
                    pass
        pat = re.compile(rf"(?:fix(?:es)?|close[sd]?|resolve[sd]?)\s+#{num}\b", re.I)
        merged_fix = next((p for p in closed_prs if p.get("merged_at") and pat.search(p.get("body") or "")), None)
        if merged_fix and apply_mode:
            gh_request(f"{API}/repos/{owner}/{name}/issues/{num}/comments", token, method="POST", payload={"body": f"Fixed by merged PR #{merged_fix['number']}."})
            gh_request(f"{API}/repos/{owner}/{name}/issues/{num}", token, method="PATCH", payload={"state": "closed"})
            stats["issues_closed_fixed"] += 1
            continue
        open_match = next((p for p in open_prs if pat.search(p.get("body") or "")), None)
        if open_match:
            stats["issues_linked_open_pr"] += 1


def draft_releases(token, owner, repo, apply_mode, stats):
    name = repo["name"]
    default_branch = repo.get("default_branch", "main")
    releases = gh_request(f"{API}/repos/{owner}/{name}/releases?per_page=5", token)
    published = next((r for r in releases if not r.get("draft")), None)
    since = published["published_at"] if published else None
    pulls = gh_request(f"{API}/repos/{owner}/{name}/pulls?state=closed&base={default_branch}&sort=updated&direction=desc&per_page=30", token)
    merged = [p for p in pulls if p.get("merged_at") and (since is None or p["merged_at"] > since)]
    if not merged:
        return
    notes = "\n".join(f"- {p['title']} (#{p['number']})" for p in merged[:25])
    existing_draft = next((r for r in releases if r.get("draft")), None)
    if apply_mode:
        if existing_draft:
            gh_request(f"{API}/repos/{owner}/{name}/releases/{existing_draft['id']}", token, method="PATCH", payload={"body": notes})
        else:
            gh_request(f"{API}/repos/{owner}/{name}/releases", token, method="POST", payload={"tag_name": "v0.0.0-next", "name": "Upcoming Release (Draft)", "body": notes, "draft": True})
    stats["draft_releases_updated"] += 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stream", default=os.environ.get("STREAM", "all"))
    args = parser.parse_args()

    token = os.environ.get("GH_TOKEN", "").strip()
    if not token:
        print("GH_PAT is not configured yet; skipping estate maintenance.")
        return 0
    owner = os.environ.get("PR_OWNER", "edithatogo")
    apply_mode = os.environ.get("APPLY_MODE", "false").lower() == "true"
    repo_limit = int(os.environ.get("REPO_LIMIT", "0") or "0")
    run_number = int(os.environ.get("RUN_NUMBER", "0") or "0")

    repos = list_public_repos(token, owner)
    if repos:
        offset = run_number % len(repos)
        repos = repos[offset:] + repos[:offset]
    if repo_limit > 0:
        repos = repos[:repo_limit]

    stats = {
        "repos": len(repos),
        "apply_mode": apply_mode,
        "delete_on_merge_enabled": 0,
        "branches_deleted": 0,
        "security_alerts": {"dependabot": {}, "code_scanning": {}, "secret_scanning": {}},
        "drift_repos": {},
        "issues_labeled": 0,
        "issues_closed_fixed": 0,
        "issues_linked_open_pr": 0,
        "draft_releases_updated": 0,
    }
    for repo in repos:
        try:
            if args.stream in ("all", "branches"):
                clean_merged_branches(token, owner, repo, apply_mode, stats)
            if args.stream in ("all", "security"):
                triage_security_alerts(token, owner, repo, stats)
            if args.stream in ("all", "drift"):
                audit_repo_drift(token, owner, repo, apply_mode, stats)
            if args.stream in ("all", "issues"):
                triage_issues(token, owner, repo, apply_mode, stats)
            if args.stream in ("all", "releases"):
                draft_releases(token, owner, repo, apply_mode, stats)
        except Exception as exc:
            print(f"Warning on {owner}/{repo['name']}: {exc}", file=sys.stderr)

    summary = json.dumps(stats, indent=2)
    print(summary)
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as fh:
            fh.write(f"## Estate Maintenance Summary (`{args.stream}`)\n\n```json\n{summary}\n```\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
