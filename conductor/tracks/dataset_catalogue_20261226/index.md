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
uses a dataset-scoped Trusted Publisher. GitHub
[verified the upload plan](https://github.com/edithatogo/repository-standards/actions/runs/51951046808).
The owner opened [Hub PR #2](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/discussions/2)
after automated submission returned HTTP 403. The verified proposal covers
108 of 108 public listings. After a separate [merge attempt](qualification.md#owner-request-for-pr-2)
returned HTTP 401, the registry on main still covered 77.
