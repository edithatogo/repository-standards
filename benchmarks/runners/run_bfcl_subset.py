#!/usr/bin/env python3
"""Deterministic OpenAI tools/JSON-schema benchmark runner (loopback llama-server only)."""

from __future__ import annotations

import argparse
import http.client
import json
import statistics
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from benchmarks.common import validate_loopback_endpoint


def _lookup_dotted(obj: dict[str, Any], path: str) -> Any:
    cur: Any = obj
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _post_chat_completion(
    endpoint: str,
    model_alias: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    timeout_s: int = 120,
) -> dict[str, Any]:
    parsed = urlsplit(validate_loopback_endpoint(endpoint))
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 80
    path = f"{parsed.path.rstrip('/')}/chat/completions"
    payload = {
        "model": model_alias,
        "messages": messages,
        "tools": tools,
        "temperature": 0.6,
        "top_p": 0.95,
        "max_tokens": 512,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    body = json.dumps(payload).encode("utf-8")
    conn = http.client.HTTPConnection(host, port, timeout=timeout_s)
    try:
        conn.request(
            "POST",
            path,
            body=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer local-only-no-cloud",
            },
        )
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        if resp.status >= 400:
            raise OSError(f"HTTP {resp.status}: {raw[:200]}")
        return json.loads(raw)
    finally:
        conn.close()


def evaluate_bfcl_response(
    response: dict[str, Any],
    expect: dict[str, Any],
) -> tuple[bool, bool, str]:
    """Return (passed, tool_call_valid, detail)."""
    choices = response.get("choices") or []
    if not choices:
        return False, False, "empty choices"
    message = choices[0].get("message") or {}
    tool_calls = message.get("tool_calls") or []
    content = str(message.get("content") or "")
    mode = expect["mode"]

    if mode == "no_tool":
        if tool_calls:
            return False, False, f"unexpected tool call: {tool_calls}"
        required = expect.get("contains") or []
        ok = all(str(token).lower() in content.lower() for token in required)
        return ok, True, "no_tool ok" if ok else f"missing expected tokens {required} in {content!r}"

    if not tool_calls or not isinstance(tool_calls, list):
        return False, False, "missing tool_calls"
    first = tool_calls[0].get("function") or {}
    fn_name = first.get("name")
    raw_args = first.get("arguments")
    try:
        args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
    except ValueError:
        return False, False, f"invalid JSON arguments: {raw_args!r}"
    if not isinstance(args, dict):
        return False, False, f"arguments not an object: {args!r}"
    if fn_name != expect["name"]:
        return False, True, f"wrong function: got {fn_name}, expected {expect['name']}"

    if "args_exact" in expect:
        if args != expect["args_exact"]:
            return False, True, f"args mismatch: got {args}, expected {expect['args_exact']}"
        return True, True, "exact match"

    for key_path, expected_val in (expect.get("required_paths") or {}).items():
        if _lookup_dotted(args, key_path) != expected_val:
            return False, True, f"path {key_path} mismatch in {args}"
    for key_path, min_len in (expect.get("array_min_len") or {}).items():
        val = _lookup_dotted(args, key_path)
        if not isinstance(val, list) or len(val) < int(min_len):
            return False, True, f"path {key_path} shorter than {min_len} in {args}"
    return True, True, "schema match"


def run_bfcl_suite(
    tasks_file: Path,
    endpoint: str,
    model_alias: str,
    timeout_s: int = 120,
    smoke: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    suite = json.loads(tasks_file.read_text(encoding="utf-8"))
    tasks = list(suite["tasks"])
    if smoke:
        tasks = tasks[:2]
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
        try:
            resp = _post_chat_completion(
                endpoint=endpoint,
                model_alias=model_alias,
                messages=task["messages"],
                tools=task["tools"],
                timeout_s=timeout_s,
            )
            passed, valid_tc, detail = evaluate_bfcl_response(resp, task["expect"])
            t_info = resp.get("timings") or {}
            if isinstance(t_info.get("predicted_per_second"), (int, float)):
                tps_samples.append(float(t_info["predicted_per_second"]))
            else:
                usage = resp.get("usage") or {}
                comp = usage.get("completion_tokens")
                dt = max(time.monotonic() - t0, 0.001)
                if isinstance(comp, (int, float)) and comp > 0:
                    tps_samples.append(float(comp) / dt)
        except TimeoutError:
            timeouts += 1
            detail = "timeout"
        except OSError as exc:
            if "timed out" in str(exc).lower():
                timeouts += 1
                detail = f"timeout: {exc}"
            else:
                crashes += 1
                detail = f"server error: {exc}"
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
    p = argparse.ArgumentParser(description="Run deterministic BFCL-v4 tool-call subset.")
    p.add_argument("--tasks", type=Path, required=True)
    p.add_argument("--endpoint", default="http://127.0.0.1:8080/v1")
    p.add_argument("--model-alias", required=True)
    p.add_argument("--timeout-seconds", type=int, default=120)
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    result = run_bfcl_suite(
        tasks_file=args.tasks,
        endpoint=args.endpoint,
        model_alias=args.model_alias,
        timeout_s=args.timeout_seconds,
        smoke=args.smoke,
        dry_run=args.dry_run,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
