"""Local-only OpenHands escalation adapter for F04 `agent-required` residuals.

Enforces hard guardrails:
- Zero cloud LLMs: fails closed unless `model_base_url` resolves to loopback
  (`localhost`, `127.0.0.1`, `::1`) or RFC1918/Tailscale private LAN host.
- Zero GitHub tokens inside the worker container: strips `GH_TOKEN` / `GITHUB_TOKEN`.
- Only accepts items explicitly tagged `status == "agent-required"`.
"""

from __future__ import annotations

import ipaddress
import os
from typing import Any
from urllib.parse import urlparse


TAILSCALE_CGNAT = ipaddress.ip_network("100.64.0.0/10")

FORBIDDEN_CLOUD_HOST_SUBSTRINGS = (
    "openai.com",
    "anthropic.com",
    "generativelanguage.googleapis.com",
    "openrouter.ai",
    "api.githubcopilot.com",
    "groq.com",
    "mistral.ai",
    "cohere.com",
    "together.xyz",
    "fireworks.ai",
)


def validate_local_endpoint(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"Invalid model endpoint URL: {url!r}")
    host = parsed.hostname.lower()
    for banned in FORBIDDEN_CLOUD_HOST_SUBSTRINGS:
        if host == banned or host.endswith("." + banned):
            raise ValueError(f"Cloud LLM endpoint refused by zero-cloud policy: {host}")
    if host == "localhost" or host.endswith(".local"):
        return url
    try:
        ip = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError(f"Non-local hostname refused by zero-cloud policy: {host}") from exc
    if ip.is_loopback or ip.is_private or (ip.version == 4 and ip in TAILSCALE_CGNAT):
        return url
    raise ValueError(f"Public IP refused by zero-cloud policy: {host}")


def is_eligible_escalation(item: dict[str, Any]) -> bool:
    return (
        isinstance(item, dict)
        and item.get("status") == "agent-required"
        and bool(item.get("repository"))
        and bool(item.get("operation_key"))
    )


def build_sandbox_env(base_url: str, model_name: str, extra: dict[str, str] | None = None) -> dict[str, str]:
    safe_url = validate_local_endpoint(base_url)
    reserved_llm_keys = {"LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY"}
    forbidden_secret_keys = {"GH_TOKEN", "GITHUB_TOKEN", "GITHUB_PAT"}
    env: dict[str, str] = {}
    if extra:
        for k, v in extra.items():
            upper = k.upper()
            if upper in forbidden_secret_keys or upper in reserved_llm_keys:
                continue
            env[k] = v
    env["LLM_BASE_URL"] = safe_url
    env["LLM_MODEL"] = model_name
    env["LLM_API_KEY"] = "local-only-no-cloud"
    # Never inherit host GitHub credentials into the sandboxed worker.
    for secret_key in forbidden_secret_keys:
        env.pop(secret_key, None)
    return env


def current_default_endpoint() -> str:
    return os.environ.get("LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/v1")
