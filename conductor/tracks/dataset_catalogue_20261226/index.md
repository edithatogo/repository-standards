# Dataset catalogue, Unity Catalog and CKAN

- [Scope and acceptance](spec.md)
- [Plan](plan.md)
- [Readiness](metadata.json)
- [External metadata-only canary (open follow-on, issue #950)](external-metadata-canary.md)
- [Continuous publication](../continuous_publication_20261226/index.md)
- [F01 inventory](../frontier_01_evidence_inventory_20261113/index.md)
- [F04 verification](../frontier_04_verification_harness_20261113/index.md)

[Phase 8](plan.md#phase-8-refresh-evidence) verified an
[unattended owner refresh](qualification.md#unattended-owner-refresh) on
31 December 2026. The scheduler record and both local receipts matched.
For later runs, use the [interval check](../../../docs/catalogue-ckan.md#check-a-refresh-interval)
before any manual retry.

[Phase 7](plan.md#phase-7-ckan-discovery) connects the verified public
metadata in Unity Catalog to a [local CKAN search portal](../../../docs/catalogue-ckan.md).
The [operator qualification](qualification.md#ckan-discovery) covers 106 open
Hub listings, one GitHub-only example and 179 external links. The portal has
no authority over source access, registration or release.

The [owner catalogue](../../../docs/dataset-catalogue.md#owner-catalogue)
extends the public pilot with isolated private discovery and reviewed analytical
releases. See [phase 6](plan.md#phase-6-owner-catalogue) for deployment and checks.
The public workflow retains its original scope.

The [30 December refresh](plan.md#phase-5-physiology-archive-registry-refresh--30-december-2026)
added the public physiology archive through
[Hub PR #3](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/discussions/3).
The registry now matches **109 public listings**, including three gated datasets.
The [hosted refresh](qualification.md#hosted-physiology-refresh) verified all
31 pilot tables. The earlier pilot receipts below retain their original counts.

[Hub PR #2](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/discussions/2)
merged on 27 December 2026. The [accepted registry](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/blob/15be17e7d05ef184cc0b2078bfae29dbdca3f8f6/catalog.json)
covered all 108 public listings then observed, including three gated datasets. The
[Atlas AC-05 audit](https://github.com/edithatogo/global-medicines-atlas/pull/1531)
matched every ID and access label. The [hosted catalogue refresh](https://github.com/edithatogo/repository-standards/actions/runs/52065502242)
found zero missing and zero held records. All 31 pilot tables passed.

[PR #668](https://github.com/edithatogo/repository-standards/pull/668)
delivered the catalogue. [GitHub delivery](../../../docs/dataset-catalogue.md#deliver-reviewed-registry-metadata-from-github)
uses a dataset-scoped Trusted Publisher for upload planning and proposal
checks. The registry owner merged this batch. Future proposals still require
owner acceptance. Each source retains its release, access and licence decisions.

[Runbook and rollback](../../../docs/dataset-catalogue.md) ·
[Qualification and reception](qualification.md#accepted-registry-and-catalogue-refresh)
