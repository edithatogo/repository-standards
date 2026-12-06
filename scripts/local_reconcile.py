#!/usr/bin/env python3
"""Deterministic-first PR/CI reconciler backed by repository-standards core."""

import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

STANDARDS_SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(STANDARDS_SCRIPTS))
import os
import socket

from merge_conflict_controller import (
    HOLD_LABELS,
    MAX_ATTEMPTS,
    MAX_PASSES,
    require_repo,
)

_HOST = socket.gethostname().lower()
HOST_TAG = "nas" if "nas" in _HOST else "win"
MY_CLAIM = f"agent:{HOST_TAG}"
PEER_CLAIM = "agent:win" if HOST_TAG == "nas" else "agent:nas"
STATE_PATH = (
    Path(os.environ.get("HERMES_HOME", "/var/lib/hermesagent/hermes"))
    / "state/reconcile_state.json"
)
REPOS_DIR = (
    Path("/Volume1/AppData/hermesagent/repos")
    if HOST_TAG == "nas"
    else (Path.home() / "hermes_repos")
)
LOCKFILES = {"uv.lock", "pnpm-lock.yaml", "package-lock.json", "Cargo.lock"}

CAREOPS_GRAPHQL = """
query($owner:String!, $name:String!) {
  repository(owner:$owner, name:$name) {
    nameWithOwner
    pullRequests(first:30, states:OPEN, orderBy:{field:UPDATED_AT, direction:DESC}) {
      nodes {
        number title isDraft headRefName baseRefName headRefOid mergeable url
        labels(first:10) { nodes { name } }
        commits(last:1) { nodes { commit { statusCheckRollup { state } } } }
      }
    }
  }
}
"""

PR_GRAPHQL = """
query($owner:String!) {
  repositoryOwner(login:$owner) {
    repositories(first:20, isArchived:false, ownerAffiliations:OWNER, orderBy:{field:PUSHED_AT, direction:DESC}) {
      nodes {
        nameWithOwner
        pullRequests(first:12, states:OPEN, orderBy:{field:UPDATED_AT, direction:DESC}) {
          nodes {
            number title isDraft headRefName baseRefName headRefOid mergeable url
            labels(first:10) { nodes { name } }
            commits(last:1) { nodes { commit { statusCheckRollup { state } } } }
          }
        }
      }
    }
  }
}
"""


def run(cmd, cwd=None, check=True, input_text=None, timeout=120):
    return subprocess.run(
        cmd,
        cwd=cwd,
        input=input_text,
        text=True,
        capture_output=True,
        check=check,
        timeout=timeout,
    )


def load_state():
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text())
    return {"items": {}, "rule_stats": {}, "idle_streak": 0}


def save_state(state):
    from collections import Counter

    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2, sort_keys=True))
    items = state.get("items", {})
    repos = sorted({k.split("#")[0] for k in items})
    outcomes = Counter(v.get("outcome", "unknown") for v in items.values())
    lines = [
        f"# PR & CI Reconciliation Metrics ({HOST_TAG})",
        f"Updated: `{state.get('last_scan_at', 'pending')}` | Idle streak: `{state.get('idle_streak', 0)}`",
        f"- Repos reviewed: **{len(repos)}** | PRs tracked: **{len(items)}**",
        f"- Outcomes: `{dict(outcomes)}`",
        f"- Rule stats: `{state.get('rule_stats', {})}`",
    ]
    (STATE_PATH.parent / "RECONCILE_METRICS.md").write_text("\n".join(lines) + "\n")


def record_rule(state, rule, ok):
    st = state["rule_stats"].setdefault(rule, {"ok": 0, "fail": 0})
    st["ok" if ok else "fail"] += 1


def ranked_rules(state):
    """Self-improvement heuristic: order deterministic rules by historical success rate."""
    defaults = ["clean_merge", "lockfile_regen", "ruff_format"]

    def score(r):
        st = state.get("rule_stats", {}).get(r, {"ok": 1, "fail": 0})
        return (st["ok"] + 1) / (st["ok"] + st["fail"] + 2)

    return sorted(defaults, key=score, reverse=True)


WIN_KEYWORDS = (
    ".net",
    "dotnet",
    "windows",
    "sdk",
    "pbip",
    "power bi",
    "powerbi",
    "msix",
)


def is_windows_pr(pr):
    hay = f"{pr.get('title', '')} {pr.get('headRefName', '')}".lower()
    return any(k in hay for k in WIN_KEYWORDS)


