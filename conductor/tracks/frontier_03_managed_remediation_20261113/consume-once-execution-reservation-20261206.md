# Consume-once execution reservation — 6 December 2026

Refs #192/#24/#323/#351/#355. F03/F04/F07. Base
361fb3adac4ca59bcae0f2117cd625e30d3d6186. The existing recovery claim
and additive reservation use one private SQLite file and BEGIN IMMEDIATE.
A claim is an advisory fence, not an execution slot. This increment
adds an explicit one-shot transition before hypothetical consumer checks.

## Acceptance contract

- Extend the existing ledger with one namespaced recovery_dispatches table.
  No second database, queue, scheduler, writer or change to native
  reservations/recovery_claims columns. Require the existing exact
  recovery fence, claimant, operation and fresh head/base/policy identity.
  Only one fixture attempt per fence, even with identical concurrent
  callers, restarts or a changed candidate/profile.
- Bind candidate tree, fixed-profile digest, claim operation/evidence,
  claimant, fence and consume time into a canonical dispatch digest.
  Atomically persist before any hypothetical dispatch and return only
  after commit. The function never executes a package, model or command.
- Record one independently asserted terminal fixture outcome
  (completed, failed, not_started) bound to the dispatch. Unknown outcomes,
  invalid or stale evidence, partial/changed identities and locked
  databases hold. No retry or expiry takeover. A terminal observation
  alone never retires the fence. Existing retire_recovery requires the
  exact retained terminal digest/observer and non-regressing clock if a
  dispatch exists; legacy no-dispatch advisory retirement remains supported.
- Existing repository-wide exclusion against additive reservations
  survives until explicit retirement. Retired operations remain spent.
  Keep all execution/inference/write/merge/authentication/retry flags false.
  This records fixture bookkeeping, not provider-side fencing, candidate
  admission, approved task execution or verified independent closure.
- The trusted private store and caller still supply clocks and evidence.
  All clients must be upgraded before use; an older writer does not
  participate in the new protocol. A preexisting database is opened
  read/write only for consumption/outcome. Missing schema holds until
  the existing reservation path upgrades it. A deleted/tampered/restored
  database or copied trust domain is not protected by SQLite alone.
  Independently authenticated latest state and receipt verification,
  actual consumer isolation, remote transaction and App gates remain.

## Test-first evidence

Hosted RED at 5863368b5cce03d420788483602824dbeae654d3:
[policy job](https://github.com/edithatogo/repository-standards/actions/runs/47645011507/job/146067822501)
(Python 3.15.2), 1,966 discovered, one intended ImportError for
consume_recovery_dispatch, 39 existing skips. Seven new test methods
exercise native SQLite concurrency, exact scope/fence and freshness,
unknown terminal and additive exclusion, terminal receipt/replay,
legacy retirement, absent/locked store and corrupt candidate/profile
binding. Implementation follows observed RED; fresh hosted GREEN,
full policy, independent review and receiving-main evidence required.
No local full-suite execution asserted.

#351 fixed npm and #355 fixed uv experiments establish narrow native
toolchain evidence, not arbitrary consumer tasks. #358 retains the
unqualified remote expected-OID rejection hold. Next integrate the
existing controller with independently authenticated execution evidence,
qualified protected storage, exact receipt and candidate verification,
then one scoped consumer executor; no second control plane.
