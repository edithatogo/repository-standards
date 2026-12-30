# CF-F native trigger context — 31 December 2026

This versioned handoff continues the
[30 December service qualification](cf-f-service-qualification-20261230.md).
It is not the mutable readiness register and does not mark CF-F complete.
The implementation base is `a7ae05f69be87f20512536073cd023bfe6f8671f`.

## Delivery boundary and ownership

The CF-F session is the integrator. Its implementation writer owns only the
two `reusable-merge-conflict-reconcile` workflow variants and their existing
assertions in `tests/test_merge_conflict_automation.py`; the integrator owns
the matching guard assertion in `tests/test_f02_f05_canaries.py` and this
handoff. Reviews are read-only. The controller, queue producer, shared
F03/F06/F07 plans and consumer work packages retain their existing owners.

The reusable producer must be received before its consumers adopt the new
immutable revision. Caller-pin adoption is a separate receiving boundary.
Neither a tested source change nor a successful producer PR qualifies an
unexecuted consumer or event.

## Recording gap and bounded change

Existing native job logs bind the actual caller and immutable reusable source,
but omit the pull-request activity subtype. A run labelled
`pull_request_target`, or a nearby timeline event, cannot by itself prove
`opened`, `reopened`, `synchronize`, `edited`, `ready_for_review`,
`converted_to_draft`, `labeled` or `unlabeled` execution.

Both reusable workflows now declare six additional environment fields on the
existing immutable-source validation step: event name, action, PR number,
PR head SHA, base ref and base SHA. GitHub's original step log retains these
selected values beside the existing caller/callee identities. The values are
data; the unchanged shell does not evaluate or use them. Non-PR events have
empty PR fields. The complete event payload is not copied.

There is no new step, job, script, API request, token, artifact schema or
permission. The metadata does not grant execution or publication authority.
Rollback removes the six environment mappings from both workflow variants
and their contract assertions together.

## Acceptance evidence

Before producer receiving, retain the original missing-field test failures,
focused and canonical validation, native workflow lint, independent review,
exact candidate tree and required hosted checks. Existing immutable-source
failure tests must still reject invalid caller/callee bindings.

After producer receiving, adopt its exact revision in both central split
callers through ordinary protected checks. Qualify each event from the original
run/attempt, actual source-validation and reconciliation jobs, selected native
context, original detection artifact and verified source identities. A
cancelled, skipped or zero-job run gives no execution credit. Every activity
subtype needs its own retained native observation; timestamps alone are only
corroboration. Retain an applicable nondefault-target observation separately.

## Continuing operational evidence

- Protected [PR #820](https://github.com/edithatogo/repository-standards/pull/820)
  received the retained-pending group isolation at `36c80ae6`. Its original
  received-main push
  [52772048632](https://github.com/edithatogo/repository-standards/actions/runs/52772048632)
  subsequently completed successfully. The earlier queued checkpoint remains
  valid history. Original manual run
  [52772654811](https://github.com/edithatogo/repository-standards/actions/runs/52772654811)
  was still pending at the continuation checkpoint; it is not replaced by a
  fresh dispatch.
- Protected [PR #816](https://github.com/edithatogo/repository-standards/pull/816)
  received bounded queue confirmation. Original received-source estate run
  [52774945254](https://github.com/edithatogo/repository-standards/actions/runs/52774945254)
  completed with verified queue publication, three preparations and 35
  controller API requests. Its complete discovery covered 110 public
  repositories and 51 PR observations. All 335 earlier charged records were
  preserved, advancing the ledger to 338 without a duplicate charged attempt.
- Five actually unserved central subjects remained after that run; already
  prepared and held subjects are not counted as unserved preparation backlog.
  Observe the fixed cohort through subsequent successful service opportunities,
  preserving eligibility exits, repository selection, per-repository budgets
  and original failures. Manual runs remain separate from scheduled cadence;
  the proposed seven-day observation window is not a contractual SLA.
- Consumer presence, exact-template compatibility, native execution and
  receiving remain separate observations. Local consumer policy and active
  path reservations are preserved. Private execution remains unqualified
  under the owner's confirmed resource constraint; no private dispatch or
  spending change is part of this continuation.
