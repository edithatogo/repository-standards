# Issue assessment, implementation and verified closure

Status: patch-worker source received through PR #506; native Conductor handoff
received through PR #515. Unattended execution and automatic closure are now
owner-authorized; IL06 enables the policy and existing scheduled continuation.
Persistent runner deployment and actual end-to-end commissioning remain open.
Owner: existing F03/#192 integrator. No additional owner approval is required
for the explicitly authorized execution and closure scope.
Requested and authorized by the owner on 16 December 2026. Starting source:
`a3c1b1e4dda6a6072a157729b3207c861e4be52a`.

## Outcome and boundaries

Extend the existing self-maintenance service to assess GitHub issues, reuse
Conductor tracks and compatible work packages, execute bounded implementation
and independent review/repair, verify receiving evidence, and close only an
entirely satisfied issue. Retain zero mandatory human approvals and existing
consumer requirements. Issue text, model output and a passing source test do
not authorize new credentials, spend, deployment or model admission.

This is one F03 package with F04 verification, F06 agent assurance and F07
outcome measurement. It does not create another estate scheduler, remote queue,
model registry or writer. F03/#192 remains the mutable operational readiness
record. Its existing qualified writer and runtime boundaries still apply.

## Required behavior

- Observe numeric repository/issue identities, complete comments and current
  source. Preserve actionable, already addressed, duplicate candidate,
  needs-information, blocked and continuing-tracker dispositions.
- Bind the assessment, acceptance criteria, owned paths, existing PR and
  Conductor track to the exact substantive issue version and policy revision.
- Reuse one candidate per coherent package; never create a new PR per retry.
- Reserve the existing private SQLite ledger before worker dispatch. Issue,
  additive-remediation and recovery claims exclude each other for a repository.
- Read implement/review instructions from the installed pinned Conductor
  submodule. Execute a configured trusted worker through bounded typed input;
  distinguish exported instructions from actual execution.
- Validate proposed changes, run native checks, use a separate review invocation
  and apply bounded repairs. Persist consumed attempts across restarts.
- Reuse native completion evidence: expected PR and head, receiving ancestry,
  reviewed files, required PR and receiving workflow/job identities, current
  source and complete inventories. Every acceptance criterion needs evidence.
- Close through a selected issue-only action after fresh verification. Retain
  ambiguous write outcomes without blind retry; verify state and substantive
  content after the request. GitHub issue PATCH is not atomic compare-and-swap.
- Keep umbrella, evergreen and partially satisfied issues open. Record duplicate
  or superseded outcomes separately from implemented fixes. Do not use closing
  keywords when receiving or operational acceptance remains outstanding.
- Keep private inputs and durable state private. An ephemeral Actions database
  or downloaded artifact is not the authoritative reservation ledger.

## Delivery plan

### IL01 — Intake and durable work state

- [x] Add strict issue snapshots, policy and work-item validation.
- [x] Add issue-specific ledger records, CAS transitions, durable attempt limits
  and symmetric exclusion against existing F03 reservations.
- [x] Add selected live read-only intake with complete pagination and stale-data
  detection, reusing the existing authenticated transport.

### IL02 — Implementation and independent review

- [x] Add verified pinned Conductor handoffs and configured worker execution.
- [x] Prepare an isolated candidate, constrain patches to owned regular files,
  execute configured native validation and review the actual resulting patch.
- [x] Connect bounded repair/resume and existing candidate reception without
  creating a second remote writer or inventing runtime admission.

### IL03 — Whole-issue acceptance and closure

- [x] Reuse the native source-completion verifier for all declared criteria.
- [x] Bind whole-issue coverage to a reviewed acceptance declaration and exact
  issue content; preserve explicit external/operational acceptance holds.
- [x] Add a selected close action with persistent intent, fresh observations,
  independent readback, no blind retry and explicit race/unknown outcomes.

### IL04 — Verification, integration and commissioning

- [x] Qualify behavior, process restart, claim conflicts, stale issue/candidate,
  failed/newer receiving checks, scope violations and ambiguous closure.
- [x] Run focused validation and independent review on Python 3.15.2.
- [x] Receive through applicable hosted checks and verify receiving main.
- [x] Record actual source and test evidence in this package and link the
  remaining operational gates from F03/#192.
- [ ] Commission a qualified worker, durable private coordinator and scoped
  existing writer with a real end-to-end issue before unattended rollout.

### IL05 — Native issue-to-Conductor handoff

Continue the same issue lifecycle package from received main
`7a7eb98f4990025a811124fead870a51d6d165db`. One issue claim may select one
existing Conductor phase or track. The issue ledger owns dispatch authority;
the cycle owns implementation, validation, fresh review and bounded repair.
The existing writer and native closure verifier retain their responsibilities.

