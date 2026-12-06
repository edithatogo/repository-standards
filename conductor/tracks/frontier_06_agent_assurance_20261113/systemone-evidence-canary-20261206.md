# Native run-bound synthetic System One evidence canary — 6 December 2026

Refs #192/#339/#340/#342/#345; F06/F07 qualification. #339 evidence
provenance, #340 rollback comparison, #342 atomic checkpoint transitions
are merged; receiving main f6c55a31cfdd2db34861739d6a9d510ae3832726.
#342's receiving policy run 47626163887/job 146008056367 discovered
1,786 tests, 39 existing skips, no failures; all six new methods passed.
No overlap with #343/#344/#335/#333/#323/#320 or native F03 ownership.

## Scope and permissions

The path-limited main-push/manual canary uses the existing F07
attested_evidence.authenticate_bytes boundary and exact System One
build_bundle/verify_bundle contract. One fixed fabricated d1.3-ultra
campaign; synthetic clocks, price, receipts and budget are NOT current
provider or owner evidence. Run ID, attempt and source revision generate
unique deterministic bundle bytes. The producer emits only their digest.
No source receipts or credentials are included in the signed subject
metadata or public verification report.

Three main-only jobs: prepare with contents read; attest with narrowly
scoped OIDC/attestations write, one pinned GitHub attestation action and
no checkout or arbitrary commands; verify with contents/attestations
read. No PR trigger, scheduled job, provider credential, external model
call, new persistent signer service or F03 writer. The verifier reconstructs
the fixed bytes, requires exact producer digest and uses the platform
run identity with the existing main-only, run-bound gh verifier.

Positive verification, a deliberately wrong expected run attempt
(specifically attestation_run_mismatch), and positive recheck are
required. An outage or unclassified negative is a hold. The signed
subject and certificate establish producer provenance only; this
in-run verifier does not establish that the entire run has completed,
a provider's terms, owner spend authority, latest checkpoint, billing,
admission or inference permission. No direct Liquid or gateway request.

## Validation

Hosted test-only RED at 8a99e68b946c13953da87a02100de161637abbe8:
[policy job](https://github.com/edithatogo/repository-standards/actions/runs/47626549544/job/146009205916),
1,787 discovered, one expected ModuleNotFoundError for
systemone_evidence_canary, 39 existing skips. Six behavioural methods
and one static workflow-boundary test exercise run-specific identity,
digest mismatch, exact positive/negative/positive recheck and deny
conditions. Actual native attest/verify is separate from mocked tests:
require all hosted policy/security checks, independent review, protected
merge, then actual receiving-main canary completion and independent
readback of its fixed report. No native result claimed before that.
Local container cannot resolve GitHub and no full checkout is available.

Next: independently retain/authenticate latest ledger anchors outside
the rollback domain; qualify real provider terms, rights, retention,
version, restricted credential, enforced cost ceiling, and explicit
synthetic-only trial approval. No operational or paid activation.
