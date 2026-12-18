# Assurance scorecards and attestations

## Security Insights

Maintained public published/high-risk repositories should carry a validated
`security-insights.yml`. It is a machine-readable snapshot, not proof that all
claims are current; consumers must bind it to the commit or release that ships
it. Repository-specific facts override inherited defaults.

## SLSA

Published artifacts should carry verifiable provenance. SLSA verification is a
release-consumption gate: it checks the artifact, provenance statement, source
URI, source commit SHA and trusted builder identity. It complements, but is
stronger than, a Scorecard provenance check.

### F05 release supply-chain contract wiring

The F05 release supply-chain contract (`schemas/release-supply-chain-v1.schema.json`,
documented in `docs/release-supply-chain-standard.md`) binds source identity,
immutable toolchain references, artifact SHA-256 digests, resolved SBOM
inventories, fresh Grype dependency audits, provenance envelopes,
reproducibility accounting, publication separation, pinned action monitoring,
and rollback instructions. Two reusable workflows enforce distinct stages of
this contract without merging verification with publication:

- **Producer contract check and attestation generation
  (`.github/workflows/supply-chain-evidence.yml`)**:
  - A dedicated read-only `verify-contract` job (`permissions: { contents: read }`)
    gates the `evidence` job (`needs: verify-contract`). When a caller supplies
    `contract-path` and its expected 64-hex `contract-sha256`, the workflow
    pins the central standards checkout to the caller's immutable
    `job.workflow_sha`, rejects `pull_request_target` and path traversal, and
    runs `scripts/release_supply_chain.py verify` fail-closed in offline mode
    (never passing `--hosted-attestation-verified`).
  - Any digest mismatch, schema failure, mutable toolchain reference, blocked
    Grype audit, unpinned action, untrusted PR publication attempt, or forged
    offline SLSA-level claim (`slsa_level_claim != "none"` or
    `verification.status == "pass"` without hosted verification) fails closed
    before the `evidence` job can mint build provenance.
  - The `evidence` job holds only `contents: read`, `id-token: write`, and
    `attestations: write` to generate SPDX and CycloneDX SBOMs, checksums, and
    build provenance via `actions/attest-build-provenance`. It never publishes
    releases or authorizes downstream writes.
- **Consumer verification gate (`managed-files/templates/slsa-verification.yml`)**:
  - Runs strictly read-only (`permissions: { contents: read }`) and separate
    from build or publication workflows, passing every caller input through
    environment variables rather than shell template interpolation.
  - Fails closed before invoking `slsa-verifier` if the downloaded artifact
    SHA-256 does not match `artifact-sha256`, if `source-sha`, `source-uri`, or
    `builder-id` is malformed or mismatched against the signed DSSE/Sigstore
    provenance envelope, if signatures are missing, or if an optional F05 v1
    `contract-path` diverges on digests, trust state, or publication separation.
  - Executes pinned `slsa-verifier verify-artifact` against the artifact,
    provenance envelope, `source-uri`, `builder-id`, and optional `source-tag`
    to perform live cryptographic provenance verification.

### Claim boundaries

Do not conflate the three independent assurance stages:

1. **Offline contract verification** (`scripts/release_supply_chain.py verify`
   in `verify-contract`, reporting `mode: offline_contract_only`,
   `status: held`, `hosted_attestation_verified: false`,
   `publish_authorized: false`, `write_authorized: false`) establishes only
   structural, digest, and policy consistency. It does **not** prove live
   Sigstore/OIDC cryptographic attestation, any SLSA build level, or release
   publication authority.
2. **Hosted attestation generation** (`.github/workflows/supply-chain-evidence.yml`
   `evidence` job) generates SBOMs and build provenance on a hosted runner, but
   generation alone is **not** consumer release acceptance.
3. **Consumer release acceptance** requires independent live cryptographic
   verification (`slsa-verifier` / `gh attestation verify` against the
   published release artifact) plus hosted immutable release-SBOM rescanning
   (`grype-release-rescan.yml`); those hosted release gates remain explicitly
   open until observed on hosted runners.

## OpenSSF Best Practices Badge

Pilot only on mature public canonical repositories. The badge is partly
self-attested and must not be copied into READMEs before the project has
completed the questionnaire with evidence. It is not required for every
single-developer repository.

## Criticality Score

Use OpenSSF Criticality Score as an internal prioritisation input, never as a
quality or security grade. It can raise the review tier for repositories with
high external influence, but it cannot lower controls for a low-scoring private
repository. Running the upstream collector may require GCP/BigQuery access;
that credential boundary remains explicit.

## Non-goals

CLOMonitor, Allstar and Minder are not added as concurrent estate writers at
this stage. They may be evaluated after the GitHub App and managed-remediation
canaries are operational, with one authoritative policy writer retained.
