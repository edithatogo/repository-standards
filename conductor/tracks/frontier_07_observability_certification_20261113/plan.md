# Execution plan — Continuous assurance scorecard and frontier certification

## 16 December — F03 issue lifecycle accounting

The [F03 delivery package](../frontier_03_managed_remediation_20261113/issue-lifecycle-20261216.md)
records semantic assessment origin, actual worker starts, consumed attempts,
reviewed candidates, native reception and four separate closure observations:
attempted, acknowledged, state observed and completion verified. Unknown results
remain unresolved. F07 operational acceptance requires elapsed time, rework and
reopen evidence from commissioned runs; source tests and closure counts alone
do not establish maintenance impact.

## Incremental deliverables
1. Publish machine-readable metric dictionary and explain how unknown, inapplicable, blocked and failed results differ.
2. Use risk-weighted scorecards with hard blockers: stale inventory, missing required gate, unresolved executed secret finding, unsupported privacy claims and unverified publication evidence.
3. Implement longitudinal data retention, audit diff and signed evidence exports; provide redacted public and access-controlled private views.
4. Evaluate independent adversarial canaries and simulated drift, including an invalid exception, expired pin, failed scheduled check and false-green snapshot.
5. Review policy precision, cost and false-positive impacts quarterly; avoid gaming by using hard gates plus trend diagnostics rather than an arbitrary blended score.

## Implementation loop and review
For every numbered increment: define fixtures and negative controls, demonstrate failing tests, implement the minimum coherent change, run focused and full policy checks, perform independent automated security/behavioral review, fix findings, then verify hosted canary and exact-commit evidence. Update track status only after evidence; archive only after documented acceptance. Use scoped PRs, never force-push or bypass required checks.

## Owned paths (initial candidates; reconcile before edits)
- `audits/`
- `registry/assurance-controls.json`
- `docs/assurance-scorecards.md`

## Release gate
Frontier designation is evidence-backed and dated, never permanent; all P0 hard gates demonstrated on applicable canaries; no unknown recorded as pass; audit regression reliably revokes designation; clear exceptions/owners/expiry and low-cost ongoing operation.

## Blockers and recovery
API forbidden, unsupported entitlement, unstarted runners, stale branch, unmerged consumer PR and nondeterministic test are explicit unresolved states. Maintain retry bounds and no-false-green accounting. Do not claim estate deployment when only central code passes.

## 30 November 2026 — historical receiving checkpoint

The #202 synthetic aggregate contract is received. Current provider metadata collection failed with exit 2 after 29 focused passes, artifact 15383030340 retained. Recover the receipt, classify the failure, and independently qualify live coverage. Snapshot canary and catalogue schedule/attestation/readiness passed in observed runs. Approved private storage, off-host recovery and measured outcomes remain open.

[Full issue and programme reconciliation](../../merge-reconciliation-20261130.md).

## Coverage failure diagnosis — issue #69

Artifact 15383030340 from [run 46426817661](https://github.com/edithatogo/repository-standards/actions/runs/46426817661)
has verified ZIP SHA-256 `483a071fa79dc29c22681b4b884f1688534b29cd364a3e422799cb5ef318000e`.
It records `run_listing_changed` after 15 requests and 1,363 rows, with completed
child counts but an incomplete parent. It does not identify the changed fields.
The reporter now records only aggregate initial/final sample mismatch counts:
missing identities, changed status/conclusion, changed `updated_at`, and other
metadata changes. Counts can overlap; no IDs or field values are included. The
existing incomplete result, request budgets and comparison remain unchanged.
A future successful live observation and the other F07 gates are still required.


## 6 December — bounded receiving acceptance

- [x] Qualify target-workflow identity and bounded completed interval
  acquisition on actual receiving metadata (#352/#354/#359).
- [x] Preserve conflicting interval observations and exact repeats with
  the received #357 history assessor, including actual-input replay.
- [x] Receive #362 signing and explicit selection verifier; independently
  qualify one actual completed signed coverage run through #363 and
  [47649096073](https://github.com/edithatogo/repository-standards/actions/runs/47649096073).
  The authenticated interval retains an artifact hold; no historical
  unsigned observation is retroactively authenticated.
- [x] Bind verified receipt/member bytes and exact producer identity to
  the existing private store (#365), then qualify native actual-input
  retention, backed-up v1→v2 migration, close/reopen and local recovery
  (#367; [47654624692](https://github.com/edithatogo/repository-standards/actions/runs/47654624692)).
  Ephemeral runner scope only; one actual signed observation.
- [ ] Authorize the actual persistent destination and retention owner;
  retain a separately protected backup digest/identity anchor and
  qualify independent off-host restore and stale/rollback refusal.
  No same-store hash is sufficient as independent rollback protection.
- [ ] Verify scheduled recurrence and backfill/gap reconciliation without
  discarding conflicts; retain per-attempt and target archive evidence.
- [ ] Measure independent real repair/outcome labels, time/compute/cost
  and longitudinal coverage before claiming operational benefit.

The overall F07 hosted canary/implementation/estate certification flags
remain false because this is one bounded receipt, not full operational
acceptance. See [signed-inventory-provenance.md](signed-inventory-provenance.md).

## 12 December — current receiving reconciliation

This receiving package also owns the dated Best Practices application,
public-response evidence, interface/build index and three-file fuzz-builder
identity repair. Root is the integrator and writer for these F07/doc paths;
the isolated fuzz author supplies exact reviewed bytes. Existing independent
F01/F03 and offline-security work keeps its own ownership and acceptance.

- [x] Receive the latest coverage ZIP and independently reproduce its six-run
  target denominator from the completed three-page interval query. Preserve
  its one available artifact, five failed producers and artifact hold.
- [x] Record eight observed successful scheduled collector executions without
  treating a first-page run listing as a complete intended-slot denominator.
- [x] Receive the current snapshot rehearsal's exact aggregate receipt, with
  one authenticated observation and ephemeral backup/reopen/recovery scope.
- [x] Inspect one historical failed producer's actual attestation log: its
  transparency-log request failed with HTTP 500. Retain that failure beside
  the later successful producer on unchanged inspected implementation.
- [ ] Complete the existing persistent-placement, independent anchor,
  off-host restoration, recurrence/backfill and actual-outcome requirements.

The [dated receiving record](receiving-20261212.md) binds exact source,
provider and artifact identities. No runtime repair is supported by this
observation; no retry, workflow activation or broader permission was applied.
All four implementation, hosted-canary, estate and certification flags in
track metadata remain false. The earlier receipts retain their original scope.
