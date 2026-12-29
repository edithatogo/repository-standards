# Frozen dependency snapshots

`scripts/dependency_snapshot.py` adds a local replay route for the existing
Grype **0.122.1** built-inventory policy. Connected acquisition produces an
immutable, digest-bound input directory. Evaluation uses those inputs in a
Linux network namespace with no external interfaces or routes. It does not
download packages, resolve a lockfile, rebuild an artifact or refresh a database.

The [ownership profile](../profiles/dependency-scanners.json) and the
[Grype standard](grype-rollout.md) define scope. This is an additive capability:
existing connected Grype consumers do not become offline until their own
immutable producer update and receiving qualification have occurred.

## One owner for each inventory

| Inventory / policy | Selected owner | Boundary |
| --- | --- | --- |
| Python source dependencies | Existing pip-audit profile | Caller opt-in and public-dependency disclosure rules still apply; the root source-quality caller currently disables that optional audit |
| npm source dependencies | Existing npm audit profile | Preserve native upstream-identity and supported-update qualifications |
| Cargo source advisories | Existing cargo-audit profile | All committed lock entries differ from actual built-package linkage; label ephemeral library resolution separately |
| Cargo license, ban and source policy | Existing cargo-deny profile | Its existing advisory overlap needs an explicit consumer decision; this increment disables no incumbent check |
| Pull-request dependency delta | Existing dependency-review job | Delta review is a separate scope from a full source or built inventory |
| Identified packages in a retained built SBOM | Grype | Resolved CycloneDX, SPDX or Syft JSON; source locks are not accepted by this new route |
| Later released-asset assessment | Existing immutable released-SBOM monitor | Reuses the original inventory with a separately acquired fresh database |
| Additional source ecosystems | OSV, conditionally | Require a documented coverage benefit or reviewed replacement, immutable runtime, ecosystem DB snapshots and their own qualification |

