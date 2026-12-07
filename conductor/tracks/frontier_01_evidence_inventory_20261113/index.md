# Fresh inventory and evidence-grade conformance

Status: **F01 source accepted; live credential gate still blocked**.
Priority: **P0**. Created: 2026-11-13. Updated: 2026-11-30.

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