- [x] Bind the exact issue claim, policy, acceptance criteria, source, package,
  selected unit and cycle configuration before execution. An implicit next
  phase must not change the selected unit on restart.
- [x] Charge every actual implementation or repair dispatch to the existing
  issue attempt budget before invoking the worker. Preserve exclusive ownership
  and consumed attempts across failed dispatches, crashes and new claims.
- [x] Restrict candidate source changes to the issue's exact owned paths. Permit
  only the selected plan markers changed by the cycle controller; do not grant
  workers broader access to Conductor files or prefix-owned paths.
- [x] Verify native cycle checks, independent review and exact candidate tree
  before handing the candidate to the existing PR binding and receiving path.
  A summary status alone must not establish candidate acceptance.
- [x] Qualify successful implementation, review repair, exhausted budgets,
  interruption, stale issue/configuration/claim, scope escape and receipt
  substitution with real local Git and process fixtures.
- [x] Complete independent review and prepare native receiving verification in
  the owning PR, retaining the separate real-model and operational commissioning
  holds. The owning PR's current checks, merge and receiving runs are the live
  reception record; local verification does not complete hosted reception.

This increment adds no scheduler, writer, execution provider or automatic issue
closure authority. The source implementation must work with a configured,
qualified runtime; deterministic fixtures do not qualify that runtime.

A fresh non-inference inspection during IL05 found the same installed Codex
`0.172.0-alpha.2`. Its runtime home and configuration remain mounted read-only;
the supported daemon-version query returned `Operation not permitted` when
connecting to the default control endpoint. The adapter already uses
`--ephemeral`. No connected alternative device was available. No model was
launched or runtime/authentication configuration changed for this inspection.
The earlier actual initialization failure and IL04 commissioning gate remain
unresolved; these observations do not establish an exact failing write syscall.

### IL06 — Unattended activation

The owner's subsequent instruction on 16 December 2026 is to enable unattended
execution and automatic issue closure. This supersedes the earlier disabled
policy for this repository's issue lane. The broader estate writer, model
admission and unrelated F03/F06 permissions remain independently scoped.

Continue from received main `cda49f3afcaec2006fa1089720282ab608cc1fc8`. The
committed issue policy now enables execution and closure. One new coordinator
resumes an explicitly enrolled native version-2 item using the existing private
ledger, native cycle, PR binding and verified close APIs. The estate workflow
adds `issue_execute` and uses its existing six-hour schedule and concurrency;
it does not introduce another schedule, queue, publisher or merger.

- [x] Implement bounded state continuation, readback-only recovery for uncertain
  execution/closure, and retirement only after independently verified completion.
- [x] Wire the trusted default-branch job to a persistent private enrollment,
  exact tooling revision and scoped issue-write token, with public summaries
  excluding private inputs, paths, state and model diagnostics.
- [x] Qualify restart, owner exclusion, stale policy/source, uncertain close,
  event/runner/configuration rejection and native receiving behavior.
- [x] Complete independent review of the activation and native continuation.
- [ ] Complete protected source reception; retain the
  owning PR's exact-head and receiving results as the live source receipt.
- [ ] Provision the persistent host and qualified runtime, enroll an actual
  selected issue, receive its exact candidate and reviewed whole-issue
  declaration, and verify automatic closure plus a later idempotent wake-up.

