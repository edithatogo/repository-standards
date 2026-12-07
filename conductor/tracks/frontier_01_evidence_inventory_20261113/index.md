# Fresh inventory and evidence-grade conformance

Status: **F01 source accepted; live credential gate still blocked**.
Priority: **P0**. Created: 2026-11-13. Updated: 2026-12-07.

- [Specification](spec.md)
- [Execution plan](plan.md)
- [Track metadata](metadata.json)
- [Implementation status](implementation-status.md)
- [Acceptance evidence and remaining credential gate](acceptance-20261114.md)
- [Execution ledger](execution-ledger-20261114.md)
- [Bounded lifecycle lineage probe and 6 December receiving checkpoint](lifecycle-lineage-20261206.md)
- [Evidence standard](../../../docs/estate-evidence-standard.md)
- [Programme roadmap](../../frontier-roadmap-20261113.md)

Dependencies: none.

PR #138 merged the remaining source implementation and passed hosted validation.
Its main-branch live run stopped with estate_credential_unavailable before
collection; no fresh inventory, attestation or public publication is claimed.
The track remains in progress and is not archived. Configure the credential
securely in Actions, execute the workflow and verify its actual receipts before
closing the full specification's acceptance gates.

## Current receiving checkpoint — 30 November 2026

Run [46426817332](https://github.com/edithatogo/repository-standards/actions/runs/46426817332/job/141876221931) failed with estate_credential_unavailable; aggregate publication skipped. Secure read-only credential and verify actual scoped inventory/attestation.

[Full issue and programme reconciliation](../../merge-reconciliation-20261130.md).

## Provider rollout — 7 December 2026

[Bounded public provider checkpoint (#1/#2/#3/#4)](provider-rollout-checkpoint-20261207.md). Central verified; complete authenticated F01 scope and provider acceptance remain held.


## Canonical provider trackers — 7 December 2026

The provider rollout is now tracked in two open issues:

- [#2 — Renovate activation and safe Dependabot retirement](https://github.com/edithatogo/repository-standards/issues/2), with entitlement, installation scope, repository-specific first-run and manager-coverage evidence preceding configuration removal, existing bot PR disposition, continuity checks and registry reconciliation.
- [#3 — Codecov activation and real coverage ingestion](https://github.com/edithatogo/repository-standards/issues/3), with public/private entitlement, installation/visibility, test-produced coverage and exact-commit provider receipts, justified N/A and registry reconciliation.

[#1](https://github.com/edithatogo/repository-standards/issues/1) is administratively superseded by #2/#3; [#4](https://github.com/edithatogo/repository-standards/issues/4) is a duplicate of the expanded #2. Neither closure constitutes rollout acceptance. Historical issue bodies, comments, the checkpoint and registry states are preserved; do not rewrite the historical checkpoint's original issue list.

The shared authenticated inventory/attestation gate (#24, F01) remains open. [PR #382](https://github.com/edithatogo/repository-standards/pull/382) was received at `280f1bb39f670bc95a07f80b2a4b1d09d8f4ab76`; the [live F01 job](https://github.com/edithatogo/repository-standards/actions/runs/47720842859/job/146308379806) remained blocked by `estate_credential_unavailable`. The separate [#382 image qualification failure](https://github.com/edithatogo/repository-standards/actions/runs/47730018645/job/146337121809) and squash-merge ancestry discrepancy belong to #180. No live inventory, provider activation, entitlement, migration, coverage acceptance or release is claimed here.
