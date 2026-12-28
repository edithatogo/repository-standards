# Local Agentic Maintenance Standard (`mini-swe-agent` + `llama.cpp` MTP)

Status: opt-in reusable standard for public repositories running on free GitHub
Actions CPU runners (`ubuntu-latest` / `ubuntu-24.04-arm`). Zero cloud LLM APIs,
zero mandatory human approvals, and zero direct pushes to the default branch.

## Components

| Component | Path | Purpose |
| --- | --- | --- |
| Composite setup action | [`.github/actions/setup-local-llm/action.yml`](../.github/actions/setup-local-llm/action.yml) | Downloads, SHA-256 verifies, caches (< 8 GB), launches `llama-server` with `draft-mtp`, and checks health + MTP initialization + smoke completion |
| Reusable workflow | [`.github/workflows/local-agent-maintenance.yml`](../.github/workflows/local-agent-maintenance.yml) | Tier routing, deterministic pre-check, read-only local agent execution, deterministic post-validation, and isolated PR creation |
| Agent configuration | [`config/mini_swe_agent.yaml`](../config/mini_swe_agent.yaml) | Non-thinking bash-only `mini-swe-agent` prompt, 16k CPU observation bounds, credential stripping, and command/diff guardrails |
| Router & guardrail helper | [`scripts/local_agent_maintenance.py`](../scripts/local_agent_maintenance.py) | Pure-stdlib deterministic event router, loopback validator, command guardrail, `mini-swe-agent` runner wrapper, and binary diff validator |
| Consumer caller template | [`managed-files/templates/local-agent-maintenance.yml`](../managed-files/templates/local-agent-maintenance.yml) | Ready-to-adopt thin workflow calling the central reusable workflow at an immutable 40-char commit SHA |

## Hard Architectural Constraints

1. **Zero Cloud LLM APIs:** All inference binds strictly to loopback
   (`http://127.0.0.1:8080/v1`). `validate_loopback_endpoint()` rejects cloud
   LLM hosts (`openai.com`, `anthropic.com`, `generativelanguage.googleapis.com`,
   `openrouter.ai`, etc.), public IPs, non-loopback LAN hosts, and embedded URL
   credentials. The agent subprocess strips `GH_TOKEN`, `GITHUB_TOKEN`,
   `GITHUB_PAT`, and provider API keys, and command guardrails refuse external
   `curl`/`wget`/`ssh`/`scp`/`nc`/`gh` network calls.
2. **Deterministic-First Execution:** Deterministic tools (`ruff`, `pytest`,
   `unittest`, `git`, `gh` CLI) perform detection, pre-checks, validation,
   branch management, and PR creation. If the deterministic pre-check passes and
   no explicit semantic `task_prompt` or `/agent-*` comment asks for synthesis,
   the workflow skips downloading weights and launching `llama-server` entirely.
3. **Runner Hardware & Cache Budgets (4 vCPUs, 16 GB RAM, ~8–10 GB SSD, CPU-only):**
   - Total cached artifacts per job (`llama-server` binary + `.gguf` weights)
     must stay strictly under **8 GB** (`8000000000` bytes, enforced by
     `du -sb` in `setup-local-llm`).
   - `actions/cache` is pinned to `55cc8345863c7cc4c66a329aec7e433d2d1c52a9`
     (`v6.1.0`) and keyed by
     `${{ runner.os }}-${{ inputs.model_file }}-${{ runner.arch }}-${{ inputs.llama_cpp_release }}-${{ steps.resolve.outputs.cache_fingerprint }}`
     so `4B` and `9B` weights, architectures, runtime releases, model repos,
     revisions, and integrity digests never collide.
   - The `agent-maintenance` job enforces `timeout-minutes: 20`.
   - Workflow-level `concurrency` sets `cancel-in-progress: true` for
     `pull_request` triggers and sequential queueing (`false`) for scheduled
     maintenance and comment-triggered runs.
