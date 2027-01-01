# Agent Workflows Standard (Layer A — Local `mini-swe-agent` Fleet)

This document describes the live read-and-write local `mini-swe-agent` fleet,
separate from the frozen scheduled preview standard in
[`local-agentic-maintenance-standard.md`](local-agentic-maintenance-standard.md).

## Architecture

1. **Zero cloud LLMs:** Every `agent-*.yml` workflow runs on a single public
   `ubuntu-latest` job using local `llama-server` MTP speculative decoding
   (`Qwen3.5-4B` fast / 12 steps or `Qwen3.5-9B` accurate / 6 steps).
2. **Bidirectional pairing:** [`config/workflow-pairing-registry.json`](../config/workflow-pairing-registry.json)
   maps `107` deterministic workflows ↔ `39` `agent-*.yml` workflows (including
   [`agent-ci-failure-fixer.yml`](../.github/workflows/agent-ci-failure-fixer.yml)).
   [`deterministic-agent-escalation.yml`](../.github/workflows/deterministic-agent-escalation.yml)
   routes failed deterministic runs on `main` to the paired agent while deferring
   when active runs `>= 12`.
3. **Deterministic pre-gates & pre-hydration:** Every `agent-*.yml` gates LLM
   startup on `steps.prepare.outputs.needs_agent != 'false'` and pre-hydrates
   `deterministic_scan` context for repo-wide CVE, dependency, and setup
   workflows.
4. **Decoupled YOLO writes:** Inside the agent loop `GH_TOKEN` is unset
   (`env -u GH_TOKEN`). All GitHub mutations (idempotent comment/issue upsert,
   label/reviewer/milestone updates, and PR creation with optional
   `sign_commits` via GraphQL `createCommitOnBranch`) happen in deterministic
   post-steps.
5. **Companion Tier 1/2 deterministic workflows:**
   [`.github/CODEOWNERS`](../.github/CODEOWNERS),
   [`deterministic-health-suite.yml`](../.github/workflows/deterministic-health-suite.yml),
   [`opentofu-validate.yml`](../.github/workflows/opentofu-validate.yml),
   [`changelog-preview.yml`](../.github/workflows/changelog-preview.yml), and
   [`pinact-verify.yml`](../.github/workflows/pinact-verify.yml).
6. **Declarative settings & rollout:**
   [`infra/github-settings/`](../infra/github-settings/README.md) defines repo
   and ruleset settings via OpenTofu (`prevent_destroy = true`).

## YOLO Fleet Caller (`agent-fleet-caller.yml`)

For downstream repositories opting into the 39-workflow live read+write fleet
(instead of the legacy scheduled preview template):

1. Copy [`managed-files/templates/agent-fleet-caller.yml`](../managed-files/templates/agent-fleet-caller.yml)
   into `.github/workflows/` and replace `<REVIEWED_STANDARDS_COMMIT_SHA>` with
   a reviewed 40-character SHA of `edithatogo/repository-standards`.
2. Configure `GH_PAT` on the receiving repository so PR-creating jobs trigger
   required CI checks. Pass `sign_commits: true` on non-conflict PR workflows
   if the target branch enforces `required_signatures`.
3. Seed required trigger labels with:
   `python3 scripts/compile_aw.py --list-labels` piped to `gh label create --force`.
4. All workflows honor `steps.prepare.outputs.needs_agent != 'false'` pre-gates
   and bidirectional pairing in [`config/workflow-pairing-registry.json`](../config/workflow-pairing-registry.json).
