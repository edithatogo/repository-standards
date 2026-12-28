# Shared hosted scanner receiving route

`.github/workflows/reusable-ai-sec-dapane.yml` receives two separate immutable
components. Its existing filename, Dapane defaults, job names and Dapane receipt
format remain stable. The workflow selects an explicit consumer policy from
`GITHUB_REPOSITORY`; callers cannot supply an arbitrary policy revision.
Both supported profiles require `github_hosted: true` and
`verify_scanner_model: true`. Model opt-out, other repositories, fork pull
requests and unsupported events are rejected before preparation. The existing
self-hosted and Aegis archive workflow remains separate.

| Caller | Consumer policy | Application enforcement |
| --- | --- | --- |
| `edithatogo/dapane` | `d34118ac173ee99590407c6a31196b3c782ccb8b` | Existing `enforce_ai` behavior and default `false` are preserved. |
| `edithatogo/rcagent` | `b5a12d0e53467b553d813e224a0b14ef080d9327` | Requires `enforce_ai: false`; scanner-model verification remains mandatory. |

The rcagent policy is a published, independently reviewed versioned dependency.
Normal central source qualification and actual rcagent receiving execution are
still required. This source increment does not claim a receiving rcagent scan.

| Component | Immutable source | Purpose |
| --- | --- | --- |
| Image producer | `601961f6233182253a1e9b66308064a04c2c23a5` | Rebuild the reviewed Go binary, patched Wolfi runtime, complete Python/npm closure and model inventory; execute all eight isolated image controls; collect the image SBOM and all-layer vulnerability evidence; verify installed backport bytes. |
| Consumer policy | Exact profile pin above | Preserve full-history Gitleaks, tracked-source SAST, positive/negative fixtures, Python/Node policy suites, mandatory real-model qualification and mock red-team checks. |
| Consumer source | Exact event head SHA | Scan the PR head, push commit or manually selected commit with the full Git history and immutable base identity. |

The hosted consumer and current Aegis policies are separate Git lineages. Moving Dapane
to the Aegis-only `qualify_archive` route would neither support the existing
inputs nor preserve its consumer policy. The received image producer is also
separate from the consumer policy: its `run.sh` does not implement Dapane's
`VERIFY_SCANNER_MODEL` branch. The workflow therefore exports and executes
the selected immutable policy, while rebuilding its execution image from the
repaired producer. The consumer policy is never modified in the checkout or generated
from caller-controlled files.

## Policy history

The current Dapane and rcagent policies have the same parent,
`d71c7e8614a6e570b4970600a8a65307958d4d9b`. Dapane updated the
model and container verification helpers and their container tests.
The following account of the earlier Dapane review applies to that
shared parent. It is a direct child of
`b1c786f00d92f37b666036dc003717995d659e7b`. Its sole changed file is
`privacy/reviewed-findings.json`: the existing 160 exact Gitleaks identities are
preserved, and one reviewed synthetic tenant UUID match is added for Dapane
commit `2e0f12baff6dbac73ac4bb53b84fb68fdaadb47c`, path
`providers/mchs/power-platform/evidence/powerapp-runtime-launch-20260525.json`,
line 24, rule `generic-api-key`. The record contains the actual scanner match's
SHA-256, not the matched text. The resulting 125,148-byte registry remains below
the existing 128 KiB loader limit. The matching key still requires the exact
commit, path, rule, line and value digest; no scanner implementation, source rule,
model policy, path exclusion or ignore mechanism changed.

This is necessary because the offline consumer imports the registry from its
own immutable policy snapshot, not current central main. The separate Presidio
table review belongs to the privacy job; this offline entry point does not run
that target-data scan. Its mandatory DLP/model tests remain required.

## rcagent policy dependency

The rcagent policy is a direct child of that shared parent. Its sole changed
file is `privacy/reviewed-findings.json`: all 161 existing records are preserved,
and one exact rcagent review is copied unchanged from the already received
central registry. It identifies commit
`083d70ea2feebd5d526b174463c3cb3dea7d693a`, path
`docs/plans/2026-02-25-rca-skill-implementation.md`, line 2050 and rule
`generic-api-key`. The existing review establishes that the matched text is a
Markdown template basename. No new admission or matched value is introduced.

The resulting registry is 126,198 bytes, below the unchanged 128 KiB loader cap.
The current-main registry and scanner remain unchanged. No policy projection or
second scanner is added: the existing exporter archives the exact policy commit
and rejects a dirty or mismatched checkout. Full/root/merge history checks, Git
producer preflight, diagnostic rejection and exact unique review matching remain
those of the received hosted lineage.

