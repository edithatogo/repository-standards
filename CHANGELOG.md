# Changelog

All notable changes to the repository standards control plane are documented here.

The [release and source-delivery notes](docs/release-notes.md) explain both
existing privacy-scanner component tags, their immutable targets and upgrade
impact. Tag notes were prepared retrospectively on 16 December 2026; no new
release or tag is declared here. Older dated entries remain historical
development summaries.

## Current changes — 2026-12-16

- Require a supplied GitHub App RSA key to have at least 2,048 actual modulus
  bits and emit RS256-compatible signatures. Weak, malformed or incompatible
  keys fail before an API request with the existing fixed diagnostic.
- Compare Conductor checkout and committed blob content with SHA-256, including
  symlink targets. Both conflict assemblers require exact native blob readback
  before accepting a replacement. Retain bounded reads and the source database's
  existing trust requirements. See [cryptographic controls](docs/cryptographic-controls.md).
- Add pinned, read-only Python and shell warning checks, and correct all observed
  default Ruff findings without suppressions. Preserve the native security
  observation and pagination changes received in PR #517.
- Add complete supported-interface references, readable component delivery
  notes and a reviewed OpenSSF follow-up application. Actual hosted badge state
  remains a separate external observation.

## Received source — 2026-12-16

Source checkpoint: `ece689c342512afd7ab6bb92de06a99a2c073f65`.

- Repair privacy-scanner pin provenance using a received commit with an
  identical reviewed scanner closure. Preserve scanner policy and qualification
  history. See [PR #512](https://github.com/edithatogo/repository-standards/pull/512).
- Repair locked npm/Renovate dependency graphs, preserve reviewed npm source
  and tar stream contracts, and retain original-identity advisory monitoring
  for the private backport. Reinstall frozen tooling with the documented Node
  26.15.0/npm and Node 24.24.0/Renovate routes. See
  [PR #516](https://github.com/edithatogo/repository-standards/pull/516) and
  [upgrade consequences](docs/release-notes.md#security-and-dependency-changes).
- Check Conductor candidate freshness, reconcile receiving evidence and connect
  issue claims to native cycles. Existing source/ownership checks and disabled
  execution/closure defaults remain applicable. See
  [lifecycle upgrade notes](docs/release-notes.md#conductor-and-lifecycle-changes).
- Document the received metadata-audit, DLP key-boundary, publication-packaging
  and policy-source corrections with their original review and commit links.
  See [own-source security notes](docs/release-notes.md#own-source-security-corrections-in-received-history).

## Component tags documented retrospectively — 2026-12-16

- [`privacy-secrets/v2026.12.12-py3152`](docs/release-notes.md#privacy-secretsv20261212-py3152):
  Python 3.15.2 scanner environment, exact reviewed privacy-finding records and
  merge-history coverage. Rebuild the isolated environment; Action defaults
  remain `auto` and `repository`.
- [`privacy-secrets/v2026.11.16-py3151`](docs/release-notes.md#privacy-secretsv20261116-py3151):
  Python 3.15.1 checksum-locked source-control scanner with retained upstream
  Presidio notices. Use its exact target when reproducing that component.

## Unreleased — 2026-12-12

- Bind receipt-fuzz builder pulls and image observations to the canonical
  digest-pinned Dockerfile. Reject unsupported parser forms and mismatched
  observed references; preserve historical mismatched receipts.
- Add a source-linked Best Practices application with owner attestations,
  classified public response evidence and explicit unknown answers. Record the
  actual in-progress hosted enrolment separately from any passing-badge claim.
- Reconcile F07 coverage and recovery observations with actual retained
  artifacts. Complete history, durable deployment and measured operational
  benefit remain open.
- Index documented interfaces and build routes, retaining draft adapter,
  image vulnerability and deployment boundaries.

## 2026-11-15

- Qualify the isolated privacy and secret scanner on Python 3.15.2.

## [2026.08.03] - 2026-08-03

### Added

- Executable archetype-aware conformance scanning and nested issue reconciliation.
- Renovate, Codecov, Scorecard, CodeQL, SBOM/provenance, SLSA verification, and `zizmor` controls.
- Advisory OpenSSF Criticality Score workflow with retained evidence artifacts.
- Solo-maintainer protections with zero mandatory human approvals.
- Apache-2.0 licensing and citation metadata.

## 2026-10-29

- Add the scientific/native ownership and qualification profile, read-only
  candidate/resource validators, and linked ecosystem delivery planning.
- Move policy workflows and reusable Python defaults to Python 3.15.1.