4. **Least-Privilege Permissions & Branch Isolation:**
   - Root workflow declares `permissions: {}`.
   - `route-model-tier` receives only `contents: read`, `issues: read`, and
     `pull-requests: read`.
   - `agent-maintenance` runs strictly with `contents: read` and
     `persist-credentials: false`, uploading only a validated patch artifact.
   - `create-pr` is the sole job granted `contents: write`,
     `pull-requests: write`, and `issues: write`. It downloads the exact
     same-run artifact by `artifact-id` with `digest-mismatch: error`, verifies
     the patch SHA-256, refuses any branch outside
     `^agent/maintenance-[a-z0-9-]+$` or equal to the default branch, pushes
     via an ephemeral HTTP `extraheader`, and opens a PR via `gh pr create`.

## Dynamic Model-Tier Routing (`Qwen3.5-9B` vs. `Qwen3.5-4B` MTP)

| Tier | Model Repo | Logical `model_file` | Alias | `max_steps` | Triggers |
| --- | --- | --- | --- | --- | --- |
| `accurate` (default) | `unsloth/Qwen3.5-9B-MTP-GGUF` | `Qwen3.5-9B-MTP-Q4_K_M.gguf` (~5.6–5.9 GB) | `qwen3.5-9b-mtp` | `6` | Scheduled `cron` maintenance, CI failure repairs, merge conflicts, `task_type: fix` / `ci-repair` / `merge-conflict` / `maintenance` / `auto`, `/agent-fix` comments |
| `fast` (lightweight) | `unsloth/Qwen3.5-4B-MTP-GGUF` | `Qwen3.5-4B-MTP-Q4_K_M.gguf` (~2.7–2.8 GB) | `qwen3.5-4b-mtp` | `12` | `pull_request` events, `task_type` in `docs`, `triage`, `changelog`, `lint`, `/agent-docs`, `/agent-triage`, `/agent-lint` comments |

**Unsloth filename resolution:** Upstream `unsloth/Qwen3.5-*-MTP-GGUF`
repositories publish MTP-embedded Q4_K_M files as `Qwen3.5-9B-Q4_K_M.gguf`
(~5.87 GB) and `Qwen3.5-4B-Q4_K_M.gguf` (~2.83 GB) without the `-MTP-` infix.
`setup-local-llm` tries the logical `model_file` URL first and, on HTTP 404 for
`unsloth/*-MTP-GGUF`, automatically retries `${MODEL_FILE//-MTP-/-}` and saves
it at `$CACHE_DIR/$MODEL_FILE` before checking the GGUF magic header (`47475546`)
and optional `model_sha256`.

## Exact `llama.cpp` Runtime & MTP Configuration

The default runtime is pinned to `ggml-org/llama.cpp` release **`b11960`**
(published 2026-10-28, post-May 2026 with `draft-mtp` support and already pinned
in [`tooling/decision-native-assets.sha256`](../tooling/decision-native-assets.sha256)):

- `ubuntu-latest` (`x86_64`): `llama-b11960-bin-ubuntu-x64.tar.gz` — SHA-256
  `31cc3a6bc638ac6c48dc4b1b74888f1eaadf3d14227c1e5f67daf9a49541d97a` (~22.7 MB)
- `ubuntu-24.04-arm` (`aarch64`): `llama-b11960-bin-ubuntu-arm64.tar.gz` — SHA-256
  `0065ecfbffe8a790bb0d28059a3320cdc8f723b7f3f248cdc8bfc04790927715` (~18.4 MB)

`llama-server` launches with:

```bash
llama-server \
  --model "$MODEL_PATH" \
  --alias "$MODEL_ALIAS" \
  --host 127.0.0.1 \
  --port 8080 \
  --ctx-size 16384 \
  --threads 4 \
  --threads-batch 4 \
  --batch-size 1024 \
  --ubatch-size 256 \
  --parallel 1 \
  --jinja \
  --spec-type draft-mtp \
  --spec-draft-n-max 3 \
  --spec-draft-p-min 0.65 \
  --cache-type-k q8_0 \
  --cache-type-v q8_0 \
  --temp 0.6 \
  --top-p 0.95 \
  --top-k 20 \
  --min-p 0.00 \
  --chat-template-kwargs '{"enable_thinking":false}' \
  < /dev/null > "$LOG_FILE" 2>&1 &
```

Key tuning choices:

