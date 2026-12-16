# Versioned agent skill updates

Status: source implementation and follow-through qualification complete.
Protected reception and branch cleanup are recorded by the linked PRs.
The initial implementation is received.
On 16 December 2026 the owner requested continued implementation, PR review and
repair, protected merge and branch cleanup.

- [Specification](spec.md)
- [Implementation plan and evidence](plan.md)
- [Metadata](metadata.json)
- Related owners: [F03 dependency delivery](../frontier_03_managed_remediation_20261113/index.md),
  [F06 agent assurance](../frontier_06_agent_assurance_20261113/index.md), and
  [template consolidation](../template_consolidation_20261212/index.md).
- Companion workflow: [bounded Conductor execution and review](../conductor_cycle_20261216/index.md).

This track owns skill dependency installation and update coherence. It reuses
Renovate and existing repository checks; it does not replace the separate
Conductor execution or issue-management workflow work. Central source, shared
preset reception, consumer reception and APM execution are recorded separately.
The linked PRs are authoritative for protected merge and current receiving checks;
this source completion record does not grant merge authority or replace those checks.
