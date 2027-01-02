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

## Workflow generation and runtime source

[`compile_aw.py`](../scripts/compile_aw.py) retains PyYAML for workflow structure,
triggers, permissions, inputs, concurrency, model settings and pinned actions.
The substantial executable programs live in two static files:

| Source | Responsibility |
| --- | --- |
| [`agent_workflow_runtime.sh`](../scripts/agent_workflow_runtime.sh) | Install the pinned venv, prepare inputs, run the bounded agent, stop the server and publish deterministic outputs |
| [`agent_workflow_data.py`](../scripts/agent_workflow_data.py) | Context hydration, bounded selections and JSON payload construction; PyYAML is loaded only by venv-based hydration |

Generated steps pass explicit, quoted role arguments. Only exact recognized
output capabilities are serialized. Workflow-literal SHA-256 values verify
both regular helper files before execution. Installation captures the files in
`$RUNNER_TEMP_DIR/agent-workflow-runtime`; later steps verify and use those copies
so conflict checkout and ordinary workspace edits retain the reviewed helper
source. Cleanup without a PID remains a no-op after an early install failure.
This source continuity check retains the existing same-user runner assumptions.

Changes to either helper require regeneration of all 39 workflows. The compiler
CLI still accepts the pinned upstream Markdown templates; the checked-in
[`generation fixtures`](../tests/fixtures/agent-workflow-inputs.json) retain their
effective event and output contracts for complete offline parity tests. The
local `ci-failure-fixer` template is included. Runtime contract tests exercise
Git/GitHub operations through local fixtures, including replay, gates, signing
payloads, credential stripping and source continuity. Static shell now receives
the existing ShellCheck gate as well as Bash syntax checking.

Reusable calls check out the consumer in `.agent-target` and the producer in
`.standards-tooling`. The latter is fixed to `edithatogo/repository-standards`
at the called workflow's native `job.workflow_sha`; installation verifies the
workflow repository, file and checked-out commit. The local action, runtime,
configs, dependency lock and pairing registry come from that producer checkout.
Consumer instructions, skills, manifests, edits and Git operations remain in the
consumer directory. The model environment is separate from the consumer's native
test environment. The run and publisher steps compare the runtime and policy
configuration against the reviewed producer commit before using them.

Each installed run retains a small allowlisted execution summary containing
source and target identities, step outcomes and bounded completion counters.
It distinguishes missing or malformed agent receipts and never publishes model
context, endpoint details or guardrail command text. The initial checkout SHA
does not claim to be a later conflict-checkout SHA. A successful process or
publisher step does not establish correct repair, native validation or protected
receiving; those observations remain AM-WP3 acceptance gates. Early installation
failures remain visible in the native workflow result.
See the [LIB03 record](../conductor/tracks/mini_swe_agent_consolidation_20261231/static-workflow-runtime-20270102.md)
for historical source metrics and the
[rollout/settings record](../conductor/tracks/mini_swe_agent_consolidation_20261231/rollout-settings-integration-20270102.md)
for this integration's qualification boundaries.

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
5. Preserve existing consumer workflows and native checks. Omit any template job
   already owned by another maintenance path; a conflict observer is not replaced
   simply because the generic caller includes a conflict helper. Qualify one
   public consumer before expanding with the existing
   [multi-gitter rollout](fleet-multi-gitter.md). The managed-file entry has no
   automatically enrolled profiles.
