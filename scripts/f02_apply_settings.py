"""Personal-account F02 repository settings reconciler (dry-run by default).

Replaces GitHub Safe-Settings (which strictly requires a GitHub Organization)
using direct `gh api` calls under the solo-maintainer contract.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from typing import Any

STANDARD_REPO_PATCH: dict[str, Any] = {
    "allow_merge_commit": False,
    "allow_rebase_merge": False,
    "allow_squash_merge": True,
    "allow_auto_merge": True,
    "allow_update_branch": True,
    # Preserve branch retention contract checked by scripts/pr_cron_pilot.py settings_verified().
    "delete_branch_on_merge": False,
    "has_wiki": False,
    "has_projects": False,
}


def reconcile_repo(repo: str, apply: bool) -> dict[str, Any]:
    proc = subprocess.run(
        ["gh", "api", f"repos/{repo}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return {"repo": repo, "status": "error", "error": proc.stderr.strip()[:200]}
    current = json.loads(proc.stdout)
    drift = {
        key: {"current": current.get(key), "desired": desired}
        for key, desired in STANDARD_REPO_PATCH.items()
        if current.get(key) != desired
    }
    if not drift:
        return {"repo": repo, "status": "compliant", "drift": {}}
    if not apply:
        return {"repo": repo, "status": "drift_detected", "drift": drift}
    patch_proc = subprocess.run(
        ["gh", "api", f"repos/{repo}", "-X", "PATCH", "--input", "-"],
        input=json.dumps(STANDARD_REPO_PATCH),
        capture_output=True,
        text=True,
        check=False,
    )
    if patch_proc.returncode != 0:
        return {"repo": repo, "status": "apply_failed", "drift": drift, "error": patch_proc.stderr.strip()[:200]}
    return {"repo": repo, "status": "applied", "drift": drift}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", dest="repos", required=True, help="owner/repo (repeatable)")
    parser.add_argument("--apply", action="store_true", help="Apply settings patches (default: dry-run)")
    args = parser.parse_args(argv)

    results = [reconcile_repo(repo, apply=args.apply) for repo in args.repos]
    print(json.dumps({"apply": args.apply, "results": results}, indent=2))
    return 1 if any(r["status"] in ("error", "apply_failed") for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
