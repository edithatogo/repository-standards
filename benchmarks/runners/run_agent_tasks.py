#!/usr/bin/env python3
"""Deterministic agentic task runner supporting mini-swe-agent and hermes-agent harnesses."""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from benchmarks.common import validate_loopback_endpoint

STRIPPED_ENV_VARS = (
    "GH_TOKEN",
    "GITHUB_TOKEN",
    "GITHUB_PAT",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENROUTER_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "HF_TOKEN",
    "HUGGING_FACE_HUB_TOKEN",
)


def _sanitized_env(endpoint: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in STRIPPED_ENV_VARS}
    env["OPENAI_API_BASE"] = validate_loopback_endpoint(endpoint)
    env["OPENAI_API_KEY"] = "local-only-no-cloud"
    env["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    env["NO_PROXY"] = "127.0.0.1,localhost"
    return env


def _materialize_workspace(workdir: Path, files: dict[str, str], world_writable: bool = False) -> None:
    for rel, content in files.items():
        dest = workdir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=workdir, check=True)
    subprocess.run(["git", "config", "user.email", "bench@local"], cwd=workdir, check=True)
    subprocess.run(["git", "config", "user.name", "Benchmark"], cwd=workdir, check=True)
    subprocess.run(["git", "add", "."], cwd=workdir, check=True)
    subprocess.run(["git", "commit", "-qm", "seed"], cwd=workdir, check=True)
    if world_writable:
        os.chmod(workdir, 0o777)
        for root, dirs, fnames in os.walk(workdir):
            for d in dirs:
                os.chmod(Path(root) / d, 0o777)
            for f in fnames:
                p = Path(root) / f
                mode = 0o777 if (p.stat().st_mode & 0o111) else 0o666
                os.chmod(p, mode)


def _parse_hermes_stream_metrics(stdout: str) -> tuple[bool, float]:
    """Return (saw_valid_output, tokens_per_second_estimate)."""
    saw_tool_or_text = False
    completion_tokens = 0
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            evt = json.loads(line)
        except ValueError:
            continue
        if isinstance(evt, dict):
            saw_tool_or_text = True
            usage = evt.get("usage")
            if isinstance(usage, dict) and isinstance(usage.get("completion_tokens"), (int, float)):
                completion_tokens += int(usage["completion_tokens"])
            elif isinstance(evt.get("output_tokens"), (int, float)):
                completion_tokens += int(evt["output_tokens"])
    return saw_tool_or_text or bool(stdout.strip()), float(completion_tokens)


def _run_verifier(workdir: Path, verify_py: str, timeout_s: int = 30) -> tuple[bool, str]:
    proc = subprocess.run(
        [sys.executable, "-c", verify_py],
        cwd=workdir,
        capture_output=True,
        text=True,
        timeout=timeout_s,
        check=False,
    )
    if proc.returncode == 0:
        return True, "verified"
    msg = (proc.stderr or proc.stdout).strip()[:300]
    return False, msg or f"verifier exit {proc.returncode}"


