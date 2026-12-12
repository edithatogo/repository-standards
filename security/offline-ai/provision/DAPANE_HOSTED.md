# Dapane hosted scanner receiving route

`.github/workflows/reusable-ai-sec-dapane.yml` receives two separate immutable
components. Its supported caller is `edithatogo/dapane` with
`github_hosted: true` and `verify_scanner_model: true`. It rejects model opt-out,
other repositories, fork pull requests and unsupported events before preparation.
The existing self-hosted and Aegis archive workflow remains separate.

| Component | Immutable source | Purpose |
| --- | --- | --- |
| Image producer | `bd1f5ef0168cb303d0ebaa2f1aeedad05a94bf0d` | Rebuild the reviewed Go binary, patched Wolfi runtime, complete Python/npm closure and model inventory; execute all eight isolated image controls; collect all-layer SBOM/vulnerability evidence; verify installed backport bytes. |
| Dapane consumer policy | `d71c7e8614a6e570b4970600a8a65307958d4d9b` | Preserve the consumer's full-history Gitleaks, tracked-source SAST, positive/negative fixtures, Python/Node policy suites, mandatory real-model qualification and mock red-team checks. |
| Consumer source | Exact event head SHA | Scan the PR head, push commit or manually selected commit with the full Git history and immutable base identity. |

The Dapane and current Aegis policies are separate Git lineages. Moving Dapane
to the Aegis-only `qualify_archive` route would neither support the existing
inputs nor preserve its consumer policy. The received image producer is also
separate from the consumer policy: its `run.sh` does not implement Dapane's
`VERIFY_SCANNER_MODEL` branch. The workflow therefore exports and executes
Dapane's existing policy, while rebuilding its execution image from the repaired
producer. The consumer policy is never modified in the checkout or generated
from caller-controlled files.

The consumer-policy source is a direct child of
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

## Required execution and acceptance

1. Publish the central work package with its immutable source selection intact.
   The `Offline image qualification` workflow triggers for the new Dapane route
   and its tests. Its additive `dapane-image-controls` job checks out the fixed
   producer, rebuilds in reviewed mode and executes the eight controls. The
   existing image job remains required under its existing policy.
2. Receive the new job's `dapane-image-evidence-RUN-ATTEMPT` artifact. Verify the
   workflow head and producer SHA separately. Require `qualification.json`
   with all eight named stages passed, the reviewed-build execution flag, the
   exact-image SBOM and all-layer vulnerability receipt, and
   `wolfi-image-disposition.json` with status `passed`. Unreviewed or ignored
   findings fail. CPython/glibc findings may only be accepted after installed
   bytes match the immutable backport catalogs; there is no blanket allowlist.
3. Pin each Dapane caller to the published immutable central commit and the
   new workflow filename, retaining `enforce_ai: false`,
   `verify_scanner_model: true` and `github_hosted: true` for the existing Dapane
   profile. Keep the caller job ID `offline-ai-security` and callee job ID
   `offline-security` so the required check name remains stable.
4. Require an actual fresh Dapane hosted run on each receiving PR head and the
   eventual integrated main commit. It repeats the image build, all eight
   controls and live vulnerability review before executing Dapane's unchanged
   target scan. Its `dapane-hosted-receipt.json` binds both policy commits,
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
