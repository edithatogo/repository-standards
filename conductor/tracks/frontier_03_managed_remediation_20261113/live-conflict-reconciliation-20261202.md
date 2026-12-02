# Live conflict reconciliation extension — 2 December 2026

## Scope and ownership

The current user instruction expands F03 from supplied offline targets to a
central periodic conflict census and per-repository event detection, with
deterministic-first preparation, bounded recursion and rollout ordered by
confirmed conflicts, other open PRs, then remaining repositories. It supersedes
the earlier synthetic-only restriction for this new discovery/adoption work.

F03 owns the new controller, provider adapter, complete-tree adapter, caller
renderer and three workflow entry points. F06 retains model admission and
consumer acceptance. The existing signed PR planner/ingestion producer pins,
additive remediation ledger, remote apply refusal and #69 estate credential lane
are not changed. Consumer active paths and scientific acceptance remain owned by
their existing tracks.

## Increment

- Paginated public owned-repository and nested PR discovery, without a search
  result-window assumption; caller-scoped private repository observation.
- Exact live base-ref resolution alongside the provider's older PR base identity.
- Public metadata queue on a dedicated branch, no forced update, conflict/repeat
  accounting and explicit private-publication refusal.
- Bounded native/structural proposal acquisition and complete-tree assembly,
  preserving clean paths, modes, empty trees and replacement envelopes.
- Three-pass state reconciliation; duplicate/no-progress/cycle stops; bounded
  transient retries; drafts, forks, owner holds and hard eligibility refusals.
- Metadata-only PR/CI/push/manual/scheduled wakeups and a shared immutable caller.
- Existing model/workflow research and a benchmark-first fine-tuning decision.

The new controller's only remote write is the dedicated public metadata queue.
It has no PR writer, merge, model execution or consumer test-execution capability.
Agent-required records are pending requests, not successful agent runs. Public
enumeration is explicitly distinct from private-estate coverage.

## Verification and acceptance

The independent review reproduced stale-base false-clear and permanently held
transient-fetch failures; both were fixed with behavioral regressions. Complete
tree tests use actual disposable Git repositories and verify clean changes,
protected-path precedence, malicious envelope/revision substitution, whole-tree
budgets and ref immutability. Provider tests cover both pagination levels,
unavailable pages, cursor cycles, private-data refusal and queue races. Workflow
tests cover immutable shared source, read-only consumer tokens and trusted-main
queue publication.

The PR-target and workflow-run trigger exceptions were independently reviewed
against the exact source blobs. They retain only metadata wakeups and are scoped
to their individual trigger lines. Mutation regressions lock both callers and
the reusable job against added execution, secret forwarding, permission
escalation, PR-selected source and triggering-run artifact consumption. No
unrelated security finding or enforcement policy is suppressed.

Subsequent automated review reproduced two additional liveness defects. The
repository caller now rotates proposal slots across run numbers, focuses a
freshly discovered PR-target event and uses an independent daily rotation to
recover from skipped run-number strides. The durable controller retains a
completed advisory result across temporary metadata holds, preserving immutable
identities, hard refusals and attempt counts. Behavioral regressions demonstrate
stateless multi-run coverage and repeated hold/release recovery; neither fix
adds artifact reads, credentials, execution or merge authority.

The parallel candidate-verification increment was received on main during
delivery. Integration preserves its verifier, seven installed payloads and
24-check native canary, alongside the live controller's tests and documentation.
The tree adapter passes the original source inventories to the existing blob
budget guard: unchanged large regular objects are accepted under the received
exact-identity rule, while a changed large object is still held. Both cases are
covered by real-Git regressions. No concurrent implementation is overwritten.

Canonical CPython 3.15.2, the hash-locked tooling installation and full repository
tests are required before source acceptance. Hosted source/receiving checks and
actual scheduled/event observations are recorded on the delivery PR rather than
invented in advance or embedded as a self-referential source hash.

Remaining qualification is explicit: live GraphQL/event behavior, consumer
rollout observations, complete private coverage, admitted agent runtime,
repository-specific independent verification and App writer happy/stale/denial/
repeat/rollback evidence. No scheduled collector credential is borrowed or
manufactured to close those gaps.

See [operator guide](../../../docs/merge-conflict-automation.md) and
[model/workflow reuse research](../../../docs/merge-conflict-model-reuse.md).
