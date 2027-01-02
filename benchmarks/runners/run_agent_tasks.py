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


def _materialize_workspace(workdir: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        dest = workdir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=workdir, check=True)
    subprocess.run(["git", "config", "user.email", "bench@local"], cwd=workdir, check=True)
    subprocess.run(["git", "config", "user.name", "Benchmark"], cwd=workdir, check=True)
    subprocess.run(["git", "add", "."], cwd=workdir, check=True)
    subprocess.run(["git", "commit", "-qm", "seed"], cwd=workdir, check=True)


def _parse_hermes_exec_output(stdout: str) -> tuple[bool, float]:
    """Return (saw_valid_output, completion_tokens) from hermes_exec.py JSON line."""
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            evt = json.loads(line)
        except ValueError:
            continue
        if isinstance(evt, dict) and "completed" in evt:
            tok = evt.get("completion_tokens")
            return bool(evt.get("completed") or evt.get("tool_calls", 0) > 0), float(
                tok if isinstance(tok, (int, float)) else 0.0
            )
    return False, 0.0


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
    hermes_python: str = "/var/lib/hermesagent/venvs/app/bin/python3",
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
            _materialize_workspace(workdir, task["files"])
            chowned = False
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
                    hermes_exec_src = Path(__file__).resolve().parent / "hermes_exec.py"
                    hermes_exec = Path(tmp) / "hermes_exec.py"
                    hermes_exec.write_text(hermes_exec_src.read_text(encoding="utf-8"), encoding="utf-8")
                    hermes_cmd = [
                        hermes_python,
                        str(hermes_exec),
                        "--endpoint",
                        validate_loopback_endpoint(endpoint),
                        "--model",
                        model_alias,
                        "--workdir",
                        str(workdir),
                        "--prompt-file",
                        str(prompt_file),
                        "--max-steps",
                        str(max_steps),
                        "--timeout-seconds",
                        str(task_timeout_s),
                    ]
                    if hermes_user:
                        subprocess.run(
                            ["sudo", "-n", "chown", "-R", f"{hermes_user}:{hermes_user}", tmp],
                            check=True,
                        )
                        chowned = True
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
                        capture_output=True,
                        text=True,
                        timeout=task_timeout_s + 30,
                        check=False,
                    )
                    if chowned:
                        subprocess.run(
                            ["sudo", "-n", "chown", "-R", f"{os.getuid()}:{os.getgid()}", tmp],
                            check=False,
                        )
                        chowned = False
                    valid_tc, tok_count = (
                        _parse_hermes_exec_output(proc.stdout)
                        if proc.returncode == 0
                        else (False, 0.0)
                    )
                    elapsed_inner = max(time.monotonic() - t0, 0.001)
                    if tok_count > 0:
                        tps_samples.append(tok_count / elapsed_inner)
                    passed, detail = _run_verifier(workdir, task["verify_py"])
                    if not passed and proc.returncode != 0:
                        err_snip = (proc.stderr or proc.stdout).strip()[-350:]
                        detail = f"hermes rc={proc.returncode}: {err_snip} | {detail}"
                else:
                    raise ValueError(f"Unsupported harness: {harness}")
            except subprocess.TimeoutExpired:
                timeouts += 1
                detail = "timeout"
            except Exception as exc:  # noqa: BLE001
                crashes += 1
                detail = f"{type(exc).__name__}: {exc}"
            finally:
                if chowned:
                    subprocess.run(
                        ["sudo", "-n", "chown", "-R", f"{os.getuid()}:{os.getgid()}", tmp],
                        check=False,
                    )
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
    p.add_argument("--hermes-python", default="/var/lib/hermesagent/venvs/app/bin/python3")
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
        hermes_python=args.hermes_python,
        hermes_home=args.hermes_home,
        smoke=args.smoke,
        dry_run=args.dry_run,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
