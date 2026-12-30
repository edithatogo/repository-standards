# Execution plan — Reproducible release and supply-chain evidence

## Hosted complete-lock coverage continuation — 30 December 2026

The same PR #808 now reuses the existing nonpublishing F05 canary to install
the dedicated release lock and import both release/native modules under its
private Python 3.15.1 interpreter. Its 43 unit tests, eight inert CLI cases,
permissions and publication holds remain intact. The
[source-bound continuation](release-tooling-hosted-coverage-20261230.json)
records local checks, preserved failures and the pending hosted qualification.

Producer #817 is received at `cfa1392c7939bc201b591684a1ce7d2a63f7f770`.
Incumbent #821 owns the separate enrolled-caller pin adoption. The duplicate
local pin proposal was withdrawn before publication; both pin paths match
received source. PR #808 receiving remains held pending that adoption,
current-base integration and applicable exact-candidate checks. The initial
seven-file preparation checkpoint below remains historical evidence.

## Isolated F05 and native dependency correction — 30 December 2026

This bounded maintenance increment starts from received main
`6874349bd7089e488f40b107d9d3417fb01d1788`, tree
`2097d2175346d201dd57fc9eeb83258e1e8321fe`. The isolated branch
`fix/estate-evidence-yaml-lock-20261230` has one implementation writer for
`tooling/release-evidence-requirements.txt`, `tests/test_native_release_profile.py`,
`.github/workflows/supply-chain-evidence.yml`, `tests/test_f02_f05_canaries.py`,
`docs/native-binary-release-profile.md`, this plan and its
[local evidence record](release-tooling-20261230.json). The integrator owns
remote publication and receiving.
Open PRs #802/#803 own npm files; the existing pip-refresh branch only changes
the APM lock. No competing candidate owns this correction.

Installing only the evidence lock in a clean Python 3.15.1 environment succeeds,
but importing `native_release_profile` fails with missing `yaml`: the native
profile imports F05, which imports the existing action-pin reviewer. Broader
policy environments already contain YAML and can hide the missing declaration.

- [x] Preserve the real isolated-install/import failure and a regression-test
  failure against the unchanged lock. Retain the separate virtual-environment
  setup failure; it is not evidence for the dependency defect.
- [x] Add a dedicated release-evidence lock including the unchanged estate lock
  and PyYAML 6.0.5 with the complete hash block already received in the
  local-agent lock. Reuse the strict lock parser in the regression test and
  document the caller's installation prerequisite. Correct the existing
  reusable F05 verification step to install that same complete lock after a
  failing route expectation; permissions, guards and verification logic stay unchanged.
- [x] Verify a fresh release-lock-only installation and both actual imports on
  Python 3.15.1; all 152 focused tests pass without failures, errors or skips.
- [x] Preserve the preliminary native-only full-policy attempt: 5,090 tests,
  154 skips, two failures and one error. All three unsuccessful cases occur
  in unchanged offline DLP socket tests when this local environment denies
  AF_UNIX creation. Do not suppress that result or claim the full suite passed.
- [x] Pass exact-base preflight for all seven changed paths: both isolated test
  modules, workflow hygiene, Conductor coherence and compile/diff checks pass.
  Blob-pin checks are not applicable; no producer source or pinned blob changes.
  Preserve the separately passing earlier 34-test native-only preflight.
- [ ] Obtain independent review, exact-candidate hosted checks and ordinary
  protected receiving before any consumer adopts the resulting commit.

The executor packet `evidence/upstream-estate-lock` retains commands, source
and log hashes, failures and qualification limits. The initial proposal to add
PyYAML to the shared estate lock is superseded, with its test results retained.
Existing policy callers install the estate/build locks and then the separately
qualified community PyYAML 6.0.4 source pin. These are sequential installations,
not a same-command conflict. The dedicated release lock avoids changing those
routes or adding dependencies to unrelated estate-only users.

This corrects a tooling dependency declaration. The estate and community locks,
native profile semantics, workflow permissions and guards,
source-lock versus built-inventory distinctions and all nine real-release
holds are unchanged. F05 and issue #761 remain open. No consumer pin is moved
by this upstream package; no native payload, device or release operation runs.

