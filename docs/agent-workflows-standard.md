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

### LIB02 ordinary publisher canary

`agent-setup-validator.yml` additionally accepts `publisher_canary: v1` or `v2`
for a manual, deterministic trial of
`peter-evans/create-pull-request@9f65713476493cc4f5e5936bffc153e912e103d6`
(v8.1.6, MIT, Node 24; runner minimum 2.327.1). An empty value retains the normal
agent. The canary requires an owner dispatch from received central `main`, the
public repository's exact numeric identity, and a clean checkout matching the
live base. Reusable calls and unknown nonempty revisions fail admission.

The trial writes only the fixed `docs/maintenance-publisher-canary.md` fixture
to `agent/maintenance-lib02-publisher-canary`. It skips model execution and the
legacy publisher, reuses the complete diff guard, checks fixed bytes and paths,
binds source/base/candidate tree and receipt digests, then reads back the actual
PR, branch, tree and requested signature. It publishes twice to test replay,
discarding the disposable unsigned local action branch after verified readback
so replay fetches the actual published commit. The PR remains draft until the
integrator observes the final revision and receiving checks. A received
no-change fixture skips publication entirely. The existing ordinary publishers
and conflict helper retain their current paths.

Only the repository `GITHUB_TOKEN` reaches this canary; it does not use the broad
estate `GH_PAT`. [Current GitHub behavior](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)
places PR workflows caused by this token in an approval-required state. An
explicitly approved check run can establish protected receiving but cannot
establish unattended triggering. Dedicated App commissioning remains separate.

The action's signed path force-updates its owned ref without an expected old
head. Stable concurrency, ownership checks and pre/post observations bound this
experiment; they do not establish compare-and-swap equivalence or eliminate the
race between an external writer and the action. Keep wider migration gated on
that decision. See the [LIB02 qualification record](../conductor/tracks/mini_swe_agent_consolidation_20261231/pr-publisher-canary-20270102.md)
for scope, native/hosted evidence, failure receipts and remaining gates.

### Existing consumer caller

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
