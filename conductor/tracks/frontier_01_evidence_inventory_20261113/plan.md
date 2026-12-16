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

## 17 December 2026 — Codecov issue #3 work package

Owner: issue #3 integrator for registry and F01 evidence; central coverage
contributor for policy instrumentation; OncoReg-NLP contributor for synthetic
Rust coverage under its existing T03/T17 ownership. Each source increment needs
independent review, required local gates, protected PR checks and a separate
receiving-main provider receipt.

- [x] Observe actual free, trial-free Developer entitlement, public/private
  limits and all 193 eligible repositories in the authenticated provider account.
- [x] Review 31 public source trees, repair twelve stale N/A and six missing
  classifications, and retain thirteen justified source-bound N/A records.
- [x] Reconcile two bootstrap-only starters and twenty exact observed
  default-branch coverage candidates; fourteen measured scopes qualify.
- [x] Record visibility-only evidence for already-registered eligible private
  repositories without adding private identities or asserting ingestion.
- [x] Admit the sole unmatched eligible public repository, digitalequity, after
  direct identity and Rust source review; leave private enrollment and provider
  acceptance open.
- [x] Implement central source coverage over the existing canonical policy suite,
  normalize a nonempty report and upload it through an isolated OIDC job.
- [ ] Review and validate central changes, then record actual protected PR and
  receiving-main ingestion and provider-status receipts separately.
- [x] Complete the installed OncoReg-NLP pre-transfer privacy guard and independent
  review for the exact prepared source; publish the red checkpoint in consumer #26.
- [x] Observe the exact expected hosted red result and retain its real job log,
  tested merge, head/tree binding and single missing-module error.
- [x] Publish the independently reviewed, guarded implementation as OncoReg-NLP
  PR #26 head `d46864ad89a5b8fad26b743367c7430a62a57846`.
- [ ] Qualify protected green PR and receiving-main coverage/provider receipts.
- [x] Inspect the GitHub App installation: existing all-current-and-future
  repository selection and status/check permissions are verified without changes.
- [x] Review all 106 eligible public and 87 eligible private source scopes; record
  157 executable, 35 justified N/A and one unresolved applicability case.
- [x] Reconcile 28 public coverage candidates, including five additional qualified
  scopes, without treating historic or missing reports as current evidence.
- [ ] Resolve the single native-source applicability uncertainty, complete public
  coverage repairs and private execution/allowance/ingestion qualification.
- [ ] Resolve unmatched/unavailable enrollment through existing F01 ownership;
  close issue #3 only after full eligible-scope acceptance.

Evidence: [readiness](codecov-rollout-readiness.md),
[machine scope](codecov-rollout-readiness.json),
[public receipts](codecov-public-evidence-20261217.json).