## Incremental deliverables
1. Define publication contract: source SHA, immutable toolchain, SPDX/CycloneDX SBOM, dependency audit, SLSA-style provenance, artifact digest, verification status and rollback instructions.
2. Test artifact substitution, wrong source URI, mismatched builder ID, unsigned/tampered provenance and expired/revoked signing trust as applicable.
3. Canary release dry-runs, compare reproducible builds where feasible and record known nondeterminism; use artifact attestations rather than misleading guarantees.
4. Ensure releases/DOI/data publication require explicit authorisation and avoid automated publication from untrusted PRs.
5. Monitor pinned action updates, dependency freshness and verified artifact consumption.

## Implementation loop and review
For every numbered increment: define fixtures and negative controls, demonstrate failing tests, implement the minimum coherent change, run focused and full policy checks, perform independent automated security/behavioral review, fix findings, then verify hosted canary and exact-commit evidence. Update track status only after evidence; archive only after documented acceptance. Use scoped PRs, never force-push or bypass required checks.

## Owned paths (reconciled implementation)
- `schemas/release-supply-chain-v1.schema.json`
- `scripts/release_supply_chain.py`
- `tests/test_release_supply_chain.py`
- `tests/fixtures/release-supply-chain-v1.json`
- `docs/release-supply-chain-standard.md`
- `conductor/tracks/frontier_05_release_supplychain_20261113/`

Workflow-wiring increment (reconciled):
- `.github/workflows/supply-chain-evidence.yml`
- `managed-files/templates/slsa-verification.yml`
- `docs/assurance-scorecards.md`

## Release gate
Canary verifier rejects mismatched provenance/artifacts; publication stays separate from validation; evidence bound to exact source and output digest; no unsupported SLSA-level claims.

## Acceptance checkpoint — 2026-12-16 (local contract, verifier, and workflow-wiring increments)

