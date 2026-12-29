# Execution plan — Risk-tiered enforcement and privacy rollout

## 29 December 2026 — repository defaults for shared maintenance

- [x] Reconcile the approved repository IDs, active workflow sources and
  [settings audit](workflow-defaults-20261229.md) under Deliverable 4.
- [ ] Obtain an administrator readback for every selected repository. Verify
  the requested default and unchanged pull request approval option. Resolve
  each unknown or changed target before closing this item.

## 28 December 2026 — public enforcement and receiving checks

The [maintenance record](merge-reconciliation-20261228.md) reconciles the
earlier branch exceptions, PR outcomes and default-branch checks under
Deliverables 3 and 4. The repository workflow defaults above still need
their own administrator readback. Keep live canaries and rollout open.

## Incremental deliverables
1. Define fail-closed enforcement contract per risk/archetype: required checks, ruleset semantics, approval_count=0, signed/tag protection where applicable, scoped recovery and immutable evidence.
2. On representative canaries, test safe/unsafe PR merge outcomes, missing checks, fail/skipped/queued/not-started jobs, stale SHA, bypass attempts and deletion/force-push protection.
3. Reconcile consumer privacy PRs and blocked installations via existing rollout track, without treating PR creation as installed or scan configured as executed.
4. Record admins-only gaps as manual external blockers rather than fabricated successful updates; maintain action-level audit of exceptions and rollback.
5. Pilot change simulation and conflict-free ruleset activation by risk tiers; then expand in bounded batches.
6. Receive the scoped offline lifecycle preview, using the existing F01 semantic validator and F03 proposal planner. Bind exact private inventory, audit and lineage/approval records independently; hold missing immutable IDs/heads, stale or contradictory records, and restrict reference/retirement candidates. Require verified origin/approval and private receipt binding plus independent review before any operational caller; do not change passive observation, security checks, or write authority. See [lifecycle preview](lifecycle-preview-20261206.md).

## Implementation loop and review
For every numbered increment: define fixtures and negative controls, demonstrate failing tests, implement the minimum coherent change, run focused and full policy checks, perform independent automated security/behavioral review, fix findings, then verify hosted canary and exact-commit evidence. Update track status only after evidence; archive only after documented acceptance. Use scoped PRs, never force-push or bypass required checks.

## Owned paths (reconciled)
- Central enforcement contracts, simulator, schema, registry, standard doc, and tests:
  - `scripts/f02_enforcement_policy.py`
  - `schemas/enforcement-policy.schema.json`
  - `registry/assurance-controls.json`
  - `tests/test_f02_enforcement_policy.py`
  - `docs/enforcement-policy-standard.md`
  - `conductor/tracks/frontier_02_enforcement_20261113/{plan.md,index.md,metadata.json}`
- Open downstream rollout paths (Deliverables 2 & 3, untouched in central contract PR):
  - `profiles/`
  - `.github/workflows/privacy-secrets.yml`

## Release gate
Canary ruleset tests show both deny and allow behavior; required gates cannot be bypassed by skipped/cancelled jobs; no human reviewer required; every eligible repository either has verified enforcement or a dated, owned exception/blocker.

## Blockers and recovery
API forbidden, unsupported entitlement, unstarted runners, stale branch, unmerged consumer PR and nondeterministic test are explicit unresolved states. Maintain retry bounds and no-false-green accounting. Do not claim estate deployment when only central code passes.

## Deliverable and acceptance checklist — reconciled 16 December 2026

