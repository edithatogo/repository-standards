# Phase 3: Local-Only OpenHands Escalation (Zero Cloud LLMs)

`scripts/local_agent_escalation.py` defines the fail-closed boundary for escalating **only** `agent-required` residuals (after the 5 deterministic stages fail) to a disposable, local **OpenHands** Docker container backed by **Ollama / vLLM / llama.cpp / MLX**.

## Hard Invariants

1. **Zero Cloud LLMs**: `validate_local_endpoint()` refuses any non-loopback, non-private-LAN host or known cloud LLM domain (`openai.com`, `anthropic.com`, `openrouter.ai`, `api.githubcopilot.com`, etc.).
2. **No GitHub Credentials Inside the Container**: `build_sandbox_env()` strips `GH_TOKEN`, `GITHUB_TOKEN`, and `GITHUB_PAT`. Patch verification and PR creation happen strictly on the trusted host after deterministic tests/linters pass.
3. **Deterministic Waterfall First**: Only items explicitly marked `"status": "agent-required"` by `merge_conflict_controller.py` or CI failure triage are eligible.
