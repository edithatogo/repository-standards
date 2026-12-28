# Local Agentic Maintenance Standard (`mini-swe-agent` + `llama.cpp` MTP)

This opt-in workflow runs on standard GitHub-hosted Linux CPU runners in
public repositories. It previews a patch by default. An owner can publish a
new candidate branch without sending review requests or opening a pull request.

The central workflow is scheduled at 00:43 and 12:43 UTC daily. Automatic
execution remains opt-in; passing prechecks without semantic work skip inference.
The consumer template retains its existing cadence until separately qualified.
See the [F03 local semantic maintenance work package](../conductor/tracks/frontier_03_managed_remediation_20261113/local-semantic-maintenance-20261228.md)
for planned decision-model triage and additional services; these are not yet
operational capabilities.

## Publish a public candidate

1. Select **Local agent maintenance** in Actions on the default branch.
   Use the task types below with one bounded public assignment. Include the
   allowed paths, acceptance criteria and relevant public context. Keep issue
   and PR text out of shell commands.
2. Leave `dry_run` on for the first run. Inspect the precheck, the patch and
   the validation result. A passing precheck without a prompt skips inference.
   Check the actual wording or behavior against the assignment. For a literal
   edit, compare the resulting file with the expected text. A passing build
   can still contain copied instructions or an unrelated change.
3. For a qualified repository, dispatch from the current default branch with
   `dry_run` off and `allow_write_branch` on. This runs the task again. A new
   output may differ from the preview. Validate and review the actual commit.
   The summary identifies `agent/maintenance-<task>-<run-id>` and its SHA.
