# Dataset catalogue and Unity Catalog pilot

- [Scope and acceptance](spec.md)
- [Plan](plan.md)
- [Readiness](metadata.json)
- [Continuous publication](../continuous_publication_20261226/index.md)
- [F01 inventory](../frontier_01_evidence_inventory_20261113/index.md)
- [F04 verification](../frontier_04_verification_harness_20261113/index.md)

[PR #668](https://github.com/edithatogo/repository-standards/pull/668)
delivered discovery, the registration client and the CI workflow to main.
The [first hosted refresh](https://github.com/edithatogo/repository-standards/actions/runs/51923651483)
verified all 31 tables. The external registry change remains open.
The separate
[Atlas AC-05 repair](https://github.com/edithatogo/global-medicines-atlas/pull/1530)
owns the public registry audit. Existing data publishers retain release,
access, provenance and licence decisions.

[Runbook and rollback](../../../docs/dataset-catalogue.md) ·
[Qualification and reception](qualification.md)

[GitHub delivery and authorisation](../../../docs/dataset-catalogue.md#deliver-reviewed-registry-metadata-from-github)
uses a dataset-scoped Trusted Publisher. Check the
[workflow summary](https://github.com/edithatogo/repository-standards/actions/workflows/huggingface-registry.yml)
for actual write permission and proposal readback. Keep upstream acceptance
open until the registry main branch contains the reviewed files.
