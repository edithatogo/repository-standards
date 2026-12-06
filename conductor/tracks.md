# Tracks

## Frontier control-plane programme (13 November 2026)

[Programme roadmap](frontier-roadmap-20261113.md). F01, F02, F03, F04, F06 and F07 have received source increments; F02 and F05
retain open track-specific canaries. See the [Post-integration reconciliation (30 November 2026)](merge-reconciliation-20261130.md) for current evidence. Merged source changes are not completed estate
deployments. See the [2026-11-14 reconciliation](merge-reconciliation-20261114.md)
for exact-head evidence, superseded PRs and open gates.

- [~] **P0 Fresh inventory and evidence-grade conformance** — [Track](tracks/frontier_01_evidence_inventory_20261113/index.md).
- [~] **P0 Risk-tiered enforcement and privacy rollout** — [Track](tracks/frontier_02_enforcement_20261113/index.md); depends on `frontier_01_evidence_inventory_20261113`, `privacy_secrets_rollout_20261110`.
- [~] **P0 Bounded GitHub App remediation control plane** — [Track](tracks/frontier_03_managed_remediation_20261113/index.md); depends on `frontier_01_evidence_inventory_20261113`, `frontier_02_enforcement_20261113`.
- [~] **P1 Archetype-based verification and scientific reproducibility** — [Track](tracks/frontier_04_verification_harness_20261113/index.md); depends on `frontier_01_evidence_inventory_20261113`, `bounded_execution_merkle_lineage_20261110`.
- [ ] **P1 Reproducible release and supply-chain evidence** — [Track](tracks/frontier_05_release_supplychain_20261113/index.md); depends on `frontier_03_managed_remediation_20261113`, `frontier_04_verification_harness_20261113`.
- [~] **P1 Agent harness, context and change safety** — [Track](tracks/frontier_06_agent_assurance_20261113/index.md); depends on `frontier_03_managed_remediation_20261113`, `frontier_04_verification_harness_20261113`.
- [~] **P1 Continuous assurance scorecard and frontier certification** — [Track](tracks/frontier_07_observability_certification_20261113/index.md); depends on `frontier_01_evidence_inventory_20261113`, `frontier_02_enforcement_20261113`, `frontier_03_managed_remediation_20261113`, `frontier_04_verification_harness_20261113`, `frontier_05_release_supplychain_20261113`, `frontier_06_agent_assurance_20261113`.

### Receiving checkpoint — 6 December 2026

The protected main revision `89cb8e7e00fafede9ef55008a2bca8dcfa6f874b`
contained the corrected [#323 local operator view](tracks/frontier_03_managed_remediation_20261113/local-reconciler-reception-20261206.md)
and the [#349 actual read-only issue inventory canary](tracks/frontier_06_agent_assurance_20261113/systemone-issue-inventory-20261206.md).
At this observation there were zero open PRs and 58 open issues. This is
not completion of the estate programme. Keep the track statuses and their
existing acceptance dependencies open. Current ordered outstanding gates:

| Owner | Remaining acceptance | Existing issue |
| --- | --- | --- |
| F01/F02 | Authorized private/estate inventory; risk and provider permission/protection canaries; immutable lifecycle identity and approval binding | #24, #16, #17, #22 |
| F03/F04 | Isolated consumer verification and lockfile regeneration; durable pre-dispatch reservation; scoped writer and rollback | #192, #24 |
| F01/F03/F06 | Independent duplicate retrieval adjudication, privacy-cleared issue projection, preflight integration and auditable disposition | #76, #192 |
| F06 | Exact d1.3-ultra provider/version, rights/retention, restricted credentials, enforceable spend, actual capability trial and paired evaluation | #192 |
| F07/F03 | Independent protected anchor/storage, authenticated operational evidence and longitudinal outcome measurement | #69, #192 |
| F03/F06/F07 | Admitted shadow routing, reversible action qualification, then opt-in consumer deployment | #192, #283 |

Source-complete, hosted-test-passed, actual canary, and operational authority
are distinct states. The native issue canary establishes only its declared
public read-only scope. No whole-issue closure, model admission, production
executor or writer activation is claimed. The 30 November checkpoint above
remains historical evidence.

## Existing tracks (retained)

- [~] **Scientific ecosystem alignment: ownership, dependencies and build qualification**
  [Track](tracks/scientific_ecosystem_alignment_20261029/index.md)

- [~] **Innovation/native ownership, Polars and application capability promotion**
  [Track](tracks/innovation_native_boundaries_20261107/index.md)
  Central policy/tests recorded; consumer runtime migrations and acceptance remain open.

- [~] **Bounded process-group execution, two-tier Merkle lineage and metamorphic property gates**
  [Track](tracks/bounded_execution_merkle_lineage_20261110/index.md)
  Estate-wide standard for PGID-scoped macOS RSS guards, non-circular two-tier Merkle provenance manifests and deterministic metamorphic property suites (`tobac` F00/H2 co-design).

- [~] **Privacy and secret scanning across owned repositories**
  [Track](tracks/privacy_secrets_rollout_20261110/index.md)
  Shared pinned Presidio/Gitleaks tooling; inventory complete, implementation in
  progress, consumer deployment and execution pending. Public evidence is aggregate-only.

## Public fuzz and property rollout (20 November 2026)

- [~] **Bounded consumer campaigns and revision-bound execution receipts**
  [Track](tracks/fuzz_property_rollout_20261120/spec.md) ·
  [Execution ledger](tracks/fuzz_property_rollout_20261120/ledger.md).
  Public source candidates and targeted receipts are recorded separately from
  full repository gates, integration and release/scientific acceptance.

## Community and repository bootstrap (15 November 2026)

- [~] **Inherited community guidance, bounded validation and starter setup**
  [Track](tracks/community_bootstrap_20261115/index.md).
  Source prepared across central standards, public defaults and seven starters;
  final qualification and integration remain in progress. Whole-estate rollout
  and existing F01/F03 gates are separate.

## Offline security and dependency scanners

- [~] **Offline AI security** — [Track](tracks/offline_ai_security_rollout_20261111/index.md); central source and bounded image execution received, vulnerability disposition and runner/consumer qualification open.
- [~] **OpenGrep SAST** — [Track](tracks/opengrep_sast_20261120/index.md); pinned supplement received and benign target controls passed; consumer rollout and parser/coverage qualification remain open.
- [~] **Grype** — [Track](tracks/grype_rollout_20261120/index.md); source/receipts received, consumer release qualification separate.
