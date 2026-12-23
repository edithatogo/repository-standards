"""Find CI check names failing across multiple open PRs or the default branch.

Stdlib-only helper that uses ``gh`` to detect shared base-branch blockers so one
root-cause PR can unblock many failing PRs at once.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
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


def extract_main_failures(
    check_run_pages: list[dict[str, Any]],
    status_pages: list[dict[str, Any]],
) -> set[str]:
    """Aggregate failing check-run and commit-status names across paginated responses."""
    failed: set[str] = set()
    for page in check_run_pages:
        for run in page.get("check_runs", []):
            if str(run.get("conclusion") or "").upper() in FAILURE_CONCLUSIONS:
                name = str(run.get("name") or "").strip()
                if name:
                    failed.add(name)
    for page in status_pages:
        for st in page.get("statuses", []):
            if str(st.get("state") or "").upper() in FAILURE_CONCLUSIONS:
                name = str(st.get("context") or "").strip()
                if name:
                    failed.add(name)
    return failed


def _gh_json(args: list[str]) -> Any:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)} failed: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def _gh_pages(endpoint: str) -> list[dict[str, Any]]:
    data = _gh_json(["api", "--paginate", "--slurp", endpoint])
    return data if isinstance(data, list) else [data]


def fetch_open_prs(repo: str, limit: int = 200) -> list[dict[str, Any]]:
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
    check_run_pages = _gh_pages(
        f"repos/{repo}/commits/{branch}/check-runs?per_page=100"
    )
    status_pages = _gh_pages(f"repos/{repo}/commits/{branch}/status?per_page=100")
    return extract_main_failures(check_run_pages, status_pages)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="GitHub repository in owner/name form")
    parser.add_argument(
        "--min-prs", type=int, default=2, help="Minimum non-draft PRs sharing a failure"
    )
    parser.add_argument(
        "--limit", type=int, default=200, help="Maximum number of open PRs to fetch"
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    prs = fetch_open_prs(args.repo, limit=args.limit)
    truncated = len(prs) >= args.limit
    main_failures = fetch_main_failures(args.repo)
    blockers = find_shared_blockers(prs, main_failures, min_prs=args.min_prs)

    if args.json:
        payload: dict[str, Any] = {"repo": args.repo, "blockers": blockers}
        if truncated:
            payload["truncated"] = True
            payload["limit"] = args.limit
        print(json.dumps(payload, indent=2))
    else:
        if truncated:
            print(
                f"Warning: fetched {len(prs)} open PRs (hit --limit {args.limit}); results may be truncated.",
                file=sys.stderr,
            )
        if not blockers:
            print(
                f"{args.repo}: no shared CI blockers found across {len(prs)} open PRs."
            )
        else:
            print(f"{args.repo}: {len(blockers)} shared CI blocker(s):")
            for item in blockers:
                pr_list = ", ".join(f"#{n}" for n in item["prs"])
                tag = " [on default branch]" if item["on_main"] else ""
                print(f"  - {item['check']}{tag}: {pr_list}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
