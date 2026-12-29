# Versioned agent skill updates

Status: **in progress** (`2026-12-30`) — the
[Renovate validation maintenance](renovate-maintenance-20261230.md) is implemented
and locally qualified. Independent review, exact-candidate hosted checks and
protected receiving remain open. The previous feature completion below retains
its historical scope and does not close this maintenance follow-up.

## Historical completion

Status at the `2026-12-16` checkpoint: **completed** — central skill-update implementation, shared Renovate preset,
PelicanBench pilot (`#255`), APM 0.42 follow-through, and locked-tooling Dependabot remediation
are all verified received on `main` (`#504` `4ffa433`, `#508` `b754ce5`, `#516` `ece689c`; 22/22
plan tasks complete, 0 open gates), with 0 open Dependabot alerts and all 50 tracked alerts
verified `fixed` at the 16 December checkpoint. Whole-estate consumer rollout remains
explicitly separate and out of scope. The first live native APM source-pin update
was observed on 20 December in [PR #625](https://github.com/edithatogo/repository-standards/pull/625):
hosted Renovate 45.41.4 regenerated the source lock with APM 0.42.0, and its original
bot commit passed frozen installation, audit and live behavior qualification.
The final candidate was received at `08d4710` after its enforced source and
security gates passed. All 15 applicable PR checks are now successful, two jobs
were intentionally skipped, and its task branch is deleted. The shared grouping
repair was received through [PR #21](https://github.com/edithatogo/renovate-config/pull/21)
at `691afa8`. The plan and PR preserve the distinction between these results and
ordinary post-merge runs superseded by the subsequent F03 observer delivery. The bounded
[publication submodule discovery follow-through](plan.md#publication-submodule-discovery)
preserves the authoritative root mapping and the admitted donor metadata.

- [Specification](spec.md)
- [Implementation plan and evidence](plan.md)
- [Metadata](metadata.json)
- [Individual Dependabot inventory and dispositions](../../../security/dependabot-remediation-20261216.json)
- Related owners: [F03 dependency delivery](../frontier_03_managed_remediation_20261113/index.md),
  [F06 agent assurance](../frontier_06_agent_assurance_20261113/index.md), and
  [template consolidation](../template_consolidation_20261212/index.md).
- Companion workflow: [bounded Conductor execution and review](../conductor_cycle_20261216/index.md).

This track owns skill dependency installation and update coherence. It reuses
Renovate and existing repository checks; it does not replace the separate
Conductor execution or issue-management workflow work. Central source, shared
preset reception, consumer reception and APM execution are recorded separately.
The linked PRs and observed `main` merge commits are authoritative for protected
merge and receiving checks; whole-estate consumer rollout is not claimed here.