def fetch_failed_ci_tail(repo, head_sha):
    r = run(
        [
            "gh",
            "run",
            "list",
            "-R",
            repo,
            "--commit",
            head_sha,
            "--status",
            "failure",
            "--json",
            "databaseId,name",
            "--limit",
            "1",
        ],
        check=False,
        timeout=20,
    )
    if r.returncode != 0 or not r.stdout.strip():
        return ""
    runs = json.loads(r.stdout)
    if not runs:
        return ""
    rid = str(runs[0]["databaseId"])
    rname = runs[0].get("name", "ci")
    lg = run(
        ["gh", "run", "view", rid, "-R", repo, "--log-failed"], check=False, timeout=25
    )
    tail = "\n".join((lg.stdout or "").splitlines()[-25:])[-800:]
    return f" | ci_fail[{rname}]: {tail}" if tail else f" | ci_fail[{rname}]"


def pr_priority(pr, labels, repo=""):
    """Lower tuple sorts first: careops repos first, then P0 security/hotfix -> P1 normal -> P2 chore/stale."""
    repo_tier = 0 if "careops" in repo.lower() else 1
    low = {l.lower() for l in labels}
    title = (pr.get("title") or "").lower()
    win_boost = 0 if (HOST_TAG == "win" and is_windows_pr(pr)) else 1
    if low & {"security", "urgent", "hotfix"} or "security" in title:
        return (repo_tier, win_boost, 0, pr["number"])
    if low & {"chore", "dependencies", "dependabot", "stale"}:
        return (repo_tier, win_boost, 2, pr["number"])
    return (repo_tier, win_boost, 1, pr["number"])


def should_backoff(state, win_ok, now=None):
    """After 2 empty ticks with solar override off, back off from 15m to 60m."""
    if win_ok or state.get("idle_streak", 0) < 2:
        return False
    last = state.get("last_scan_at")
    if not last:
        return False
    now = now or datetime.now(UTC)
    return (now - datetime.fromisoformat(last)) < timedelta(minutes=55)


def should_skip(state, key, head_sha, labels, pr=None):
    if any(l in HOLD_LABELS for l in labels):
        return True, "held_label"
    if PEER_CLAIM in labels:
        return True, "claimed_by_peer"
    if HOST_TAG == "nas" and pr and is_windows_pr(pr):
        return True, "routed_to_win"
    entry = state["items"].get(key)
    if (
        entry
        and entry.get("head_sha") == head_sha
        and entry.get("attempts", 0) >= MAX_ATTEMPTS
    ):
        return True, "max_attempts_reached"
    return False, None


def bump_attempt(state, key, head_sha, outcome):
    entry = state["items"].get(key, {})
    attempts = (
        (entry.get("attempts", 0) + 1) if entry.get("head_sha") == head_sha else 1
    )
    state["items"][key] = {
        "head_sha": head_sha,
        "attempts": attempts,
        "outcome": outcome,
        "updated_at": datetime.now(UTC).isoformat(),
    }


def ensure_repo(repo):
    require_repo(repo)
    dst = REPOS_DIR / repo.split("/")[1]
    if not (dst / ".git").is_dir():
        run(["gh", "repo", "clone", repo, str(dst)])
    else:
        run(["git", "fetch", "--all", "--prune"], cwd=dst)
        run(["git", "worktree", "prune"], cwd=dst, check=False)
    return dst


def run_repo_tests(repo_dir):
    if (repo_dir / "pyproject.toml").exists() and (repo_dir / "tests").is_dir():
        r = run(["uv", "run", "--frozen", "pytest", "-q"], cwd=repo_dir, check=False)
        return r.returncode == 0, r.stderr[-400:]
    if (repo_dir / "package.json").exists():
        r = run(["pnpm", "test", "--if-present"], cwd=repo_dir, check=False)
        return r.returncode == 0, r.stderr[-400:]
    if (repo_dir / "Cargo.toml").exists():
        r = run(["cargo", "test", "--quiet"], cwd=repo_dir, check=False)
        return r.returncode == 0, r.stderr[-400:]
    return True, "no_local_suite"