4. Use the [public write procedure](agentic-development.md#public-maintenance-writes)
   for reception. Check review costs before opening any PR. A branch push with
   `GITHUB_TOKEN` may suppress follow-up workflows. Confirm required checks
   against the actual candidate before requesting integration.

| Work | Existing task type | What the assignment supplies |
| --- | --- | --- |
| Resolve a conflict or help integrate a PR | `merge-conflict` or `ci-repair` | Reviewed conflict context, both revisions and expected behavior. The integrator owns Git reconciliation. |
| Quality, safety or privacy | `lint` or `fix` | Reproduction and acceptance check with synthetic data. Keep findings and private inputs out of public logs. |
| Documentation | `docs` or `changelog` | Current behavior and the pages to update |
| GitHub issue | `triage` or `fix` | Public issue number, scope and reproduction. Closure belongs to the accepted lifecycle. |
| Conductor implementation | `maintenance` | One ready track unit, permitted files and native validation. The controller owns completion markers. |

The workflow cannot approve or merge its output, update an existing PR branch,
post comments, close issues, change the default branch or commission the App
writer. For rollback, keep the branch out of the receiving PR and restore
`dry_run`. To retire the integration, revert the caller through normal review.

### Optional App PR

Use a branch for normal maintenance. The standard caller passes no App key.
For a separately commissioned [PR-writer App](local-agent-pr-writer-app-setup.md),
an owner may explicitly choose `allow_write_pr` on a default-branch dispatch
with both `dry_run` and `allow_write_branch` off. First verify that automatic
review settings cannot incur charges. The App job uses the same validated
artifact. Missing or partial App configuration stops publication. This mode
has no fallback that would open a PR without normal CI. Keep the default
preview when the App or review settings are uncertain.

## Components

| Component | Path | Purpose |
| --- | --- | --- |
| Composite setup action | [`.github/actions/setup-local-llm/action.yml`](../.github/actions/setup-local-llm/action.yml) | Verifies the runtime and weights, then checks server health, MTP and a local completion |
| Reusable workflow | [`.github/workflows/local-agent-maintenance.yml`](../.github/workflows/local-agent-maintenance.yml) | Tier routing, deterministic pre-check, read-only local agent execution, deterministic post-validation, and isolated branch publication |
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
   and branch publication. If the deterministic pre-check passes and
   no explicit semantic `task_prompt` or `/agent-*` comment asks for synthesis,
   the workflow skips downloading weights and launching `llama-server` entirely.
3. **Runner Hardware & Cache Budgets (4 vCPUs, 16 GB RAM, ~8–10 GB SSD, CPU-only):**
   - The runner limits the unpacked binary and model to 8 GB per job.
     `actions/cache/restore` uses pin `55cc8345863c7cc4c66a329aec7e433d2d1c52a9`.
     The caller limits cache access to reads, including on issue comments.
     A miss downloads the weights into the temporary runner directory. No job
     saves a multi-gigabyte model cache. The two tiers together exceed 8 GB.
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
   - Only `write-branch` receives `contents: write`. It downloads the exact
     same-run artifact by ID with `digest-mismatch: error`, checks the patch
     digest and base commit, and applies the patch without running project code.
     It rechecks the active public original, repository and owner IDs, default
     branch and live refs. A moved tip or existing candidate stops the push.
     Git uses the GitHub CLI credential helper for this job only.
   - The optional `create-pr` and `verify-pr-writer-app` jobs isolate the
     App credential from the agent and branch writer. Their workflow tokens
     have no write permissions. The verifier only checks configuration.
   - The agent checks out the receiver under `target-repo`. Pinned tooling,
     dependencies and diagnostics stay outside that working tree.

## Dynamic Model-Tier Routing (`Qwen3.5-9B` vs. `Qwen3.5-4B` MTP)

| Tier | Model Repo | `model_file` | Alias | `max_steps` | Triggers |
| --- | --- | --- | --- | --- | --- |
| `accurate` (default) | `unsloth/Qwen3.5-9B-MTP-GGUF` | `Qwen3.5-9B-Q4_K_M.gguf` (~5.6–5.9 GB) | `qwen3.5-9b-mtp` | `6` | Scheduled `cron` maintenance, CI failure repairs, merge conflicts, `task_type: fix` / `ci-repair` / `merge-conflict` / `maintenance` / `auto`, `/agent-fix` comments |
| `fast` (lightweight) | `unsloth/Qwen3.5-4B-MTP-GGUF` | `Qwen3.5-4B-Q4_K_M.gguf` (~2.7–2.8 GB) | `qwen3.5-4b-mtp` | `12` | `pull_request` events, `task_type` in `docs`, `triage`, `changelog`, `lint`, `/agent-docs`, `/agent-triage`, `/agent-lint` comments |

The [managed manifest](../managed-files/manifest.json) binds each Unsloth
filename to its source revision and SHA-256. Verify both when changing weights.
A custom model requires both values. Each restored or downloaded GGUF must
match its digest and magic header. There is no floating branch or filename retry.

Renovate updates the [agent inputs](../tooling/local-agent/requirements.in)
and regenerates the [hash lock](../tooling/local-agent/requirements.txt) through
the existing `pip-compile` manager. To reproduce a lock refresh, run its header
command with Python 3.12 from `tooling/local-agent`. Install with
`python -m pip install --only-binary=:all: --require-hashes -r requirements.txt`
in a clean environment and run `python -m pip check`.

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
- Sets `PYTHONDONTWRITEBYTECODE=1` for the maintenance job so Python checks
  leave the candidate tree clean even when the caller has no Python ignore rules.
  If a tool still generates a `.pyc` or `.pyo` change, the validator rejects
  the entire patch. Rerun with a clean tree after fixing the check.
- Validates the resulting working-tree diff in a temporary Git index before branch
  publication, rejecting empty diffs, path traversal, symlinks (`120000`),
  submodule gitlinks (`160000`), protected paths (`.github/workflows/**`,
  `.github/actions/**`, `SECURITY.md`, `CODEOWNERS`), `git diff --check`
  failures, and oversized edits (> 25 files or > 800 changed lines).
- Consumer settings can add protected paths, exclusions and command restrictions
  or reduce these limits. The central restrictions always apply.

## Security Model & Bot-Loop Protection

- **Actor & fork guards:** Runs skip automatically when `github.actor` ends in
  `[bot]`, `github.event.sender.type == 'Bot'`, or `head_ref` starts with
  `agent/maintenance-`. Fork `pull_request` events are refused.
- **Comment authorization:** `/agent-fix`, `/agent-docs`, `/agent-triage`, and
  `/agent-lint` comments are honored only for `OWNER`, `MEMBER`, or
  `COLLABORATOR` associations.
- Routing reads every page of open PRs and holds a write when an
  `agent/maintenance-*` PR already exists. Scheduled runs also check inactivity.
- Passive PR and schedule events require `enabled: true` or
  `LOCAL_AGENT_MAINTENANCE_ENABLED=true`. Passive and comment events only
  produce previews. Keep the variable off until a preview passes on the
  intended runner. An explicit `workflow_dispatch` remains available.
- Only the repository owner in the public `edithatogo` estate can publish.
  The initial and rerunning actors must match the owner. A reusable caller
  must grant branch permission explicitly and supply the native validation
  command. A legacy caller hardcoding `allow_write_pr: true` cannot request
  a PR without the same explicit dispatch input. The branch writer needs no
  permission to create or approve PRs.
- The tooling checkout uses `job.workflow_sha`. The optional `standards_ref`
  must match it. For PR previews, the agent verifies the source commit
  against the second parent of the test merge and detaches to that source.
- Only a `Submitted` agent result can progress to validation. An interrupted
  or exhausted run stops before publication even if it left a nonempty edit.
- **Failure-safe diagnostics:** `agent-maintenance` always uploads available
  diagnostic logs and receipts (`precheck.log`, `post-validate.log`,
  `llama-server.log`, `agent-receipt.json`, `diff-check.json`, `metadata.json`)
  in a separate `local-agent-diagnostics-*` artifact when precheck has run,
  without including `candidate.patch` or enabling `write-branch`.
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
3. Set `precheck_command` to the trusted native check in the reviewed caller.
   The same command validates changes unless the caller supplies a stricter
   `validate_command`. Both commands start in the receiver's checkout. Use
   repository-relative paths. The workspace also contains the pinned tooling
   in a sibling checkout. Prepare prerequisites before qualifying a repository.
   Keep the workflow in preview mode if validation cannot run on a clean runner.
4. Verify a hosted preview with a synthetic task, startup log, validated patch
   and successful checks for each target architecture. The linked standard
   does not qualify another repository or runner by itself.
5. Follow [public candidate publication](#publish-a-public-candidate). Do not
   enable a paid model, expand token permissions or disable existing gates.