- `--parallel 1` is mandatory for MTP speculative decoding in `llama.cpp`.
- `--spec-draft-n-max 3` and `--spec-draft-p-min 0.65` balance draft acceptance
  on 4-vCPU memory bandwidth without excessive wasted verification passes.
- `--chat-template-kwargs '{"enable_thinking":false}'` avoids reasoning-token
  budget exhaustion on CPU.
- `LLAMA_ARG_LOG_VERBOSITY=4` is set in the launch step environment because
  `llama.cpp` `b11960` emits `adding speculative implementation 'draft-mtp'` at
  trace level (`SPC_TRC` / level 4) while default verbosity is 3.
- Startup verification polls `http://127.0.0.1:8080/health`, greps the log for
  `(draft-mtp|speculative.*mtp|n_draft.*=.*3)`, and performs a smoke completion
  against `http://127.0.0.1:8080/v1/chat/completions`.

## `mini-swe-agent` Harness & Guardrails

[`config/mini_swe_agent.yaml`](../config/mini_swe_agent.yaml) configures
`mini-swe-agent==3.1.0` with `model_class: litellm_textbased`, zero JSON
tool-schema overhead, `action_regex: '```bash\s*\n(.*?)\n```'`,
`context_window: 16384`, `cost_tracking: ignore_errors`, and the exact
non-thinking system/instance prompt template.

`scripts/local_agent_maintenance.py` runs `GuardedLocalEnvironment`, which:

- Intercepts every command before execution and blocks destructive commands
  (`rm -rf /`, `git push`, `git reset --hard`, `git clean -f`, `mkfs`, `dd if=`,
  etc.) and external network/API commands (`ssh`, `scp`, `nc`, `gh pr/api/issue`,
  and `curl`/`wget` to any non-loopback host).
- Strips GitHub tokens and cloud provider API keys from subprocess environments
  and excludes `os.environ` from Jinja2 prompt template variables.
- Binds `max_steps`, `repo_name`, `cwd`, and `task` explicitly for Jinja2
  `StrictUndefined` rendering.
- Validates the resulting working-tree diff in a temporary Git index before PR
  creation, rejecting empty diffs, path traversal, symlinks (`120000`),
  submodule gitlinks (`160000`), protected paths (`.github/workflows/**`,
  `.github/actions/**`, `SECURITY.md`, `CODEOWNERS`), `git diff --check`
  failures, and oversized edits (> 25 files or > 800 changed lines).

## Security Model & Bot-Loop Protection

- **Actor & fork guards:** Runs skip automatically when `github.actor` ends in
  `[bot]`, `github.event.sender.type == 'Bot'`, or `head_ref` starts with
  `agent/maintenance-`. Fork `pull_request` events are refused.
- **Comment authorization:** `/agent-fix`, `/agent-docs`, `/agent-triage`, and
  `/agent-lint` comments are honored only for `OWNER`, `MEMBER`, or
  `COLLABORATOR` associations.
- **Candidate-PR & scheduled hygiene:** Read-only `gh api` inspection checks
  repository metadata and open `agent/maintenance-*` PRs. Overlapping
  non-`dry_run` requests across all triggers are held with
  `open_maintenance_pr_exists` (emitting the existing candidate URL/branch) so
  duplicate PRs are not opened. Scheduled runs also skip archived repositories
  and repositories inactive beyond `inactivity_days` (default `90`).
- **Passive-trigger gating:** Automatic `pull_request` and `schedule` triggers
  are gated by `ROUTE_AUTO_ENABLED` (`inputs.enabled == true ||
  vars.LOCAL_AGENT_MAINTENANCE_ENABLED == 'true'`). Standalone runs on
  `edithatogo/repository-standards` skip passive triggers until
  `LOCAL_AGENT_MAINTENANCE_ENABLED` is set to `'true'`, while opt-in
  `workflow_call` callers default to `enabled: true`. Explicit
  `workflow_dispatch` and authorized `/agent-*` comment commands always remain
  runnable.
