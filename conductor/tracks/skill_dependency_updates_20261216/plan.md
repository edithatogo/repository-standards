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