- [x] Deliverable 1 (central source, schema, registry, and tests): Fail-closed enforcement contract per risk tier (`high_risk`, `published`, `baseline`, `unclassified`) and archetype implemented in `scripts/f02_enforcement_policy.py`, `schemas/enforcement-policy.schema.json`, `registry/assurance-controls.json`, `docs/enforcement-policy-standard.md`, and `tests/test_f02_enforcement_policy.py` (enforcing `approval_count == 0`, no CODEOWNERS review, required checks, stale-SHA rejection, non-bypass of skipped/cancelled/queued/not-started checks, force-push/deletion protection, release/signed tag protection where applicable, scoped owner recovery, and SHA-256 evidence binding).
- [ ] Deliverable 2 (live hosted canaries): Qualify ruleset/protection allow/deny, stale-SHA, and bypass resistance on representative live canary repositories (open; `hosted_canary_verified=false`).
- [ ] Deliverable 3 (consumer rollout): Reconcile consumer privacy PRs and blocked installations via `privacy_secrets_rollout_20261110` (open; never equate PR creation with installation or scan configuration with execution).
- [x] Deliverable 4 (central source, schema, and tests): Admins-only, HTTP 401/403, and unsupported-entitlement gaps (including User-owned Merge Queue) recorded as dated, owned `manual_external_blocker_record`s (`applied: false`, `write_authorized: false`) with fail-closed rejection of fabricated success; action-level audit records and validators implemented for exceptions (owner, rationale, expiry, creation ordering) and rollback plans.
- [x] Deliverable 5 (offline simulation & batch planner — central source only): Deterministic offline ruleset change simulator (`simulate_ruleset_changes`), overlapping branch/tag conflict detector (`detect_ruleset_conflicts`), and conflict-free risk-tiered bounded batch planner (`plan_conflict_free_batches`) implemented and verified with adversarial negative controls in `scripts/f02_enforcement_policy.py` and `tests/test_f02_enforcement_policy.py`.
- [ ] Deliverable 5 (live activation & bounded estate rollout): Execute live conflict-free ruleset activation by risk tier and expand in bounded batches after live canary qualification and explicit write-authority authorization (open; `write_activation_authorized=false`, `estate_rollout_verified=false`).
- [x] Deliverable 6 (offline source only): Receive offline lifecycle advisory (PR `#343`, merge `3302b98c7c2dda1355c5987b6639a11c0dc9749c`) and scoped offline lifecycle preview (PR `#356`, merge `c7b12a8ffbbba167188d543daf16968656f4c4ed`; policy run `47640756335`, 1,905/1,944 passed, 39 skips; five receiving-main runs passed).
- [ ] Live lifecycle admission, verified owner approval and private receipt binding, live enforcement canaries, and write-authority gates remain open (`live_lifecycle_admission_verified=false`, `write_activation_authorized=false`, `hosted_canary_verified=false`, `estate_rollout_verified=false`).

## 19 December — isolated rule decisions and live ref handoff

