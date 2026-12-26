#!/usr/bin/env python3
"""Safely dispatch central 1-job estate workflows in repository-standards if idle."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys

ALLOWED_WORKFLOWS = {
    "estate-pr-automerge.yml",
    "estate-merge-conflicts.yml",
}


def has_active_run(repo: str, workflow: str) -> bool:
    res = subprocess.run(
        [
            "gh",
            "run",
            "list",
            "--repo",
            repo,
            "--workflow",
            workflow,
            "--limit",
            "5",
            "--json",
            "status",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"Failed to list runs for {workflow}: {res.stderr.strip()}")
    runs = json.loads(res.stdout)
    return any(
        r.get("status") in {"queued", "in_progress", "waiting", "pending"} for r in runs
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="edithatogo/repository-standards")
    parser.add_argument("--workflow", required=True, choices=sorted(ALLOWED_WORKFLOWS))
    parser.add_argument(
        "--mode", default="reconcile", help="Mode input for estate-merge-conflicts.yml"
    )
    parser.add_argument("--ref", default="main")
    parser.add_argument(
        "--apply", action="store_true", help="Actually dispatch the workflow"
    )
    args = parser.parse_args(argv)

    if has_active_run(args.repo, args.workflow):
        print(f"SKIP: {args.workflow} already has an active/queued run on {args.repo}")
        return 0

    cmd = [
        "gh",
        "workflow",
        "run",
        args.workflow,
        "--repo",
        args.repo,
        "--ref",
        args.ref,
    ]
    if args.workflow == "estate-merge-conflicts.yml":
        cmd.extend(["-f", f"mode={args.mode}"])
    elif args.workflow == "estate-pr-automerge.yml" and args.apply:
        cmd.extend(["-f", "apply=false"])

    if not args.apply:
        print("[DRY-RUN] WOULD RUN:", " ".join(cmd))
        return 0

    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    sys.stdout.write(res.stdout)
    sys.stderr.write(res.stderr)
    return res.returncode


if __name__ == "__main__":
    sys.exit(main())