def try_deterministic_pr(state, repo, pr):
    """Bounded deterministic merge/lockfile/format reconciliation (max MAX_PASSES)."""
    branch = pr["headRefName"]
    base = pr["baseRefName"]
    if branch in {"main", "master", "production"}:
        return False, "protected_branch"
    repo_dir = ensure_repo(repo)
    run(["git", "checkout", "-B", branch, f"origin/{branch}"], cwd=repo_dir)
    if (repo_dir / ".gitmodules").exists():
        run(
            ["git", "submodule", "update", "--init", "--recursive"],
            cwd=repo_dir,
            check=False,
            timeout=180,
        )

    for _pass in range(MAX_PASSES):
        m = run(
            ["git", "merge", "--no-edit", f"origin/{base}"], cwd=repo_dir, check=False
        )
        if m.returncode == 0:
            record_rule(state, "clean_merge", True)
            ok, msg = run_repo_tests(repo_dir)
            if ok:
                run(["git", "push", "origin", branch], cwd=repo_dir)
                return True, "clean_merge"
            return False, f"tests_failed_after_merge: {msg}"

        conflicts = set(
            run(
                ["git", "diff", "--name-only", "--diff-filter=U"], cwd=repo_dir
            ).stdout.splitlines()
        )
        if conflicts and conflicts.issubset(LOCKFILES):
            for lf in conflicts:
                run(["git", "checkout", "--theirs", lf], cwd=repo_dir)
                if lf == "uv.lock":
                    run(["uv", "lock"], cwd=repo_dir, check=False)
                elif lf == "pnpm-lock.yaml":
                    run(
                        ["pnpm", "install", "--lockfile-only"],
                        cwd=repo_dir,
                        check=False,
                    )
                elif lf == "Cargo.lock":
                    run(["cargo", "generate-lockfile"], cwd=repo_dir, check=False)
            run(["git", "add", *conflicts], cwd=repo_dir)
            run(["git", "commit", "--no-edit"], cwd=repo_dir)
            record_rule(state, "lockfile_regen", True)
            ok, msg = run_repo_tests(repo_dir)
            if ok:
                run(["git", "push", "origin", branch], cwd=repo_dir)
                return True, "lockfile_regen"
            return False, f"tests_failed_after_lockfile: {msg}"

        run(["git", "merge", "--abort"], cwd=repo_dir, check=False)
        record_rule(state, "clean_merge", False)
        break
    return False, "code_conflict_requires_ai"


