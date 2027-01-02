#!/usr/bin/env python3
"""End-to-end orchestrator launching GitHub Actions and pleiadesnas tracks concurrently."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time

from benchmarks.common import DEFAULT_MATRIX_PATH, DEFAULT_RESULTS_DIR, REPO_ROOT


def _ensure_branch(branch: str) -> None:
    check = subprocess.run(
        ["git", "ls-remote", "--exit-code", "--heads", "origin", branch],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if check.returncode != 0:
        subprocess.run(["git", "fetch", "origin", "main"], cwd=REPO_ROOT, check=True)
        subprocess.run(["git", "push", "origin", f"FETCH_HEAD:refs/heads/{branch}"], cwd=REPO_ROOT, check=True)


def _trigger_github_track(branch: str, max_cells: int, smoke: bool, models: str, benchmarks: str) -> None:
    cmd = [
        "gh",
        "workflow",
        "run",
        "model-benchmark-suite.yml",
        "--ref",
        "main",
        "-f",
        f"benchmark_branch={branch}",
        "-f",
        f"max_cells_per_run={max_cells}",
        "-f",
        f"smoke_mode={'true' if smoke else 'false'}",
        "-f",
        f"auto_chain={'false' if smoke else 'true'}",
        "-f",
        f"auto_publish={'false' if smoke else 'true'}",
    ]
    if models:
        cmd.extend(["-f", f"models_filter={models}"])
    if benchmarks:
        cmd.extend(["-f", f"benchmarks_filter={benchmarks}"])
    subprocess.run(cmd, cwd=REPO_ROOT, check=True)


def _github_queue_remaining(branch: str) -> int:
    subprocess.run(["git", "fetch", "origin", branch], cwd=REPO_ROOT, check=False)
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "benchmarks.plan",
            "--matrix",
            str(DEFAULT_MATRIX_PATH),
            "--results-dir",
            str(DEFAULT_RESULTS_DIR),
            "--target",
            "github-runner",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout)
    return int(data["summary"]["missing_cells"])


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Orchestrate dual-target local-model benchmarks.")
    p.add_argument("--branch", default="benchmarks/local-model-runs")
    p.add_argument("--max-cells-per-run", type=int, default=4)
    p.add_argument("--models", default="")
    p.add_argument("--benchmarks", default="")
    p.add_argument("--trigger-github", action="store_true")
    p.add_argument("--nas-track", action="store_true")
    p.add_argument("--wait-and-publish", action="store_true")
    p.add_argument("--post-hf", action="store_true")
    p.add_argument("--poll-seconds", type=int, default=60)
    p.add_argument("--smoke", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    _ensure_branch(args.branch)

    if args.trigger_github:
        _trigger_github_track(args.branch, args.max_cells_per_run, args.smoke, args.models, args.benchmarks)
        print(f"Triggered GitHub Actions benchmark track on {args.branch}.", flush=True)

    if args.nas_track:
        cmd = [
            sys.executable,
            "-m",
            "benchmarks.run_nas",
            "--branch",
            args.branch,
        ]
        if args.models:
            cmd.extend(["--model", args.models])
        if args.benchmarks:
            cmd.extend(["--benchmark", args.benchmarks])
        if args.smoke:
            cmd.append("--smoke")
        subprocess.run(cmd, cwd=REPO_ROOT, check=True)

    if args.wait_and_publish and not args.smoke:
        while True:
            rem = _github_queue_remaining(args.branch)
            print(f"Remaining github-runner cells: {rem}", flush=True)
            if rem == 0:
                break
            time.sleep(args.poll_seconds)

        subprocess.run(
            [
                sys.executable,
                "-m",
                "benchmarks.publish",
                "--apply-promotion",
                "--open-pr",
            ],
            cwd=REPO_ROOT,
            check=True,
        )
        if args.post_hf:
            subprocess.run(
                [sys.executable, "-m", "benchmarks.post_hf_comments"],
                cwd=REPO_ROOT,
                check=True,
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