- [x] Define versioned v1 publication and release supply-chain contract (`schemas/release-supply-chain-v1.schema.json`) covering source SHA, immutable toolchain, CycloneDX/SPDX/Syft SBOM, Grype audit, provenance envelope, reproducibility accounting, publication separation, pinned action monitoring, and rollback instructions across all six archetypes (`python_wheel`, `rust_crate`, `node_package`, `container_image`, `data_release`, `documentation`).
- [x] Implement offline evidence assembler and fail-closed contract verifier (`scripts/release_supply_chain.py`) reusing `grype_scan.py`, `released_sbom.py`, `attested_evidence.py`, `verify_receipt.py`, and `action_dependency_update.py`.
- [x] Add TDD fixture and adversarial negative-control suite (`tests/test_release_supply_chain.py`, `tests/fixtures/release-supply-chain-v1.json`) proving rejection of artifact substitution, wrong source URI/digest, mismatched builder ID, unsigned/tampered provenance, expired/revoked signing trust, unsupported offline SLSA-level claims, undocumented build nondeterminism, untrusted PR publication, missing explicit release/DOI authorization, mutable toolchain refs, and spoofed audit outcomes.
- [x] Document central contract, reuse boundaries, and deferred workflow wiring (`docs/release-supply-chain-standard.md`).
- [x] Wire `scripts/release_supply_chain.py` into `.github/workflows/supply-chain-evidence.yml` and reconcile `managed-files/templates/slsa-verification.yml` under workflow-owning review (with `docs/assurance-scorecards.md` and executable workflow/template negative-control tests in `tests/test_release_supply_chain.py`).
- [x] Run full hosted policy suite and independent code/security review on the exact receiving commit.
  - *Observed evidence on repaired receiving `main` (27 December 2026):* PR `#695` merged to `main` at `4de73c08ee280fb299dbc6c342e97a918f174ce8`. Receiving-`main` `Policy gate` [52031914821](https://github.com/edithatogo/repository-standards/actions/runs/52031914821) (job `160880177627`, `policy-coverage` `160881304928`, `community-standards` `160880177403`) passed on `4de73c08ee280fb299dbc6c342e97a918f174ce8` (`CPython 3.15.1`, `modules=320/320 tests=4079 failures=0 errors=0 skipped=120`, `test_release_supply_chain.py` `43/43` pass). Dispatched `main` `F05 supply-chain canary` [52032156258](https://github.com/edithatogo/repository-standards/actions/runs/52032156258) (job `160880976569`, artifact `f05-supply-chain-canary-52032156258-1` id `17944697127`, `sha256:1b8110b5b7f2579dec6c809127c6c6ec6a448403b9abf315ce3976afdcdb13f0`) passed on `4de73c08ee280fb299dbc6c342e97a918f174ce8` with `write_authorized: false`, `publish_authorized: false`, and `hosted_attestation_verified: false` (all 6 negative controls exit `2`; both offline holds exit `1`). Receiving-`main` `CodeQL` (`52031914242`), `GitHub Actions security lint` (`52031914839`), `Source quality` (`52031915014`), `Conductor runtime` (`52031914833`), `Privacy and secrets` (`52031914789`), `Scorecard supply-chain security` (`52031915018`), and `Starter catalogue` (`52031914778`) all succeeded on `4de73c08ee280fb299dbc6c342e97a918f174ce8`. Independent exact-head code and security re-review of the PR `#695` remediation (`M1`–`M4`, `L1`–`L5`/`L7`, plus RFC 3339 timezone offset parity with `scripts/verify_receipt.py` in `managed-files/templates/slsa-verification.yml`) returned `PASS` (`0` Critical, `0` High, `0` Medium; `L6` PR trigger paths and `L8` Draft 2020-12 header retained as low notes; `schemas/release-supply-chain-v1.schema.json` and `.github/workflows/f05-supply-chain-canary.yml` unchanged). This reconciliation modifies only `metadata.json` and `plan.md` with zero changes to code, workflow, template, schema, or test bytes relative to `4de73c08ee280fb299dbc6c342e97a918f174ce8`. Historical pre-fix baseline runs on `64c36923787563bf2e93d0b2b4961787e300536b` (`Policy gate` [51961228114](https://github.com/edithatogo/repository-standards/actions/runs/51961228114), canary [52019274104](https://github.com/edithatogo/repository-standards/actions/runs/52019274104)) and earlier PR evidence (`#482`, `#496`, `#520`, `#633`) remain historical context. Items 2–4 below (live release tagging/Sigstore attestation, hosted Grype release-SBOM rescan, and downstream consumer canary consumption) remain strictly open.
- [ ] Execute live canary release tag/build and hosted Sigstore/OIDC attestation verification (`gh attestation verify` / `slsa-verifier`) against actual release artifacts.
  - *Status (26 December 2026):* Still open; `gh release list --repo edithatogo/repository-standards` returns no releases.
- [ ] Execute hosted Grype release-SBOM rescan (`grype-release-rescan.yml`) on a published immutable release SBOM asset.
  - *Status (26 December 2026):* Still open; no `grype-release-rescan.yml` or `supply-chain-evidence.yml` runs exist on this repository.
- [ ] Verify downstream consumer canary consumption, record full acceptance evidence, and archive track only after all preceding gates pass.

## 18 December — action pin coverage (increment 5)

Extend the existing workflow checks to composite action steps and route
manifest edits through preflight (`tests/test_workflow_pin_coherence.py`,
`scripts/agent_preflight.py` and `tests/test_agent_preflight.py`). Include
mutable references, linked manifests and directory links as negative controls. [Lockfile adoption](../../../docs/release-supply-chain-standard.md#workflow-and-composite-action-pins)
remains a separate experiment, not a change in updater or release authority.

## Blockers and recovery
API forbidden, unsupported entitlement, unstarted runners, stale branch, unmerged consumer PR and nondeterministic test are explicit unresolved states. Maintain retry bounds and no-false-green accounting. Do not claim estate deployment or SLSA certification when only local contract checks pass.

## SEC-21 bounded wheel transport received (29 December)

- [x] Receive the same-run wheel artifact interface in PR #758 at
  `92aa80d788a9540748f2e43c31e58a4ec2008436`, with the original hosted
  SEC-21 canary and policy tests passing on the identical tested/received
  tree. See the [source-bound receiving reconciliation](native-archive-intake-20261229.md#original-receiving-reconciliation--29-december-2026).
- [ ] Qualify other build profiles, signing and the legacy SLSA migration
  before changing existing consumer pins. No release authority is inferred.

## Native archive metadata intake (issue #761)

- [x] Receive the [held intake schema and assessor](native-archive-intake-20261229.md)
  in PR #774 at `861502242835c78fec6c8c0c702658ad7504b71a`, with ten
  corrected focused tests and 4,737 hosted policy tests (140 capability
  skips), zero failures or errors. Preserve the initial import failure.
- [ ] Separately establish native F05 artifact profile, verified inventory and provenance; no native-release authority is granted by metadata intake.

Original independent agent-panel acceptance for #758/#774 was not located in
the fetched PR reviews, comments or track receipts. Receiving and passing
checks do not prove that acceptance. Fresh review of the current bounded
increment must state its own source and scope; it cannot fill that history.

## Caller-context reconciliation increment — 29 December 2026

Base: `47d11100b2be3174c9f00d2031e532e3171eb304`. The assigned upstream
evidence writer owns `scripts/native_archive_intake.py`,
`tests/test_native_archive_intake.py`, this plan, the linked native-intake
receipt and `docs/release-supply-chain-standard.md` on
`maintenance/native-intake-context-20261229`. The session integrator owns
receiving; independent reviewers remain read-only. Open PR #778 owns the
separate conflict-resolution work and is unchanged.

- [x] Add optional caller-owned source, run/attempt and required-target
  comparison to the existing assessor, preserving its original call and
  unconditional held/no-authentication result.
- [x] Demonstrate test-first rejection of incomplete, invalid or mismatched
  expected context and retain missing-target reporting for matching context.
- [x] Reconcile #758/#774 receiving and hosted results, preserving historical
  failures and the absence of an independently located original review receipt.
- [x] Run 17 focused tests and the documented changed-path preflight; preserve
  the initial uninitialized-Conductor failure and its exact-pin restoration.
- [x] Obtain independent correctness, defensive supply-chain and evidence review
  of the exact source/test blobs, plus integration architecture/coherence review.
- [x] Verify exact-candidate hosted checks and protected receiving in
  [PR #779](https://github.com/edithatogo/repository-standards/pull/779), received
  at `535380b9da2579ac0a49961c3d9e6cb6bccc5e0d`. Reviewed, hosted-tested and
  received trees match; see the [bounded receiving snapshot](native-archive-intake-20261229.md#caller-context-comparison-received--29-december-2026).

This increment validates declarations only. Native profile admission,
artifact transport, actual built inventory, provenance, consumer acceptance
and release authorization retain their existing gates under issue #761.

## Additive native F05 profile — 29 December 2026

Base: `ccec09530b3f78870aba9143fcdfb6f74c6c6aef`. Existing issue #761 owns this
offline implementation. At that original baseline, PRs #778/#782 owned
nonoverlapping conflict, F06 and scanner work. The assigned writer owns the two
new native schemas, helper,
tests, [profile documentation](../../../docs/native-binary-release-profile.md),
this plan and the integrator-approved closed selector in `release_supply_chain.py`.
The original generic v1 schema and wheel transport implementation are unchanged.

- [x] Demonstrate the fixture module's import failure before the helper exists.
- [x] Implement a genuine native target profile and exact-target aggregate,
  reusing F05 policy/inventory checks and received intake context validation.
- [x] Bind actual supplied archive/member, inventory, licence and audit bytes;
  preserve source-lock separation and unconditional offline trust/support holds.
- [x] Preserve the second test-first red: 21 tests exposed five errors involving
  absent aggregate context, nonobject audit/database inputs, missing source-lock
  reporting and unreadable ZIP handling. Correct those boundaries.
- [x] Run 90 focused native-profile, intake, wheel-transport and existing F05
  tests on Python 3.15.1: zero failures/errors/skips. This is local inert evidence.
- [x] Run changed-path preflight: isolated native-profile module, 17/17 producer
  pin/integrity checks, 4/4 Conductor checks and 4/4 compile/diff checks passed.
  Workflow hygiene was inapplicable because no workflow or action changed.
- [x] Obtain integrator actual-code/schema/documentation review without a
  substantive finding; preserve the separate independent panel outcome below.
- [x] Address independent finding R1 at the native boundary: malformed nested
  audit/inventory data and decompression errors now return fixed validation
  reasons; existing `SupplyChainError` reasons remain unchanged. Two inert
  regressions first produced six subcase errors, then passed after correction.
  The initial regression also retained an already-correct shared SBOM reason;
  its expectation was corrected rather than changing the shared scanner.
- [x] Complete the second independent actual-code review after R1 correction:
  accepted for offline machinery only, with no remaining substantive finding.
  The implementor reran 92 tests and changed-path preflight; the reviewer
  independently ran 96 tests including wheel inventory. All passed without
  failures, errors or skips. Reviewed helper blob
  `896079acc2b6353d8f27935e3c88873d8933f992` and test blob
  `c61b58c7125975816c563394d486230988cc14f5` retain the original generic schema,
  six-kind behavior and wheel transport. Local corrected test-log SHA-256:
  `d6a4ebc7217d8b5d134c20bf578bd63105ca9035ea10bc718b5e43cc5ac39c01`.
- [x] Verify required hosted checks on the exact final candidate; retain the
  original hosted result in the [receiving record](#protected-receiving-of-the-offline-profile).
- [x] Receive the offline implementation normally and record the
  reviewed/tested/receiving identities below.
- [ ] Qualify native immutable transport, actual built inventory/licences,
  independent provenance/rebuilds and consumer/package acceptance before release
  or support promotion. Release and support acceptance under #761 and the F05
  track remains open.

### Current-base reconciliation before receiving

The first candidate, reviewed head `fc9909cdda37510b839cf7b8f4ec66f7ecf589d5`,
completed 33 head checks: 24 success, nine skips, no failures or pending checks.
Policy run [52533556195](https://github.com/edithatogo/repository-standards/actions/runs/52533556195),
job `162532920117`, tested checkout `c801c739d98092fbcf25dce3c1daac61a628ef9d`
with the same tree `e83aac4db90129d7e0a94bc44be2e9ee8fdd51fc`. It passed
4,829 tests across 371 modules, with 140 skips and no failures,
errors, crashes or timeouts. Validated coverage measured 44,125 of 52,160 lines;
artifact `18148924491` has provider digest
`3f06fdb24e86b26650cc62ac4a85437b503b264877c0773ee4601339b2260b60`.
Publisher job `162538829770` verified that artifact and submitted the report
with OIDC for the measured checkout. External processing completion is not
inferred from upload submission.

Concurrent #782 was received at `7ae751e0cd3aee6c4cffb98e089e8485be518129`
before this candidate's merge. Strict branch protection required integrating
that actual current base and obtaining fresh candidate checks. Its three F06/
scanner-profile files do not overlap this native-profile change; no base file
is overwritten and the reviewed native code/schema/test blobs stay unchanged.
This base update retains the successful first-candidate receipt rather than
treating it as current-base receiving evidence.

Separate PR-target reconciliation run `52533556399` failed before jobs; its
provider annotation states that the public-repository policy blocks
`pull_request_target` without explicit permission. The same caller's edited-event
run `52534406626` also failed before jobs, but exposed no diagnostic annotation
when inspected, so its exact cause remains unconfirmed. Existing #778 owns
the workflow and its unapplied exact-path owner-policy proposal. Branch-push
reconciliation run `52533548712` was cancelled. These outcomes are retained
separately from the successful head checks; no Actions policy or protection
was changed by the F05 lane.


A second nonoverlapping main update, documentation-only #786 at
`74fb606310c0fd3f8e24fcc62d8899d98a4f0ad2`, arrived while the updated head
`3a1c9d14043fd291d455b43abc47e94b5f376c7f` was queued. At observation that
head had four skipped and 22 queued checks; no policy test result is claimed
for it. Its PR-target run `52539091323` also ended in `startup_failure` before
jobs; its precise diagnostic has not been independently established. The
existing candidate incorporates the two received F03 documentation files
unchanged, retains every native code/schema/test blob, and requires fresh
checks on the resulting current-base candidate. No workflow was manually
cancelled, rerun or weakened for this reconciliation.


The superseded `3a1c9d14043fd291d455b43abc47e94b5f376c7f` ultimately
reported 34 checks: 11 success, six skips and 17 cancellations. Its 13 workflow
runs comprised five successes, seven cancellations and the already-recorded
startup failure. Policy run `52539095705`, job `162551919930`, was cancelled;
this attempt supplies no successful policy qualification.

The subsequent head `c418024ffab933d0fe40abfc633259bd5412b601` completed
33 checks: 24 success, nine skips and no failed, cancelled or pending checks.
Its policy run [52540455055](https://github.com/edithatogo/repository-standards/actions/runs/52540455055),
job `162556788920`, passed 4,829 tests across 371 modules, with 140 skips and
no failures, errors, crashes or timeouts. Actual checkout
`0471ad00b5509d7d23db506e571ddba2dbc8e5d7` matched candidate tree
`a6f652c5315dc88d7f2a14c17ba85f1e517c2784`. Normalized coverage remained
44,125 of 52,160 lines; provider artifact `18151559412` has digest
`dcd5e31d97bde5a83303a99a040fe6ff8ec2b95a23a4b266957c753974201e16`.
This successful receipt is retained separately from subsequent receiving.

Before its merge, documentation-only #787 advanced main to
`cdc457cca03fef0f0bbfa84187e89c116fa040eb`. The ten Conductor records do not
overlap F05; they are preserved byte for byte, and all reviewed native code,
schemas, tests and profile documentation remain unchanged. The existing PR
incorporates this third actual base update and requires new protected checks.
Its inherited F02 records grant this lane no settings or policy authority.

### Protected receiving of the offline profile

[PR #783](https://github.com/edithatogo/repository-standards/pull/783) was received
by ordinary protected squash auto-merge at `2026-12-29T14:39:15Z`.
The active strict ruleset required `policy-gate`, `Analyze (actions)` and
`Analyze (python)`; all three succeeded before receiving. The final base was
`cdc457cca03fef0f0bbfa84187e89c116fa040eb`. No required context, threshold,
workflow permission or protection was changed for this work.

| Identity | Immutable value |
| --- | --- |
| Reviewed final head | `5b343d2c16e7efba188bd1dea57d71654b306aca` |
| Actual hosted policy checkout | `e2f0bfd6c5ff5846e722f51f677cbf52430cdaf2` |
| Received commit | `598ee311a32e246cb1b0c467cfc9e1a3276ba7a4` |
| Identical reviewed, tested and received tree | `b8022ca69d0db9fbea0b1b232f1e618712e31e08` |

Original policy [run 52542602719](https://github.com/edithatogo/repository-standards/actions/runs/52542602719),
[job 162563989960](https://github.com/edithatogo/repository-standards/actions/runs/52542602719/job/162563989960),
reported PASS for 4,829 tests across 371/371 modules, with 140 skips and zero failures,
errors, crashes or timeouts. Test wall time was 108.21 seconds. Before receiving,
the same job normalized and validated coverage for the actual checkout above:
240 files, 44,125 of 52,160 lines, XML SHA-256
`fc04bf5e0bd771f7bd74c42565b1b563eb22921fa9ef2444a4cda278ea81b0f8`.

The original upload logs and provider metadata agree on these policy artifacts:

- Test JSON archive `18154246263`, `policy-test-result-52542602719-1`, 6,912 bytes,
  provider SHA-256 `0c9c047ccb1de772ae6eb637906e4ed238ab5709997082435a290a81e9aec450`.
- Coverage and validation-receipt archive `18153252869`,
  `policy-coverage-52542602719-1`, 174,044 bytes, provider SHA-256
  `9b25d46087f8786ac64a945e2f24094763a22b611147992e221335582b5b5127`.

This receiving review checked the original logs and provider metadata; it did
not independently download and rehash those archives. The separate coverage
[publisher job 162566204515](https://github.com/edithatogo/repository-standards/actions/runs/52542602719/job/162566204515)
subsequently downloaded the matching digest and submitted coverage with OIDC
for `e2f0bfd6c5ff5846e722f51f677cbf52430cdaf2`. Its log reports external processing
queued at `14:39:56Z`; completed external processing was not independently
observed. These are policy-test/coverage artifacts, not native release archives
or built-inventory qualification.

Some ordinary checks completed after receiving. At `2026-12-29T14:43:05Z`, the
final head had 34 completed check runs: 25 success and nine skips, with no
failed, cancelled or pending check. Separate workflow history still matters.
The `c418024f` candidate retains PR-target startup failure `52540450807` and
cancelled push reconciliation `52540446535`. The received head retains
PR-target startup failures `52542600475` and `52544174267`; their exact
diagnostics have not been independently established. At `14:44:34Z`, its 14
workflow records comprised 12 successes and those two startup failures. The
earlier candidates, cancellations and directly observed policy diagnostic
remain recorded above; no run was manually cancelled or retried by this lane.

Issue #761 was closed immediately after receiving, at
`14:39:16Z` (event `41126033396`). The merged description contained a negated
closing-keyword phrase. The integrator removed that phrase and restored the
issue's open state at `14:43:16Z` (event `41126472508`), because the broader
acceptance requirements remain unmet. Provider issue state was independently
read back as `open`, reason `reopened`. Both events are retained as history.

Only the offline implementation, review, hosted-test and protected-receiving
items are complete. All nine gates remain open: native execution, immutable
artifact transport, inventory completeness, licence review, independent
provenance verification, independent rebuild, minimum-runtime/package lifecycle,
consumer/support acceptance and publication authorization. Issue #761 and the
F05 track remain open. This snapshot records the received implementation without
creating a further receiving task for the snapshot itself.


## Native immutable artifact transport prerequisite — 30 December 2026

The [dated record](native-artifact-transport-20261230.md) owns this bounded
transport-only increment at main `a4e9b02632aab16a77fdea5474c763414588099a`.
It preserves the prior received wheel, intake and offline-profile evidence
above. PR #794 privacy and PR #798 Renovate maintenance are disjoint concurrent
work. Before freeze, the candidate adopted received #798 at
`28ce70a9c7a89667e36181a13911ef3fac4e0dfc`, preserving all twelve received paths.
Further current-base integration remains the single integrator's responsibility.

- [x] Inspect current main, existing PRs/branches, F05/SEC-21 requirements and
  the received wheel/native contracts; reserve one isolated writer and nine paths,
  including the subsequently approved central interface-reference correction.
- [x] Preserve the test-first red: 31 test methods reported two failures and
  46 subcase/module errors before native API/CLI/workflow support existed.
  The thirteen existing wheel tests passed; no threshold or old test changed.
- [x] Reuse the bounded SEC-21 provider ZIP/identity verifier with an explicit
  closed native mode, independent original payload size/digest and held receipt.
- [x] Extend the existing read-only reusable producer and inert canary without
  changing the wheel inventory commands, native profile/intake or schemas.
- [x] Pass 124 focused tests on Python 3.15.1 with zero failures/errors/skips,
  including the actual small inert fixture-producing step and both native suffixes.
- [x] Complete exact-base changed-path preflight, retaining its initial isolated
  test-import failure and the minimal import correction. All five groups pass;
  the corrected focused suite again passes 124 tests without failures/errors/skips.
- [x] Preserve original evidence and source/control bindings for the independent
  panel, including the inspection-helper failure and correction. After received
  #798 integration, rerun all 124 focused tests successfully on the actual base.
- [ ] Obtain independent actual-source/evidence review and resolve findings.
- [ ] Qualify required hosted checks and same-run inert transport; independently
  verify original provider ZIP/payload identities and held receipt.
- [ ] Receive through existing branch protection and reconcile the exact
  reviewed/tested/received identities against then-current main.
- [ ] Qualify actual native release consumers and all remaining real-release
  inventory, provenance, rebuild, runtime, support and publication requirements.

A successful inert transport result cannot complete the native profile's nine
real-release gates or SEC-21's broader release trust. Issue #761 and F05 stay
open; no native binary/member executes and no actual release build is converted.

## Native transport protected receiving — 30 December 2026

The [receiving record](native-transport-receiving-20261230.md) and
[source-bound receipt index](native-transport-receiving-20261230.json) now record
actual PR #799 receiving at `4350153a8f0fb264da1c17a428c4b3610b6d1ec4`,
parent `dc1e1c1a673b05ea7fbf5dfb07c62a309b0553e0`, with reviewed/tested/received
tree `cf7655a70ef93f408036f5be770a57da5d2a7506`. The pending boxes in the prior
local checkpoint remain dated history; this section supplies their subsequent
bounded disposition without rewriting that evidence.

- [x] Obtain independent review of the actual nine-path implementation and
  current-base integration, preserving the received wheel controls and failures.
- [x] Qualify exact-candidate hosted policy and all six same-run inert canary
  jobs in run `52644509772`, attempt 1, actual standards source
  `beb95477d234c3515508e2b48ba6f34d24b22e8f`.
- [x] Independently verify original numeric provider archives, opaque payload
  size/digests and held receipts; root separately verified all four canary
  archives and original native/wheel receipt members before receiving.
- [x] Receive by ordinary strict branch protection, verify all nine source
  paths and identical tree, and confirm completed-branch deletion. Provider
  merge time is `00:28:08Z`; commit time is separately `00:28:07Z`.
- [x] Preserve terminal receiving observations: policy 5,079 tests/385 modules,
  154 skips and zero failures/errors/crashes/timeouts; 19 native tests pass;
  27 Renovate contracts and unchanged audit pass. Two Starter jobs fail on the
  dated nine-ID monitor observation; three PR startup failures remain failed
  with uninspected causes. Prior two/four/six-ID observations remain intact.
- [ ] Independently review, hosted-test and receive this separate documentation
  integration; these records do not attest their own protected receiving.
- [ ] Qualify actual native consumers and the remaining real-release inventory,
  licences, provenance, rebuild, runtime, lifecycle, support and publication gates.

There was no receiving-push native/wheel canary: the received workflow only
supports PR and explicit dispatch events. Original successful transport evidence
applies to the unchanged received tree; no run using the later `4350153a` pin
is inferred. Native hosted evidence covers one inert tar.gz; ZIP remains locally
tested. Full native-profile acceptance, F05 completion, issue #761 closure,
production support, publication and SLSA-level claims remain held.

## Offline transport and profile composition on 30 December 2026

This bounded F05/SEC-21 increment starts from actual received main
`1313d04e369aed9cbd23064cb44ebecc51ebf23d`, tree
`6e3d682f0cf5c9ae10887341b41d72b7b0e56344`. Current main, open PRs and branches
were inspected before reserving one isolated writer. No competing open PR
owned this composition. The integration owner retains all remote writes.

PR #799 received the transport implementation and original inert-canary
qualification at `4350153a8f0fb264da1c17a428c4b3610b6d1ec4`. PR #800 subsequently
received the preceding transport documentation at the current base above.
Its original receiving manifest is
`a14fb7a488b1ca4ec9c7233d9240b6d7c119cd4f547a101de9df6e5b6b3d2c01`.
That documentation receiving did not execute another transport canary.
Earlier local pending boxes, failures, skipped observations and original
provider receipts remain historical; this new implementation has its own
review, hosted and receiving requirements.

The [additive API](../../../docs/native-binary-release-profile.md#offline-transport-and-profile-composition)
composes the received SEC-21 transport and native aggregate/member validators.
It requires independent receipt and outer-ZIP digests, original payload
name/digest/size, provider artifact/repository/head, producer revision and exact
profile source/run/attempt/target context. Supplied provider metadata and every
receipt field are rechecked; success flags grant no authority. Provider head,
actual profile source and central standards revision remain separate identities.
Repository-name/ID and head/tested-source authentication remain external gates.

The following status and checkboxes preserve the source-preparation checkpoint
on 30 December 2026. Later independent review, hosted qualification and protected
receiving are established by their immutable evidence records. This snapshot
does not predict its own acceptance or require a recursive source edit to
insert its future receiving commit.

- [x] Preserve the unchanged-base five-path preflight: four applicable groups
  pass; workflow hygiene is not applicable because no workflow changes.
- [x] Preserve the first test-first red: ten methods, 82 subcase errors because
  the composition API was absent. The initial ten-method core-receipt green
  is retained as an intermediate result, not final producer compatibility.
- [x] Reconcile the original #799 retained receipt with the actual producer.
  Its three added fields and distinct head/producer identities required an
  additional interface red: ten methods, 90 subcase errors for the missing
  independent identity arguments. The corrected ten methods pass unchanged.
- [x] Add one closed offline wrapper without changing the wheel/default APIs,
  schemas, producer, scanner, permissions, dependency graph or admission rules.
- [x] Pass 130 focused tests across native profile/intake/transport, SEC-21,
  F05 contract and wheel-inventory modules on Python 3.15.1, with zero
  failures, errors or skips. Fixtures are small and inert; no payload executes.
- [ ] Obtain independent review of the actual source and evidence and resolve
  substantive findings; this implementer's local results are not that review.
- [ ] Qualify the exact candidate through required hosted checks and ordinary
  protected receiving; no workflow has been dispatched or rerun by this lane.
- [ ] Qualify actual native consumers and all remaining real-release gates.

The executor packet `evidence/rs-native-transport-profile-20261230` retains
original red/green logs, exact commands/runtime/source identities, the final
exact-base preflight and link checks, the original-receipt comparison, and
unchanged wheel/workflow/schema/control bindings. It also preserves the
non-mutating documentation-patch context failure and its corrected retry.
No expensive native build or previous hosted canary is repeated.

Successful composition reports supplied-evidence consistency and retains
`immutable_transport_verified: false`, all nine open real-release gates,
`slsa_level_claim: none` and every publication, support, completeness,
provenance and independent-rebuild hold. The `github_hosted_transport_only`
receipt field is checked as a declaration, never proof of authenticated
execution. F05 and issue #761 remain open.