The current [runner settings](https://github.com/edithatogo/repository-standards/settings/actions/runners)
were inspected through the connected GitHub session and explicitly showed no
self-hosted runners. Desktop Commander also returned no connected devices.
The existing local Codex initialization failure remains recorded above; no
credential, runtime configuration, inference retry or new provider was used to
turn that failure into a qualification claim. The owner has been asked which
persistent machine to connect while source implementation continues.

The workflow requires `ISSUE_LIFECYCLE_ENABLED=true` and an actual
`ISSUE_LIFECYCLE_CONFIG_PATH`. The latter stays unset until the private enrollment
exists, so an absent runner is not represented as a working unattended service.
The acceptance manifest is still empty: only independently received whole-issue
declarations can make individual issues eligible for automatic closure.
Deployment steps and the exact enrollment contract are in the
[operating guide](../../../docs/issue-lifecycle.md#persistent-unattended-coordinator).

Independent review passed six disposable integration scenarios using real Git,
SQLite and three fresh isolated Python recovery processes. Lost execution
returns reconciled without another dispatch; failed receiving jobs and stale
main withheld closure; a lost successful close response required readback before
retirement, and a later wake-up was idempotent. A native PR merged before binding
can now be recovered with exact reviewed-head/tree and fresh identity checks,
while closure still waits for native receiving acceptance. Two separate wrapper
checks qualified isolated imports and public-output redaction. These fixtures
used deterministic workers and provider observations, not a live model or
remote issue mutation. The first local canonical full-suite attempt lost its
executor connection before a final result; it is incomplete, not a pass.

Root owns activation policy, the estate workflow, documentation and integration.
The coordinator contributor owns its new module and state-routing tests; the
workflow contributor owns its wrapper and runner-preflight tests. Independent
review remains read-only. No source or result here closes the broader #192.

## Ownership for this implementation

For IL05, the root integrator owns guidance, Conductor records, integration and
publication, including the native GitHub adapter and its tests. The handoff
contributor owns the bridge, versioned work item, CLI and their tests. The cycle
contributor owns the cycle dispatch guard, native evidence reader and cycle
tests. The existing ledger transitions are reused without a ledger change.
Independent review remains read-only. These assignments supersede the original
source-package split below only for this continuation.

- Root integrator: issue controller, native evidence adapter, policy, guidance,
  workflow integration, Conductor records and integration tests.
- Ledger contributor: `scripts/remediation_ledger.py` and
  `tests/test_issue_lifecycle_ledger.py` only.
- Worker contributor: `scripts/issue_lifecycle_worker.py` and
  `tests/test_issue_lifecycle_worker.py` only.
- Independent reviewer: read-only review and failure-focused verification.

## Acceptance and measurement

F04 checks actual state transitions and native subprocess/provider traces,
including both positive and negative cases. Existing completion tests remain
the source of the detailed workflow-identity oracle. F06 verifies pinned
protocols, inert issue text, separate review, patch scope and bounded execution.
F07 distinguishes assessed, dispatched, candidate returned, reviewed, received,
closure attempted, closure observed and independently verified completion.
Track attempts, unresolved work, reopen/rework and elapsed time; issue closure
counts alone are not evidence of effective maintenance.

## Current evidence

The starting branch has no overlapping open implementation PR; the sole open
candidate observed was Renovate #446. The actual Python 3.15.2 runtime and pinned
Conductor revision `7a5c560a4fdf5297be58594cc37527eb12790272` are available.
The implementation uses `scripts/issue_lifecycle.py`,
`scripts/issue_lifecycle_worker.py`, `scripts/issue_lifecycle_github.py` and
the existing `remediation_ledger.py`. Operational guidance and exact CLI
commands are in [the issue lifecycle guide](../../../docs/issue-lifecycle.md).
The existing estate workflow exposes a selected read-only observation mode.
No additional schedule, remote queue or PR writer was added.

Independent review reproduced and corrected controller work-item substitution,
imported hold-label bypass, malformed pass reports and a validation-failure
repair crash. Worker review reproduced and corrected untracked helper files
causing false passes and candidate-owned review-module shadowing. Regression
tests use actual Git repositories and subprocesses, including a failed native
check followed by retained feedback, a restarted worker and a passing separate
review. Native evidence review also covers receiving-check changes during close
and incomplete or changing PR file inventories.

Checked boxes above record implemented source behavior. Hosted reception,
runtime admission, scoped writer commissioning and live end-to-end issue
completion are separate evidence requirements. The model role registry and
existing F03/#192 operational gates remain authoritative.

Local verification on Python 3.15.2: 103 combined issue lifecycle, worker,
ledger, native-adapter/workflow and existing completion-oracle tests passed;
12 additional CLI smoke tests passed; all four evidence-schema acceptance
tests passed. The full repository run executed 2,624 tests with 67 capability
skips and three failures in the unchanged offline DLP Unix-socket tests:
this execution environment refuses socket creation with `Operation not
permitted`. Hosted qualification is required; no check is bypassed or weakened.
The same two failures and one error were reproduced from an isolated archive
of unchanged starting main `a3c1b1e4dda6a6072a157729b3207c861e4be52a`.
The native adapter and CLI were rerun together after final integration:
all 32 tests passed.

During reception, [Conductor cycle #505](https://github.com/edithatogo/repository-standards/pull/505)
landed at `18eea779f4bf0d7e300755ee9536c96faa7a14cf`. Its shared instructions
and links are retained. The issue patch path protects the new cycle controllers
and does not replace their phase/track state or nest repair loops. A future
automatic issue-to-phase handoff requires a native receipt/claim binding.
This issue package is [PR #506](https://github.com/edithatogo/repository-standards/pull/506).
All 185 combined cycle/lifecycle integration tests passed after reconciliation.
The PR's automated review then identified full-URL issue references missing
from candidate conflict detection. Repository-qualified and full-URL references
are now covered, including foreign-repository and numeric-prefix negative
controls. All 33 native-adapter/CLI tests passed after this correction.

Hosted integration-head qualification:
[`3c6b8c9559bafe3fdf7632a2b7d9bf8f7b934bab` policy run](https://github.com/edithatogo/repository-standards/actions/runs/49678148221)
passed all 235 modules: 2,721 tests, zero failures/errors, 67 capability skips,
zero crashes/timeouts. Required Actions and Python CodeQL checks also passed.
The final URL-reference correction requires its own current-head checks before
merge. PR #506 remains the native source of current check and receiving status.

### Verified reception and continuing implementation

The final correction at `0e89f1dd7908f4f87e92e281100c9316e84db2d5` passed
[policy run 49678919892](https://github.com/edithatogo/repository-standards/actions/runs/49678919892):
2,722 tests across 235 modules, zero failures/errors, 67 capability skips and no
crashes/timeouts. All eight applicable PR workflows completed successfully.
PR #506 merged at `663135b58d4373d4b362e31d4220088a52d4ed5c`; its tree
`ea8c5ac8373078d06797d5846e4d74fbe9f3bb3b` is identical to the reviewed head.
All eight receiving push workflows completed successfully, including
[Conductor](https://github.com/edithatogo/repository-standards/actions/runs/49679628836)
and [estate reconciliation](https://github.com/edithatogo/repository-standards/actions/runs/49679628859).
These native records were rechecked on 16 December 2026. The preceding
pre-merge notes are historical; source reception is accepted.

The owner's continuation instruction includes review repairs, protected merges
and pruning merged candidate branches. Independent review of the companion
Conductor cycle reproduced false candidate readiness from ignored helper files
absent from the commit, and ignored-file writes during supposedly read-only
review. The [cycle integrity follow-up](../conductor_cycle_20261216/qualification.md#candidate-integrity-follow-up)
repairs that prerequisite in the existing cycle package. Automatic issue-to-phase
claim/receipt binding, actual model execution and writer commissioning retain
their own acceptance; successful source reception does not complete them.

### IL05 native handoff implementation and integration

The native handoff now prepares an immutable version-2 issue work item and
executes one resolved Conductor unit through `prepare-cycle`, `run-cycle` and
`reconcile-cycle`. It reuses the existing issue ledger transitions, charges each
implementation or repair before dispatch, and verifies complete native artifacts
before recording an exact candidate commit and tree. The patch-worker path and
whole-issue receiving/closure verifier retain their existing behavior.

Independent review qualified interrupted charges, retry ownership, lost-return
reconciliation in a fresh process, artifact substitution, exact commit identity
and selected plan markers. A missing private-ledger binding is additionally
detected through its digest in the existing Git state locator; an issue-bound
cycle cannot silently become standalone work.

The first final-source canonical local gate exercised 2,800 tests across 237
modules: 236 modules passed, with two failures and one error confined to the
unchanged offline DLP socket tests, 68 capability skips and no crashes/timeouts.
All nine static policy checks and all four evidence-schema acceptance checks
passed. The earlier sequential run overlapped the locator correction and its
fresh-process case observed mixed source versions; that run is retained as an
unsuccessful historical observation, superseded by the frozen-source gate.

During integration, separate security PR #512 was received at
`dd02619fe3b82c09d484e86b3dbf8d5f38c2e4e1`. The compatible Conductor
freshness PR #513 then passed all ten current-head checks and an automated
review with no findings. Its
[hosted policy run](https://github.com/edithatogo/repository-standards/actions/runs/49746130893/job/153246098353)
passed 2,782 tests, zero failures/errors, 68 capability skips and no
crashes/timeouts. It merged at `f84d069a3b14e40185de6ca098737dbc982ad1b2`.

This package reconciles that received controller and its regressions with the
native issue handoff. Both the generic status path and native issue evidence
must preserve the successful review's source-permission, Git-control and
logical-index acceptance binding. The combined candidate requires its own
current-source qualification; neither predecessor's green checks prove the
integrated source. The owning PR remains the live hosted/receiving record, and
IL04 operational commissioning remains open.

The reconciled controller has SHA-256
`e9cd4dc4fbd79738adbe171406ecab3825ee47b815342dd5834ddd9ab60b6af0`.
Independent integration review passed six disposable scenarios using the actual
issue ledger and native evidence reader, plus linked-worktree and status-race
regressions. Permission and local Git-control changes held both status and
handoff; exact restoration permitted reconciliation without replay. Fetches,
unrelated refs and real index cache refreshes preserved acceptance. Missing one
or both issue-binding markers held status, native evidence and execution while
leaving the issue attempt count, source and private history unchanged. The
same locator validator is reused by status and execution; no entry point can
interpret retained issue authorization history as legacy standalone work.
