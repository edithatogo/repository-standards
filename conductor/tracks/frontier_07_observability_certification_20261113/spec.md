# Specification — Continuous assurance scorecard and frontier certification

## Requirement and contract
Define falsifiable frontier status and sustain it through time-series assurance, not a static badge or self-declaration. Track coverage, evidence freshness, required-check execution, enforcement, escaped defects, remediation lead time, exceptions, flakiness and costs with explicit denominators and stratification.

## Acceptance criteria
Frontier designation is evidence-backed and dated, never permanent; all P0 hard gates demonstrated on applicable canaries; no unknown recorded as pass; audit regression reliably revokes designation; clear exceptions/owners/expiry and low-cost ongoing operation.

## Boundaries and dependencies
- frontier_01_evidence_inventory_20261113
- frontier_02_enforcement_20261113
- frontier_03_managed_remediation_20261113
- frontier_04_verification_harness_20261113
- frontier_05_release_supplychain_20261113
- frontier_06_agent_assurance_20261113

## Policy ownership
Central standards controls and evidence contracts only; consumer repositories retain their own product behavior, scientific correctness, and stronger controls. Write authority is separately gated. Never count scheduled/queued/unobserved checks as passed.

## Conflict service evidence

The 31 December service increment requires original event action, exact caller
and producer sources, current head/target observations, job timing and artifact
identity. Separate transitions must witness opened, reopened, synchronization,
draft/ready eligibility, label delivery and a target push while its PR is open.
A later successful schedule establishes only its observed catch-up interval;
preserve the earlier missed starts and their intended-slot denominator. Compare
immutable schema-3 checkpoints for charged history, new work, duplicate results,
age and API use. These witnesses depend on F03's persistence and F06's separate
admission gates. Installed configuration, one public sweep and private repository
visibility do not establish universal service coverage.

Use the shared [F03/F06 package](../frontier_06_agent_assurance_20261113/conflict-detection-first-20261229.md).
Report archived, unavailable, private and unsupported callers against the
observed denominator. Verify default and target branch configuration separately
from native run, attempt, job, reconciliation step and reusable revision. Event
execution still requires its original detection artifact to establish coverage.
Qualify missed/coalesced-event recovery and repeated schema-3 queue persistence,
backlog age, preparation latency, repository fairness, duplicate suppression,
attempts and API consumption before claiming sustained estate service.

Audit each policy epoch against active registration and exact immutable caller
bytes. Where a separately scoped PR-target caller is permitted, require coherent
pins/runtime with the ordinary caller and reject duplicate PR configuration.
Received #856 removes the central direct caller: retain its earlier execution
receipts as historical and report the resulting current coverage gap. An old
queued caller that starts after retirement does not restore the subscription.
Preserve missing/unavailable evidence, cancelled zero-job starts and their unknown
attribution. Policy readback and an actually executed reconciliation step are
separate requirements; workflow success alone gives no event-execution credit.

For a newly enrolled consumer, retain its original native receiving checks,
resulting default tree, exact installed caller and active registration separately
from actual post-receiving events. A feature-branch push is not a nondefault
PR-target witness. A private job refused before startup is an observed coverage
gap; keep the private repository identity and provider details access-controlled.

An ordinary consumer PR in a repository without enabled protection is not a
protected receiving witness. A successful matrix label is not proof of its
declared interpreter; inspect original execution logs. Preserve explicitly
disabled Actions and required native authoring gates as installation constraints.
For recovery, bind the actual observed nondefault head/target pair and timing to
the original later artifact; an earlier cancelled zero-job run gives no direct
event-execution credit and does not establish why the provider cancelled it.

The current schema-3 FIFO tickets encode order without clock observations.
Report missing historical backlog age and per-preparation duration explicitly.
Bounded timing belongs in the existing run summary, not durable queue records,
preparer results or provider snapshots. Record observation intervals and actual
preparation durations with monotonic clocks; preserve unknown or regressing
clock values without changing selection, attempts, callbacks or error handling.
Never subtract monotonic clocks across runs. Report API counter scope and whole
workflow startup/runtime separately from controller preparation time.

Saved-report aggregation keeps schedule-only behavior as its default. An
explicit observed-run selection may include push/manual samples with separate
event denominators. First-to-last observed spans are not actual PR backlog age,
continuous observation or sustained fairness. Historical reports without timing
remain valid with unknown durations; no new timestamp is inferred for them.

Keep a dated estate census immutable when a later targeted caller is received.
Record the new installation and original event witnesses separately until the
full denominator is observed again. A native policy that prohibits a trigger
remains an explicit partial-coverage constraint after other subscriptions are
updated; a green partial caller cannot become a recognized complete subscription
by changing its label. An ephemeral single-repository reconciliation is not a
new durable estate scheduling sample.
Preserve failed persistence receipts separately from later observed ref
advancement. Retain attempted and observed commit identities before diagnosing
a receiving mismatch; missing historical readback identities leave its cause
unknown. Count bounded receiving observations separately from transport-level
HTTP retries. Reconcile a changed connector-visible estate denominator without
upgrading installed subscriptions to event witnesses, and record unsupported
Git object formats explicitly rather than treating them as qualified coverage.
