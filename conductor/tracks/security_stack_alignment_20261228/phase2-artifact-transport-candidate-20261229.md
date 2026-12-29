# SEC-21 — bounded artifact transport candidate, 29 December 2026

Status: implementation candidate; hosted execution, independent review and
protected receiving are pending. SEC-21 remains unchecked in the plan.
F05 remains the owner of release trust and publication authorization.

## Observed gap and selected increment

At received SEC-20 revision
`2507ec6f847e2bcc9f5dc44159b15a47c08c90c5`,
the existing reusable supply-chain evidence workflow checks out the caller in
a separate evidence job and inventories a caller path. That does not establish
cross-job transport of built bytes. Its two SBOM-action invocations do not
derive both output formats from one retained canonical inventory. The existing
offline F05 contract and attestation verifier remain unchanged.

This candidate adds a public inert-wheel canary, not a release consumer:

- One build job produces one wheel archive containing metadata only and uploads
  the result; a separate read-only job receives the immutable artifact ID,
  provider archive digest and independently computed payload digest.
- The receiver verifies provider metadata (artifact ID, run ID, repository ID,
  provider head SHA, expiry, byte length and digest), the downloaded ZIP bytes,
  the exact expected member and the payload digest before writing the fixture.
  Archive and payload verification are distinct.
- The canary uses Syft 1.58.0, with the Linux x86-64 release archive SHA-256
  pinned to the provider's observed release asset digest. That is an integrity
  pin, not verified upstream signing provenance. One native Syft JSON scan
  is converted to SPDX and CycloneDX; the canary requires exactly the expected
  versioned fixture package in all three outputs and rehashes the received
  payload after inventory. No second build or artifact scan is introduced.
- One evidence upload contains the three reports and receipt. The receipt
  explicitly denies publication/write authorization, hosted attestation and
  any SLSA-level claim. The build artifact is a separate required transport
  object, not a redundant SBOM upload.

Only public fixture data is permitted in this workflow. The receiving job
uses read-only Actions and contents access; no OIDC, signing credential,
release, registry publication, or downstream changes are added.

## Remaining acceptance

- Establish native provider archive retrieval and digest equality, actual Syft
  cataloguing and conversion, focused regressions and full policy checks on
  the exact candidate. Review before protected reception.
- Qualify a general bounded transport contract (including build attempt,
  caller/reusable identity, multiple artifact types, private retention,
  actual consumer build-to-inventory-to-publish byte parity). Do not assume
  the one-file fixture is a production release transport.
- Replace redundant inventory invocations in the F05 reusable workflow after
  compatible consumer contracts are reviewed. Retain SEC-20's separation
  between a frozen assessment and a current exposure check.
- Reconcile the legacy SLSA template with current upstream migration guidance
  and verify actual signature bundles against independently expected signer,
  builder and trust identities. Keep ordinary PR jobs without new signing
  permissions and F05's existing live release and consumer gates held.
- Measure native time and resource use, record failures and reviewed/tested/
  received identities; close SEC-21 only for its actually received scope.

No native success, release acceptance, production replacement or SLSA level
is asserted by this candidate.
