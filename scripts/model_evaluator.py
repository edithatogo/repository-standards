#!/usr/bin/env python3
"""Episodic search -> evaluate -> compare -> update heuristic for Hermes free cloud models."""

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import yaml

HERMES_DIR = Path("/Volume1/AppData/hermesagent/hermes")
ENV_PATH = HERMES_DIR / ".env"
CFG_PATH = HERMES_DIR / "config.yaml"
STATE_PATH = Path("/var/lib/hermesagent/hermes/state/model_eval_state.json")
REPORT_PATH = Path("/Volume1/DockerAppData/LlamaCppDocker/MODEL_EVAL.md")

NIM_BASE = "https://integrate.api.nvidia.com/v1"
OR_BASE = "https://openrouter.ai/api/v1"

# Skip non-chat/safety/embedding models when scanning provider catalogs
SKIP_RE = re.compile(
    r"embed|safety|guard|rerank|whisper|tts|parakeet|riva|bge|clip|vision-only",
    re.IGNORECASE,
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "gh_pr_comment",
            "description": "Post a brief triage comment on a GitHub PR.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pr_number": {"type": "integer"},
                    "status": {"type": "string"},
                    "summary": {"type": "string"},
                },
                "required": ["pr_number", "status", "summary"],
            },
        },
    }
]


def load_env() -> dict:
    env = dict(os.environ)
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def capability_tier(model_id: str) -> int:
    """Heuristic capability rank (higher = stronger flagship model)."""
    s = model_id.lower()
    if "1t" in s or "ultra-550b" in s or "large-4" in s:
        return 100
    if "k3" in s or "k2.5" in s or "480b" in s or "405b" in s or "v3.2" in s:
        return 90
    if "super" in s or "120b" in s or "pro" in s or "glm-5" in s:
        return 80
    if "35b" in s or "31b" in s or "30b" in s or "flash" in s:
        return 60
    return 40


def score_result(r: dict) -> float:
    """Rank passing tool-call models by capability tier first, then latency."""
    if not r.get("tool_ok"):
        return -1.0
    latency_penalty = min(r.get("elapsed_s", 30.0), 30.0) * 0.5
    return capability_tier(r["model"]) - latency_penalty


def fetch_models(
    base_url: str, api_key: str, free_suffix_only: bool = False
) -> list[str]:
    headers = {"User-Agent": "hermes-model-eval"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(f"{base_url}/models", headers=headers)
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.load(r).get("data", [])
    out = []
    for m in data:
        mid = m["id"]
        if SKIP_RE.search(mid):
            continue
        if free_suffix_only and ":free" not in mid:
            continue
        out.append(mid)
    out.sort(key=lambda m: (capability_tier(m), m), reverse=True)
    return out


def probe_model(provider: str, base_url: str, api_key: str, model: str) -> dict:
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "You are a concise GitHub PR triage assistant.",
            },
            {
                "role": "user",
                "content": "PR #323 adds scripts/local_reconcile.py with ruff checks passing. Call gh_pr_comment with pr_number=323.",
            },
        ],
        "tools": TOOLS,
        "tool_choice": "auto",
        "max_tokens": 512,
        "temperature": 0.0,
    }
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "hermes-model-eval",
        },
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=35) as r:
            body = json.load(r)
        elapsed = round(time.monotonic() - t0, 2)
        msg = body["choices"][0]["message"]
        tool_ok = bool(msg.get("tool_calls"))
        return {
            "provider": provider,
            "model": model,
            "elapsed_s": elapsed,
            "tool_ok": tool_ok,
            "error": "",
        }
    except (OSError, urllib.error.URLError, ValueError, KeyError) as e:
        return {
            "provider": provider,
            "model": model,
            "elapsed_s": round(time.monotonic() - t0, 2),
            "tool_ok": False,
            "error": str(e)[:120],
        }


