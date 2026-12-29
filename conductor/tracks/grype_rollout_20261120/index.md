# Grype rollout — 20 November 2026

## Scope and ownership

Own the new `grype-scan`, `cargo-lock-sbom` and `download-release-sbom` actions,
their focused scripts/tests, the released-SBOM reusable monitor and adoption
documentation. Preserve the existing supply-chain workflow and all offline
security branches. Consumer changes are separate scoped pull requests.

## Acceptance

- Resolved inventories retain dependency versions and truthful coverage limits.
- Critical findings block protected publication; PR findings are advisory.
- Operational errors, missing/empty inventory and stale databases fail.
- Container publication promotes the exact scanned candidate across every
  configured platform, with no rebuild after scan.
- Tool, database, source role, artifact digest and policy evidence is retained.
- Weekly released-asset scans resolve and hash-check immutable input bytes.

## Evidence and open gates

Local behavioral verification and real scanner canaries are recorded in the
pull request. Hosted checks must run on the final proposed head. Consumer
release execution, initial vulnerability baselines, private storage qualification
and existing scientific/publication holds are not inferred from central tests.
No release, deployment, branch-protection change or offline-security approval
is included. Keep this track open until actual consumer integration is observed.

## Dated reconciliation

- [29 December 2026 — SEC-20 frozen dependency inputs](../security_stack_alignment_20261228/phase2-dependency-snapshots-20261229.md).
  The additive snapshot CLI, action and native qualification are received in
  [#756](https://github.com/edithatogo/repository-standards/pull/756) at
  `a824946529fa8974674e766c24b847bfa9bcc821`. The
  [source-bound receipt](../security_stack_alignment_20261228/phase2-dependency-receiving-20261229.json)
  records offline repetition and verified compact evidence. Connected consumers,
  private storage and release holds retain their own acceptance boundaries.

- [30 November 2026 — current revisions, checks, review and owner handoffs](reconciliation-20261130.md)
- [30 November morning follow-up — retained inventory, completed checks and remaining owner gates](reconciliation-20261130.md#morning-follow-up--30-november-2026)

## 30 November 2026 — receiving checkpoint

#236 coordination received; #231 action dependency changes received. Consumer release execution and independent residual findings remain open. [Full issue and programme reconciliation](../../merge-reconciliation-20261130.md).

## 26 December 2026 reconciliation

- Central issue [#663](https://github.com/edithatogo/repository-standards/issues/663) is `closed` (`completed`, `2026-12-26T09:53:54Z`) following `#670` and `#671`.
- Separate Dapane Wolfi advisory hold (`dapane-image-controls` job `160546243996` in [run 51926708862](https://github.com/edithatogo/repository-standards/actions/runs/51926708862)), consumer release execution, vulnerability baselines, private storage qualification, and `estate_rollout_verified: false` remain open.
