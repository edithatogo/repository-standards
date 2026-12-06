# Continuous assurance scorecard and frontier certification

Status: **Scoped live coverage and first native signed receipt verified; durable history and impact incomplete** · Priority: **P1** · Created: 2026-11-13 · Updated: 2026-12-06

- [Specification](spec.md)
- [Execution plan](plan.md)
- [Track metadata](metadata.json)
- [Metric definitions and qualification](metric-dictionary.md)
- [Programme roadmap](../../frontier-roadmap-20261113.md)

Dependencies: `frontier_01_evidence_inventory_20261113`, `frontier_02_enforcement_20261113`, `frontier_03_managed_remediation_20261113`, `frontier_04_verification_harness_20261113`, `frontier_05_release_supplychain_20261113`, `frontier_06_agent_assurance_20261113`.

Existing related tracks remain independently open. Completion requires observed test and deployment receipts, not just merged documentation.

## Current receiving checkpoint — 30 November 2026

#202 received. Postmerge coverage job [46426817661](https://github.com/edithatogo/repository-standards/actions/runs/46426817661/job/141875793778) exited 2 after 29 passing focused tests; snapshot and catalogue/readiness canaries succeeded. Recover failed artifact and qualify private storage/recovery/real outcomes.

[Full issue and programme reconciliation](../../merge-reconciliation-20261130.md).


## 6 December 2026 — receiving interval and history reconciliation

[#352](https://github.com/edithatogo/repository-standards/pull/352) and
[#354](https://github.com/edithatogo/repository-standards/pull/354) are merged.
The [actual receiving report](https://github.com/edithatogo/repository-standards/actions/runs/47640456536)
at `f7225b6db45e33df165a3ea4813ede551a52f74a` lists 15 target workflow runs
during 00:00–05:59:59 UTC using two metadata requests for identity/run listing;
five artifacts available, ten unavailable, zero scheduled runs, incomplete
artifact listing. Its 642-byte ZIP (artifact 15982894887) independently
matches SHA-256 `28296043013540b94dbddea0803253b0f3b2b136e0b96d8f2766dbc0f4fc1c25`.
The run failed, not a whole-repository denominator or a recurrence pass.
See [#69](https://github.com/edithatogo/repository-standards/issues/69#issuecomment-7456211356).

[#357](https://github.com/edithatogo/repository-standards/pull/357) adds a
bounded, read-only interval history reconciliation over already acquired
schema-2 aggregate JSON receipts. Require caller-supplied exact bytes and
independently supplied SHA-256, aligned inclusive six-hour slots, a maximum
28 slots and 112 receipts (64 KiB each), and one independently approved
producer/horizon. Deduplicate exact bytes, distinguish missing/incomplete,
empty, consistent observations and artifact holds; disagreeing observations
hold even when a newer report is successful. Only fixed aggregate statuses,
counts and disjoint backfill candidates are returned; unknown fields and
receipt digests are not exposed. No automatic replacement, archive
acceptance, producer authentication, storage migration or scheduler.

This pure assessment is not a new store. The existing signed inventory
ingestion/private SQLite lifecycle remains the owner of durable evidence.
Caller-side acquisition, identity/attestation, private persistence,
authorized backfill, retention and independent measurement remain open.
Artifact availability is not archive verification or an outcome measure.


## First native coverage-receipt authentication — 6 December

[#363](https://github.com/edithatogo/repository-standards/pull/363) received
at `e2bdb1f63b84ede5b1c8049d7b9bbc4ce008a84d`.
[Native verification 47649096073](https://github.com/edithatogo/repository-standards/actions/runs/47649096073)
passed. The selected 06:00–11:59:59 UTC coverage receipt is bound to
producer run 47646827269, attempt 1; independent native signature
verification, wrong-attempt rejection and positive recheck passed.
The interval is `artifact_hold`, with 23 available artifacts and
two failed producer runs among 25 targets. Artifact metadata listing
is complete, not target archive bytes or historical attempts.
See [signed provenance](signed-inventory-provenance.md) for exact
archive digest and receipt controls. Existing unsigned observations
remain unauthenticated and retained. Persistent history, independently
retained anchors, actual recurrence, outcomes and estate qualification
remain open; no track completion or dispatch authority.