The profile records ownership choices, not universal activation. It creates no
alert writer, update bot or repository rollout. Strict offline OSV disables call
analysis. Its existing pinned action internally references a tagged container
image, so that action SHA alone does not qualify an immutable offline runtime.
See the [exact action source](https://github.com/google/osv-scanner-action/blob/a2b667c3c1f146327c5e3ec33cc24173895ae77e/osv-scanner-action/action.yml)
and [offline-mode contract](https://google.github.io/osv-scanner/usage/offline-mode/).

Reachability and inventory completeness remain **unknown**. No OpenVEX or ignored
match is accepted. A future disposition needs the exact package/advisory and
artifact/source identities, an accountable owner, supporting evidence,
independent review, expiry/reassessment and the preserved original finding.

## Acquisition and retained identities

Run the CLI from the selected source checkout using Python **3.15.1**, on Linux
x86-64. Output must be a new directory outside the producer/caller checkout.
The shared profile separately pins the extracted Grype executable, while the
existing `grype_scan.TOOLS` mapping remains the release archive/version owner.

```sh
python -I -S -B scripts/dependency_snapshot.py acquire \
  --output /private/security/snapshot-20261229 \
  > /private/security/acquisition-20261229.json
```

Acquisition verifies the pinned release archive and executable, obtains the
official native database listing, selects one active compatible v6.1 snapshot,
and checks the original download against the advertised SHA-256. Downloads are
bounded; database acquisition permits only the official HTTPS origin, including
redirects. It imports the verified local archive and independently requires a
valid native database status and the existing **120-hour** freshness policy.

The snapshot retains:

- The exact Grype release archive and version output.
- The original database download and native listing/status bytes.
- A compressed installed cache, including the hydrated database and native
  `import.json`; each expanded file has its own SHA-256 and size.
- `snapshot.json`, which binds every retained file, acquisition time, official
  archive identity, installed-cache identities, profile and configuration.

The distributed archive and installed database have different roles. Grype
hydrates indexes during import and its native import metadata uses its own
integrity digest; the wrapper independently records SHA-256 for each retained
and installed file. See the pinned
[database commands](https://github.com/anchore/grype/tree/v0.122.1/cmd/grype/cli/commands)
and [v6 import metadata](https://github.com/anchore/grype/blob/v0.122.1/grype/db/v6/import_metadata.go).

Keep the emitted `snapshot_sha256` in a trusted run receipt or immutable artifact
handoff. A mutable cache key, or hashing whatever a cache happens to contain,
does not establish which snapshot was approved. Restore by immutable artifact
identity, verify the provider digest and then supply the separately retained
manifest digest. This is integrity against trusted expected inputs, not a new
signature or database-provider authentication system.

## Current assessment

Evaluation validates all snapshot files, captures the SBOM once, and derives
the package counts and native scan from those exact retained bytes. It unpacks
one private installed-cache copy, checks every file identity before use and
again after scanning, and preserves the original native JSON report.

On a local Linux host with unprivileged user namespaces available:

```sh
unshare --user --map-root-user --net \
  python -I -S -B scripts/dependency_snapshot.py evaluate \
    --snapshot /private/security/snapshot-20261229 \
    --snapshot-sha256 "$SNAPSHOT_SHA256" \
    --sbom /private/build/candidate.cdx.json \
    --source-sha "$SOURCE_SHA" --scope built-inventory \
    --mode advisory --cutoff critical \
    --output /private/security/assessment-20261229
```

Current assessments use the actual evaluation clock; backdating via `--as-of`
is forbidden. Native wall-clock age validation is disabled in the frozen
configuration so historical replay remains possible, but the wrapper always
enforces the same Grype freshness validator against the appropriate assessment
time. Hash validation stays enabled. Application updates, automatic DB updates,
external matching services and ignore rules are disabled. Evaluation uses a
neutral home/config directory and does not inherit scanner or proxy overrides.

| CLI exit | Meaning |
| --- | --- |
| `0` | Completed within the selected policy; advisory mode can retain findings |
| `1` | Completed, but enforce mode blocks findings at or above the threshold |
| `2` | Invalid/missing inputs, stale current DB, unavailable namespace, native error, incomplete receipt or failed replay |

Grype's native findings exit is **2**, which is retained separately in the
receipt. The wrapper deliberately maps native findings to its own policy
outcome; it does not interpret every native nonzero exit as an operational error.
Unexpected native codes, missing `matches`, suppressed matches and disagreement
between report and threshold fail. Unknown severity remains visible.

## Historical replay

A replay requires the original **completed current-assessment receipt** and its
trusted digest. It binds source, inventory, snapshot, database, configuration,
tool, Grype policy and threshold identities, then uses the original assessment
time. A second replay cannot become a new original receipt. A supplied `--as-of`
must exactly match the original receipt; it is normally omitted.

```sh
unshare --user --map-root-user --net \
  python -I -S -B scripts/dependency_snapshot.py evaluate \
    --snapshot /private/security/snapshot-20261229 \
    --snapshot-sha256 "$SNAPSHOT_SHA256" \
    --sbom /private/build/candidate.cdx.json \
    --source-sha "$SOURCE_SHA" --scope built-inventory \
    --purpose replay \
    --replay-receipt /private/security/assessment-20261229/policy.json \
    --replay-receipt-sha256 "$ORIGINAL_RECEIPT_SHA256" \
    --mode enforce --cutoff critical \
    --output /private/security/replay-20261229
```

The replay must reproduce the original normalized result digest. Normalization
sorts complete native match objects and removes invocation-specific descriptor
paths/timing from comparison; every original report remains available. The
policy mode may change from advisory to enforce without changing the underlying
native threshold or findings. A replay always records `current_exposure: false`.
It neither refreshes the original assessment nor satisfies a current release
freshness gate. Reassess present exposure with a separately acquired fresh
snapshot and a new current-assessment receipt.

## Composite action and downstream impact

Pin `.github/actions/grype-snapshot` to its received 40-character producer
commit. Supply the restored snapshot, trusted manifest digest, resolved SBOM,
source SHA, scope, purpose and a new output directory under `runner.temp`.
Replay additionally requires the original receipt path and digest. The action
uses Python 3.15.1 and standard Ubuntu 24.04 `sudo`, `unshare` and `setpriv`:
only namespace creation is privileged; the scanner runs as the original user.
Unsupported runners fail explicitly. Native Windows/macOS execution and Linux
arm64 are not qualified by this profile.

No user secret, OIDC token or signing credential is needed. Ordinary jobs need
only `contents: read`. Acquisition is a connected stage; evaluation is isolated.
The action publishes no report or alert automatically. The caller must retain
the raw snapshot and evidence using its qualified storage, including on failed
policy evaluation. SBOM paths, packages and scanner output can be private.
Do not copy private inputs into this public repository or its public canary.

The shared static SARIF adapter has different exit-code and coverage semantics;
this package does not add Grype to it or create duplicate alert uploads. A future
SCA projection must preserve package/database identities and its single owner.
F05's closed v1 `dependency_audit` schema remains unchanged; this is a separate
sidecar, not an undocumented schema extension or release acceptance.

## Runner fit and qualification

The current database's raw archive expands to more than 3 GB. Retaining a
compressed installed cache avoids storing a second full uncompressed cache in
the snapshot. One evaluation unpacks one verified working copy and removes it
afterward. Run one such job per runner, separately from CodeQL or model jobs.

The profile caps the original DB archive at 512 MiB, installed-cache archive at
768 MiB, installed cache at 4 GiB, retained snapshot at 1.5 GiB, SBOM at 16 MiB,
and native output at 32 MiB. Working-file samples are limited to 8 GiB, within
the planning envelope of 4 vCPUs, 16 GB RAM and approximately 10 GB available
disk. These are explicit limits, not a promise that every future database or
consumer inventory fits. Missing capacity or an exceeded limit is an error;
requalify before changing a limit.

The canary acquires one snapshot, runs current/advisory and original-bound
replay/enforce evaluations with networking unavailable, and requires identical
normalized findings. Its fixture consists only of public package metadata; it
never downloads, imports or executes the referenced vulnerable package. The
expected enforced failure is checked by a final verifier rather than waived.
It retains the original input snapshot and both results for seven days. Longer
replay retention requires separately qualified archival storage; expiration is
not historical coverage.

The canary also retains a compact review artifact with the manifests,
acquisition receipt, public fixture and both original reports and policy
receipts. This enables independent result inspection without downloading the
large executable/database archives. Full replay still requires the complete
snapshot and its trusted digest; the compact artifact alone is not replay input.

Measurements distinguish acquisition time, evaluation time, sampled regular-file
storage and wrapper/largest-child RSS. They do not claim aggregate runner peak
memory or total disk from one process's counters. The canary has a 15-minute
operational timeout; the planned pilot target remains ten minutes. Use the
actual hosted receipt and complete job duration to assess that target.

Source review, native central qualification, consumer reception and release
acceptance remain distinct. The current progress and evidence are recorded in
[SEC-20's Conductor record](../conductor/tracks/security_stack_alignment_20261228/phase2-dependency-snapshots-20261229.md).
Rollback uses the prior qualified consumer pin and preserves historical inputs
and failures. Existing F05 signing, artifact transport, vulnerability disposition
and consumer release gates remain open.
