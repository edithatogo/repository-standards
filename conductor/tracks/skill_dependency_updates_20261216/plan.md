# Implementation plan

## Phase 0: inventory and ownership

- [x] Inspect repository-standards, the shared Renovate preset and pelican-bench;
  identify existing Conductor submodules, local adaptations and updater policy.
- [x] Confirm native APM support and current Dependabot deployment/lockfile caveat;
  choose a Renovate/APM pilot without migrating all installations.
- [x] Establish one integrator and separate writers for central source, shared
  Renovate policy, pelican-bench and the APM pilot. Initial central base:
  a3c1b1e4dda6a6072a157729b3207c861e4be52a.

## Phase 1: central installation and update policy

- [x] Add stable-release discovery and coherent Conductor preparation to the
  existing runtime; preserve installed-context validation.
- [x] Add and validate shared skill-specific Renovate rules without changing
  unrelated dependency policy.
- [x] Document installation forms, source/version ownership and local deployment.

## Phase 2: actual consumers

- [x] Reconcile pelican-bench's actual upstream candidate, remove the hardcoded
  refresh revision and verify adapted-source provenance and refusal controls.
- [x] Install and verify a native APM pilot containing an owned reusable skill and
  Ponytail, including a frozen reinstall from its committed lockfile.

## Phase 3: review and reception

- [x] Run focused behavior tests and the complete central policy suite with the
  qualified Python 3.15.2 interpreter; preserve limitations and failures.
- [x] Obtain independent code/source review, apply findings and revalidate.
- [x] Publish independently reviewed candidates for protected reception; record
  their PRs and actual hosted qualification below. The linked PR checks and merge
  states are authoritative for reception, including subsequent record-only commits.

## Phase 4: updater follow-through and PR cleanup

The owner requested continued implementation, comment/conflict repair, protected
reception and PR-branch pruning on 16 December 2026. The received Phase 0–3 work
remains intact; this phase owns the subsequent skill-tooling maintenance package.

- [x] Recheck the three receiving PRs, review threads, current consumers and branch
  deletion; preserve unrelated drafts and unmerged work without supersession evidence.
- [x] Verify that the executing Renovate service detects both native APM source
  pins and its CLI/tool constraint, distinct from local-manager qualification.
- [x] Qualify the available APM 0.42.0 CLI and matching constraint together,
  including generated locks, frozen installation and future update grouping.
- [x] Repair compatible npm dependency paths implicated in the post-merge
  Dependabot failure; record unsupported upstream fixes without suppression.
- [x] Independently review and repair the source candidate, preserve concurrent
  work and link its protected receiving package. Gitleaks PR #446 retains its
  separate binary/image qualification and receiving evidence.