The existing consumer-policy secret suite passed all 57 tests with the verified
Gitleaks 8.30.1 binary, with zero skips. This is local dependency evidence; the
new profile still requires complete central and actual rcagent receiving checks.
Its receipt is named `rcagent-hosted-receipt.json`, and its artifact prefix is
`rcagent-hosted-offline-security`. Dapane retains its original receipt name,
kind, artifact prefix and policy SHA. Both receipts keep application-adapter,
runner-registration, image-redistribution and release qualification false.

## Received dependency repair

The producer's exact locks contain these versions, all newer than the failing
Dapane image's vulnerable packages:

| Component | Received version |
| --- | --- |
| cross-spawn | 7.1.1 |
| engine.io | 6.6.13 |
| minimatch | 11.0.10 |
| mongoose | 9.13.2 |
| mongodb under mongoose | 7.9.1 |
| filelock | 4.3.3 |
| Gitleaks build toolchain | Go 1.27.5 |

These are received unchanged from the independently reviewed producer. They do
not downgrade or replace current main's other npm/Python/Go closures. The new
route selects `--gitleaks-reviewed-build`; the evidence-only candidate flag is
not accepted as qualification.

Historical [image run 48895117787](https://github.com/edithatogo/repository-standards/actions/runs/48895117787/job/150371498805)
ran at workflow head `5906fc5b6cd33f191141c91dd783f17601b0da69`, selected source
`6ec9e60932d71434484c34cdcaa6a10bc68caa07`, and passed all eight image controls.
Artifact `16580775905` has ZIP SHA-256
`1266a9b4c4287674c95693ee8b137349dc6e46caa0d6923fa168164df960df8b`.
Its image is
`localhost/offline-ai-security@sha256:40b978b3d27eaed034f26c912c089bf1e7c612a0ab00eafcd292735a261b7ba8`.
The all-layer Grype receipt records three CPython matches and zero ignored
matches, with status `review_pending`. That earlier successful job is image
control evidence; it is not a fresh Dapane consumer or vulnerability acceptance
receipt. The subsequent producer review at `bd1f5ef` binds the rebuilt Gitleaks
binary and the received evidence. Every new workflow execution still rebuilds,
retests and performs the actual byte-bound image review.

The complete [central qualification run 48950784204](https://github.com/edithatogo/repository-standards/actions/runs/48950784204)
subsequently passed at PR #427 head
`c2b5142d1cdc95f69247da6ace303c58fbcd9fd8`, before normal reception at
`dd5573873243149c3b97721d693ee4098a13e304`. The Dapane producer artifact
`16606584752` was independently downloaded and verified, ZIP SHA-256
`343e7e924055a4e3923bef4cf3ff5b78cd2db419cce89ade4128af612a3a0120`.
All eight controls passed; the all-layer scan retained three findings, zero
ignored matches and a passing byte-bound backport disposition.

The producer's SBOM collector records `scope=squashed`; the separate Grype
vulnerability collector records `scope=all-layers`. Both bind the exact tested
image and their actual output bytes. The all-layer vulnerability review does
not turn the retained SPDX SBOM into an all-layer inventory.

The actual [Dapane receiving run 48958128012](https://github.com/edithatogo/dapane/actions/runs/48958128012)
passed at `d28dfdb01a53e7cd3e1bdef451d16d1b3cfa4a98`. Artifact `16610427611`
was independently verified against ZIP SHA-256
`a38835e8b95cc840783646323bc0c5d36dbf69752aaf8845023a425feb6bc148`,
including every manifest, SBOM and vulnerability hash binding. This is accepted
Dapane evidence; it does not qualify a different consumer or a new source pin.

## Required execution and acceptance

1. Independently review and publish the exact consumer-policy dependency. For
   rcagent, verify the sole registry addition against its already admitted
   identity, unchanged prior records, complete executable source and loader cap.
   Receive it as a versioned dependency of the normal central work package;
   never replace current-main policy files with its historical lineage.
2. Publish central source S containing the complete profile and dependency pin,
   then direct child P changing only the policy SHA in
   `.github/workflows/reusable-ai-sec-pipeline.yml` to S. Preserve the existing
   ancestor, clean-checkout and byte-identity selector. Require the whole
   central policy, privacy and image qualification to pass before reception.
   Merge with ancestry preserved; a squash requires a fresh receiving-source
   pin-only qualification before consumer repinning.
   The `Offline image qualification` workflow triggers for the shared route
   and its tests. Its existing `dapane-image-controls` job checks out the fixed
   producer, rebuilds in reviewed mode and executes the eight controls. The
   existing image job remains required under its existing policy.
3. Receive the job's `dapane-image-evidence-RUN-ATTEMPT` artifact. Verify the
   workflow head and producer SHA separately. Require `qualification.json`
   with all eight named stages passed, the reviewed-build execution flag, the
   exact-image SBOM and all-layer vulnerability receipt, and
   `wolfi-image-disposition.json` with status `passed`. Unreviewed or ignored
   findings fail. Require the exact SQLite library, local build provenance,
   original package SBOM and successful runtime verification for each
   reviewed backport. Other unresolved packages block qualification.
4. Pin the selected caller to the received immutable central commit and the
   existing shared workflow filename. rcagent requires `enforce_ai: false`,
   `verify_scanner_model: true` and `github_hosted: true`; existing Dapane
   callers retain their accepted profile. Keep caller job ID
   `offline-ai-security` and callee job ID
   `offline-security` so the required check name remains stable.
5. Require an actual fresh hosted run on each receiving PR head and the
   eventual integrated main commit. It repeats the image build, all eight
   controls and live vulnerability review before executing the selected
   target scan. Its profile-specific receipt binds both policy commits,
   image digest, exact consumer commit, manifest and vulnerability evidence,
   model verification and GitHub run identity. Failed, skipped, empty or
   mismatched image stages cannot produce that receipt.

The image and consumer containers retain no networking, a read-only filesystem,
UID/GID 65534, dropped capabilities, `no-new-privileges`, bounded memory/CPU/PID
resources and a `noexec` scratch mount. Online package/model preparation is a
distinct preceding stage. No image is exported by this route. Runner
registration, image redistribution, application-agent integration, release and
MCHS retirement remain separately qualified decisions.

## Local verification

The workflow tests execute its actual scope guard and receipt-validation Python
code against valid and adversarial synthetic records. They cover missing/empty
or skipped controls, wrong policy/image bindings, candidate-only builds,
network-enabled execution, model opt-out, ignored/unreviewed findings, changed
report bytes and wrong caller/source identity. These tests do not claim local
Docker, model or hosted consumer execution.

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -p test_dapane_hosted_workflow.py -v
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
actionlint .github/workflows/reusable-ai-sec-dapane.yml .github/workflows/offline-image-qualification.yml
```

## Earlier December 2026 runtime refresh

Both Dapane image callers use Python 3.15.3 and Node 24.24.0. The producer
builds libc and its matching loader offline using the Wolfi 2.44-r37 source
and the upstream catgets correction. The vendor SBOM describes the original
package. The installed manifest identifies the replacements. The final image
review checks all four files, the CPython fixes and every Grype finding.
Ignored, changed or unresolved findings block adoption. A producer rehearsal
alone cannot establish consumer acceptance.

### December 23, 2026 Wolfi runtime refresh

Refreshed the immutable Dapane image producer to upgrade `glibc-2.44` to `2.44-r39`, `python-3.15` to `3.15.3_git20261218-r0`, `sqlite-libs` to `3.55.0-r0` with an offline-rebuilt `libsqlite3.so.3.55.0` carrying upstream commit `3504ed01978e059f6cdc1610d91e6ce77b59cd2b` (`CVE-2026-152923`, verified by SHA-256 and FTS5 regression probe), `transformers` to `5.27.1` (`GHSA-p9cj-vqc4-6qf6`), and `hono` to `4.13.28` (`GHSA-fchq-xxfc-3c5m`).

### December 26, 2026 SQLite maintenance

The [reviewed dedicated package source](https://github.com/edithatogo/repository-standards/tree/601961f6233182253a1e9b66308064a04c2c23a5/security/offline-ai/provision)
retains the vendor inventory and incorporates four upstream SQLite updates.
The producer builds the library offline, checks the patch and reconstructed
source by digest and records the build inputs. The signed package index and
the original SBOM remain required. The active Python and glibc packages
supersede the older local rebuilds described above.

Three independent local builds produced byte-identical library, provenance
and SBOM files. These are package checks only. The normal hosted image and
consumer gates still apply. If the image fails, keep adoption on hold.
Revert the two workflow pins, receipt check and corresponding test together
to roll back the producer. Reversion alone cannot clear the earlier failure.
