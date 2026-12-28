# Implementation plan

## Phase 1: Contract and integration boundaries

- [x] Record the selected scope, ownership, existing authorization and acceptance.
- [x] Reuse existing Conductor and work-package interfaces; define strict inputs.
- [x] Review phase/track semantics and candidate-versus-received completion.

## Phase 2: Bounded implementation, review and repair

- [x] Implement deterministic scope selection and context/ownership validation.
- [x] Add the configured Codex adapter and fresh read-only review protocol.
- [x] Run native checks, validate result identity and repair on the same branch.
- [x] Preserve attempts across restart and enforce lock, timeout and stop rules.
- [x] Verify phase/track behavior and failure boundaries with subprocess fixtures.

## Phase 3: Reusable consumer entry point

- [x] Add the persistent-runner reusable workflow and consumer configuration.
- [x] Document setup, invocation, resumption, PR handoff and private state.
- [x] Reconcile the central workflow, interface index and related Conductor tracks.
- [x] Check workflow inputs, immutable dependencies and consumer opt-in behavior.

## Phase 4: Source qualification and reception

- [x] Run focused behavioral checks and the qualified complete policy suite.
- [x] Obtain independent read-only review and apply material findings.
- [x] Publish the coherent candidate and observe hosted checks for its head.
- [x] Verify receipt on main and record the actual evidence and limitations.

## Phase 4 follow-up: Candidate integrity

- [x] Reproduce false readiness from ignored helpers, read-only writes, forged
  index stat caches and permission-only test dependencies.
- [x] Bind implementation, native checks and review to committed candidate bytes
  and Git controls; preserve valid worktree and submodule operation.
- [x] Run the regression controls, complete local suite and independent review;
  reproduce the executor-specific failures against unchanged received source.
- [x] Pass applicable hosted checks and verify the corrected source on main.

## Phase 4 follow-up: Fresh status and handoff

- [x] Reproduce stale `candidate_ready` status after file, HEAD and configuration
  changes; identify unbound state and same-HEAD permission/control changes.
- [x] Bind current readiness to the accepted source, permissions and local Git
  execution controls; validate saved identity and contract while preserving
  diagnostics and private attempt budgets.
- [x] Run behavioral regressions, the complete policy suite and independent review.
- [x] Pass applicable hosted checks and verify the corrected source on main.

## Phase 4 follow-up: Commissioning diagnostics

- [x] Add a manual central caller bound to the received workflow/tooling commit.
- [x] Report missing opt-in and persistent settings before selecting a runner.
- [x] Preserve private state, cancellation handling and distinct execution evidence.
- [x] Bind tooling to the authoritative reusable-job revision and reject invalid
  callers or mismatched assertions before repository checkout and execution.
- [x] Require literal full-SHA reusable refs and bind the central main-ref
  exception to its caller repository, branch and exact commit.
- [x] Verify behavioral tests, independent review, hosted checks and reception.

## Phase 4 follow-up: Hosted commissioning plan

- [x] Inspect the real default-plan failure and preserve its native evidence.
- [x] Report all public declaration gaps without requiring a private runner.
- [x] Keep controller planning and execution behind their existing admission
  and make report completion distinct from model or receiving qualification.
- [x] Align this workflow and wrapper with the repository's authoritative Python
  contract; preserve the runtime used for each historical observation.
- [x] Verify declaration combinations, private admission, caller guards and
  public-output privacy with focused behavioral tests.
- [x] Record the canonical local run and its two failures and one error from
  unavailable Unix sockets; preserve that limitation and the native acceptance.
- [x] Obtain independent source and merge-resolution review; retain the chronology
  of the final receiving review after merge.
- [x] Verify applicable hosted checks, source reception and a receiving plan report.

The [commissioning-plan qualification note](commissioning-plan-20261217.md)
records the baseline failure and separates local tests from native acceptance.
The [20 December reception checkpoint](qualification.md#commissioning-reception-checkpoint-2026-12-20)
reconciles the received source; [metadata](metadata.json) is the canonical
readiness record.

The parallel GitHub-hosted adapter belongs to the
[F03 modular maintenance package](../frontier_03_managed_remediation_20261113/plan.md).
It must not replace or qualify this track's existing persistent-runner lane.

## Phase 5: Operational qualification

- [!] Exercise an actual configured model on one authorized consumer phase.
- [ ] Verify persistent runner resumption and handoff through the consumer PR lane.

Fixture tests, source reception and operational qualification are separate
evidence. Keep the operational tasks open until their actual executions pass.
The [qualification record](qualification.md) preserves the local environment
failures and actual model-startup blocker without treating them as passes.

## 26 December 2026 reconciliation

Central `main` advanced through `#675`–`#682` (including `#681` at `620c0aa82d3f3c872050d485047d9719d325474f`, passing `Policy gate` [51940816725](https://github.com/edithatogo/repository-standards/actions/runs/51940816725)). Phase 5 remains open: `actual_model_pilot_verified: false`, `consumer_runner_verified: false`, and `estate_rollout_verified: false`.

## 28 December 2026 — local provider selection

- [x] Bind the Codex CLI's local Ollama provider for implementation, repair
  and review. Reject nonpublic and unknown callers before selecting a runner.
  All 209 focused cycle, issue bridge and hosted adapter tests passed with
  local fixtures. No model ran.
- [ ] Confirm an approved offline runner, installed local model, native
  checks, independent review and restart on an actual consumer. Preserve
  the existing Phase 5 holds.
