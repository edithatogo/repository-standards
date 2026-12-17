# Execution plan — Fresh inventory and evidence-grade conformance

## Incremental deliverables
1. Add coverage-denominator/scope reconciler and typed evidence schema: repository ID, classification, risk, source, observed_at, commit, run, result and explicit unknown status.
2. Test pagination, forks, renamed/empty repositories, inaccessible private repos, rate limits, deleted/archived entries, partial API responses and inconsistent snapshots.
3. Generate bounded redacted JSON/Markdown evidence, attach artifacts and attest audit run provenance; forbid false-green on missing evidence.
4. Compare registry and live estate with drift issue deduplication and freshness SLA; determine which dashboards should be private.
5. Backfill historical audit without overwriting original evidence.
6. Qualify a bounded private lineage observation for one explicitly selected repository ID using existing F01 API transport, exact snapshot digest and repeated metadata/head reads. Keep owner approval, structural audit head/ID binding, signed private receipt and operational caller qualification separate. See [lineage probe](lifecycle-lineage-20261206.md).

## Implementation loop and review
For every numbered increment: define fixtures and negative controls, demonstrate failing tests, implement the minimum coherent change, run focused and full policy checks, perform independent automated security/behavioral review, fix findings, then verify hosted canary and exact-commit evidence. Update track status only after evidence; archive only after documented acceptance. Use scoped PRs, never force-push or bypass required checks.

## Owned paths (reconciled implementation)
- `scripts/estate_evidence.py`, `scripts/estate_lifecycle_lineage.py` and `scripts/publish_estate_evidence.py`
- `schemas/estate-evidence*.json`
- `tests/test_estate_evidence*.py`, `tests/test_estate_lifecycle_lineage.py` and `tests/evidence_schema_acceptance.py`
- `tooling/estate-evidence-requirements.txt`
- `.github/workflows/estate-conformance.yml`
- `docs/estate-evidence-standard.md`
- This Conductor track

The older structural scanner remains available for explicit private analysis;
registry and historical audit inputs are preserved, not rewritten as fresh data.

## Release gate
Every in-scope accessible repo is accounted for once; unavailable identities are counted separately. No undocumented scope mismatch; no inferred branch protection from forbidden API responses; reproducible snapshot schema and redacted public aggregate; stale/missing evidence cannot count as pass; tests prove all counterexamples.

## Acceptance checkpoint, 2026-11-14

- [x] Implement identity/scope reconciliation and versioned evidence schemas.
- [x] Qualify pagination, privacy, stale/unknown and negative-control behavior.
- [x] Implement aggregate outputs, checksum/provenance workflow and bounded issue updates.
- [x] Implement historical scope reconciliation without modifying original inputs.
- [x] Pass full hosted source suite and explicit schema/pipeline cases on Python 3.15.2.
- [x] Merge source PR #138 after the separate security alert gates passed.
- [x] Supply the approved read-only credential for the explicit 283-repository
  issued-token scope; live run `49895769882` supersedes the earlier two-repository limit.
- [x] Observe successful authenticated inventory and aggregate publication for
  that declared scope (`283` observations, artifact `17045696856`, issue `#16`).
  Unobservable owned scope remains unknown; this is not conformance acceptance.
- [~] Produce the actual aggregate attestation and bounded issue publication
  (both completed in `49895769882`); independent attestation verification remains open.
- [ ] Record full acceptance and archive the track only after the preceding gates and the native lifecycle lineage canary pass.

Evidence: [acceptance record](acceptance-20261114.md). The live attempt failed at
the credential boundary before scanning; synthetic tests cannot replace it.

## Blockers and recovery
API forbidden, unsupported entitlement, unstarted runners, stale branch, unmerged consumer PR and nondeterministic test are explicit unresolved states. Maintain retry bounds and no-false-green accounting. Do not claim estate deployment when only central code passes.

## 17 December 2026 — scope and current-evidence follow-through

The current work package extends the existing F01 collector and aggregate
contract. The root integrator owns collector/schema/publication wiring and this
track; the registry contributor owns the independent classifier and its tests.
The Conductor commissioning contributor owns the separate cycle wrapper and
workflow paths. No registry enrollment, exception acceptance or repository
setting change is inferred from these reporting improvements.

- [ ] Partition observed repositories by registry eligibility, registration,
  current visibility and stable-ID versus name-based binding, without publishing
  private identities or changing the original unmatched total.
- [ ] Reject malformed, overlapping or inconsistent aggregate partitions and
  preserve incomplete discovery as incomplete.
- [ ] Distinguish an immutable audit receipt's observation time and expiry from
  a later status observation; do not extend evidence lifetime or increase full
  estate sweep frequency to hide expired evidence.
- [ ] Reconcile the current 283-repository live coverage with historical
  two-repository readiness records; preserve still-open acceptance conditions.
- [ ] Run focused, complete policy and schema qualification, independent review,
  protected receiving checks and an actual receiving audit before recording
  implementation acceptance.

## 17 December 2026 — Renovate issue #2 reconciliation

[Current public receipt](renovate-rollout-20261217.md) and
[machine-readable observations](renovate-rollout-20261217.json) retain source
identity, private aggregate boundaries and capture-time limitations.

- [x] Prepare the 283-visible / 193-eligible population reconciliation and the
  12 public historical Renovate observations without enrolling repositories.
