"""Thin, dry-run-first wrapper around lindell/multi-gitter for fleet rollouts.

Runs deterministic scripts, ast-grep autofixes, pinact, or Apache-2.0 OpenRewrite
across owned repositories with bounded concurrency and single-commit PR hygiene.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys


def build_command(
    *,
    repos: list[str],
    branch: str,
    commit_message: str,
    pr_title: str,
    script_path: str,
    apply: bool,
    concurrency: int,
) -> list[str]:
    if concurrency < 1 or concurrency > 8:
        raise ValueError("concurrency must be between 1 and 8")
    if not repos:
        raise ValueError("at least one --repo is required")
    cmd = [
        "multi-gitter",
        "run",
        script_path,
        "-B", branch,
        "-m", commit_message,
        "-t", pr_title,
        "-C", str(concurrency),
        "--skip-forks",
        "--merge-type", "squash",
        "--conflict-strategy", "skip",
    ]
    if not apply:
        cmd.append("--dry-run")
    for repo in repos:
        cmd.extend(["-R", repo])
    return cmd


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", dest="repos", required=True, help="owner/repo (repeatable)")
    parser.add_argument("--script", required=True, help="Deterministic script to run inside each repo root")
    parser.add_argument("--branch", required=True)
    parser.add_argument("--commit-message", required=True)
    parser.add_argument("--pr-title", required=True)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--apply", action="store_true", help="Actually push branches and open PRs (default: --dry-run)")
    parser.add_argument("--receipt", type=Path, default=None, help="Optional JSON receipt output path")
    args = parser.parse_args(argv)

    if shutil.which("multi-gitter") is None:
        print("ERROR: multi-gitter is not installed on PATH (brew install multi-gitter).", file=sys.stderr)
        return 2

    cmd = build_command(
        repos=args.repos,
        branch=args.branch,
        commit_message=args.commit_message,
        pr_title=args.pr_title,
        script_path=args.script,
        apply=args.apply,
        concurrency=args.concurrency,
    )
    proc = subprocess.run(cmd, check=False)
    if args.receipt is not None:
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(
            json.dumps(
                {
                    "apply": args.apply,
                    "concurrency": args.concurrency,
                    "repositories": args.repos,
                    "branch": args.branch,
                    "exit_code": proc.returncode,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
