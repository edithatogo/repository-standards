# Private lifecycle planning preview and receiving reconciliation — 6 December 2026

Refs #22, #16, #24, #192. Primary F02; F01 inventory and F03 proposal planning
remain their existing owners. No new track, provider, registry, store, scheduler,
model call, remote writer, or destructive action.

## Received advisory

PR #343 merged at `3302b98c7c2dda1355c5987b6639a11c0dc9749c`. The tested head
`2fa7a7d36a12de7d190d84241c2d58d898c06efc` had 1,802 tests discovered,
1,763 passed and 39 existing capability-dependent skips on Python 3.15.2
([policy gate](https://github.com/edithatogo/repository-standards/actions/runs/47628868691)).
Five observed receiving-main runs passed: [conflict reconciliation](https://github.com/edithatogo/repository-standards/actions/runs/47629111986),
[PR integration plan](https://github.com/edithatogo/repository-standards/actions/runs/47629112030),
[privacy](https://github.com/edithatogo/repository-standards/actions/runs/47629111959),
[security lint](https://github.com/edithatogo/repository-standards/actions/runs/47629111973),
[Scorecard](https://github.com/edithatogo/repository-standards/actions/runs/47629111998).
This is the previously received offline advisory only, not an enforcement
canary. F02 in-progress status reflects that source increment, not completion.

## Narrow implementation

The private F01 v1 inventory has numeric IDs, stable-head evidence, private/fork
flags, but does not carry authoritative upstream lineage or internal/public/private
visibility detail. The legacy structural audit has names, not independently
observed numeric IDs and exact source heads. Neither can establish lifecycle
approval. Never join the two by name alone or manufacture absent lineage.

The opt-in, in-memory `scripts/lifecycle_remediation_preview.py::preview` composes
the existing F01 semantic validator, F02 advisory and F03 proposal planner.
The caller must independently authenticate the three JSON-native inputs and
their canonical SHA-256 digests, validate the F01 schema, and bind the audit
rows' explicit repository IDs and source heads to independently observed identity.
The sidecar carries snapshot and audit digests plus one record per ID, matching
source head, explicit lineage/visibility observation, and verified owner
decision. Times are timezone-aware ISO strings in the input records. The
preview checks exact digest/ID/head/name/flag binding, freshness, complete
declared inventory scope, uniqueness and bounded row/byte counts. It holds
legacy name-only rows, unavailable/unstable/empty repositories, stale or
inconsistent evidence, and restricts reference/retirement dispositions.
Existing F03 checks still hold inconsistent controls and bound proposals.

Matching digests do not authenticate an approver, prove provider evidence,
qualify a live snapshot or authorize writes. No CLI, file I/O, provider calls
or production caller is introduced. Private results must remain private;
public evidence may carry counts only, subject to existing disclosure gates.
Never treat a lifecycle restriction as an exemption from passive inventory,
security controls or current obligations. The original planner and live
workflow remain unchanged; this is not production enforcement.

## Focused qualification

Test-first isolated Python 3.13.5 execution: missing-module RED; nine initial
tests GREEN. Added stricter negative controls; 12 tests with three failing
assertions (Boolean schema version and list-shaped observation/approval)
before strict-type fix, then all 12 passed. The local source of the existing
F02 advisory and F03 planner matched their Git blobs. F01 semantic validation
functions were transcribed into an isolated harness with a minimal synthetic
observation fixture helper; this was not a full checkout or full F01 schema
test. The proposed two new file blobs match the locally tested files.
Require the receiving Python 3.15.2 full suite and independent automated review.

## Remaining acceptance

F01 secure credential, authenticated inventory and private receipt handling
remain external gates; no credential is requested in chat. A later increment
must establish native observation of IDs and heads, exact upstream and
visibility evidence, independently authenticated owner decisions, schema and
receipt binding, private storage and operational canaries with existing
security/writer gates intact. Retirement preservation remains separate:
verified complete restore, PR/issues/wiki/Pages/release preservation, consumer
and workspace reconciliation, and explicit administrative authority. The
preview cannot authorize detachment, visibility changes or deletion.
