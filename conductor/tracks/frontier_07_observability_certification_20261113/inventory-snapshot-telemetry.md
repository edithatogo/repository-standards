# Read-only inventory snapshot telemetry — 29 November 2026

Refs #69, #192 and F07. Independent follow-on to merged #203
(`8eb1d9bfe522ae39384605c3aa9a976041f81dff`); does not edit #196,
#202 or existing workflow/track-owner files.

## Implemented increment

`scripts/inventory_snapshot_ledger.py` consumes the existing inventory ZIP
and independently obtained GitHub run and artifact API metadata. It checks
the exact archive digest/size, artifact/run/attempt/repository identity,
workflow, main-branch successful execution, scanner revision and observation
window. It accepts only the existing bounded, read-only v1 plan, with no
extraction, duplicate JSON keys, duplicate PRs, extra fields or unknown states.

A dedicated private SQLite connection retains only aggregate dispositions,
snapshot/run/attempt/artifact identity, revision and digest. Atomic insertion,
identity and digest uniqueness, and repository/revision/observation uniqueness
prevent repeated counting or conflicting substitutions. A repeat is
idempotent; history is a sequence of snapshots, not a count of unique PRs,
successful repairs or avoided maintenance events. Output omits PR identifiers
and per-PR revisions. The database and raw metadata remain private.
The bounded history interface fails instead of silently truncating.

## Qualification

Python 3.13.5: initial missing-module failure; nine initial focused methods
passed. Two additional adverse tests reproduced re-compressed observation
duplication and uncommitted explicit-autocommit transactions. Corrected
implementation: eleven focused methods passed. Exact tested Git blobs:

- Module: `f16c52ce192d553356358e41bb6bb810cd125be6`.
- Tests: `e83ca355fd7bd848812ad9706afa4c9fd5551f0b`.

Real read-only historical observation: [run 45785120410](https://github.com/edithatogo/repository-standards/actions/runs/45785120410),
attempt 1, artifact 15099572973, scanner revision
`49b532a8cb5627fe904ae6fa7032b6814fb001f3`. Separately retrieved run/artifact
metadata matched the downloaded ZIP's actual SHA-256 and 1432-byte size.
Digest-first checksum:

```text
b880e2f11754d22bcef578ca0ba07fc05b2fd568c8fabb1fa6c887890bd5f332  pr-integration-plan-45785120410-1.zip
```

Observation 26 November at 08:41:16.527351 UTC: 27 open PRs, 13 held,
14 waiting, zero inspect-conflict/base-update/checks/merge-candidate
dispositions. Native file-backed SQLite insertion succeeded, connection
closed, repeat ingestion returned inserted=false, history contained one
snapshot. The test database was temporary; no production data store or
continuous capture was created. This is archive integrity/identity
consistency against connector-fetched metadata, not signed provenance,
completeness of GitHub state or proof of maintenance impact.

## Remaining gates

- Full hosted Python 3.15.2 policy suite, applicable checks, independent
  exact-head automated code review, protected integration and receiving-main
  checks. Preserve #196 distinct security review and #202 independent approval.
- Qualify a bounded read-only provider acquisition path for run attempts and
  artifacts; separate metadata capture from payload, pin trusted workflow
  revisions, exercise failed/expired/missing observations and preserve coverage
  gaps. This library does not fetch or authenticate API data by itself.
- Qualify actual producer attestations via the existing F04 adapter; establish
  private persistent storage permissions, durable retention, backup/restore,
  schema migration and operational bounds before scheduled ingestion.
- Add paged/versioned longitudinal outcome events, independent outcome labels,
  pre/post follow-up windows and matched resource measurements, then compose
  with the monthly aggregator and #203 evaluator. No current metric is evidence
  of causal time savings, repair quality or model drift.
- No live repair replay, model inference, privileged writer, policy change,
  automatic model promotion or deployment in this increment.