- [x] Record Riopa #813's exact receiving commit and six passing native checks;
  retain all unaccepted migration states and historical removal-order holds.
- [x] Observe the active Renovate installation with All repositories selected
  for the owned account; no settings changed. The earlier Confirm access block
  is superseded, with no current user-authentication request needed.
- [x] Observe Community (Free), Interactive mode, reported version 45.36.0 and
  completed jobs in Citeweft's logged-in Mend portal; retain repository scope.
- [x] Record the observed Community plan's official unlimited public/private
  terms and resource, concurrency and schedule limits; the unavailable overview
  UI adds no billing requirement. Other repositories' effective activation and
  successful execution remain within the existing provider-qualification gates.
- [x] Subsequently observe the account overview itself: Community (Free),
  default Interactive mode, reported version 45.36.0 and 283 repositories.
  Incomplete five-page pagination is not a new complete estate census;
  individual repository overrides and manager qualification remain separate.
- [x] Verify Citeweft #43's ordered migration, identical tested/received tree,
  subsequent provider extraction and individual replacement-PR dispositions;
  promote only its repository-specific status and retain the earlier capture.
- [x] Receive Typst #15 and Rust #17 at qualified exact trees and observe their
  subsequent hook extraction; retain Dependabot and keep retirement open.
- [x] Receive Arxiv #13 and Latex #12 after their actual native and visual
  requirements pass; retain the unchanged observer startup failures as separate
  operational nonacceptance and keep Dependabot configured.
- [x] Receive Riopa #814 and Node #17 after all six and five native checks,
  respectively, and verify their identical receiving trees. Observe Riopa's
  live extraction guards and Node's three external hooks after receipt.
- [ ] Complete Riopa routine-lock #815/#816 and further onboarding/configuration
  repairs through their own native gates; prove applicable provider behavior
  before any further updater retirement.
- [ ] Resolve all relevant onboarding/configuration errors, manager gaps and
  existing Dependabot PR dispositions; preserve intentional manual pin ownership.
  Qualify shared validator 44.166.0 against observed hosted 45.36.0 behavior;
  the version/form difference is not itself evidence of a broken runtime.
- [ ] Pass exact-candidate central hosted qualification. The local baseline's
  two failures and one error are retained, not waived.
- [ ] Close #2 only after eligible-estate acceptance; keep expired F01 receipt
  handling, independent attestation and lifecycle acceptance separately open.

## 30 November 2026 — receiving checkpoint

Latest live collection on #231 receiving main failed with estate_credential_unavailable ([job 141876221931](https://github.com/edithatogo/repository-standards/actions/runs/46426817332/job/141876221931)). Source validation passed; aggregate publication skipped. Existing acceptance checklist remains authoritative.

[Full issue and programme reconciliation](../../merge-reconciliation-20261130.md).

## Duplicate parent reporting candidate — issue #76

`scripts/duplicate_issue_report.py` provides a read-only report over a caller's
explicitly classified, counted issue snapshot; see the
[contract](../../../docs/duplicate-tracker-report.md). It does not independently
verify the snapshot, prevent issue creation, close trackers or enable the F03
writer. Keep the live duplicate guard, owner disposition and credential-dependent
inventory gates open until separately evidenced.

## 15 December 2026 — live bounded-scope reconciliation

Scheduled `estate-conformance.yml` run
[49238933169](https://github.com/edithatogo/repository-standards/actions/runs/49238933169)
(`2026-12-14T07:52:20Z`, `sha=6faa4ea62abd85e5036ddc1f3d477de41b78a12c`) passed all
three jobs (`validate-policy` `151480458649`, `reconcile-estate` `151481591957`,
`publish-aggregate` `151482590317`; artifact `estate-evidence-49238933169-1` id
`16727834019`), updating Issue `#16` to 2 observed owned repositories
(`protection: 2 pass`; `current_ci: 0 pass / 1 fail / 1 unknown`). The prior
`estate_credential_unavailable` blocker is stale because a 2-repository
authenticated credential is live. Full-estate scope, independent attestation
verification, `lifecycle_lineage_native_canary_verified` (`false`), and track
archival remain open.

## Renovate receiving continuation — 17 December 2026

The earlier prerequisite-state bullets are preserved as dated history; this continuation records the subsequent acceptance.

- [x] Verify and receive all five template retirements after actual update, manager, native and applicable visual qualification; record identical receiving trees and empty recorded PR lists.
- [x] Receive Riopa Cargo update 815, NZ runner 198, NSW onboarding 1, Ecosystem prerequisite 11 and Homebrew onboarding 3 with exact receiving evidence.
- [x] Publish reviewed Riopa #816 reproducibility/formatter repair and bounded EE_TRD/Unisa onboarding repairs; keep their receiving checks open.
- [x] Preserve all 183 registry rows and non-Renovate fields while reconciling eight public Renovate objects against continuation receipts.
- [ ] Qualify the new central source through the documented validation target and protected hosted gates.
- [ ] Complete VOP coverage/PR dispositions and all remaining repository-specific execution, manager, chronology and retirement acceptance.
- [ ] Obtain the exact GFJD signed successor through an existing authorized signing capability; retain the actual signature and native gates.
- [ ] Complete the live F01 refresh, independent attestation and lifecycle acceptance without extending the expired receipt.
- [ ] Close issue #2 only after eligible-estate acceptance, preserving unknown/private/canonical boundaries.