def apply_winners(nim_best: dict | None, or_best: dict | None) -> bool:
    cfg = yaml.safe_load(CFG_PATH.read_text())
    changed = False
    if nim_best and nim_best["tool_ok"]:
        desired_primary = {"default": nim_best["model"], "provider": "nvidia"}
        if cfg.get("model") != desired_primary:
            cfg["model"] = desired_primary
            changed = True
    # Preserve Groq, Google, NIM, and local 11435 contingencies; only refresh top OpenRouter :free entry
    fb = list(cfg.get("fallback_model", []))
    if or_best and or_best["tool_ok"]:
        or_idxs = [i for i, e in enumerate(fb) if e.get("provider") == "openrouter"]
        top_or = {"provider": "openrouter", "model": or_best["model"]}
        if or_idxs and fb[or_idxs[0]] != top_or:
            fb[or_idxs[0]] = top_or
            cfg["fallback_model"] = fb
            changed = True
    if changed:
        CFG_PATH.write_text(yaml.safe_dump(cfg, sort_keys=False))
        subprocess.run(
            ["systemctl", "restart", "hermesagent.service", "hermes-gateway.service"],
            check=False,
        )
    return changed


def self_test():
    assert capability_tier("mistralai/mistral-large-4-1t-a52b") == 100
    assert capability_tier("nvidia/nemotron-3-ultra-550b-a55b") == 100
    assert score_result(
        {
            "model": "mistralai/mistral-large-4-1t-a52b",
            "tool_ok": True,
            "elapsed_s": 2.0,
        }
    ) > score_result({"model": "z-ai/glm-5.3-flash", "tool_ok": True, "elapsed_s": 1.0})
    assert (
        score_result(
            {
                "model": "mistralai/mistral-large-4-1t-a52b",
                "tool_ok": False,
                "elapsed_s": 1.0,
            }
        )
        < 0
    )
    print("SELF_TEST_OK")


def main():
    if "--self-test" in sys.argv:
        return self_test()
    env = load_env()
    nim_key = env.get("NVIDIA_API_KEY", "")
    or_key = env.get("OPENROUTER_API_KEY", "")

    results = []
    # Respect NIM 40 RPM: test at most top 5 flagship candidates with 1.5s spacing
    if nim_key:
        for m in fetch_models(NIM_BASE, nim_key)[:5]:
            r = probe_model("nvidia", NIM_BASE, nim_key, m)
            r["score"] = round(score_result(r), 2)
            results.append(r)
            time.sleep(1.5)
    if or_key:
        for m in fetch_models(OR_BASE, or_key, free_suffix_only=True)[:3]:
            r = probe_model("openrouter", OR_BASE, or_key, m)
            r["score"] = round(score_result(r), 2)
            results.append(r)
            time.sleep(1.0)

    nim_ok = sorted(
        [r for r in results if r["provider"] == "nvidia" and r["tool_ok"]],
        key=lambda x: x["score"],
        reverse=True,
    )
    or_ok = sorted(
        [r for r in results if r["provider"] == "openrouter" and r["tool_ok"]],
        key=lambda x: x["score"],
        reverse=True,
    )
    nim_best = nim_ok[0] if nim_ok else None
    or_best = or_ok[0] if or_ok else None

    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(
        json.dumps(
            {
                "evaluated_at": datetime.now(UTC).isoformat(),
                "nim_best": nim_best,
                "or_best": or_best,
                "results": results,
            },
            indent=2,
        )
    )

    lines = [
        "# Episodic Free Cloud Model Evaluation",
        "",
        f"Evaluated: `{datetime.now(UTC).isoformat()}`",
        "",
        "| Provider | Model | Latency (s) | Tool OK | Score | Error |",
        "| --- | --- | ---: | :---: | ---: | --- |",
    ]
    for r in sorted(results, key=lambda x: x["score"], reverse=True):
        lines.append(
            "| `{}` | `{}` | {} | {} | {} | {} |".format(
                r["provider"],
                r["model"],
                r["elapsed_s"],
                "yes" if r["tool_ok"] else "no",
                r["score"],
                r["error"],
            )
        )
    REPORT_PATH.write_text("\n".join(lines) + "\n")
    print(REPORT_PATH.read_text())

    if "--apply" in sys.argv:
        updated = apply_winners(nim_best, or_best)
        print(f"CONFIG_UPDATED={updated}")


if __name__ == "__main__":
    main()