The F02 integrator owns the [central guard change](../../../docs/enforcement-policy-standard.md#live-branch-checks-before-merge)
and compatibility of its two callers. F03 retains its independent writer,
review and recovery gates. No activation or change to production settings.

- [x] [Isolated live record](https://github.com/edithatogo/maintenance-enforcement-canary/pull/1):
  two protected squashes, eight refused rule evaluations, a distinct stale
  head refusal and exact tree restoration. Verified the temporary ruleset
  and all nine disposable branches removed. Only the original main remains.
- [x] Reproduce the lagging PR base, including after managed upgrade intent,
  and the missing head lease on enabling auto-merge. Require matching live
  tips, a fresh eligibility check at the central mutation boundary and an
  expected head. The legacy caller must supply the new fields too.
- [ ] Verify independent review, PR dry run and receiving checks against
  the candidate. Revert the source change through protected review if needed;
  never restore the temporary rule or treat a prior check as a fresh lease.
  - *Observed evidence (reconciled 26 December 2026):* Central candidate [#600](https://github.com/edithatogo/repository-standards/pull/600) merged at `abd55a6af6798dc75c98aa6946c3ec579c5b0dfa` (`2026-12-19T08:03:39Z`) with PR `Policy gate` [50462489795](https://github.com/edithatogo/repository-standards/actions/runs/50462489795) and receiving-main push `Policy gate` [50463080601](https://github.com/edithatogo/repository-standards/actions/runs/50463080601) passing.
- [!] Deliverable 2 remains partial. The skipped specimen was not itself
  blocking; only the explicit verdict blocked. No isolated queued or neutral
  result, force-push, tag protection, consumer enforcement or writer proof.
  No change to `hosted_canary_verified` or rollout authority.

## 18 December — check alignment and qualification (one central candidate)

- [x] Reconcile rendered check names against public GitHub Actions inventories
  for this repository and one Typst consumer. Preserve local protections and
  reject missing, skipped, ambiguous, failed or stale checks. No activation.
- [x] Supply real read-only dependency review (source only). Bring F01 schema acceptance into
  the required F04 suite; keep focused PR validation and full pre-collection checks.
- [x] Exercise the receipt example and private test fixtures; align the setup
  instructions and move the PR updater runbook out of the README.
- [ ] Run the full suite and independent review. Verify hosted checks, receiving
  main and operational consumer evidence separately. No consumer writes,
  settings changes, release or grant of rollout authority.
  - *Observed evidence (reconciled 26 December 2026):* Central candidate [#574](https://github.com/edithatogo/repository-standards/pull/574) merged at `dff2806c2cb4abbd4db5b9c37e48acd45967c7ff` (`2026-12-18T13:13:03Z`) with PR `Policy gate` [50300396252](https://github.com/edithatogo/repository-standards/actions/runs/50300396252) and `Estate conformance` [50300396203](https://github.com/edithatogo/repository-standards/actions/runs/50300396203), plus receiving-main push `Policy gate` [50302563353](https://github.com/edithatogo/repository-standards/actions/runs/50302563353), `Estate conformance` [50302563340](https://github.com/edithatogo/repository-standards/actions/runs/50302563340), `Estate merge conflict reconciliation` [50304134602](https://github.com/edithatogo/repository-standards/actions/runs/50304134602), and `Estate PR Auto-Merge` [50304165667](https://github.com/edithatogo/repository-standards/actions/runs/50304165667) passing. Operational consumer enforcement remains open separately.

Handoff: this branch owns the F02 renderer, profiles, public check replay and
source-quality job; F01/F04 own schema discovery and the estate PR lane.
The same candidate carries the receipt example, test-only mode fixes,
[F05 composite pin checks](../frontier_05_release_supplychain_20261113/plan.md#18-december--action-pin-coverage-increment-5)
and onboarding docs. See [consumer hold](../../../docs/enforcement-policy-standard.md#from-logical-checks-to-exact-github-job-names)
and [PR suite evidence](../../../docs/advisory-validation-scope.md#18-december-2026--overlapping-f01-prs).
Revert the candidate to restore the prior offline names and duplicate PR suite.
No external settings need restoring.

## 26 December 2026 — central candidate reception reconciliation

Reconciled merged central source PRs with hosted check receipts:
- [#522](https://github.com/edithatogo/repository-standards/pull/522) (`4f35f01b43d916e3a5b6205d242b5988324cecbe`, merged `2026-12-16T10:13:54Z`): PR `Policy gate` [49771427409](https://github.com/edithatogo/repository-standards/actions/runs/49771427409) and `Estate conformance` [49771427455](https://github.com/edithatogo/repository-standards/actions/runs/49771427455) passed.
- [#574](https://github.com/edithatogo/repository-standards/pull/574) (`dff2806c2cb4abbd4db5b9c37e48acd45967c7ff`) and [#600](https://github.com/edithatogo/repository-standards/pull/600) (`abd55a6af6798dc75c98aa6946c3ec579c5b0dfa`): PR and push receiving runs passed as cited above.

Deliverables 2 (live hosted canaries), 3 (consumer privacy rollout), and 5 (live ruleset activation), plus `live_lifecycle_admission_verified`, `write_activation_authorized`, `hosted_canary_verified`, `estate_rollout_verified`, `implementation_complete`, and `frontier_certified`, remain explicitly open / `false`.
