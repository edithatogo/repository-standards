# System One atomic checkpoint-bound transitions — 6 December 2026

Refs #192/#338/#339/#340/#342. D05/F03/F06/F07 synthetic-only increment.
The evidence provenance PR #339 merged at
40193d3620e7e166d46c647d99e9ab989ac2e301 after current-head review, eleven
successful and two intentionally skipped checks. #340 is in serial
receiving. The disjoint CallTrack scanner workflow #341 is preserved.

## Acceptance contract

- Reuse the same private SQLite ledger and existing consume/outcome rules.
  Extract a logical checkpoint helper that reads the caller's transaction;
  standalone comparison remains read-only. No second database, queue or writer.
- Require exact externally retained checkpoint bytes, digest and context
  (ledger ID, sequence, predecessor, capture clock) before a transition.
  Verify the complete logical trial namespace within the same BEGIN IMMEDIATE
  transaction that consumes or finishes the operation. Reject an earlier
  clock, mismatched snapshot, malformed inventory or stale anchor.
- Construct successor checkpoint bytes inside the same transaction, bound
  to the previous digest and incremented sequence. A successor failure
  (including sequence exhaustion) rolls back the mutation. Return only
  after successful commit; terminal unknown observations remain held.
- The existing unanchored fixture APIs remain synthetic and cannot dispatch.
  The anchored functions still do not authenticate the supplied latest
  anchor, physical storage identity, provider or owner approval. Both
  an old database and old anchor restored together can defeat the local
  comparison. A successful commit requires independently durable external
  successor publication before any future dispatch. A crash between commit
  and anchor publication is a hold requiring independent reconciliation,
  not an authorization to retry or refund. No external anchor service or
  atomic cross-system transaction is supplied.
- No real provider transport, credentials, budget release, inference,
  admission, production activation or write authority.

## Validation

Test-only RED at 0ed686f88275bd83547a0b610d00983cb09d37e2:
[hosted policy job](https://github.com/edithatogo/repository-standards/actions/runs/47625724327/job/146006613955)
on Python 3.15.2 reported 1,781 tests, one expected import error (missing
consume_anchored_once) and 39 existing skips. Six new test methods cover
checkpoint-bound consume/outcome, stale and malformed anchors, concurrent
claimants, restore of a pre-consume backup, successor overflow rollback,
and unavailable terminal observations. Fresh GREEN, complete hosted checks
and independent exact-head review remain required. Local container cannot
resolve GitHub and does not have a full checkout; no local pass is asserted.