def classify_with_d1(detail):
    """Optional System One (d1) route hint; fails open if Ollama is unavailable."""
    try:
        r = run(
            [
                "/usr/local/bin/systemone-decide",
                "--model",
                "d1",
                "--state",
                detail[:1500],
                "--choice",
                "route=deterministic_fix,llm_review,ignore|Which handler should process this PR failure?",
            ],
            check=True,
        )
        return json.loads(r.stdout)["answers"]["route"]["choice"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        return "llm_review"


def fetch_conflicting_prs():
    """Fetch careops repos directly first (avoids 502), then top 20 active repos."""
    repos = []
    seen_repos = set()
    for name in ("careops", "careops-sim", "careops-approve", "careops-costing-public"):
        rc = run(
            ["gh", "api", "graphql", "--input", "-"],
            check=False,
            input_text=json.dumps(
                {
                    "query": CAREOPS_GRAPHQL,
                    "variables": {"owner": "edithatogo", "name": name},
                }
            ),
        )
        if rc.returncode == 0 and rc.stdout:
            node = json.loads(rc.stdout).get("data", {}).get("repository")
            if node and node.get("nameWithOwner") not in seen_repos:
                repos.append(node)
                seen_repos.add(node["nameWithOwner"])
    r = run(
        ["gh", "api", "graphql", "--input", "-"],
        check=False,
        input_text=json.dumps(
            {"query": PR_GRAPHQL, "variables": {"owner": "edithatogo"}}
        ),
    )
    if r.returncode == 0 and r.stdout:
        for node in (
            json.loads(r.stdout)
            .get("data", {})
            .get("repositoryOwner", {})
            .get("repositories", {})
            .get("nodes", [])
        ):
            if node and node.get("nameWithOwner") not in seen_repos:
                repos.append(node)
                seen_repos.add(node["nameWithOwner"])
    items = []
    for repo in repos:
        name = repo["nameWithOwner"]
        for pr in repo.get("pullRequests", {}).get("nodes", []):
            rollup = (pr.get("commits", {}).get("nodes") or [{}])[0].get(
                "commit", {}
            ).get("statusCheckRollup") or {}
            ci_failed = rollup.get("state") in {"FAILURE", "ERROR"}
            if pr.get("mergeable") != "CONFLICTING" and not ci_failed:
                continue
            pr["_ci_failed"] = ci_failed
            labels = [n["name"] for n in pr.get("labels", {}).get("nodes", [])]
            if pr.get("isDraft") and "ready-for-ai" not in {l.lower() for l in labels}:
                continue
            items.append((pr_priority(pr, labels, name), name, pr, labels))
    items.sort(key=lambda x: x[0])
    return [(name, pr, labels) for _, name, pr, labels in items]


def self_test():
    st = {
        "items": {},
        "rule_stats": {
            "lockfile_regen": {"ok": 5, "fail": 1},
            "clean_merge": {"ok": 1, "fail": 3},
        },
        "idle_streak": 2,
        "last_scan_at": datetime.now(UTC).isoformat(),
    }
    assert ranked_rules(st)[0] == "lockfile_regen"
    assert should_backoff(st, win_ok=False) is True
    assert should_backoff(st, win_ok=True) is False
    assert pr_priority({"number": 5, "title": "fix"}, ["security"])[2] == 0
    assert (
        pr_priority({"number": 9, "title": "bump"}, ["chore"], "edithatogo/careops")[0]
        == 0
    )
    assert (
        pr_priority({"number": 1, "title": "fix"}, ["security"], "edithatogo/other")[0]
        == 1
    )
    assert pr_priority({"number": 2, "title": "bump"}, ["dependencies"])[2] == 2
    assert (
        is_windows_pr({"title": "Qualify .NET SDK", "headRefName": "fix/win"}) is True
    )
    assert (
        is_windows_pr({"title": "Update ruff config", "headRefName": "chore/ruff"})
        is False
    )
    assert should_skip(st, "r#1", "a" * 40, ["hold"]) == (True, "held_label")
    bump_attempt(st, "r#2", "b" * 40, "fail")
    assert should_skip(st, "r#2", "b" * 40, []) == (False, None)
    bump_attempt(st, "r#2", "b" * 40, "fail")
    assert should_skip(st, "r#2", "b" * 40, []) == (True, "max_attempts_reached")
    assert should_skip(st, "r#2", "c" * 40, []) == (False, None)
    print("SELF_TEST_OK")


def main():
    if "--self-test" in sys.argv:
        return self_test()
    state = load_state()
    win_ok = (not Path("/usr/local/bin/solar-gate").exists()) or (
        run(["/usr/local/bin/solar-gate", "--wake"], check=False).returncode == 0
    )
    if "--dry-run" not in sys.argv and should_backoff(state, win_ok):
        return

    pr_budget = 10 if win_ok else 6
    candidates = fetch_conflicting_prs()
    agent_items = []
    processed = 0

    for repo, pr, labels in candidates:
        if pr_budget <= 0:
            break
        num = pr["number"]
        key = f"{repo}#pr-{num}"
        skip, _ = should_skip(state, key, pr["headRefOid"], labels, pr=pr)
        if skip:
            continue
        pr_budget -= 1
        processed += 1
        if "--dry-run" in sys.argv:
            agent_items.append(
                f"DRY_RUN PR {key} ({pr.get('headRefName')} -> {pr.get('baseRefName')}): {pr.get('title')} | {pr.get('url')}"
            )
            continue
        run(
            [
                "gh",
                "label",
                "create",
                MY_CLAIM,
                "-R",
                repo,
                "--color",
                "1D76DB",
                "--force",
            ],
            check=False,
        )
        run(
            ["gh", "pr", "edit", str(num), "-R", repo, "--add-label", MY_CLAIM],
            check=False,
        )
        ok, detail = try_deterministic_pr(state, repo, pr)
        bump_attempt(state, key, pr["headRefOid"], detail)
        attempts_now = state["items"][key]["attempts"]
        if ok or attempts_now >= MAX_ATTEMPTS:
            run(
                ["gh", "pr", "edit", str(num), "-R", repo, "--remove-label", MY_CLAIM],
                check=False,
            )
        if not ok:
            ci_tail = (
                fetch_failed_ci_tail(repo, pr["headRefOid"])
                if pr.get("_ci_failed")
                else ""
            )
            agent_items.append(
                f"AGENT_REQUIRED {key} [{MY_CLAIM}] ({detail}, d1={classify_with_d1(detail)}): {pr.get('title')} | {pr.get('url')}{ci_tail}"
            )

    if "--dry-run" not in sys.argv:
        state["last_scan_at"] = datetime.now(UTC).isoformat()
        state["idle_streak"] = 0 if processed > 0 else state.get("idle_streak", 0) + 1
        save_state(state)
        if HOST_TAG == "win" and processed > 0:
            run(
                [
                    "hermes",
                    "peer",
                    "dm",
                    "pleiadesnas",
                    f"WIN_RECONCILE: processed={processed}, agent_items={len(agent_items)}",
                ],
                check=False,
                timeout=25,
            )
    if agent_items:
        print("\n".join(agent_items))


if __name__ == "__main__":
    main()
