# SEC-21 — bounded artifact transport candidate, 29 December 2026

Status: implementation candidate; native public-fixture archive transport and
SBOM package-identity parity passed. Independent source review and protected
receiving remain pending. SEC-21 remains unchecked in the plan.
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

- Native provider archive retrieval, digest equality, Syft cataloguing and
  conversion, and nine focused transport regressions passed on the candidate
  identified below. Full receiving checks and independent source review remain
  separate.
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

No release acceptance, production replacement or SLSA level is asserted by
this candidate.

## Native qualification — 29 December 2026

Initial run [52463107713](https://github.com/edithatogo/repository-standards/actions/runs/52463107713)
at `bc958de7ebb62b413b6bfd81017863ffa289c259` passed the build,
nine transport tests, exact provider archive verification and Syft execution.
The inventory-parity gate failed because at least one inventory had no
versioned package identities. No success was recorded for that run.
Its 469-byte build archive (ID 18120870458, SHA-256
`f0f154ff130730747271b3efa3198cff82f09ffac18098b3a37953e2bec0fcb3`)
was downloaded and independently rehashed.

The correction at `218520801c665300ab9490aedc438fb9e6fb7ae9` derives
the inventory input from only the three expected, bounded metadata members
of the digest-verified wheel, without installation or rebuilding. Syft's
Python installed-package cataloger discovers the internal dist-info metadata
paths; no package identity is synthesized in an SBOM. Cataloguing and
conversion execute inside a Linux network namespace as the runner user.
The public evidence upload retains diagnostics even if parity fails.

Successful [run 52463682242, attempt 1](https://github.com/edithatogo/repository-standards/actions/runs/52463682242):

- Candidate head: `218520801c665300ab9490aedc438fb9e6fb7ae9`.
- Tested PR merge: `c00dc6935ad223e92f5c2113aee07fdffa3a39ac`.
- Head and tested merge tree: `468053db372dc48bf79dec05f86d7736f8bf757c`.
- Both native jobs passed, including all nine transport contract tests.
  Observed build job duration 5 seconds, verification job 19 seconds;
  workflow run-start to final update 29 seconds. These are hosted fixture
  timings, not general release or resource-envelope qualification.
- Both artifacts were downloaded independently and their lengths and
  SHA-256 digests matched GitHub metadata:
  - Build ID 18120646508, 469 bytes,
    `e2db49ebcb07d14f06e8b0b75073cf45d61580b070471461caf2a31d376c13ca`.
  - Evidence ID 18119778425, 6956 bytes,
    `d96cf3e629d1bcbefa756459dedd2533e8677badeef74f1679098cddc37326e1`.
- Wheel bytes 717; SHA-256
  `e23c1cfbd1e18781f9fc4e3e45e20ea692fba60749b7c5a535a8a991e31af713`.
  All three member hashes match the retained wheel-members manifest.
- Syft native version 1.58.0, Linux amd64, binary SHA-256
  `13015b73402eaea5fb8eb3d681b8f7e687a1eb430d9a29e98cdb53c5d47affbc`
  as recorded by the hosted runner. The binary itself was not independently
  downloaded in this review.
- Recomputed all three raw report digests against the transport receipt:
  - Syft JSON: `3b80d5f0f210da2467bd588725bb97c7fc7b8ba1d0c704bc4aa9e89160c95365`.
  - SPDX 2.3 JSON: `87fe3703ac67a73b4065c78bc5952ca38872b8b0bd78c1215944ee2c94d643bc`.
  - CycloneDX 1.7 JSON: `e7b1d98300e52e13d6585c81926bb076cf1dce87528717f3a41523fd952625f1`.
- Independently inspected the raw documents: each contains exactly one
  PURL-identified package, sec21-canary, version 0.1.0,
  `pkg:pypi/sec21-canary@0.1.0`. This qualifies resolved package identity
  parity only, not lossless conversion of all SBOM metadata, reproducible
  report bytes across runs, or inventory completeness for arbitrary artifacts.
- Receipt records transport_verified and format_parity_verified.
  Hosted attestation, publication and write authorization are false;
  SLSA level claim remains none.

The native fixture milestone is qualified on the identified tested tree.
Production transport integration, independent source review, hosted signature
and trust qualification, legacy SLSA migration and protected receiving remain
open. This evidence-only record does not close SEC-21 or F05.

## Reusable workflow integration candidate

The next increment integrates the qualified route into the existing F05
`supply-chain-evidence.yml` rather than retaining a second implementation.
Its initial supported profile is a single wheel's metadata; the caller passes
an immutable same-run build artifact ID, provider archive digest and independently
computed wheel digest. Attempt-specific name, exact source and repository
metadata, archive and payload size bounds and byte identity are checked.
The optional offline F05 contract stays held and its declared artifact name,
SHA-256 and size must match. The canary now invokes the actual reusable
workflow. Raw SBOM retention is explicitly opt-in; no signing credentials,
attestation minting or release authority are introduced. Existing pinned
consumer workflows are unchanged; the observed glkvm-8021x caller supplies a
Rust source directory and must qualify its build profile separately.

The pre-fix regression run on `9425ff022e54860eca1dc0e0d2ebaf6473ce4517`
([policy run 52465875440](https://github.com/edithatogo/repository-standards/actions/runs/52465875440))
failed the four new transport-interface cases (old verifier did not accept
filename/attempt) and three existing concurrency policy tests. The candidate
adds the missing canary concurrency declaration and the required transport
contract. Native reusable-workflow execution, full policy, independent review
and receiving are pending. SEC-21 remains open.

## Native reusable-workflow qualification and receiving boundary

The original canary now calls the F05 reusable workflow, not a parallel
implementation. Run
[52466791744](https://github.com/edithatogo/repository-standards/actions/runs/52466791744)
on `cea214a671003c81771eb90834ba721820e13edf` passed all three jobs.
Its downloaded build/evidence archives and three report digests were checked.
The subsequent full gate rejected the stale assurance-registry assertion
requiring the former attestation-minting step. CodeQL also reported one high
alert. These are retained failures, not acceptance evidence.

The correction at `1e96b1d6d0f2150de9176551162d995c5e9f4614` reconciles the registry with the held signing
state, places the received payload and scan metadata at fixed local paths
while preserving original archive-member hashes, and binds the optional
contract's expected name/digest/size inside the already validated offline
contract step. The regression tests cover the subject mismatch and held
authorization. The initial supported profile remains same-repository,
same-run, same-attempt single-wheel transport and wheel metadata inventory;
no existing consumer pins or legacy SLSA template were changed.

The corrected native run
[52467549647, attempt 1](https://github.com/edithatogo/repository-standards/actions/runs/52467549647)
passed all three jobs (build 6 s, contract/identity guard 5 s, inventory
receiver 17 s). No optional contract was supplied in this native fixture;
the offline contract tests are distinct evidence.

- Tested PR merge and exact central checkout:
  `7616cd9f53d1f35204bd16c830bdb31fa3a1b455`.
- Candidate and tested merge tree:
  `0e37e1c3f3399eee7a89ee5bb4589b07acf4ed42`.
- Downloaded build archive ID 18122356489, 469 bytes, SHA-256
  `57a03efa1a8cff5a98b1a65280e2d7016b6bbb0a423dd4a784b5cd725181a16c`.
- Downloaded inventory evidence ID 18122052431, 6500 bytes, SHA-256
  `ce51f2c6036daea92ea25e09443d3caa1cd355d022ca583d597ff72f452eec5a`.
- Both provider archive digests and lengths independently recomputed.
  Original wheel: 717 bytes, SHA-256
  `e23c1cfbd1e18781f9fc4e3e45e20ea692fba60749b7c5a535a8a991e31af713`.
  The three original metadata member hashes and each report hash match the
  retained receipt. Raw Syft, SPDX 2.3 and CycloneDX 1.7 documents each
  contain one identical PURL, `pkg:pypi/sec21-canary@0.1.0`.
- The receipt records `transport_verified`, `format_parity_verified`,
  no hosted attestation, no publication/write authority and no SLSA claim.

Native fixture integration passes at that source revision. The CodeQL
aggregate [check 162311339506](https://github.com/edithatogo/repository-standards/runs/162311339506)
still reported a new high alert at the last observation. The available
connection did not expose the annotation, so neither its exact cause nor
resolution is claimed. Full policy and other checks were still running
at that observation. Independent source review and protected receiving
remain open. Do not merge or close SEC-21 on the native result alone.
