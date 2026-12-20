# Specification

## Problem and scope

The repository validates a pinned Conductor installation and documents an
implementation/review loop, but does not execute that loop. Add a reusable
controller for one explicitly selected phase or track, an agent adapter and a
workflow entry point. Keep each coherent delivery package on one candidate
branch, applying findings there before an independent review of the new head.

Phase boundaries govern execution and review; the existing work-package
contract governs PR boundaries. Conductor remains the readiness authority.
One unit per invocation permits bounded scheduling and durable resumption.

## Required behavior

1. Inspect actual Git state, Conductor context and the selected track. Resolve
   package context, dependencies and ownership using `scripts/work_packages.py`.
   Refuse ambiguous phase selection, incomplete dependencies and conflicting
   ownership. Configuration must select the repository, track and package.
2. Invoke the configured `conductor-implement` instructions, or an explicitly
   selected adapter to the immutable official Conductor protocol. Limit work to
   the selected unit and owned paths. Preserve unrelated phases and instructions.
3. Execute declared native checks and bind their actual results to the candidate.
   Review in a fresh, read-only agent session using `conductor-review`, the
   specification, selected scope, candidate identity and verification evidence.
4. Return actionable findings to the designated writer on the same branch.
   Re-run verification and review after repairs. Invalid results, stale bindings,
   unknown/failed checks, prohibited changes and interrupted attempts cannot
   become successful candidates.
5. Persist attempts before dispatch, retain repair limits across restart, enforce
   process deadlines and stop on exhausted budgets or repeated nonprogress.
   Retain a usable checkpoint and precise blocker. Prevent concurrent local
   controllers from writing the same repository.
6. Preserve the separation between a reviewed candidate, hosted acceptance,
   receiving-main verification and operational/whole-track completion. The new
   controller supplies a handoff to existing PR management; it does not grant
   remote write or merge authority from model output.
7. Provide a reusable workflow and consumer example. Execution uses a trusted,
   explicitly configured persistent runner and isolated candidate checkout;
   durable private state is outside source, shared with subsequent invocations.
   No schedule or consumer is silently enrolled and no provider is provisioned.

## Contracts and implementation constraints

- Use Python standard-library code, the existing work-package resolver, the
  pinned Conductor source and the consumer's declared validation commands.
- The runtime accepts explicit skill configuration and emits structured results
  with role, source identity, disposition, findings and evidence. Fresh reviewer
  sessions cannot edit candidate source or apply fixes.
- The agent cannot change its own acceptance contract or mark unrelated phases
  complete. Repository content and model output do not grant new permissions.
- The resolved runtime executable is outside the writable candidate and remains
  bound across implementation and review. Rejected provisional completion leaves
  the selected phase visibly held without overwriting a changed plan.
- Keep implementation and review processes free of GitHub write credentials.
  Hosted execution must remain in the selected consumer's appropriate context.
- State and diagnostic output remain private to the configured runner unless
  separately published through the receiving repository's existing policy.
- Preserve current F01/F03/F06 provider and writer holds. This feature's bounded
  operator-selected runtime is distinct from the proposed shadow PR-review lane.

## Acceptance and evidence

Demonstrate phase and whole-track selection; native checks; implementation,
review, repair and re-review through harmless controlled subprocess fixtures;
stale-review refusal; scope and path protection; dependency/ownership conflicts;
restart-safe budgets; malformed result rejection; bounded timeout/cleanup; and
candidate-versus-received completion semantics. Run the full policy suite with
the qualified interpreter specified by [AGENTS.md](../../../AGENTS.md#development-and-validation)
and the authoritative `prepare_ci_python.VERSION`, plus independent read-only
review. Preserve actual failures and capability skips. Hosted checks must qualify
the submitted head.

An actual model/consumer pilot must be labelled separately from fixture tests.
Where configured runtime/authentication or a persistent runner is unavailable,
record that operational gate accurately; do not fabricate model execution or
complete the deployment portion from source validation.

## Exclusions and rollback

No new paid service, model training, fleet enrollment, privacy-boundary change,
mandatory human reviewer, track deletion, protection weakening or automatic
issue closure. Other issue-processing and skill-update work keeps its own owner.
Disable the consumer caller to stop new runs; preserve candidate branches and
state for inspection. Revert the bounded source increment through normal Git
reception if needed. No shared-history rewrite or automatic candidate deletion.
