# Bounded GitHub App remediation control plane

Status: **Read-only inventory, offline conflict proposals and synthetic local transactions received; remote writer held** · Priority: **P0** · Created: 2026-11-13 · Updated: 2026-12-02

- [Specification](spec.md)
- [Execution plan](plan.md)
- [Track metadata](metadata.json)
- [Offline additive plan contract](offline-additive-plan-contract.md)
- [Persistent advisory reservation ledger](persistent-reservation-ledger.md)
- [Merge conflict implementation increment (2 December 2026)](merge-conflict-workflow-20261202.md)
- [Central installation and multimodal context refinement](multimodal-context-refinement-20261202.md)
- [Runtime scope and central installation](../../../docs/merge-conflict-workflow.md#scope-and-central-installation)
- [Programme roadmap](../../frontier-roadmap-20261113.md)

Dependencies: `frontier_01_evidence_inventory_20261113`, `frontier_02_enforcement_20261113`.

Existing related tracks remain independently open. Completion requires observed test and deployment receipts, not just merged documentation.

## Current receiving checkpoint — PR #260

[PR #260](https://github.com/edithatogo/repository-standards/pull/260) merged at
`5b80bd331764d1cdfee3830ab80caeb63f6ac69f`, with reviewed tree
`53c1889a0b41fd6dc2e83d85391faa485cebf99c`. It received bounded offline conflict
proposals, stronger read-only triage, model candidate planning and the F06
validation-only containment correction. The earlier #200/#201/#223 plan,
reservation and local transaction work remains received.

The receiving-main [inventory producer](https://github.com/edithatogo/repository-standards/actions/runs/46674574532)
and [synthetic conflict canary](https://github.com/edithatogo/repository-standards/actions/runs/46674574640)
succeeded. The [receiving inventory canary](https://github.com/edithatogo/repository-standards/actions/runs/46674648490)
verified and inserted one attested snapshot, including ephemeral reopen and
backup/restore checks. These receipts establish signed inventory ingestion and synthetic
local behavior; they do not establish production persistence or a remote writer.

F01 authorized inventory, F02 native protection canaries and
[#24's scoped App transaction/non-overwrite/rollback acceptance](https://github.com/edithatogo/repository-standards/issues/24)
remain prerequisites for apply mode. Central tooling can serve explicitly supplied
repositories, but no workstation discovery, automatic enrollment or estate-wide
activation is present. Continue with the existing disposable canary and opt-in
consumer sequence; retain the apply refusal.

[Historical 30 November programme reconciliation](../../merge-reconciliation-20261130.md).
