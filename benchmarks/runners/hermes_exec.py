#!/usr/bin/env python3
"""Direct isolated Hermes AIAgent executor for benchmark tasks (bypasses live gateway)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Execute one benchmark prompt via Hermes AIAgent.")
    p.add_argument("--hermes-repo", default="/var/lib/hermesagent/hermes/hermes-agent")
    p.add_argument("--endpoint", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--workdir", required=True)
    p.add_argument("--prompt-file", type=Path, required=True)
    p.add_argument("--max-steps", type=int, default=6)
    p.add_argument("--timeout-seconds", type=int, default=300)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.hermes_repo not in sys.path:
        sys.path.insert(0, args.hermes_repo)
    from run_agent import AIAgent  # noqa: PLC0415

    prompt = args.prompt_file.read_text(encoding="utf-8")
    tool_calls = 0

    def _on_tool_start(*_a: object, **_kw: object) -> None:
        nonlocal tool_calls
        tool_calls += 1

    agent = AIAgent(
        base_url=args.endpoint,
        api_key="local-only-no-cloud",
        provider="custom",
        model=args.model,
        max_iterations=args.max_steps,
        enabled_toolsets=["terminal", "file"],
        quiet_mode=True,
        skip_context_files=True,
        skip_memory=True,
        skip_background_review=True,
        run_budget_seconds=float(args.timeout_seconds),
        cwd=args.workdir,
        tool_start_callback=_on_tool_start,
        request_overrides={"extra_body": {"chat_template_kwargs": {"enable_thinking": False}}},
    )
    res = agent.run_conversation(prompt)
    completion_tokens = 0
    if isinstance(res, dict):
        usage = res.get("usage")
        if isinstance(usage, dict) and isinstance(usage.get("completion_tokens"), (int, float)):
            completion_tokens = int(usage["completion_tokens"])
        completed = bool(res.get("completed", True))
        final_resp = str(res.get("final_response") or res.get("response") or "")[:400]
    else:
        completed = True
        final_resp = str(res)[:400]

    print(
        json.dumps(
            {
                "completed": completed,
                "tool_calls": tool_calls,
                "completion_tokens": completion_tokens,
                "final_response": final_resp,
            }
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