- **Authoritative checkout identity:** `.standards-tooling` is checked out
  strictly from `job.workflow_sha` as a sibling to `target-repo` so standalone
  consumer repositories never see a nested tooling directory; optional
  `inputs.standards_ref` is enforced solely as a SHA equality assertion in bash,
  never as a checkout selector. Both `agent-maintenance` and `create-pr` check
  out the target repository into `target-repo` with the native workflow checkout
  ref and `fetch-depth: 2` (no dynamic `ref:` from job outputs); on
  `pull_request` runs both verify `HEAD^2 == pull_request.head.sha` and detach
  to that immutable source PR head so target-branch changes are never swept into
  the maintenance PR, and `create-pr` verifies
  `git rev-parse HEAD == EXPECTED_BASE_SHA` before applying the patch.
- **Dedicated PR-writer App & fallback:** When `LOCAL_AGENT_PR_APP_ID`,
  `LOCAL_AGENT_PR_APP_INSTALLATION_ID`, and `LOCAL_AGENT_PR_APP_PRIVATE_KEY` are
  configured (see [local-agent-pr-writer-app-setup.md](local-agent-pr-writer-app-setup.md)),
  `create-pr` publishes via
  [`scripts/local_agent_pr_credential.py`](../scripts/local_agent_pr_credential.py)
  so opened PRs trigger full `pull_request` CI (`policy-gate`, `zizmor`, and
  CodeQL). Partial configuration fails closed. When all three are unset,
  `create-pr` falls back cleanly to `GITHUB_TOKEN` with `ls-remote` ref checks
  and `credential.helper=!gh auth git-credential`. The private key is never
  passed to `route-model-tier` or `agent-maintenance`. Use
  `workflow_dispatch` with `verify_pr_writer_app: true` to test App settings
  via `check-config` without running the LLM.
- **Failure-safe diagnostics:** `agent-maintenance` always uploads available
  diagnostic logs and receipts (`precheck.log`, `post-validate.log`,
  `llama-server.log`, `agent-receipt.json`, `diff-check.json`, `metadata.json`)
  in a separate `local-agent-diagnostics-*` artifact when precheck has run,
  without including `candidate.patch` or enabling `create-pr`.
- **Template-injection prevention:** All `${{ ... }}` expressions flow through
  `env:` variables and quoted shell expansions; none appear inside `run:` blocks.
- **Solo-maintainer compatibility:** Automated deterministic checks and
  independent post-validation replace mandatory human approvals.

## Downstream Rollout & Adoption

This standard is registered **opt-in** in
[`managed-files/manifest.json`](../managed-files/manifest.json) under
`"profiles": []` and `"strategy": "opt_in_reusable_local_agent_maintenance"` so
unenrolled repositories are never flagged as drifting by estate conformance
audits.

To adopt in a public downstream repository:

1. Copy
   [`managed-files/templates/local-agent-maintenance.yml`](../managed-files/templates/local-agent-maintenance.yml)
   to `.github/workflows/local-agent-maintenance.yml` in the consumer repository.
2. Replace `<REVIEWED_STANDARDS_COMMIT_SHA>` with the exact merged 40-character
   commit SHA of `edithatogo/repository-standards` (and keep `standards_ref`
   matched to that SHA).
3. In the repository's **Settings → Actions → General → Workflow permissions**,
   enable **Allow GitHub Actions to create and approve pull requests** (required
   for `gh pr create` in `create-pr` when using the `GITHUB_TOKEN` fallback).
   Optionally configure `edithatogo-local-agent-pr-writer` per
   [local-agent-pr-writer-app-setup.md](local-agent-pr-writer-app-setup.md) so
   agent PRs trigger full `pull_request` CI.
4. Optionally supply `precheck_command`, `validate_command`, `runner_os`
   (`ubuntu-latest` or `ubuntu-24.04-arm`), `enabled: false` (to restrict to
   manual/comment triggers), or a repository-local `agent_config_path`.
5. Leave `dry_run: true` for initial qualification if you want to inspect the
   candidate patch artifact before enabling `create-pr`.

On `edithatogo/repository-standards` itself, set repository variable
`LOCAL_AGENT_MAINTENANCE_ENABLED=true` only after completing a `dry_run: true`
hosted canary run.

Note: Source validation of workflows, actions, configs, and scripts does not
replace an actual hosted GitHub Actions run against live Hugging Face weights;
verify `llama-server` MTP startup logs and cache hit sizing in the first canary
run for each target architecture (`x64` / `arm64`).
