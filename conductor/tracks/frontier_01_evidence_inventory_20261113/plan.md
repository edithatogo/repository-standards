# Execution plan — Fresh inventory and evidence-grade conformance

## 28 December 2026 — public maintenance sample

The [F02 receipt](../frontier_02_enforcement_20261113/merge-reconciliation-20261228.md)
counts visible public default commits, including forks. Preserve the earlier
inventory boundary and treat unobserved settings and runs as unknown.

## Public required results, 27 December 2026

The public maintenance work package also owns the current CI observation in
`scripts/estate_evidence.py`, its tests and the evidence standard. Keep it on
the existing observer branch, which edits the same collector. The owner
authorized public rollout without paid credits. No merge authority follows.

- [x] Keep simultaneous checks from different workflow suites visible.
- [x] Bind classic and effective branch requirements to the right check name
  and GitHub App. Test incomplete and inconsistent public metadata.
- [x] Check the candidate on synthetic fixtures and public metadata. All 130
  focused tests passed after independent review and repair. Both readers
  agreed on 361 required contexts across 89 public repositories, including
  278 with an App specified. Offline replay kept each mixed result visible.
- [ ] Verify the proposed commit in the hosted policy gate. Recheck after
  receipt on the default branch. Keep scheduled acceptance separate.

## Public evidence and stable identities, 26 December 2026

One integrator owns the public collection scope, evidence schemas, credential
diagnostics and [registry classification](../../../docs/public-maintenance-scope.md).
Existing private entries and historical evidence remain outside this change.

- [x] Check two owner listings and reconcile 94 public originals to stable IDs
  and default branches. Retain four archived originals as historical. Classify
  the shell project and synthetic canary. Hold PR-disabled targets.
- [x] Restrict collection to public metadata and intersect the approved App IDs
  before minting. Preserve the separate partial fallback, aggregate-only output,
  mandatory revocation, unknown evidence and source-bound publication.
- [x] Complete independent review. Bind the exact approved App subset between
  issuance and collection and distinguish public counts from adoption. A local
  read-only rehearsal matched all 94 public originals among 112 public
  repositories. It made no publication or credential changes.
