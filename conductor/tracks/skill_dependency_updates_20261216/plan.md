# Implementation plan

## Phase 0: inventory and ownership

- [x] Inspect repository-standards, the shared Renovate preset and pelican-bench;
  identify existing Conductor submodules, local adaptations and updater policy.
- [x] Confirm native APM support and current Dependabot deployment/lockfile caveat;
  choose a Renovate/APM pilot without migrating all installations.
- [x] Establish one integrator and separate writers for central source, shared
  Renovate policy, pelican-bench and the APM pilot. Current central base:
  a3c1b1e4dda6a6072a157729b3207c861e4be52a.

## Phase 1: central installation and update policy

- [x] Add stable-release discovery and coherent Conductor preparation to the
  existing runtime; preserve installed-context validation.
- [x] Add and validate shared skill-specific Renovate rules without changing
  unrelated dependency policy.
- [x] Document installation forms, source/version ownership and local deployment.

## Phase 2: actual consumers

- [~] Reconcile pelican-bench's actual upstream candidate, remove the hardcoded
  refresh revision and verify adapted-source provenance and refusal controls.
- [x] Install and verify a native APM pilot containing an owned reusable skill and
  Ponytail, including a frozen reinstall from its committed lockfile.

## Phase 3: review and reception

- [x] Run focused behavior tests and the complete central policy suite with the
  qualified Python 3.15.2 interpreter; preserve limitations and failures.
- [x] Obtain independent code/source review, apply findings and revalidate.
- [ ] Receive the shared preset, central source and consumer candidates after
  applicable hosted checks; record PRs, commits and actual outcomes here.

## Evidence and remaining work

The central installation remains conductor-v0.4.1 at
7a5c560a4fdf5297be58594cc37527eb12790272. Actual official release lookup and tag
fetch returned that same qualified commit; no newer release is claimed.

| Boundary | Observed evidence on 16 December 2026 |
| --- | --- |
| Shared preset | [PR #17](https://github.com/edithatogo/renovate-config/pull/17) merged at `d6373592f0428b03a46df1d0b72ea60428cc3bcb`. Native policy tests passed; both PR checks and both post-merge checks passed. |
| Central Conductor helper | 14 behavior tests passed on Python 3.15.2, including real Git preparation, incomplete updates, dirty installations, wrong sources and rollback. Seven project-bootstrap tests passed. |
| Hosted central qualification | [PR #504](https://github.com/edithatogo/repository-standards/pull/504), source `100b5447ca44f9fa0d5f0df379ef9a6d35577acb`: [policy gate](https://github.com/edithatogo/repository-standards/actions/runs/49675097259/job/153009267253) passed all 228 modules, 2,559 tests, 68 capability skips, zero failures/errors. The [skill update job](https://github.com/edithatogo/repository-standards/actions/runs/49675097152/job/153009266651) passed native extraction/replacement, frozen deployment, 15 audit checks and five live tests. Final reception also requires the subsequent lockfile correction's checks. |
| Native Renovate behavior | Strict configuration validation and all three extraction/replacement tests passed with Renovate 45.38.0 and native RE2. Both APM dependencies use branch digests. |
| Native APM pilot | APM 0.41.0 installed pinned Authentext and Ponytail. Fresh frozen installation preserved the complete lock. All 15 local audit checks and five pilot tests passed, including actual installed behavior. Organization policy was not supplied and was not assessed. |
| Independent review | Shared-preset author separately reviewed the central runtime, rollback controls, source policy, tests, complete APM deployment and isolated CI job. No blocking findings remain. All 621 installed file hashes match the lock. |
| PelicanBench | Candidate `f06add33b598f4262a190f234828dda551db70d7` → `6e8f9a860bcdd6a2c423473c12e745200688c633` is undergoing independent review. Its six adapted bodies are preserved; upstream changes are confined to eleven catalogue URL corrections. Reception is not yet claimed. |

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
The finding is repaired in source; no alert dismissal or suppression is used.

Native Renovate 44.166.0 can validate the shared policy but does not provide the
APM branch-digest behavior exercised by 45.38.0. The first update from the executing
Renovate service remains an operational observation, distinct from these actual
native-manager tests. No whole-estate or host-plugin rollout is included.
