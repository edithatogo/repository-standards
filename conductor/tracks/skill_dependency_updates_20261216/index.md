# Versioned agent skill updates

Status: **completed** (`2026-12-16`) — central skill-update implementation, shared Renovate preset,
PelicanBench pilot (`#255`), APM 0.42 follow-through, and locked-tooling Dependabot remediation
are all verified received on `main` (`#504` `4ffa433`, `#508` `b754ce5`, `#516` `ece689c`; 22/22
plan tasks complete, 0 open gates), with 0 open Dependabot alerts and all 50 tracked alerts
verified `fixed`. Whole-estate consumer rollout remains explicitly separate and out of scope;
first live Renovate APM source-pin update PR remains a separate operational observation.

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