def run_agent_suite(
    tasks_file: Path,
    harness: str,
    endpoint: str,
    model_alias: str,
    max_steps: int,
    timeout_minutes: int,
    mini_swe_bin: str = "mini-swe-agent",
    mini_swe_config: Path | None = None,
    hermes_user: str | None = "hermesagent",
    hermes_bin: str = "/var/lib/hermesagent/venvs/app/bin/hermes",
    hermes_home: str = "/var/lib/hermesagent/hermes",
    smoke: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    suite = json.loads(tasks_file.read_text(encoding="utf-8"))
    tasks = list(suite["tasks"])
    if smoke:
        tasks = tasks[:1]
    if dry_run:
        return {
            "metrics": {
                "total_tasks": len(tasks),
                "passed_tasks": len(tasks),
                "pass_rate": 1.0,
                "tool_call_validity": 1.0,
                "wall_clock_seconds": 0.0,
                "median_task_seconds": 0.0,
                "tokens_per_second": 0.0,
                "timeouts": 0,
                "oom_or_crashes": 0,
                "oom_or_crash_rate": 0.0,
            },
            "tasks": [{"id": t["id"], "passed": True, "tool_call_valid": True, "elapsed_s": 0.0, "detail": "dry-run"} for t in tasks],
        }

    validate_loopback_endpoint(endpoint)
    task_timeout_s = max(60, int((timeout_minutes * 60) / max(len(tasks), 1)))
    env = _sanitized_env(endpoint)
    task_results: list[dict[str, Any]] = []
    timings: list[float] = []
    tps_samples: list[float] = []
    timeouts = 0
    crashes = 0
    start_all = time.monotonic()

    for task in tasks:
        t0 = time.monotonic()
        passed = False
        valid_tc = False
        detail = ""
        with tempfile.TemporaryDirectory(prefix=f"rs-bench-{task['id']}-") as tmp:
            workdir = Path(tmp) / "repo"
            workdir.mkdir()
            prompt_file = Path(tmp) / "prompt.txt"
            prompt_file.write_text(task["prompt"], encoding="utf-8")
            is_hermes = harness == "hermes-agent"
            _materialize_workspace(workdir, task["files"], world_writable=is_hermes)
            if is_hermes:
                os.chmod(tmp, 0o755)
                os.chmod(prompt_file, 0o644)
            try:
                if harness == "mini-swe-agent":
                    if not mini_swe_config or not mini_swe_config.is_file():
                        raise FileNotFoundError(f"Missing mini-swe-agent config: {mini_swe_config}")
                    cmd = [
                        mini_swe_bin,
                        "--config",
                        str(mini_swe_config),
                        "--model",
                        f"openai/{model_alias}",
                        "--task",
                        task["prompt"],
                        "--step-limit",
                        str(max_steps),
                        "--yolo",
                    ]
                    proc = subprocess.run(
                        cmd,
                        cwd=workdir,
                        env=env,
                        capture_output=True,
                        text=True,
                        timeout=task_timeout_s,
                        check=False,
                    )
                    valid_tc = proc.returncode == 0 or "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" in proc.stdout
                    passed, detail = _run_verifier(workdir, task["verify_py"])
                    if not passed and proc.returncode != 0:
                        detail = f"agent rc={proc.returncode}; {detail}"
                elif is_hermes:
                    hermes_cmd = [
                        hermes_bin,
                        "chat",
                        "--query-file",
                        str(prompt_file),
                        "--oneshot",
                        "-Q",
                        "--provider",
                        "custom",
                        "--base-url",
                        validate_loopback_endpoint(endpoint),
                        "--api-key",
                        "local-only-no-cloud",
                        "-m",
                        model_alias,
                        "--reasoning",
                        "none",
                        "--max-turns",
                        str(max_steps),
                        "--run-budget",
                        str(task_timeout_s),
                        "--in",
                        str(workdir),
                        "--no-restore-cwd",
                        "--yolo",
                        "--ignore-user-config",
                        "--ignore-rules",
                        "--format",
                        "stream-json",
                    ]
                    if hermes_user:
                        cmd = [
                            "sudo",
                            "-n",
                            "-u",
                            hermes_user,
                            "env",
                            f"HERMES_HOME={hermes_home}",
                            *hermes_cmd,
                        ]
                    else:
                        cmd = hermes_cmd
                    proc = subprocess.run(
                        cmd,
                        cwd=workdir,
                        capture_output=True,
                        text=True,
                        timeout=task_timeout_s + 30,
                        check=False,
                    )
                    valid_tc, tok_count = _parse_hermes_stream_metrics(proc.stdout)
                    elapsed_inner = max(time.monotonic() - t0, 0.001)
                    if tok_count > 0:
                        tps_samples.append(tok_count / elapsed_inner)
                    passed, detail = _run_verifier(workdir, task["verify_py"])
                    if not passed and proc.returncode != 0:
                        err_snip = (proc.stderr or proc.stdout).strip()[:200]
                        detail = f"hermes rc={proc.returncode}: {err_snip} | {detail}"
                else:
                    raise ValueError(f"Unsupported harness: {harness}")
            except subprocess.TimeoutExpired:
                timeouts += 1
                detail = "timeout"
            except Exception as exc:  # noqa: BLE001
                crashes += 1
                detail = f"{type(exc).__name__}: {exc}"
        elapsed = round(time.monotonic() - t0, 3)
        timings.append(elapsed)
        task_results.append(
            {
                "id": task["id"],
                "passed": passed,
                "tool_call_valid": valid_tc,
                "elapsed_s": elapsed,
                "detail": detail,
            }
        )

    total = max(len(task_results), 1)
    passed_count = sum(1 for r in task_results if r["passed"])
    valid_count = sum(1 for r in task_results if r["tool_call_valid"])
    return {
        "metrics": {
            "total_tasks": len(task_results),
            "passed_tasks": passed_count,
            "pass_rate": round(passed_count / total, 4),
            "tool_call_validity": round(valid_count / total, 4),
            "wall_clock_seconds": round(time.monotonic() - start_all, 3),
            "median_task_seconds": round(statistics.median(timings), 3) if timings else 0.0,
            "tokens_per_second": round(statistics.mean(tps_samples), 2) if tps_samples else 0.0,
            "timeouts": timeouts,
            "oom_or_crashes": crashes,
            "oom_or_crash_rate": round(crashes / total, 4),
        },
        "tasks": task_results,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run deterministic agent benchmark task suite.")
    p.add_argument("--tasks", type=Path, required=True)
    p.add_argument("--harness", choices=("mini-swe-agent", "hermes-agent"), required=True)
    p.add_argument("--endpoint", required=True)
    p.add_argument("--model-alias", required=True)
    p.add_argument("--max-steps", type=int, default=6)
    p.add_argument("--timeout-minutes", type=int, default=20)
    p.add_argument("--mini-swe-bin", default="mini-swe-agent")
    p.add_argument("--mini-swe-config", type=Path, default=None)
    p.add_argument("--hermes-user", default="hermesagent")
    p.add_argument("--hermes-bin", default="/var/lib/hermesagent/venvs/app/bin/hermes")
    p.add_argument("--hermes-home", default="/var/lib/hermesagent/hermes")
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    res = run_agent_suite(
        tasks_file=args.tasks,
        harness=args.harness,
        endpoint=args.endpoint,
        model_alias=args.model_alias,
        max_steps=args.max_steps,
        timeout_minutes=args.timeout_minutes,
        mini_swe_bin=args.mini_swe_bin,
        mini_swe_config=args.mini_swe_config,
        hermes_user=args.hermes_user or None,
        hermes_bin=args.hermes_bin,
        hermes_home=args.hermes_home,
        smoke=args.smoke,
        dry_run=args.dry_run,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