Phase 4's protected reception, main verification and branch cleanup are tracked
by [PR #508](https://github.com/edithatogo/repository-standards/pull/508). Its
actual final-head checks, merge commit and branch state are authoritative.
Source completion does not stand in for those receiving checks. The candidate
is based on `480a7ef8e164f07588530831f336855343bcfbc5`, preserving the separately
received Gitleaks #446 and Conductor-cycle #507 work.

### Follow-through observations

All three original receiving PRs remain merged, with their head branches already
deleted and no unresolved review findings. PelicanBench's later main
`e0d58449216814749d20d735c456078ef79a1afe` retains the installed skill sources,
adapters and verification helpers; its actual harness passes 2,706 tests with
92.46% coverage. The explicitly superseded `gap-closure` branch from closed
[PR #163](https://github.com/edithatogo/pelican-bench/pull/163) was removed after
verifying the owner's supersession comment and merged replacement #164. Its PR
history and normal branch-restore capability are preserved.

The live [Renovate dashboard](https://github.com/edithatogo/repository-standards/issues/115)
detects `edithatogo/authentext main@1bbd67a` and
`DietrichGebert/ponytail/skills/ponytail main@c018488`, and schedules both the APM
CLI and tool-constraint update to 0.42.0. No source-pin update PR is claimed.
The failed [Dependabot job](https://github.com/edithatogo/repository-standards/actions/runs/49683210623/job/153037702272)
concerns npm security dependency paths; it did not run the APM manager.

APM 0.42.0 passed hash-verified installation, two frozen deployments, all 15
native local audit checks and five live behavior tests. Both source commits and
all 621 deployment hashes remain unchanged. Independent review found that the
first compile-manager test supplied a filename without testing discovery; the
repair enables the precise lock pattern, excludes duplicate requirements-file
ownership and preserves the inherited directory exclusions. All four final
native manager tests pass through actual discovery, extraction and grouping.
Independent review accepted these source changes with no remaining findings.

The compatible npm corrections use native-generated locks: Renovate's scoped
`node-html-parser` override advances from 9.0.16 to 9.0.22, whose own declarations
select the patched CSS parser; the documentation starter scopes KaTeX 0.19.1 to
its math extension. Native audit findings change from 11 to 7 for the validator
and from 4 to zero for the docs starter. Actual selector, deeply nested CSS,
inline/display math and inherited-trust rejection checks pass, as does the docs
starter's native Node 26.15.0/npm 12.2.3 lint target.

The security failure is not fully resolved. The validator retains six moderate
and one high audit findings through its existing glob/minimatch and Yarn/tar
paths. The unchanged npm CLI retains eleven moderate and two high findings.
The current parent releases do not supply a compatible repair for every path;
[tar 8 removes APIs](https://github.com/isaacs/node-tar/releases/tag/v8.0.0) used
by the existing callers. These findings remain visible; no forced breaking
override, advisory dismissal or audit suppression is part of this package.

The documented full policy command exercised 2,735 tests in 239.668 seconds with
68 skips. Three unchanged socket-contract tests failed because this executor
denies Unix socket creation (`PermissionError: Operation not permitted`); the
remaining tests passed. The complete log SHA-256 is
`46b1a669267f92d763bcda268d0775e8c5ea9a5ca8947fc8bbfec9e9550625b1`.
Actual current-head hosted checks remain required; these local failures are
recorded, without weakening or skipping the socket controls.

## Phase 5: individual Dependabot remediation

The owner requested every open Dependabot alert be addressed individually on
16 December 2026. The initial authenticated inventory contains 50 open alerts:
28 in the bundled npm CLI and 22 in the Renovate validation installation.
This is one dependency-remediation work package; the original received work
and its evidence above remain intact.

Root is the integrator and owns the Renovate manifests, locks, workflow wiring,
the literal-deletion adapter and this readiness record. The parser writer owns
`tooling/renovate-validation/compat/yarn-parser/` and its native test, and then
the explicit starter-copy contract and catalogue/advisory workflow integration.
The npm writer owns `tooling/npm-cli/` and its native tests. Independent
reviewers do not write overlapping paths.

- [x] Read every listed alert and reconcile its package, advisory and manifest
  with fresh native audits; preserve the individual inventory.
- [x] Remove the validator's unnecessary vulnerable archive dependency using
  its actual three-function parser contract, attributed upstream source and
  native caller tests that reject changes to the reviewed consumer contract.
- [x] Repair the cache and metadata-client dependency paths and replace the
  legacy mover's explicitly literal deletion dependency with Node's native
  removal operation; exercise actual cache, HTTP and filesystem behavior.
- [x] Evaluate the npm bundle separately, including supported releases and
  maintained backports; do not hide vulnerable bytes or substitute incompatible
  tar APIs. Record the evidence and exact disposition for every alert.
- [x] Run fresh frozen installation, native qualification and the documented
  Python 3.15.2 policy suite; obtain independent review and repair its findings.
- [x] Receive the reviewed head through required hosted checks and verify the
  resulting main and authenticated Dependabot state before claiming closure.

The Renovate candidate audits with zero findings and passes the strict native
validator plus 24 actual manager, parser, cache, HTTP-client, glob and mover
checks. The parser matches 125 observations captured from the original Yarn
package. Independent review narrowed the metadata override to version 8.1.4,
preserving the separate metadata 9.3.0/gaxios 8.4.0 path; both paths retain their
JSON and HTTP-error behavior. No Renovate findings remain in source review.

Concurrent [PR #512](https://github.com/edithatogo/repository-standards/pull/512)
landed at `dd02619fe3b82c09d484e86b3dbf8d5f38c2e4e1`. Its provenance, badge
and source records are retained. Its compatibility cases now resolve through
the surviving actual glob callers, while the removed HTTP client's rimraf
dependency is checked for absence. The replacement mover's literal deletion
contract remains separately tested. Independent review accepted this
reconciliation; the combined 23 native checks pass.

The first complete policy run exercised 2,754 tests with 68 capability skips.
Three unchanged socket-contract cases encountered this executor's denial of
Unix socket creation; no test or production control was relaxed. The final
local policy result is recorded below; actual hosted checks remain required.

## Evidence and remaining work

The central installation remains conductor-v0.4.1 at
7a5c560a4fdf5297be58594cc37527eb12790272. Actual official release lookup and tag
fetch returned that same qualified commit; no newer release is claimed.

| Boundary | Observed evidence on 16 December 2026 |
| --- | --- |
| Shared preset | [PR #17](https://github.com/edithatogo/renovate-config/pull/17) merged at `d6373592f0428b03a46df1d0b72ea60428cc3bcb`. Native policy tests passed; both PR checks and both post-merge checks passed. |
| Central Conductor helper | 14 behavior tests passed on Python 3.15.2, including real Git preparation, incomplete updates, dirty installations, wrong sources and rollback. Seven project-bootstrap tests passed. |
| Hosted central qualification | [PR #504 checks](https://github.com/edithatogo/repository-standards/pull/504/checks). Source `d1b6aaa8472f96f24c2fa7683aca24a87def14aa`, including the npm-lock correction, passed all 20 hosted checks. The full policy gate ran 228 modules and 2,559 tests with 68 capability skips and zero failures/errors. The [locked skill update job](https://github.com/edithatogo/repository-standards/actions/runs/49676050631/job/153012605256) passed native extraction/replacement, frozen deployment, 15 audit checks and five live tests. Subsequent record-only commits retain the same protected checks. |
| Native Renovate behavior | Strict configuration validation and all three extraction/replacement tests passed with Renovate 45.38.0 and native RE2. Both APM dependencies use branch digests. |
| Native APM pilot | APM 0.41.0 installed pinned Authentext and Ponytail. Fresh frozen installation preserved the complete lock. All 15 local audit checks and five pilot tests passed, including actual installed behavior. Organization policy was not supplied and was not assessed. |
| Independent review | Shared-preset author separately reviewed the central runtime, rollback controls, source policy, tests, complete APM deployment and isolated CI job. No blocking findings remain. All 621 installed file hashes match the lock. |
| PelicanBench | [PR #255](https://github.com/edithatogo/pelican-bench/pull/255) merged at `e91ad36bdd826c39e24335df245077fc0a9dbded`: independently accepted `f06add33b598f4262a190f234828dda551db70d7` → `6e8f9a860bcdd6a2c423473c12e745200688c633`. Six adapted bodies are preserved; upstream changes are eleven catalogue URL corrections. All 28 source hashes and six adapter hashes match the reviewed receipt. The [hosted full harness](https://github.com/edithatogo/pelican-bench/actions/runs/49676833121/job/153015346385) passed: 2,519 tests, 12 capability skips, 58 subtests and 92.24% coverage against a 90% gate. Linux and macOS clean-clone checks and their replay comparison passed before protected reception. |

Both complete local runs exercised 2,559 tests on Python 3.15.2. Three unchanged
offline-DLP Unix-socket controls encounter `PermissionError: Operation not
permitted` when this local execution environment creates a socket. A focused
reproduction confirms the capability restriction. A fourth failure exposed the
old test assumption that this Conductor installation follows the branch tip;
that test now requires the stable-release owner and retains both automerge holds.
The final local run had only the three environment failures and 68 capability
skips. The socket controls passed in the actual hosted full policy gate; no
control was skipped or relaxed to work around the local restriction.

The first hosted security scan identified the validator's global npm installation
without a lockfile. The receiving correction uses an isolated native npm manifest
and generated lock, `npm ci --ignore-scripts` and a targeted native RE2 rebuild.
The finding is repaired and the subsequent hosted security check passed; no alert
dismissal or suppression was used. Independent review verified all 619 npm
dependency identities, registry URLs and integrity hashes against the qualified
runtime. The exact npm-locked install and native tests also passed locally.

Concurrent [Conductor cycle PR #505](https://github.com/edithatogo/repository-standards/pull/505)
landed at `18eea779f4bf0d7e300755ee9536c96faa7a14cf` during reception. The merge
preserves its accepted source, workflow check and both sets of context links.
The final combined branch requires fresh receiving checks; earlier counts above
are attributed to their actual source rather than substituted for the new head.
The subsequent [issue-lifecycle PR #506](https://github.com/edithatogo/repository-standards/pull/506)
landed at `663135b58d4373d4b362e31d4220088a52d4ed5c` before reception. Its accepted
source and operating gates are also retained. Both reconciliations preserve the
reviewed skill-update implementation and require fresh checks on the combined head.

The combined checks exposed an older issue-worker test fixture without the now
required Conductor repository, Git origin and release label. The fixture now
models those real installation fields; the production provenance guard and
negative controls are unchanged. Both the contributor and independent integrator
ran all 58 issue-worker/lifecycle tests successfully on Python 3.15.2.

A hosted concurrent replay test also exposed a real SQLite sidecar-removal race:
one worker observed a regular journal with zero links during unlink and refused
the otherwise valid replay. The single-attempt charge remained intact. A bounded
recheck now handles only that transient regular-sidecar case. Database paths,
symlinks, hardlinks and persistently unlinked entries retain their refusal checks.
Deterministic regressions exercise journal, WAL and shared-memory removal plus
unsafe replacements; the SQL transition, budget and replay contracts are unchanged.
Independent review accepted the repair; 34 related ledger tests and 300 real
four-worker repetitions passed. The integrator separately passed all 73 combined
issue-worker, lifecycle and issue-ledger tests on Python 3.15.2.

PelicanBench's initial full Python stage passed locally. Its subsequent complete
local harness was terminated with exit 137; that attempt is not recorded as a
pass. The actual hosted full harness above supplies the receiving qualification.

Native Renovate 44.166.0 can validate the shared policy but does not provide the
APM branch-digest behavior exercised by 45.38.0. The first update from the executing
Renovate service remains an operational observation, distinct from these actual
native-manager tests. No whole-estate or host-plugin rollout is included.

### Final integration follow-through

Concurrent [PR #513](https://github.com/edithatogo/repository-standards/pull/513)
landed at `f84d069a3b14e40185de6ca098737dbc982ad1b2`. Its candidate-freshness
controls and additional controller tests are retained without overlap. The final
policy run includes this received source. The subsequent documentation-only
[PR #514](https://github.com/edithatogo/repository-standards/pull/514), received at
`edaf70b54f58e0261f8051a85d3e54001b48d9b0`, is also preserved without overlap.

The starter-copy contract passes 15 tests, including rejection of unqualified
metadata, missing or modified files and linked files/directories before any
destination is created. It requires both the runtime distribution and minimal
reconstruction manifests, their locks and all declared evidence.

A separate audit rejected the inherited full upstream test/documentation build
graph (45 findings). The reconstruction now uses a conventional, minimal
compiler/bundler/type lock whose 67 dependencies audit clean. Both build and
runtime graphs remain in ongoing native audits. The upstream release input and
native npm tooling updates retain both Renovate automerge holds until coherent
reconstruction and qualification complete. The five actual native manager tests
pass with these rules. Clean reconstruction reproduces both complete final
archives byte for byte. The qualified source passes 21,271 upstream tar assertions,
85 unchanged published regressions, 18 ordinary stream cases for each CommonJS
and ESM export, 13 actual npm CLI checks and 13 advisory-monitor tests. Independent
review verifies the archive identities, 37 evidence hashes, 256 installed tar
files, 246 compiled files, 416 unchanged npm source files, licences and actual
unguarded stream behavior. No material source findings remain.

The local Python 3.15.2 policy run before nonoverlapping PR #515 executes
2,790 tests in 233.633 seconds:
2,719 pass, 68 capability skips, two failures and one error. All three failures
are the unchanged Unix-socket cases blocked by this executor. They remain
required in the actual hosted policy gate. The 15 generator tests also pass
after the final byte-preserving attributes change. Generated Node and docs
projects retain all 40 declared distribution inputs byte for byte and pass
their original-identity monitor and both runtime/build audits. The Node and docs
native harnesses and the tracked project-page overlay install/lint pass. The preserved
upstream tar README is excluded by exact path from generated documentation
style lint; its recorded bytes and hashes remain unchanged.

The receiving PR is authoritative for the final source SHA, fresh hosted checks,
protected merge, task-branch cleanup and authenticated Dependabot verification.
This source qualification does not claim a future merge or dismiss any alert.

Concurrent [PR #515](https://github.com/edithatogo/repository-standards/pull/515)
was received at `ba326aafba144923a283f4e4238af1318a30082d` before publication.
Its 13 issue-lifecycle/controller paths are retained without overlap. The
receiving PR records the repeated full policy suite and fresh hosted checks
for this combined source; earlier counts above remain attributed to their
actual tested source.

### Hosted provenance representation correction

The first candidate in [PR #516](https://github.com/edithatogo/repository-standards/pull/516)
passes all 2,842 hosted policy tests, all seven native starters and every other
applicable check except privacy scanning. The scanner reports 14 distinct
public source-file and Debian public-key identifiers, duplicated across the
proposed commit and its merge. Independent review recomputes the hashes and
verifies the public key fingerprints and Debian signature. The corrected source
uses explicit SHA-256 and OpenPGP fingerprint notation; decoding it preserves
all original identifier values. Scanner rules and exclusions remain unchanged.

Only the tar archive's embedded provenance member changes. All 246 compiled
files, source hashes, six patches and the complete npm archive are unchanged.
The corrected distribution passes fresh frozen installation, native audit,
original-identity monitoring, 13 monitor tests, 13 npm checks, 18 ordinary stream
cases per export and a clean reconstruction of both archives. The additional
metadata qualification receipt increases the current envelope to 41 declared
inputs and 38 evidence files; the earlier 40-input observations above remain
historical. The receipt attributes the 21,271/85 earlier suite results to their
unchanged executable/source bytes without claiming those suites were rerun.
The receiving PR will record the corrected source identity, unchanged scanner
result and fresh hosted reception when those gates complete.

### Hosted reception and authenticated Dependabot reconciliation on main

Verified on 16 December 2026 against `main` merge history and the authenticated
GitHub REST API for `edithatogo/repository-standards`:

| Receiving PR | Reviewed head SHA | `main` merge commit | Merged (UTC) | Observed hosted checks |
| --- | --- | --- | --- | --- |
| [PR #504](https://github.com/edithatogo/repository-standards/pull/504) | `0cb006bde7319181b0768acf5cfd540115aa2639` | `4ffa433445e516337dde35f7041d6352905baa36` | `2026-12-16T00:24:01Z` | 20/20 head check-runs `success` |
| [PR #508](https://github.com/edithatogo/repository-standards/pull/508) | `74cb00330e739f16f4d298ceead4f58af9d9422e` | `b754ce5c1d27849a4491b57a1c4830bb567bafac` | `2026-12-16T06:30:13Z` | 18/18 head check-runs `success` |
| [PR #516](https://github.com/edithatogo/repository-standards/pull/516) | `72d0bb357476d44f816661c6ebeefb048aa01cca` | `ece689c342512afd7ab6bb92de06a99a2c073f65` | `2026-12-16T08:37:40Z` | 28 `success`, 1 `skipped` (29 head check-runs); `main` `ece689c` 36 `success`, 6 `skipped` (42 check-runs, 0 failures); head branch `security/dependabot-remediation-20261216` deleted (HTTP 404) |

Authenticated Dependabot verification on `edithatogo/repository-standards` confirms
**0 open alerts**, **0 dismissed alerts**, and **70 fixed alerts** across the
repository, including all **50** tracked initial alerts (alert numbers 13–67 in
`security/dependabot-remediation-20261216.json`) observed in state `fixed`.

Scope boundary retained: this closes central hosted reception and Dependabot
verification for the `repository-standards` remediation package only. Whole-estate
consumer rollout and separately installed host/desktop plugin updates remain
explicitly out of scope, and the executing Renovate service's first live APM
source-pin update PR remains a separate operational observation.

## First live native APM source update: 20 December 2026

The existing [Dependency Dashboard #115](https://github.com/edithatogo/repository-standards/issues/115)
was used to request only the queued native Authentext source-pin update.
Hosted Renovate **45.41.4** created [PR #625](https://github.com/edithatogo/repository-standards/pull/625)
at original bot head `af10d87a94f0bdf77149b7c9d160da9ddfc56a4e` on 20 December
2026. This is the first observed source-update proposal from the executing
service and closes the previously unobserved operating event recorded above.

The bot advanced Authentext from `1bbd67a17b6127558cfebc9bfba5965f990b17f5`
to `5aab50aa0bf5f6cb7f974e424474ab817b5c6503`. Its two-file change updates
`apm.yml` and the complete CLI-generated `apm.lock.yaml`; the generator now
records the configured **APM 0.42.0**. Both tracking comments and Ponytail's
immutable source pin remain intact. The actual upstream range contains three
commits changing four workflow files and `renovate.json`; the skill instructions,
references, verifier and licences are unchanged.

Qualification of the original bot head:

- Independent review reconciled all 621 file hashes and 623 deployment records,
  including two package-directory records. The five changed hashes match the
  actual selected upstream bytes; the other 616 hashes are unchanged.
- The hash-locked APM 0.42.0 installation on Python 3.15.1 passed a clean frozen
  deployment and a second frozen installation with `APM_NO_SCRIPTS=1`.
- Native `apm audit --ci` passed all 15 local checks with no deployment drift.
  Organization-policy enforcement remains unassessed because no policy was found.
- All five live pilot tests passed on Node.js 24.24.0, including the installed
  verifier's identity acceptance and rejection of numeric drift from 17 to 18.
- SHA-256 comparisons confirmed no changes to the manifest, deployment lock or
  either CLI requirements file. The deployment lock hash is
  `15c6a36bdd7511a5a5f064af10bbde42dcf1c2cedb7827fcb346b7c7898659b1`.
- The [original hosted skill-update job](https://github.com/edithatogo/repository-standards/actions/runs/50593783260/job/156113212200)
  passed. The [hosted full policy gate](https://github.com/edithatogo/repository-standards/actions/runs/50593783364/job/156113212748)
  passed all 299 modules: 3,725 tests, zero failures/errors and 90 capability
  skips, on the original PR merge ref `a82be52148cbb2077181844a0c6f3999bfb9a859`.
  All 12 applicable original-candidate checks passed; three other jobs were skipped.

The documented local full suite also ran all 3,725 tests on Python 3.15.1 and
retained its complete failure log. That attempt had six failures, one error and
90 skips. Three affected socket tests encountered this executor's refusal to
create Unix sockets. Four other fixture cases could not locate the portable
interpreter's standard library through a temporary symlink to the copied virtual
environment executable; all four passed when rerun with the same canonical
Python 3.15.1 base executable. The local full-suite attempt remains a failed run;
the successful hosted full run above is recorded separately. No test, runtime
guard or production control was changed for these environment differences.

At this original-bot qualification checkpoint, final candidate checks, protected
merge, receiving-main verification and branch cleanup remained pending. PR #625
is the receiving record for those subsequent results.

### Inherited grouping regression during reception

Concurrent [shared-preset PR #20](https://github.com/edithatogo/renovate-config/pull/20)
introduced the `all non-major dependencies` group at
`439541143365a139b1b6359abdb853bae8a8aec3`, after the native proposal was
created. The existing source rules preserved their automerge holds but did not
reset the inherited `groupName` and `groupSlug`. Renovate therefore moved
Authentext into the general group, autoclosed PR #625 and deleted its unmodified
branch. This was a bot regrouping event, with no merge into `main`.

The receiving repair clears both grouping fields in the shared skill source
rules and in this repository's Conductor release/APM source rules. The shared
non-major grouping, PR-volume limit and conflict-only rebase policy remain
unchanged. The native regression combines inherited rules with the real local
configuration, discovers the actual APM and Conductor dependencies, and checks
that source proposals remain separate while ordinary dependencies stay grouped.
It also verifies the effective `apm-cli` branch name, minimum group size of two
and both automerge holds. Native behavior already preserves that CLI group, so
its configuration is unchanged. Reception remains bound to the final protected
candidate and the shared repair's receiving checks.

With native RE2 available, Renovate 45.38.0 reproduces the unwanted source group
from the original policy. The corrected consumer passes all seven native
manager tests, strict configuration validation and the changed-path preflight.
The shared repair has separate native policy coverage and its own hosted
validator/receiving gate; those results are linked from the PR receipt.

The shared repair was received through
[PR #21](https://github.com/edithatogo/renovate-config/pull/21) on 20 December
2026 at `691afa80efa26665f403f6a90a2f9ed772a4257c`. Its reviewed head passed
the pinned Renovate 44.166.0 validator and privacy checks. The receiving main
commit and deletion of its task branch were verified; its validation, privacy
and both CodeQL analyses also passed on the receiving main. Central PR #625
subsequently merged at `08d471098131c563ad18b26861b36dafb1e6b04a`. All 15
applicable final-head checks are successful, two jobs were intentionally skipped,
and its task branch is deleted. Its 299-module policy gate passed 3,725 tests
with zero failures/errors and 90 capability skips; strict native validation,
26 native tests, frozen deployment, local audit and five live tests also passed.
The later F03 observer PR #626 at `b95483b615841565708f3ae8c0439a4df4e037e0`
preserves all nine received paths and superseded the ordinary receiving-main
runs. The PR receipt records that cancellation separately from successful
final-candidate tests; no cancelled run is counted as a pass.

The new APM 1.0.0 CLI release remains a separate paired tool/CLI update. The
existing three-day PyPI release age, minimum group size of two, schedule, review
and automerge holds remain in force. This source-update observation does not
extend the completed track to whole-estate or independently installed host plugins.

## Publication submodule discovery

A separate extraction warning was already present on the 20 December baseline
`cde1264b18dcac210b2325ede9e5531349e01285`, before the APM source update.
Renovate discovers both the authoritative root `.gitmodules` and the retained
`publishing/arxiv/.gitmodules` donor file. The latter contains donor-relative
paths that the native manager attempts to resolve from the receiving repository
root. The actual publication gitlinks are correctly declared in the root file.

Scope this repository's `git-submodules` manager with
`includePaths: [".gitmodules"]`. Preserve both manifest blobs, all three actual
gitlinks, inherited ignore paths, Conductor's separate stable-release owner and
the existing APM source/CLI policies. The
[publication receiving record](../template_consolidation_20261212/publication-sources.md)
retains donor provenance and the root checkout contract.

With native Renovate 45.38.0, the new regression fails against the unchanged
configuration because both manifests are discovered. The scoped configuration
passes all eight manager tests with zero failures/skips and strict repository
validation. The test verifies retained donor-blob identity, every actual root
gitlink at its current SHA, inherited ignores, publication-tool eligibility and
Conductor's separate update ownership. Both manifests, the donor source manifest
and all three gitlinks remain unchanged.

Final-candidate CI, protected reception and clearance of the executing service's
warning remain separate receiving observations; the earlier #625 results do not
qualify a subsequent changed candidate.

## Validation dependency maintenance: 30 December 2026

The [bounded maintenance record](renovate-maintenance-20261230.md) preserves the
original PR #794 hosted audit failure on the unchanged Renovate 45.38.0 / tar
8.1.5 graph. The separate prerequisite advances the isolated validator to the
official Renovate 45.59.1 release and its native tar 8.1.12 dependency. The
historical completed track scope above is unchanged. The bounded prerequisite
was received through PR #798; the [receiving record](renovate-receiving-20261230.md)
keeps the separately owned PR #794 adoption and renewed qualification open.

- [x] Reconcile current main and active ownership, preserve the original failed
  hosted log, and bind the official release, source catalogue and npm archives.
- [x] Generate the native lock without force-fix, tar overrides or audit
  exemptions. Preserve the initial local 24-pass/3-failure result.
- [x] Review the unchanged Yarn caller and adapter sources, rebind its explicit
  consumer-version record, and verify both maintained metadata-client paths.
- [x] Complete a final frozen install and explicit RE2 build on Node 24.24.0;
  strict configuration, all 27 native contracts and the unchanged low-threshold
  audit pass. No native skips or cancellations occurred.
- [x] Obtain independent actual-diff review and fresh exact-candidate hosted
  checks, including full repository policy, security and privacy requirements.
- [x] Receive the bounded prerequisite through the protected branch and verify
  its receiving tree. PR #798 received at 28ce70a9c7a89667e36181a13911ef3fac4e0dfc;
  all 27 candidate checks completed before readiness and ordinary squash merge.
- [ ] Let the separately owned PR #794 adopt the received prerequisite and
  complete renewed exact-source qualification and protected receiving. This
  Conductor-only reconciliation does not close that separate acceptance.

The review packet retains source/archive inventories, all lock deltas, final
exact-base preflight and original logs. No change to Starter dependencies,
workflow permissions, privacy registry, scanner, security admissions or update
provider authority is included.

### PR #798 hosted and receiving reconciliation

The [receiving record](renovate-receiving-20261230.md) binds both independent
reviews, the exact tested/head/receiving tree, the active strict protections and
branch deletion. Candidate and receiving native contracts each pass 27 cases;
both full policy runs select 5,054 tests with 152 skips and zero failures/errors.
These overlapping executions are not summed. Both candidate zero-job startup
failures and all main job skips remain recorded, as do the original failed
old-graph audit, three first-update guard failures and initial Conductor status
failure. Final main includes the separately owned Starter four-ID monitor failure;
this is not a claim that all main checks are green. Organization-policy and
coverage-ingestion unknowns, historical alert dates and unobservable review-app
settings retain their limits. No dependency, workflow or admission changes are
part of this receiving-documentation candidate.


### Dependent PR #794 receiving — 30 December 2026

The later [PR #794 receiving record](../privacy_secrets_rollout_20261110/glkvm-source-receiving-20261230.md)
resolves the dated adoption task above. The original PR #798 receiving JSON and
narrative remain unchanged as their own checkpoint, including the then-open
PR #794 requirement, old-graph audit failure, initial three native guard
failures, initial Conductor status failure, skips and two zero-job refusals.

- [x] Integrate the received PR #798 prerequisite into the existing PR #794,
  pass the renewed exact-source gates, then receive its normally protected
  source at `dc1e1c1a673b05ea7fbf5dfb07c62a309b0553e0` and verify the tree.
- [x] Retain both candidate and main 27-case Renovate passes and zero findings
  from the unchanged low-threshold audit. Each policy execution selects 5,060
  tests with 154 capability skips; these executions are not added together.
- [x] Complete the separately owned Starter source correction and qualification
  work through [the later main verification](#renovate-and-starter-follow-up-after-pr-854).
  The [PR #794 six-ID observation](../template_consolidation_20261212/starter-advisory-pr794-receiving-20261230.md)
  preserves the earlier two/four-ID failures and does not admit new records.

The bounded dependency adoption is received. Ongoing maintenance, separate
consumer acceptance, provider policy, coverage ingestion and the new receiving-
documentation candidate's own gates retain their actual open states. No
dependency, admission, package, workflow or control changed in this reconciliation.


The later [PR #799 Starter observation](../template_consolidation_20261212/starter-advisory-pr799-receiving-20261230.md)
records nine unreviewed IDs at its own source and collection time. It preserves
all two/four/six-ID snapshots and leaves the separate monitor and supported-
correction gate open. This count is a dated observation, not a permanent total.

## Renovate and starter follow-up after PR 854

- [x] Verify the [native skill-update job](https://github.com/edithatogo/repository-standards/actions/runs/52862543895/job/163647466820) on `f136eaed`.
  The Renovate and cacache paths now use the same glob version as the build tools.
- [x] Confirm the [starter monitor and generated projects](../template_consolidation_20261212/plan.md#npm-distribution-and-generated-starters-after-pr-854) on that revision.
  This resolves the dated starter follow-up without changing the hosted Renovate service.
