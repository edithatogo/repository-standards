# Independently provisioned retained recovery package verifier — 6 December 2026

Refs #192, #24, #311, #321, #322 and F03/F04/F05/F07. Reuse the existing
private installation format and merge_conflict_launch.verify_installation.
No new package format, writer, control plane, execution path or model
admission. This increment is synthetic and read-only. No separate recovery
host has been selected or provisioned; no release or archive is published.

## Trust boundary

A future recovery host must provision a separately pinned adapter, launcher,
interpreter, dependency closure and independently authenticated catalogue
outside the failing primary path, before importing this module. The caller
must obtain expected catalogue, policy and runtime-contract digests from its
own trust root, not the candidate or failed primary. The catalogue binds
distinct current and previous source revisions/trees, manifest and original
qualification receipt digests, explicit qualification state and validity
expiry. Verify canonical bounded catalogue bytes, reject duplicate keys,
wrong policy/runtime context, expired or revoked slots, stale or future health
observations and incorrect current-revision evidence. A confirmed failure
within ten minutes is the provisional fixture trigger. Healthy, queued,
disabled, revoked, stale heartbeat, unknown and provider-unavailable all
produce no selection; stale-heartbeat handling requires a separately
qualified watchdog grace policy. Ten minutes is a test contract, not an
operational SLA.

Require the selected verifier's on-disk byte identity to match its pin
and the bootstrap to be outside the inspected package. This is drift
detection, not authentication of already executing Python. The existing
launcher checks exact private installation inventory, manifest, regular files,
stable reads, modes, Git blob/SHA-256 records and the package's runtime
declarations. The retained package's original installed-form canary receipt
must match the selected manifest, source revision, declared runtime binary
identities, installer and payload source digests, all 24 current mandatory
checks, and expected installed invocation counts. A self-computed digest
is not independent trust and a passing local canary is not proof of remote
authority. No payload is executed, returned or imported; the failing primary
installation need not exist. All authority, runtime and authentication flags
remain false. The invented qualification labels in the tests are fixture
inputs, not authenticated real receipts.

## Acceptance

Test-only head 4bdfec62b38e65f021ff47b1f112d423df06671a reproduced the
missing recovery module on [hosted RED](https://github.com/edithatogo/repository-standards/actions/runs/47596042680).
The adapter exercises actual private installation verification over invented
nonexecutable payload bytes, with negative controls for corruption, symlinks,
inventory, pin, source tree, qualification receipt, failed or missing required
checks, eligibility and freshness. Fresh full policy and independent review
required. Subsequent work: independently authenticate pinned catalogue and
actual qualification receipt, retain an immutable previously qualified
installation with its runtime closure outside the primary failure domain,
select a recovery host with owner approval, qualify independent native
watchdog observation and fault injection. Never bypass #24 transaction,
F01/F02 credential, F06 admission or required-check gates. No production
enablement, permissions change, unattended writer or release.

## Native retained-installation fixture and base reconciliation

The test suite additionally invokes the existing installed-form native
synthetic Git canary at the exact checked-out commit, verifies source
binding, creates a second private retained installation from the same
trusted source/runtime, and compares its installation manifest digest
against the actual canary receipt. The recovery adapter must select those
verified bytes on the synthetic confirmed-failure event without executing
the retained installation or requiring the failing primary. All fixture
repositories and installations are temporary; this is not a deployed
fallback or a production qualification. Refreshed on #324 receiving main
6105b20b1a7e22e33f8167cd0d354bc58257ebec, with no overlapping paths.
