"""Find CI check names failing across multiple open PRs or the default branch.

Stdlib-only helper that uses ``gh`` to detect shared base-branch blockers so one
root-cause PR can unblock many failing PRs at once.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from collections import defaultdict
from typing import Any

FAILURE_CONCLUSIONS = frozenset(
    {"FAILURE", "ERROR", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE"}
)


def _check_name(ctx: dict[str, Any]) -> str:
    return str(ctx.get("name") or ctx.get("context") or "").strip()


def _is_failure(ctx: dict[str, Any]) -> bool:
    status = str(ctx.get("conclusion") or ctx.get("state") or "").upper()
    return status in FAILURE_CONCLUSIONS


def find_shared_blockers(
    prs: list[dict[str, Any]],
    main_failures: set[str] | None = None,
    *,
    min_prs: int = 2,
) -> list[dict[str, Any]]:
    """Return failing checks hitting at least ``min_prs`` open PRs or ``main_failures``."""
    main_failed = main_failures or set()
    by_check: dict[str, list[int]] = defaultdict(list)

    for pr in prs:
        if pr.get("isDraft"):
            continue
        number = int(pr["number"])
        seen: set[str] = set()
        for ctx in pr.get("statusCheckRollup") or []:
            if _is_failure(ctx):
                name = _check_name(ctx)
                if name and name not in seen:
                    seen.add(name)
                    by_check[name].append(number)

    blockers: list[dict[str, Any]] = []
    for name in sorted(set(by_check) | main_failed):
        pr_nums = sorted(by_check.get(name, ()))
        on_main = name in main_failed
        if len(pr_nums) >= min_prs or (on_main and pr_nums):
            blockers.append({"check": name, "prs": pr_nums, "on_main": on_main})

    blockers.sort(
        key=lambda item: (-int(item["on_main"]), -len(item["prs"]), item["check"])
    )
    return blockers


def _gh_json(args: list[str]) -> Any:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)} failed: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def fetch_open_prs(repo: str, limit: int = 50) -> list[dict[str, Any]]:
    return _gh_json(
        [
            "pr",
            "list",
            "-R",
            repo,
            "--state",
            "open",
            "--limit",
            str(limit),
            "--json",
            "number,title,isDraft,statusCheckRollup",
        ]
    )


def fetch_main_failures(repo: str, branch: str | None = None) -> set[str]:
    if not branch:
        meta = _gh_json(["api", f"repos/{repo}", "--jq", "{default_branch}"])
        branch = str(meta["default_branch"])
    data = _gh_json(["api", f"repos/{repo}/commits/{branch}/check-runs?per_page=100"])
    failed = {
        str(run["name"]).strip()
        for run in data.get("check_runs", [])
        if str(run.get("conclusion") or "").upper() in FAILURE_CONCLUSIONS
    }
    status = _gh_json(["api", f"repos/{repo}/commits/{branch}/status"])
    for st in status.get("statuses", []):
        if str(st.get("state") or "").upper() in FAILURE_CONCLUSIONS:
            failed.add(str(st["context"]).strip())
    return failed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="GitHub repository in owner/name form")
    parser.add_argument(
        "--min-prs", type=int, default=2, help="Minimum non-draft PRs sharing a failure"
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    prs = fetch_open_prs(args.repo)
    main_failures = fetch_main_failures(args.repo)
    blockers = find_shared_blockers(prs, main_failures, min_prs=args.min_prs)

    if args.json:
        print(json.dumps({"repo": args.repo, "blockers": blockers}, indent=2))
    elif not blockers:
        print(f"{args.repo}: no shared CI blockers found across {len(prs)} open PRs.")
    else:
        print(f"{args.repo}: {len(blockers)} shared CI blocker(s):")
        for item in blockers:
            pr_list = ", ".join(f"#{n}" for n in item["prs"])
            tag = " [on default branch]" if item["on_main"] else ""
            print(f"  - {item['check']}{tag}: {pr_list}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