- [x] Verify hosted public collection and publication separately. Failure leaves
  the last verified issue block untouched and its existing expiry in force.
  Keep F03 apply disabled.
  - *Observed evidence (26 December 2026):* `estate-conformance.yml` push
    [run 51923209726](https://github.com/edithatogo/repository-standards/actions/runs/51923209726)
    on `a43af7746d8ad99a9a44a7604f59f97866f34ea2` (`#669`) passed all 4 jobs:
    `maintenance-inventory` (`160535148321`), `validate-policy` (`160535148614`),
    `reconcile-estate` (`160536959350`), and `publish-aggregate` (`160538561962`).
    The [Issue #16](https://github.com/edithatogo/repository-standards/issues/16)
    managed block updated (`105` observed owned public repositories, `90` active
    non-fork registered public, `0` unmatched active non-fork public, `9` unmatched
    active public forks, `4` registered archived public, `2` unmatched archived
    public; `94` bound to registry ID, `0` resolved by name/alias; generated
    `2026-12-26T08:48:40.372223+00:00`, expires `2026-12-26T09:00:00+00:00`).
    Private/full-estate inventory (`unobservable owned total is unknown`),
    independent attestation verification, native lifecycle lineage canary, and
    F03 apply remain open or disabled.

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
- `tests/test_estate_evidence*.py`, `tests/test_estate_lifecycle_lineage.py` and `tests/test_evidence_schema_acceptance.py`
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
- [x] Produce the actual aggregate attestation and bounded issue publication
  (both completed in `49895769882`). Independently verify the public JSON in
  [run 50443321279, attempt 1](https://github.com/edithatogo/repository-standards/actions/runs/50443321279/attempts/1)
  at `a08203278f0dc82dd7d1c4ccab71dff56b45c97b`, artifact `17292236233`,
  JSON SHA-256 `da322d448c91bcdc5ea384d6bbb4ba5bf8a5bde1a2fe18fcb37a0e17bf98f5ac`.
  Native verification matched the subject, source, signer and invocation;
  using attempt 2 as the expected context was rejected. Historical only:
  expiry at 04:43 UTC on 2026-12-19 still blocked republication.
- [~] Enforce [independent verification before issue publication](../../../docs/estate-evidence-standard.md#execution-and-publication)
  on the existing workflow. Require exact-source review, protected checks,
  fresh receiving attestation and bounded issue readback. This does not
  authorize private lineage collection, certify enforcement or enable writes
  to consumers.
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

## 18 December 2026 — Codecov source reconciliation and first report

The issue #3 integrator owns this continuation in the existing PR #558. The
registry merge preserves every current-main Renovate object, all earlier
Codecov classifications and unrelated fields; both providers' F01 sections are
retained. No unpublished provider handoff is inferred from narrative receipts.

- [x] Inspect the current PR, main, protected checks and review state. The recorded
  head `53af7de0b58c4a5236253123fdcefde186d61a4f` passed all eight workflows;
  main subsequently advanced to `eb9b548fa1f286c3c68d1962dfcd64d78dfedb75`.
- [x] Verify actual policy execution: 3,307 tests in 261 modules, 70 skips and no
  failures, errors, crashes or timeouts; normalize and upload the measured merge
  `cf23cb6c2630c4b18f2e15a7e79674de4f51d9ca` without relabeling it as the PR head.
- [x] Verify the retained artifact digests and Codecov's processed report: 167
  Python policy files and 33,690 lines; retain the separate producer and provider
  treatment of partially covered branch lines.
- [x] Observe the missing initial base report in Codecov. Neither queried SHA has
  a provider-issued GitHub status/check; this does not invalidate the processed
  report or authorize manufacturing a comparison, changing notification guards
  or counting PR/receiving-main acceptance.
- [x] Execute the documented local suite: 3,328 tests, 70 skips, two failures and
  one error caused by the executor denying Unix-socket creation. Preserve the
  failure log and isolated runtime reproduction; do not suppress tests.
- [x] Qualify the paper template's recorded receiving main from its six successful
  native/coverage jobs, real Python report, merged OIDC upload and exact-SHA
  provider status; retain the 19-scope historical cohort and add this one to 20.
- [x] Validate and independently review the reconciled source; fresh protected
  checks passed for head `242ad315a507857502d84b198e61d27af94c01a8` before
  the ordinary protected squash merge of #558.
- [x] Collect the actual receiving-main report and provider-issued status for
  `61cf882e19787507a5350e15228b15fe96f42808`; retain the unavailable initial
  PR comparison as pending until observed separately.

The absent initial comparison is an integration dependency. Applicable native
and protected source checks still govern reception; issue #3 and F01 remain open.

## 18 December 2026 — verified receiving evidence reconciliation

The existing issue #3 integrator owns this evidence work package after the
producer/consumer receiving boundary. The source producer is already received;
this continuation updates recorded public qualifications, one existing private
Codecov applicability classification and derived views. All other provider and
private registry fields are preserved.

- [x] Bind 7 receiving-main receipts to actual native runs, source/artifact
  checks and processed reports with provider-issued exact-commit results.
- [x] Preserve the dated nineteen-scope cohort; record 26 qualified public
  default-branch scopes and 131 executable repositories without accepted
  recorded default-branch evidence. Preserve each measured language/scope limit.
- [x] Record observed branch cleanup per receiving receipt for the merged source
  increments. The read-only qualification adds no new cleanup claim; preserve
  historical PR comparison gaps separately from receiving-main qualification.
- [x] Resolve the earlier private applicability unknown using positive source
  evidence of design/configuration only at the unchanged snapshot; record 36 N/A
  and zero unknown without inferring deployment or publishing private source.
- [x] Independently review and validate this receiving-evidence reconciliation;
  #563 was normally received at `1fea75cea56f0a71a789c62422e32418aff5bcdb`.
  Its supported receiving suite passed 3,338 tests in 263 modules with 70 skips
  and no failures, errors, crashes or timeouts. This is dated prior-tree evidence.
- [ ] Complete remaining eligible-estate native/provider qualification, private
  execution/enrollment controls and future source-applicability reassessment.

The [public receiving record](codecov-public-receiving-20261218.json) is the
source for these counts. No later-head, broader-language or F01 completion claim
is made.

## 18 December 2026 — Historical prepared Searchright-only evidence increment

The existing issue #3 integrator owns these seven evidence paths from central
main `1fea75cea56f0a71a789c62422e32418aff5bcdb`. PR #555 separately owns
typesetting registry rows/fields; preserve their current-base bytes and refresh
main/path ownership before publication. No private classification, other
provider state or earlier receipt is replaced.

- [x] Independently verify Searchright main `283113b5` after already-merged #852:
  actual native capture, 80 source-bound reported Rust files, retained artifact,
  one processed OIDC upload and genuine exact-commit `codecov/patch` success.
- [x] Preserve native LF/LH (28,617/32,434) and provider DA (27,803/31,023)
  semantics, the unchanged 61% admission floor, separate 83% patch and open
  greater-than-90% maturity targets. Retain and withdraw the invalid strict
  equality hypothesis after the pinned compiler fixture and supplier review.
- [x] Retain the absent pre-upload digest, legacy discovery/file-fix/plugin
  behavior, 52 exact public collateral sections, six unreported tracked source
  files and the separate OmicsDI live-qualification failure. No new consumer
  source publication, hosted run, consumer merge, scientific or external-provider
  acceptance is claimed.
- [x] Preserve the nineteen-scope baseline and seven earlier receiving receipts;
  add one verified public scope to 27, leaving 130 executable scopes (64 public
  and 66 private). Keep all 36 N/A and zero-unknown classifications unchanged.
- [x] Complete Python 3.15.3 changed-path preflight for all seven candidate paths:
  17 pin/integrity, four Conductor and four compile/diff checks passed.
- [ ] Complete independent exact-tree review of this data-only increment;
  no prior source pass qualifies these new bytes.
- [ ] Wait for actual RCagent receiving evidence before any coherent combined
  publication; pending consumer work does not add an accepted count.
- [ ] Observe the supported hosted full native suite and protected checks before
  ordinary reception, then collect this central receiving evidence separately.
- [ ] Complete the remaining eligible estate and separately owned F01
  attestation, lifecycle, private execution and enrollment requirements.

The [current receiving record](codecov-public-receiving-20261218.json) and
[readiness view](codecov-rollout-readiness.md) preserve the source/measurement
limits. Issue #3 and F01 remain in progress.

## 18 December 2026 — Historical prepared 29-scope receiving follow-up

The existing issue #3 integrator owns the same seven evidence paths from central
main `33255dc1b4838c110271d2a2def59fd198e0b8e7`. Its four new commits do not
overlap these paths. PR #555 still owns distinct registry fields; PR #569 owns
unrelated offline-review records. Preserve both owners and all private bytes.
The unpublished Searchright-only tree `6b9e52b8` and its exact payload/review
remain a dated preparation checkpoint, not a separate publication.

- [x] Preserve the seven earlier receiving receipts and Searchright's reviewed
  current receipt byte-for-byte, including all failed hypotheses and limits.
- [x] Bind Digital Equity receiving main `3989e7e0` after #47 to 254 native Rust
  tests, the exact single report/source/artifact and processed OIDC/issuer result.
  Retain 38 files, 28,227 unique DA lines, 9,062 hits, in-source tests, distinct
  native LF/LH and unreported module declarations; no branch claim is added.
- [x] Bind RAC receiving main `8dba1c39` after #197 to 331 native tests, four
  independent native matrix lanes, 18 exact package files and the sole processed
  XML/issuer result. Retain 861 full, 67 partial and 115 missed lines, separate
  native branch edges/provider positions and historical PR-status absence.
- [x] Verify both independent receiving reviews; derive 29 accepted recorded
  public scopes and 128 remaining executable scopes (62 public, 66 private).
  Preserve all 184 registry identities/order and all 36 N/A classifications.
- [x] Pass Python 3.15.3 changed-path preflight on all seven combined paths:
  17 pin/integrity, four Conductor and four compile/diff checks.
- [ ] Independently review the exact combined source. Historical source successes
  do not qualify new bytes.
- [ ] Await any additional actual RCagent/MARS receiving proof before coherent
  publication; unfinished consumer source and jobs do not add accepted counts.
- [ ] Observe the supported hosted full suite/protected checks and ordinary
  receiving-main evidence for this central increment before acceptance.
- [ ] Complete the remaining estate and separately owned F01 attestation,
  lifecycle, private execution and enrollment requirements.

Issue #3 and F01 remain in progress. These records qualify only the stated
revision/language/source measurements, not whole projects or scientific fitness.

## 18 December 2026 — Historical PR572 preparation

The existing issue #3 integrator owns the same seven source paths from actual
central main `b1fbd86cbc62b0181ce3f5edd4b79a47009d1660`. PR #555 is now
received. A normal conflict-free merge preserves all thirteen other incoming
paths, its seven rows of non-Codecov registry fields and every reviewed
Codecov object. Open PR #571 owns two disjoint offline-security paths. The
earlier 27-, 29- and reviewed 32-scope local packets remain immutable, unpublished
preparation; they are not additional accepted scopes.

- [x] Preserve all ten earlier public receiving objects byte-for-byte; append
  independently reviewed RCagent and MARS receipts with their exact native,
  source/artifact/OIDC/provider/issuer bindings and historical limitations.
- [x] Retain RCagent's 150 configured modules versus 147 nonempty provider files,
  full/partial counts, four-database union and branch-edge/position distinction.
  Its queued Offline AI scan is unexecuted and keeps all-repository checks open.
- [x] Retain MARS's 27-file line-only scope, exact 2,625/2,898 fraction, unchanged
  three-OS 90% gate, all successful receiving checks, prior PR status absence,
  unchanged Welcome startup failure and local AF_UNIX failure.
- [x] Accept one existing private scope from retained native/source/report/OIDC
  and genuine provider evidence, independently reviewed and owner-accepted.
  Publish only aggregate counts, opaque receipt/review digests and coarse
  Codecov state in its already-listed row; no private source/revision/run details.
- [x] Derive 31 public plus one private accepted scope: 32 total, with 125
  executable scopes remaining (60 public and 65 private). Preserve all 184
  registry identities/order, all 36 N/A classifications and zero unknowns.
- [x] Keep RCagent's account-table/API activation discrepancy and provider
  `main` versus Git `master` default mismatch separate from exact-master coverage.
  API activation is true; no cause or deactivated toggle is inferred or changed.
- [x] Pass Python 3.15.3 changed-path preflight: 17 pin/integrity, four
  Conductor and four compile/diff checks; recheck all seven final recorded paths.
- [ ] Complete independent exact-tree seven-path source/privacy review.
- [ ] Observe the actual supported hosted full native suite and required checks
  before ordinary merge, then record the central receiving-main qualification.
- [ ] Complete the remaining eligible-estate provider, source/data, private
  execution/enrollment and separately owned F01 attestation/lifecycle conditions.

No new private execution, billing or permission change occurred. The existing
local socket-denial failures are retained; no unsupported duplicate local full
suite is counted as successful. Issue #3 and F01 remain in progress.

## 18 December 2026 — RIOPA, Atlas and same-scope receiving evidence

The existing issue #3 integrator owns only the same seven evidence paths on
`fix/codecov-receiving-cohort-20261218-r2`, from main
`49d8a47ce68ba703d32e8e31fb812985a84432d2`. Preserve the received #572 evidence,
#574 instructions/validation changes, #573 source, all other registry/provider
fields and both disjoint open writers (#575 and #576). The previous PR572
preparation markers above remain historical; its subsequent source and receiving
acceptance do not qualify this new candidate.

This replaces the source candidate in [PR #577](https://github.com/edithatogo/repository-standards/pull/577),
whose original head, reviewed tree and failed privacy commit-range check remain
preserved. Two RCagent follow-up field labels described a rehashed public
provider-response digest ambiguously. Rename those keys without changing their
values or any scanner, rule, allowlist, receipt, classification or accepted count.
The earlier source and hosted results do not qualify the replacement bytes.

- [x] Verify RIOPA's canonical receiving and independent acceptance receipt
  hashes; append its exact native/Git/artifact/provider scope once.
- [x] Retain RIOPA's 2,059 Python tests, six Rust tests, seven-case Node parity,
  62 measured files, 11,016 states and permitted public tokenless authentication.
  The native 90.70% combined floor passes; provider 86.75% full-line coverage
  leaves the unchanged 90% project target unresolved. Genuine patch success
  does not imply a project-status pass, release or parent-track completion.
- [x] Verify Atlas's canonical receiving and independent root acceptance, all
  47 configured files and 3,354 full/partial/missed states. Retain 624 native
  tests, unchanged 95% floor, 97.80% native combined and 97.34% provider full-line
  measures, exact isolated OIDC report, historical PR gap and replay limits.
- [x] Add central #572 and RCagent #287 as zero-count receiving follow-ups,
  preserving original primary scopes, PR gaps and negative observations.
  Keep RCagent's native XML representation limit, queued Offline AI scan and
  provider-default/UI mismatch explicit; no settings are changed.
- [x] Derive 33 public plus one private accepted scope: 34 total, with 123
  executable scopes remaining (58 public and 65 private). Preserve every
  private row and opaque evidence digest without adding private source details.
- [x] Pass the replacement seven-path Python 3.15.3 preflight: 17 pin/integrity,
  four Conductor and four compile/diff checks; recheck the final status-recorded
  bytes. Preserve PR577's initial unavailable
  Conductor submodule failure and its prescribed, unchanged-pin initialization
  as predecessor evidence; no earlier preflight qualifies this replacement.
- [ ] Obtain independent exact-source privacy, preservation and count review.
- [ ] Observe actual supported hosted full-suite and required-check success on
  the final candidate before ordinary merge, then qualify receiving main.
- [ ] Resolve the remaining estate, private execution/enrollment and separately
  owned F01 attestation, lifecycle, conformance and operational conditions.

This data-only package changes no workflow, validation rule, source measurement,
permission or threshold. No earlier successful suite is reused as a pass for
these new bytes. Issue #3 and F01 remain in progress.

## 18 December 2026 — Final Closer and central578 receiving follow-up

The same root integrator owns only the existing seven evidence paths on
`fix/codecov-closer-receiving-20261218`, based on accepted central main
`9c04cbb81428f90d49acc4c71df48fd2ac7a46f4`. The complete PR578 preparation above,
the failed PR577 checkpoint and every older receiving object remain historical.
Open PR575 and PR576 retain disjoint writers and paths.

- [x] Verify the accepted central578 canonical/root review and prepare its
  zero-count follow-up: 3,426 tests/270 modules/79 skips, 173 exact source files,
  34,518 provider states, one retained OIDC XML and genuine patch success.
- [x] Verify Closer's frozen canonical and explicit root acceptance, all 54
  evidence references and the recorded 43-module/1,954-state Python scope.
  Append it once, retaining its existing omission, two zero-executable modules,
  actual tokenless route, PR-status gap and local missing-data handover stop.
- [x] Derive 34 public plus one private accepted scope: 35 total, with 122
  executable scopes remaining (57 public and 65 private). Preserve all 184
  registry identities, 70 private rows, 14 older primary objects and their limits.
- [x] Pass Python 3.15.3 changed-path preflight: 17 pin/integrity, four
  Conductor and four compile/diff checks. The unchanged native Gitleaks 8.30.1
  staged wrapper reported zero findings and no historical exemptions. Recheck
  final status-recorded bytes before handoff; these checks do not substitute
  for fresh supported hosted validation.
- [ ] Complete independent preservation/privacy/source review and normal
  commit hooks, then actual protected source and receiving qualification.

This is the final source reconciliation boundary for the increment. Its own
future receiving result belongs only in owner receipts and issue status, without
another source-only follow-up. No consumer tests, workflow changes, permissions,
thresholds or private source publication are part of this data-only update.
Issue #3 and F01 remain in progress.

## 26 December 2026 — central reconciliation note

Central [`scripts/estate_registry_reconciliation.py`](../../../scripts/estate_registry_reconciliation.py)
and [`scripts/estate_evidence_freshness.py`](../../../scripts/estate_evidence_freshness.py)
are merged and verified on `main` (most recently updated in `#617`
`be847c7a31467143878f53e5a84abc9181ef750c` and `#669`
`a43af7746d8ad99a9a44a7604f59f97866f34ea2`), with `#669` receiving-main
`estate-conformance.yml` run
[51923209726](https://github.com/edithatogo/repository-standards/actions/runs/51923209726)
passing all four jobs as recorded intact from `#675` above. Private full-estate
credentials (`full_estate_scope_verified: false`), independent attestation
enforcement (`independent_attestation_verified: false`),
`lifecycle_lineage_native_canary_verified: false`, Renovate issue
[#2](https://github.com/edithatogo/repository-standards/issues/2) (open), and
Codecov issue [#3](https://github.com/edithatogo/repository-standards/issues/3)
(open) remain open.
