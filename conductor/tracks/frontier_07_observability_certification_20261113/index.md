# Continuous assurance scorecard and frontier certification

Status: **Native signed coverage retention and local recovery verified; durable deployment and impact incomplete** · Priority: **P1** · Created: 2026-11-13 · Updated: 2026-12-16

- [Specification](spec.md)
- [Execution plan](plan.md)
- [CF-F trigger, installation and service verification](cf-f-service-qualification-20261230.md) — bounded census, native observations, pending-run correction and remaining operational gates.
- [Newer fleet outcome and recovery qualification (1 January)](../mini_swe_agent_consolidation_20261231/autonomous-maintenance-qualification-20270101.md) — AM-WP2/3 retention, completeness and receiving outcomes; existing collector/recovery evidence retains its original scope.
- [Issue lifecycle outcome accounting (16 December)](../frontier_03_managed_remediation_20261113/issue-lifecycle-20261216.md) — distinguish actual execution, candidate reception, attempted close and independently verified completion.
- [Track metadata](metadata.json)
- [Metric definitions and qualification](metric-dictionary.md)
- [Current typesetting evidence scopes](../../../docs/typesetting-acceptance.md) — preserve helper, provider, native receipt and full-programme denominators.
- [Programme roadmap](../../frontier-roadmap-20261113.md)

Dependencies: `frontier_01_evidence_inventory_20261113`, `frontier_02_enforcement_20261113`, `frontier_03_managed_remediation_20261113`, `frontier_04_verification_harness_20261113`, `frontier_05_release_supplychain_20261113`, `frontier_06_agent_assurance_20261113`.

Existing related tracks remain independently open. Completion requires observed test and deployment receipts, not just merged documentation.

## OpenSSF alert #9 follow-up — 16 December 2026

The [current follow-up](best-practices-follow-up-20261216.md) addresses the
remaining documentation, warning, RSA key-strength and history-evidence gaps.
Its [67-answer proposal](evidence/best-practices-application-follow-up-20261216.json)
has 58 Met, three N/A and six explicitly explained Unmet answers. Three
source-admission paths now compare actual content with SHA-256 or exact bytes;
all mandatory criteria are supported after receiving the implementation.
The saved external application was still 73% at the initial observation.
Actual candidate checks, source reception, application persistence and the
provider's alert result remain separate receiving actions recorded in the
integrating PR. This increment does not close frontier deployment/impact gates.

## Current receiving checkpoint — 12 December 2026

The [current evidence reconciliation](receiving-20261212.md) receives eight
observed successful scheduled coverage runs and the latest bounded receipt:
six target runs, one available artifact and five failed producer runs. The
metadata listing is complete; the interval still has an artifact hold.
The native snapshot rehearsal verifies one observation and local recovery in
an ephemeral runner. Persistent placement, independent anchors, off-host
recovery, complete recurrence/backfill and measured outcomes remain open.

The earlier artifact recovery was completed and its failure diagnosed in the
execution plan. Its dated record below remains historical. No new collector,
scheduler, credential or writer is required by this reconciliation.

The [Best Practices application](best-practices-20261212.md) records supported
answers, owner attestations and unresolved criteria for alert #9. The associated
fuzz-builder repair binds the observed required image to the canonical
Dockerfile and retains the historical mismatch. Source qualification and
external badge enrolment remain separate; this checkpoint claims no passing
badge, release maturity or completed frontier certification.

## Historical receiving checkpoint — 30 November 2026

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


## Native actual-input retention and recovery — 6 December

[#365](https://github.com/edithatogo/repository-standards/pull/365)
adds explicit backed-up v2 storage, and
[#367](https://github.com/edithatogo/repository-standards/pull/367)
received `ee21698627c4d138fc5aad7032a15cc9a09d12fa`.
[Actual receiving rehearsal 47654624692](https://github.com/edithatogo/repository-standards/actions/runs/47654624692)
passed authentication, migration, retention, v1 recovery, v2 reopen
and v2 backup/restore. One observation retained in ephemeral runner
scope. The authenticated interval remains `artifact_hold`; metadata
listing completeness does not establish target archive bytes or
successful all-target coverage. Exact receipt SHA-256 and controls
are recorded in [signed-inventory-provenance.md](signed-inventory-provenance.md).
The bounded local mechanism is qualified; actual operator-approved
private persistence, independent anchor and off-host restore,
scheduled recurrence and real outcomes remain unqualified.
