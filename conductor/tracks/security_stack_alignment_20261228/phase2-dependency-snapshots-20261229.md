# SEC-20 — frozen dependency inputs, 29 December 2026

## Current receiving state

The selected central capability is **received** through
[#756](https://github.com/edithatogo/repository-standards/pull/756) at
`a824946529fa8974674e766c24b847bfa9bcc821`. Its tree
`e83cc65b355331428221f917ca2915e576666667` exactly matches the independently
reviewed head `525e569b574ff079d34ee8d80e5484d74386e57b` and hosted merge
`266a0d5090340cc4dfdc0b07a09c192fd4a7833f`. All 34 active checks passed;
ten nonapplicable jobs were skipped. The full policy gate again ran 4,614 tests:
4,489 passed, 125 skipped and no failures, errors, crashes or timeouts.

The final native qualification took **165 seconds including both uploads**.
The 42,973-byte compact artifact was downloaded and independently rehashed;
two read-only reviewers verified its original reports, native policy results,
source/input/configuration identities and original-bound replay. Both reports
retain eight findings, including two at the critical cutoff, with identical
normalized results. Largest-child RSS was 377,028 KiB and sampled working files
peaked at 5,220,481,643 bytes; these remain scoped measurements, not total runner
peaks. The full 910 MB replay archive remains provider-retained and was not
independently downloaded. See the
[machine-readable receiving receipt](phase2-dependency-receiving-20261229.json)
for exact run, artifact, source and digest bindings.

This reconciliation uses `security/phase2-receiving-20261229`, based on the
verified receiving commit, with seven Conductor-only files and one integrator.
It records a completed protected-receiving transaction; it changes no scanner,
workflow, admission, branch protection or downstream consumer. Earlier
checkpoints below preserve their original pending states and failed attempts.
SEC-21 is the next work package; the wider track, estate rollout and F05 release
acceptance remain open.

## Work package and ownership

The current security-stack integrator is the sole writer on
`security/phase2-dependency-snapshots-20261229`, initially based on
`59cccae8f9c96547f9810c557d44e5ad28fccacf`. The Grype capability retains its
implementation ownership. Independent reviewers inspect source and evidence
read-only. PRs #754 and #755 subsequently received unrelated D03/triage changes
at main `8bcad7262f2f733b800222a6d3658c333adf9e17`; their paths have no overlap
with this package and are preserved. The current open-PR observation was empty.
Recheck current main, open candidates and review costs before publication or a
branch update.

Reserved paths: `scripts/dependency_snapshot.py`,
`scripts/dependency_snapshot_canary.py`, `tests/test_dependency_snapshot.py`,
`profiles/dependency-scanners.json`, `.github/actions/grype-snapshot/action.yml`,
`.github/workflows/dependency-snapshot-canary.yml`,
`docs/dependency-snapshots.md`, the additive link in `docs/grype-rollout.md`, this
track's index/plan/metadata and this record, and the Grype index/metadata.
The existing `grype_scan.py`, F05 v1 contract, source audit workflows, received
Phase 1 producer and offline-image qualification paths are outside this write set.

## Selected increment

Separate connected acquisition of the existing Grype 0.122.1 release and its
database from evaluation of a retained resolved SBOM. Preserve archive and
installed database identities, input/configuration identities, original reports
and native policy semantics. A current assessment must pass the existing
120-hour freshness policy; a replay retains its original assessment time and
does not become current release evidence. Evaluation must succeed with network
access unavailable and identical normalized results on repetition.

Keep native Python, npm and Cargo source audits as their inventory owners.
Record PR delta review separately. OSV is conditional on a documented unique
coverage or replacement decision, a frozen runtime and verified database input;
strict offline OSV does not establish call-analysis reachability. No VEX
suppression is admitted. Shared static SARIF semantics are not silently reused
for package coverage or Grype's native findings exit code.

## Acceptance and current state

The additive source implementation and two independent read-only reviews are
complete. Native hosted qualification passed at the bound revision below;
the compact-artifact follow-up and protected receiving remain open.
The reviews accepted the final source and integration bytes below after fixing
original-receipt replay binding, single-read SBOM identity, strict schema types,
input/output separation, failure-diagnostic retention, per-file input limits,
action startup/error classification and independent native-policy verification.

| Reviewed file | SHA-256 |
| --- | --- |
| `scripts/dependency_snapshot.py` | `8e97ba17295f28eb697b0fd70ed497734cce50ff0f0f5af5b515b8bd5493527c` |
| `scripts/dependency_snapshot_canary.py` | `026b9560ed60598f41d35b0763da3fb1bb75b6e5ec5d10074ed450c0e1f62d5d` |
| `tests/test_dependency_snapshot.py` | `0459c7b81784e25ffc07c7d3e0467881e24c42317f5463ac88d3b65455d0741b` |
| `profiles/dependency-scanners.json` | `01c304467989b21acdcc84cceddafdc996fd427246baf632a5e7ffba2d89ab1b` |
| `.github/actions/grype-snapshot/action.yml` | `aab7eb2432ed5208cee6b53ae189a96c13d8b9e24f12ea58ee187c4f7d1ee350` |
| `.github/workflows/dependency-snapshot-canary.yml` (initial native-qualified workflow) | `1a72c4840c3d8d7dc9073b6f44674b9e7022d6b905bad3282811733b810345c7` |

All 33 focused tests pass under Python 3.15.1, including isolated stdlib execution.
Changed-path preflight passes: blob pins, workflow pin hygiene, Conductor
coherence and compilation/whitespace checks. Ruff also passes on the three new
Python files. The local documented full suite on initial base `59cccae8...`
ran 4,591 tests in 260.864 seconds: 4,463 passed, 125 skipped, two failures and
one error. The three unsuccessful cases are the unchanged
`test_offline_dlp_socket_contract` tests: this local environment rejects AF_UNIX
socket creation with `EPERM`. Those failures remain recorded; the complete
hosted gate must pass on the final tree, including the six socket tests.

An early enrolled Python scan retained an operational error because new files
had intent-to-add entries rather than matching staged Git blobs. Its native
engine completed all 68 rules on 677 files; the admission reader correctly
refused unbound index/worktree identities. Stage the reviewed files and rerun
the gate without changing its admission catalogue or received producer.

The staged repeat on main base `8bcad7262f2f733b800222a6d3658c333adf9e17`
passes in 24.234 seconds: 679 of 679 Python targets scanned, zero skips, all
97 received WARNING/ERROR dispositions applicable and no unresolved blocking
finding. The producer and admission catalogue remain unchanged. Changed-path
preflight also passes on this integrated base. These local worktree checks
remain distinct from the final hosted candidate and receiving revision.

### Local engineering observation

The official Grype 0.122.1 executable and database schema v6.1.11 completed an
actual acquisition and two evaluations in a network namespace. The metadata-only
fixture installed or executed no referenced package. The current advisory run
returned gate 0; original-bound replay with enforce mode returned gate 1. Both
retained native exit 2, eight matches and two blocking matches. Replay reproduced
the same normalized result and retained `current_exposure: false`.

| Identity / observation | Value |
| --- | --- |
| Database built | `2026-12-28T06:27:11Z` |
| Original database archive SHA-256 | `665f6193d355fce3dfcd9c3c11777fa38a7726f38a8d6b9c2524a9df8ca9455e` |
| Snapshot manifest SHA-256 | `d1bf2d97add7d3abbc38437e610ee463110666ffccce55a4707539c6bc170a26` |
| Installed database SHA-256 | `37d706e9b314857ca1638139dbb1afb65953aca7dca8b4e21d33359578be02d3` |
| Repeated normalized result SHA-256 | `58496371c1e5cabaa7f7b11705e050a6576f5a6548dc39f5e60d7355260d9e42` |
| Acquisition / evaluation time | 135.127 / 18.188 and 15.790 seconds |
| Evaluation sampled file usage | At most 5,219,625,452 bytes |
| Evaluation wrapper / largest-child RSS | At most 303,404 KiB each; not aggregate runner memory |

This is local engineering evidence for the earlier core file SHA-256
`f6875d85d306f96748945638fa435ed16a4e3795664d16d486fdd0fa70528cd4`
and worktree based on `59cccae8f9c96547f9810c557d44e5ad28fccacf`.
It does not qualify the later action-result and diagnostic corrections or the
final receiving tree. The first acquisition receipt did not retain acquisition
resource fields; those values are unknown. Hosted qualification must use the
final source, retain complete measurements and include artifact-upload duration.

Earlier acquisition attempts exposed incompatible schema/archive assumptions
and an insufficient expanded-database budget. The implementation now supports
the observed compatible v6.1 patch format and transports a compressed installed
cache. Failed attempts remain private evidence; they are not successful runs.
No new hosted snapshot workflow has run at this checkpoint.

### Hosted candidate qualification

PR [#756](https://github.com/edithatogo/repository-standards/pull/756), initial
head `57aa90977a389b723f6f6f5519b9cf374955ef16`, ran against merge commit
`c58dfe505c6177f885f5061d6d8ba47b9a24883e`. Both commits have the independently
reviewed tree `6cf2214991f0972fd294f496834d5c688bd7526a`.
The [native job](https://github.com/edithatogo/repository-standards/actions/runs/52456487904/job/162274867555)
passed on Ubuntu 24.04, from `2026-12-29T05:27:00Z` to
`2026-12-29T05:29:38Z`: **158 seconds including artifact upload**, within the
ten-minute pilot target. Its observed results are:

| Observation | Hosted result |
| --- | --- |
| Acquisition / evaluations | 103.848 / 16.224 and 15.189 seconds |
| Identified packages / matches / blocking matches | 1 / 8 / 2 |
| Advisory / enforce gates; native findings exit | 0 / 1; native 2 |
| Network-denied evaluations / normalized repetition | 2 / equal |
| Retained snapshot | 909,940,955 bytes |
| Sampled peak regular-file storage | 5,220,481,643 bytes |
| Wrapper / largest-child RSS | 309,176 KiB each; not aggregate runner memory |
| Snapshot manifest SHA-256 | `eee9b07ea28b595aa6591005d9e7b0b9faeebffbd72357416a828992613800e0` |
| Installed database SHA-256 | `5641109fd7e43e5a8f932784e23f0d09ef2a39278cbb2b9227a20bc6ce381b21` |
| Repeated normalized result SHA-256 | `7b27c39959059202fd1524486038cdb577ac4c9d02ee5b1aec967a702b9d9f58` |

The original official database archive digest and fixture digest agree with the
local observation. Installed cache and normalized snapshot-bound digests are
recorded separately for this acquisition; no cross-acquisition byte equality
is claimed. Replay remains historical, with no release or consumer authority.

The [full hosted policy run](https://github.com/edithatogo/repository-standards/actions/runs/52456487835)
passed all 352 modules: 4,614 tests, 4,489 passed, 125 skips, no failures,
errors, crashes or timeouts. This includes all six unchanged socket tests.
The downloaded result archive, artifact `18116673604`, is 6,673 bytes and its
verified SHA-256 is
`c2f650a92f73b045d711c6e6835e1baac52c3cf40b9dd7d22be85d8718ded45c`.
All 34 active hosted checks passed; ten nonapplicable jobs were skipped.

The original native snapshot artifact `18117434406` is 910,169,998 bytes with
provider/upload-reported SHA-256
`886ea40f788a3cd57340614ca0d5964aae8a9e1f3cc5b482d8d73268b8c1422b`.
The connector could not download that large archive; its bytes were not
independently rehashed locally. The recorded native metrics came from the
source-bound completed job logs and provider metadata, not an invented
download. Small artifact retrieval succeeded. The same candidate therefore adds
a compact manifests/reports/receipts artifact for independent result inspection.
The complete original snapshot remains the replay input. This artifact-only
workflow follow-up requires fresh hosted checks and review before receiving;
the scanner, policy and native fixture source remain unchanged.
The workflow with the added compact artifact has SHA-256
`3aeaf63383d88e978b92dd3aae5c96ad09bf898a998a2beccfbda9ce7398105b`.

Raw database, SBOM and report bytes stay in the caller's qualified storage;
public records contain only classified source data and aggregate receipts.

SEC-21 artifact transport/signing and SEC-22 consumer/governance qualification
remain open. Existing vulnerability dispositions, private storage qualification,
Dapane's advisory hold, and F05 live release/attestation/rescan/consumer gates
remain with their incumbent owners. The track and estate rollout remain open.
