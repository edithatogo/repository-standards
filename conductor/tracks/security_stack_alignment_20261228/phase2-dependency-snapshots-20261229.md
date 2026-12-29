# SEC-20 — frozen dependency inputs, 29 December 2026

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
complete. Native hosted qualification and protected receiving remain open.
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
| `.github/workflows/dependency-snapshot-canary.yml` | `1a72c4840c3d8d7dc9073b6f44674b9e7022d6b905bad3282811733b810345c7` |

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

Raw database, SBOM and report bytes stay in the caller's qualified storage;
public records contain only classified source data and aggregate receipts.

SEC-21 artifact transport/signing and SEC-22 consumer/governance qualification
remain open. Existing vulnerability dispositions, private storage qualification,
Dapane's advisory hold, and F05 live release/attestation/rescan/consumer gates
remain with their incumbent owners. The track and estate rollout remain open.
