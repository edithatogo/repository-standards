# Frontier control-plane programme — 13 November 2026

## Decision and scope
Objective: turn `edithatogo/repository-standards` from an advanced policy catalogue into a demonstrably enforced, evidence-backed, continuously improving control plane for a one-maintainer GitHub estate. The programme was planned at inception; substantial source increments and bounded canaries are now integrated. See the [current execution reconciliation](estate-autonomous-engineering-20261129.md#10-current-source-and-execution-reconciliation--29-november-2026) for verified scope and remaining gates. Estate-wide operational acceptance remains open. This roadmap does not assert that branch protection can be administered via the current integration, that queued jobs passed, or that a generated SBOM implies verified provenance.

## Evidence baseline and limitations
- Historical committed audit (2026-07-31): 163 measured in its narrower scope, with 156 ruleset/protection gaps, 138 pinning gaps and 84 missing verification receipts; stale and not comparable directly to later totals.
- Privacy checkpoint (2026-11-10): 303 inventoried, 277 active, 26 archived; 41 installed default-branch workflows, 234 open installation PRs, 2 PR-creation blockers and 68 successful new privacy jobs. This is not proof of complete execution.
- Managed remediation is plan-only: its workflow intentionally refuses write mode.
- GitHub App administration/branch-protection reads may be forbidden; represent as unknown until checked through an authorised route.
- Existing scientific/native, privacy and bounded-execution tracks remain authoritative; do not overwrite or falsely close them.

## Delivery order and dependencies
| Phase | Track | Priority | Depends on | Exit evidence |
| --- | --- | --- | --- | --- |
| F01_evidence_inventory_20261113 | [Fresh inventory and evidence-grade conformance](tracks/frontier_01_evidence_inventory_20261113/index.md) | P0 | none | exact-commit receipt, canary evidence, reviewed findings |
| F02_enforcement_20261113 | [Risk-tiered enforcement and privacy rollout](tracks/frontier_02_enforcement_20261113/index.md) | P0 | frontier_01_evidence_inventory_20261113, privacy_secrets_rollout_20261110 | exact-commit receipt, canary evidence, reviewed findings |
| F03_managed_remediation_20261113 | [Bounded GitHub App remediation control plane](tracks/frontier_03_managed_remediation_20261113/index.md) | P0 | frontier_01_evidence_inventory_20261113, frontier_02_enforcement_20261113 | exact-commit receipt, canary evidence, reviewed findings |
| F04_verification_harness_20261113 | [Archetype-based verification and scientific reproducibility](tracks/frontier_04_verification_harness_20261113/index.md) | P1 | frontier_01_evidence_inventory_20261113, bounded_execution_merkle_lineage_20261110 | exact-commit receipt, canary evidence, reviewed findings |
| F05_release_supplychain_20261113 | [Reproducible release and supply-chain evidence](tracks/frontier_05_release_supplychain_20261113/index.md) | P1 | frontier_03_managed_remediation_20261113, frontier_04_verification_harness_20261113 | exact-commit receipt, canary evidence, reviewed findings |
| F06_agent_assurance_20261113 | [Agent harness, context and change safety](tracks/frontier_06_agent_assurance_20261113/index.md) | P1 | frontier_03_managed_remediation_20261113, frontier_04_verification_harness_20261113 | exact-commit receipt, canary evidence, reviewed findings |
| F07_observability_certification_20261113 | [Continuous assurance scorecard and frontier certification](tracks/frontier_07_observability_certification_20261113/index.md) | P1 | frontier_01_evidence_inventory_20261113, frontier_02_enforcement_20261113, frontier_03_managed_remediation_20261113, frontier_04_verification_harness_20261113, frontier_05_release_supplychain_20261113, frontier_06_agent_assurance_20261113 | exact-commit receipt, canary evidence, reviewed findings |

Parallelism: initiate F01 and existing privacy rollout immediately; advance F02 once scope is verified. F03 can be developed behind fail-closed switches, but never enabled before ruleset canaries. F04 can prototype alongside F02/F03. F05/F06 follow their prerequisites; F07 is the independent assurance sign-off. Roll out with small per-archetype canary cohorts before broad installation.

## MoSCoW
**Must**: inventory/freshness; explicit unknown; non-bypassable CI; no human-review requirement; privacy and secrets execution; bounded PR remediation; immutable action pins; evidence to exact commit; verified rollback and adverse canaries; privacy-safe public aggregates.
**Should**: profile-specific property/metamorphic tests, mutation/fuzzing budgets, SLSA-style verifier, risk-weighted assurance metrics, AI-agent injection evaluation, evidence time series.
**Could**: OPA policy bundles, reproducible-build comparisons, CHAOSS metrics, independent external assessment.
**Won't (this programme)**: force-push or mass rewrite; auto-archive; silently weaken protections; auto-publish scientific outputs; paywalled tools as mandatory standards; unnecessary multi-person approval for a solo maintainer.

## Non-negotiable contracts
1. **Evidence truthfulness**: configured != run != passed != enforced; unknown/blocked != pass. Every statement carries scope, source SHA, observed time and run/result where available.
2. **Change safety**: canary -> typed impact/diff -> PR -> exact-head required checks -> low-risk automerge; idempotent, revertible, least privilege, no direct branch writes.
3. **Test assurance**: failing fixture first, positive and negative controls, property tests as relevant, security/policy review, repeatable exact-commit verification.
4. **Scientific correctness**: numeric and empirical validity remain consumer-owned; central gates test reproducibility/invariants but cannot establish domain truth.
5. **Privacy/security**: redact private identities and matches in public evidence; preserve existing repository protections; hold on executed scanner failures.
6. **Single-maintainer efficiency**: prefer existing tools and language-native ecosystems; specify CI cost/runtime ceilings and exception expiry; zero mandatory second-person approval.

## Definition of frontier / no-go criteria
Required: (a) dated near-complete classified inventory with exceptions rather than missing identities, (b) executable enforceable policy on each supported canary and justified live rollout, (c) successful required exact-commit CI plus negative tests, (d) safe auto-remediation demonstrated, (e) risk-appropriate verified release/provenance where applicable, (f) continuous false-green detection and expiry-driven reassessment. Any hard-blocker or stale critical evidence changes status to **not verified**. Certification does not require every archived or unsupported repository to run identical tools.

## Review loop
Use Conductor implementation and review: spec -> tests that initially fail -> implementation -> focused tests -> full policy suite -> adversarial/agent security review -> hosted canaries -> reconcile code and track metadata -> archive only after evidence. Report exact failed/queued/skipped and blocked steps; do not claim an unexecuted run passed.


## 26 November 2026 — PR integration extension

[Issue #192](https://github.com/edithatogo/repository-standards/issues/192) is assigned
to F03 (controller), F04 (verification), F06 (local-model diagnostics and repair),
and F07 (measurements). A read-only, native-CLI inventory can be developed while F01/F02
and F03 write canaries remain open. Preserve the programme order for any mutations;
the first operational target is the existing repository-standards PR backlog, then
disposable write canaries and opt-in standards_check. Model weights must come from
Hugging Face and run locally, with no proprietary model APIs. See the respective
track plans for scope and gates. No new track, rollout or activation is implied.

## 29 November 2026 — estate-wide autonomous engineering extension

The [estate-wide autonomous engineering execution specification](estate-autonomous-engineering-20261129.md) maps observed estate problems to F01–F07 capability owners, a shared work/evidence lifecycle, model roles, independent monitoring, drift and gated delivery. It reuses the merged #203–#207 telemetry and provenance increments, preserves #196's distinct security hold and issue #192 scope, and records #202's accepted bounded integration under the owner-approved normal automated gates, and introduces no parallel control plane or activation. The [dated source and execution reconciliation](estate-autonomous-engineering-20261129.md#10-current-source-and-execution-reconciliation--29-november-2026) distinguishes merged/qualified increments from held operational exits. Checklist exits remain open until their track owners record actual acceptance.

## 30 November 2026 — after central PR integration

[Post-integration reconciliation (30 November 2026)](merge-reconciliation-20261130.md) supersedes dated pending-PR statements, maps all 55 open issues and records the actual remaining gates. F06's received benchmark lacks its prepared containment hold; F01 live collection and F07 telemetry acquisition failed after #231. Address those first, then evidence-qualified runner/consumer and App canaries. No track-wide closure or activation follows from source integration.
