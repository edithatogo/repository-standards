# Execution plan — Risk-tiered enforcement and privacy rollout

## Incremental deliverables
1. Define fail-closed enforcement contract per risk/archetype: required checks, ruleset semantics, approval_count=0, signed/tag protection where applicable, scoped recovery and immutable evidence.
2. On representative canaries, test safe/unsafe PR merge outcomes, missing checks, fail/skipped/queued/not-started jobs, stale SHA, bypass attempts and deletion/force-push protection.
3. Reconcile consumer privacy PRs and blocked installations via existing rollout track, without treating PR creation as installed or scan configured as executed.
4. Record admins-only gaps as manual external blockers rather than fabricated successful updates; maintain action-level audit of exceptions and rollback.
5. Pilot change simulation and conflict-free ruleset activation by risk tiers; then expand in bounded batches.
6. Receive the scoped offline lifecycle preview, using the existing F01 semantic validator and F03 proposal planner. Bind exact private inventory, audit and lineage/approval records independently; hold missing immutable IDs/heads, stale or contradictory records, and restrict reference/retirement candidates. Require verified origin/approval and private receipt binding plus independent review before any operational caller; do not change passive observation, security checks, or write authority. See [lifecycle preview](lifecycle-preview-20261206.md).

## Implementation loop and review
For every numbered increment: define fixtures and negative controls, demonstrate failing tests, implement the minimum coherent change, run focused and full policy checks, perform independent automated security/behavioral review, fix findings, then verify hosted canary and exact-commit evidence. Update track status only after evidence; archive only after documented acceptance. Use scoped PRs, never force-push or bypass required checks.

## Owned paths (initial candidates; reconcile before edits)
- `profiles/`
- `registry/assurance-controls.json`
- `.github/workflows/privacy-secrets.yml`

## Release gate
Canary ruleset tests show both deny and allow behavior; required gates cannot be bypassed by skipped/cancelled jobs; no human reviewer required; every eligible repository either has verified enforcement or a dated, owned exception/blocker.

## Blockers and recovery
API forbidden, unsupported entitlement, unstarted runners, stale branch, unmerged consumer PR and nondeterministic test are explicit unresolved states. Maintain retry bounds and no-false-green accounting. Do not claim estate deployment when only central code passes.

## Deliverable and acceptance checklist — reconciled 15 December 2026

- [ ] Deliverable 1: Define fail-closed enforcement contract per risk/archetype (unbuilt).
- [ ] Deliverable 2: Qualify ruleset/protection allow/deny, stale-SHA, and bypass resistance on representative canaries (unbuilt).
- [ ] Deliverable 3: Reconcile consumer privacy PRs and blocked installations via `privacy_secrets_rollout_20261110` (unbuilt).
- [ ] Deliverable 4: Record admins-only gaps as manual external blockers and maintain action-level exception/rollback audit (unbuilt).
- [ ] Deliverable 5: Pilot change simulation and conflict-free risk-tiered ruleset activation in bounded batches (unbuilt).
- [x] Deliverable 6 (offline source only): Receive offline lifecycle advisory (PR `#343`, merge `3302b98c7c2dda1355c5987b6639a11c0dc9749c`) and scoped offline lifecycle preview (PR `#356`, merge `c7b12a8ffbbba167188d543daf16968656f4c4ed`; policy run `47640756335`, 1,905/1,944 passed, 39 skips; five receiving-main runs passed).
- [ ] Live lifecycle admission, verified owner approval and private receipt binding, live enforcement canaries, and write-authority gates remain open (`live_lifecycle_admission_verified=false`, `write_activation_authorized=false`, `hosted_canary_verified=false`, `estate_rollout_verified=false`).
