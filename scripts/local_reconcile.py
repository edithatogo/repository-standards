#!/usr/bin/env python3
"""Deterministic-first PR/CI reconciler backed by repository-standards core."""

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

STANDARDS_SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(STANDARDS_SCRIPTS))
from merge_conflict_controller import (
    HOLD_LABELS,
    MAX_ATTEMPTS,
    MAX_PASSES,
    require_repo,
)

STATE_PATH = Path("/var/lib/hermesagent/hermes/state/reconcile_state.json")
REPOS_DIR = Path("/Volume1/AppData/hermesagent/repos")
LOCKFILES = {"uv.lock", "pnpm-lock.yaml", "package-lock.json", "Cargo.lock"}


def run(cmd, cwd=None, check=True):
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=check)


def load_state():
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text())
    return {"items": {}, "rule_stats": {}}


def save_state(state):
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2, sort_keys=True))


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


def should_skip(state, key, head_sha, labels):
    if any(l in HOLD_LABELS for l in labels):
        return True, "held_label"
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
        "updated_at": datetime.now(timezone.utc).isoformat(),  # noqa: UP017,
    }


def ensure_repo(repo):
    require_repo(repo)
    dst = REPOS_DIR / repo.split("/")[1]
    if not (dst / ".git").is_dir():
        run(["gh", "repo", "clone", repo, str(dst)])
    else:
        run(["git", "fetch", "--all", "--prune"], cwd=dst)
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


def self_test():
    st = {
        "items": {},
        "rule_stats": {
            "lockfile_regen": {"ok": 5, "fail": 1},
            "clean_merge": {"ok": 1, "fail": 3},
        },
    }
    assert ranked_rules(st)[0] == "lockfile_regen"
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
    repos = run(
        [
            "gh",
            "repo",
            "list",
            "edithatogo",
            "--no-archived",
            "--limit",
            "50",
            "--json",
            "nameWithOwner",
            "-q",
            ".[].nameWithOwner",
        ]
    ).stdout.splitlines()
    agent_items = []
    pr_budget = 2

    for repo in repos:
        if pr_budget <= 0:
            break
        prs_raw = run(
            [
                "gh",
                "pr",
                "list",
                "-R",
                repo,
                "--state",
                "open",
                "--json",
                "number,title,headRefName,baseRefName,headRefOid,mergeable,labels,url",
            ],
            check=False,
        ).stdout
        if not prs_raw:
            continue
        for pr in json.loads(prs_raw):
            if pr_budget <= 0:
                break
            if pr.get("mergeable") != "CONFLICTING":
                continue
            num = pr["number"]
            key = f"{repo}#pr-{num}"
            labels = [l["name"] for l in pr.get("labels", [])]
            skip, _ = should_skip(state, key, pr["headRefOid"], labels)
            if skip:
                continue
            pr_budget -= 1
            if "--dry-run" in sys.argv:
                agent_items.append(
                    f"DRY_RUN PR {key} ({pr.get('headRefName')} -> {pr.get('baseRefName')}): {pr.get('title')} | {pr.get('url')}"
                )
                continue
            ok, detail = try_deterministic_pr(state, repo, pr)
            bump_attempt(state, key, pr["headRefOid"], detail)
            if not ok:
                agent_items.append(
                    f"AGENT_REQUIRED {key} ({detail}): {pr.get('title')} | {pr.get('url')}"
                )

    if "--dry-run" not in sys.argv:
        save_state(state)
    if agent_items:
        print("\n".join(agent_items))


if __name__ == "__main__":
    main()
