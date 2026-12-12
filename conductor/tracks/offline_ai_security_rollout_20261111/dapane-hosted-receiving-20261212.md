# Dapane hosted receiving — 12 December 2026

Status: source packet verified locally; fresh hosted image, vulnerability and
receiving-consumer qualification remain open.

## Integration boundary

The Dapane migration requires a functioning existing security gate. Its older
scanner lineage differs from the current Aegis route. The additive
`reusable-ai-sec-dapane.yml` receives two immutable components without changing
the Aegis route:

| Component | Immutable commit |
| --- | --- |
| Maintained image producer | `bd1f5ef0168cb303d0ebaa2f1aeedad05a94bf0d` |
| Dapane consumer policy with one reviewed synthetic fixture | `d71c7e8614a6e570b4970600a8a65307958d4d9b` |

The policy successor changes only `privacy/reviewed-findings.json` relative to
`b1c786f00d92f37b666036dc003717995d659e7b`. Its original 160 entries are preserved,
the new exact synthetic identity is documented in the
[privacy receiving note](../privacy_secrets_rollout_20261110/dapane-mchs-receiving-20261212.md),
and its 125,148-byte registry remains below that lineage's 128 KiB cap.

The new route is limited to `edithatogo/dapane` with `github_hosted` and
`verify_scanner_model` both true. It retains the check IDs
`offline-ai-security / offline-security`, target/base validation, full-history
and changed-range Gitleaks, hosted SAST, scanner model qualification, and the
existing `enforce_ai: false` consumer profile. Scanner execution remains
network-denied, read-only, unprivileged and capability-dropped.

Every run rebuilds the producer and requires all eight image controls. An
all-layer SBOM and vulnerability report are checked against the actual installed
CPython/glibc bytes before the consumer scan. Unknown and ignored findings fail.
The new central `dapane-image-controls` job performs the same fresh image and
byte-bound review before a consumer receives the new pin. See
[the route contract](../../../security/offline-ai/provision/DAPANE_HOSTED.md).

## Evidence and its limits

Eleven behavioral tests and 18 vendor-preparation tests passed. Actionlint and
embedded Bash validation passed. The complete central suite ran 2,290 tests:
2,235 passed, 52 existing capability skips, two failures and one error. The
remaining three unchanged Unix-socket cases fail on local platform `EPERM` at
socket creation; they are left unchanged for fresh hosted execution.

A real Gitleaks 8.30.1 replay found 36 reviewed matches and zero blockers in full
history and one reviewed match with zero blockers in the migration range. This
host replay does not replace the isolated image qualification.

The earlier producer artifact from
[run 48895117787](https://github.com/edithatogo/repository-standards/actions/runs/48895117787)
passed eight image controls but recorded three vulnerability matches with
`review_pending`. It is historical evidence, not fresh vulnerability acceptance.
The [source verification receipt](evidence/dapane-hosted-source-20261212.json)
retains exact hashes, commands and those limits.

## Required receiving sequence

1. Publish source commit S containing this complete packet.
2. Publish child P changing only the existing reusable pipeline's checkout SHA
   to S. The existing policy selector must accept that exact source identity.
3. Receive passing central policy, privacy and fresh `dapane-image-controls`
   jobs, including live byte-bound vulnerability review.
4. Pin Dapane's dependency PR 140 and migration PR 141 to the immutable new
   reusable workflow and privacy action, retaining their required check names.
5. Verify actual receiving heads and integrated main before migration cutover.

This work does not close unrelated estate, production boundary, runner
registration or application enforcement tracks. Revert the consumer pins to
roll back; do not relax checks to admit a failed receiving run.
