# Repository standards: remaining-track implementation plan

**Dispatch snapshot: 20 December 2026.** This directory contains 20 standalone Ponytail prompts for the unfinished tracks in `edithatogo/repository-standards`. The plan records the agreed implementation priorities and acceptance boundaries; current track records remain the source of truth.

The registry was reconciled against main at [`52bbf40fb5fd6e00df5a60e9187c84686060342e`](https://github.com/edithatogo/repository-standards/commit/52bbf40fb5fd6e00df5a60e9187c84686060342e). See the [current track registry](../../tracks.md) and [companion Conductor index in pelican-bench](https://github.com/edithatogo/pelican-bench/blob/main/conductor/index.md). The companion plan uses the same `conductor/prompts/remaining-tracks-20261220/` location and becomes discoverable there when received.

## Using the prompts

1. Refresh remote main, open PRs, current track records and path ownership. Read [AGENTS.md](../../../AGENTS.md), the [Conductor index](../../index.md) and [workflow](../../workflow.md). Current instructions, plans, metadata and verified evidence take precedence over this dated snapshot.
2. Use the complete linked prompt for the selected track. Each invokes `$ponytail full` and the existing Conductor implementation and review workflow. Read the available specification, plan, metadata and linked receipts; follow the repository's actual entry documents where a generic filename is absent.
3. Keep one writer per overlapping path and preserve the designated integrator. Group related tasks into a coherent, independently receivable work package and extend a compatible owned candidate. The focused-PR wording does not require a new PR for each track or task.
4. Implement authorized remaining work, run required native checks, obtain independent review, repair on the same candidate and retain actual results. Return the source/PR, changed scope, evidence, unresolved gates and integration readiness. The designated integrator handles protected merges, branch pruning and archival.
5. Refresh actual acceptance before reporting completion. Retain failed and missing evidence. If a track has already completed, verify the outcome and return a no-op; otherwise name the remaining gate and responsible next action.

Use existing approved environments and free public runners. Existing access, privacy, rights, spend and publication limits continue to apply. Preparation may proceed in parallel when paths and dependencies are disjoint; operational or scientific acceptance still requires the owning track's evidence.

## Dispatch order and dependencies

This is a priority order, subject to current Conductor dependencies and path ownership. Existing receiving work keeps its owner; read-only review and disjoint preparation may proceed in parallel.

| Priority | Tracks | Handoff and acceptance boundary |
|---|---|---|
| 1. Existing receiving work | [RS-F03](RS-F03.md), [RS-F06](RS-F06.md), [RS-CONDUCTOR](RS-CONDUCTOR.md) | Reconcile producer/consumer and Conductor handoffs, including PelicanBench T20/T12, before adding a writer. Keep model admission, consumer execution and operational authority distinct. |
| 2. Inventory and assurance | [RS-F01](RS-F01.md), [RS-F02](RS-F02.md), [RS-F04](RS-F04.md), [RS-PRIVACY](RS-PRIVACY.md), [RS-FUZZ](RS-FUZZ.md), [RS-OFFLINE](RS-OFFLINE.md), [RS-OPENGREP](RS-OPENGREP.md), [RS-GRYPE](RS-GRYPE.md) | Refresh scoped inventory and actual consumer evidence. Preserve unknown coverage, reviewed findings and native qualification limits; sequence shared policy and scanner paths. |
| 3. Release and outcome evidence | [RS-F05](RS-F05.md), [RS-F07](RS-F07.md) | Follow frontier dependencies: release work consumes F03/F04 evidence; F07 combines F01–F06 evidence without promoting source checks to operational acceptance. |
| 3. Scientific and native foundations | [RS-SCI](RS-SCI.md), [RS-NATIVE](RS-NATIVE.md), [RS-MERKLE](RS-MERKLE.md) | Reuse existing native boundaries and bounded execution/lineage primitives; qualify receiving consumers within existing authority. |
| 3. Delivery and templates | [RS-WORKPACKAGES](RS-WORKPACKAGES.md), [RS-BOOTSTRAP](RS-BOOTSTRAP.md), [RS-CONSOLIDATION](RS-CONSOLIDATION.md), [RS-TEMPLATE-MAINT](RS-TEMPLATE-MAINT.md) | Preserve work-package ownership, accepted donor requirements and maintained starter profiles. Parallel work requires disjoint paths and satisfied handoffs. |

## Acceptance and current status

The registry baseline is **21 tracks: one complete and 20 in progress**. The completed `skill_dependency_updates_20261216` track is excluded. These prompts leave track statuses, plans, evidence and existing operational gates unchanged.

`RS-*` names are dispatch aliases, not Conductor track IDs. Use the linked directory name as the track ID when invoking Conductor. The 283-repository figure in RS-F01 is a historical scoped checkpoint; refresh the inventory and existing authorization before execution.

Entry-document exceptions in the inspected source:

- RS-FUZZ uses [spec.md](../../tracks/fuzz_property_rollout_20261120/spec.md), with its existing plan, metadata and ledger; it has no index.md.
- RS-OPENGREP uses [index.md](../../tracks/opengrep_sast_20261120/index.md), metadata and linked qualification records; it has no plan.md.
- RS-GRYPE uses [index.md](../../tracks/grype_rollout_20261120/index.md), metadata and its reconciliation record; it has no plan.md.

The current [work-package contract](../../../docs/work-package-standard.md) and [agentic development workflow](../../../docs/agentic-development.md) govern execution. This plan does not establish whole-estate deployment, model admission, production writer commissioning, release acceptance or sustained operational outcomes.

## Standalone prompts

| Prompt | Track | Registry snapshot | Conductor track directory |
|---|---|---|---|
| [RS-CONDUCTOR](RS-CONDUCTOR.md) | Conductor execution cycle | In progress | [conductor_cycle_20261216](../../tracks/conductor_cycle_20261216/) |
| [RS-F01](RS-F01.md) | Fresh inventory and evidence-grade conformance | In progress | [frontier_01_evidence_inventory_20261113](../../tracks/frontier_01_evidence_inventory_20261113/) |
| [RS-F02](RS-F02.md) | Risk-tiered enforcement and privacy rollout | In progress | [frontier_02_enforcement_20261113](../../tracks/frontier_02_enforcement_20261113/) |
| [RS-F03](RS-F03.md) | Bounded GitHub App remediation control plane | In progress | [frontier_03_managed_remediation_20261113](../../tracks/frontier_03_managed_remediation_20261113/) |
| [RS-F04](RS-F04.md) | Archetype-based verification and scientific reproducibility | In progress | [frontier_04_verification_harness_20261113](../../tracks/frontier_04_verification_harness_20261113/) |
| [RS-F05](RS-F05.md) | Reproducible release and supply-chain evidence | In progress | [frontier_05_release_supplychain_20261113](../../tracks/frontier_05_release_supplychain_20261113/) |
| [RS-F06](RS-F06.md) | Agent harness, context and change safety | In progress | [frontier_06_agent_assurance_20261113](../../tracks/frontier_06_agent_assurance_20261113/) |
| [RS-F07](RS-F07.md) | Continuous assurance scorecard and frontier certification | In progress | [frontier_07_observability_certification_20261113](../../tracks/frontier_07_observability_certification_20261113/) |
| [RS-SCI](RS-SCI.md) | Scientific ecosystem alignment | In progress | [scientific_ecosystem_alignment_20261029](../../tracks/scientific_ecosystem_alignment_20261029/) |
| [RS-NATIVE](RS-NATIVE.md) | Innovation/native ownership, Polars and application capability promotion | In progress | [innovation_native_boundaries_20261107](../../tracks/innovation_native_boundaries_20261107/) |
| [RS-MERKLE](RS-MERKLE.md) | Bounded execution, two-tier Merkle lineage and metamorphic properties | In progress | [bounded_execution_merkle_lineage_20261110](../../tracks/bounded_execution_merkle_lineage_20261110/) |
| [RS-PRIVACY](RS-PRIVACY.md) | Privacy and secret scanning across owned repositories | In progress | [privacy_secrets_rollout_20261110](../../tracks/privacy_secrets_rollout_20261110/) |
| [RS-FUZZ](RS-FUZZ.md) | Bounded consumer campaigns and revision-bound execution receipts | In progress | [fuzz_property_rollout_20261120](../../tracks/fuzz_property_rollout_20261120/) |
| [RS-BOOTSTRAP](RS-BOOTSTRAP.md) | Inherited community guidance, bounded validation and starter setup | In progress | [community_bootstrap_20261115](../../tracks/community_bootstrap_20261115/) |
| [RS-OFFLINE](RS-OFFLINE.md) | Offline AI security | In progress | [offline_ai_security_rollout_20261111](../../tracks/offline_ai_security_rollout_20261111/) |
| [RS-OPENGREP](RS-OPENGREP.md) | OpenGrep SAST | In progress | [opengrep_sast_20261120](../../tracks/opengrep_sast_20261120/) |
| [RS-GRYPE](RS-GRYPE.md) | Grype supply-chain scanning | In progress | [grype_rollout_20261120](../../tracks/grype_rollout_20261120/) |
| [RS-WORKPACKAGES](RS-WORKPACKAGES.md) | Work-package delivery and deterministic context | In progress | [work-packages-20261210](../../tracks/work-packages-20261210/) |
| [RS-CONSOLIDATION](RS-CONSOLIDATION.md) | Agentic template and publication consolidation | In progress | [template_consolidation_20261212](../../tracks/template_consolidation_20261212/) |
| [RS-TEMPLATE-MAINT](RS-TEMPLATE-MAINT.md) | Consolidated starter maintenance | In progress | [template_maintenance_20261213](../../tracks/template_maintenance_20261213/) |

## Source and maintenance

The prompts reproduce the corresponding sections of the supplied `repository-standards-remaining-track-prompts.md`, from the 20 December 2026 prompt pack. The source archive was `ponytail-39-track-prompts.zip` (SHA-256 `5ddcc583ae0e618fe8fe355d4414e59c0cefa16b0a33036570986da2632b1d63`). This repository holds its own prompts; the companion repository holds the other set. Combined download documents are not duplicated here.

Refresh current track evidence and ownership at dispatch. Historical PR numbers and counts identify prior handoffs, not fresh status claims. A later plan revision should update this index while retaining the original prompt snapshot or recording its replacement explicitly.
