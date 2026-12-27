# Execution plan — Reproducible release and supply-chain evidence

## Incremental deliverables
1. Define publication contract: source SHA, immutable toolchain, SPDX/CycloneDX SBOM, dependency audit, SLSA-style provenance, artifact digest, verification status and rollback instructions.
2. Test artifact substitution, wrong source URI, mismatched builder ID, unsigned/tampered provenance and expired/revoked signing trust as applicable.
3. Canary release dry-runs, compare reproducible builds where feasible and record known nondeterminism; use artifact attestations rather than misleading guarantees.
4. Ensure releases/DOI/data publication require explicit authorisation and avoid automated publication from untrusted PRs.
5. Monitor pinned action updates, dependency freshness and verified artifact consumption.

## Implementation loop and review
For every numbered increment: define fixtures and negative controls, demonstrate failing tests, implement the minimum coherent change, run focused and full policy checks, perform independent automated security/behavioral review, fix findings, then verify hosted canary and exact-commit evidence. Update track status only after evidence; archive only after documented acceptance. Use scoped PRs, never force-push or bypass required checks.

## Owned paths (reconciled implementation)
- `schemas/release-supply-chain-v1.schema.json`
- `scripts/release_supply_chain.py`
- `tests/test_release_supply_chain.py`
- `tests/fixtures/release-supply-chain-v1.json`
- `docs/release-supply-chain-standard.md`
- `conductor/tracks/frontier_05_release_supplychain_20261113/`

Workflow-wiring increment (reconciled):
- `.github/workflows/supply-chain-evidence.yml`
- `managed-files/templates/slsa-verification.yml`
- `docs/assurance-scorecards.md`

## Release gate
Canary verifier rejects mismatched provenance/artifacts; publication stays separate from validation; evidence bound to exact source and output digest; no unsupported SLSA-level claims.

## Acceptance checkpoint — 2026-12-16 (local contract, verifier, and workflow-wiring increments)

- [x] Define versioned v1 publication and release supply-chain contract (`schemas/release-supply-chain-v1.schema.json`) covering source SHA, immutable toolchain, CycloneDX/SPDX/Syft SBOM, Grype audit, provenance envelope, reproducibility accounting, publication separation, pinned action monitoring, and rollback instructions across all six archetypes (`python_wheel`, `rust_crate`, `node_package`, `container_image`, `data_release`, `documentation`).
- [x] Implement offline evidence assembler and fail-closed contract verifier (`scripts/release_supply_chain.py`) reusing `grype_scan.py`, `released_sbom.py`, `attested_evidence.py`, `verify_receipt.py`, and `action_dependency_update.py`.
- [x] Add TDD fixture and adversarial negative-control suite (`tests/test_release_supply_chain.py`, `tests/fixtures/release-supply-chain-v1.json`) proving rejection of artifact substitution, wrong source URI/digest, mismatched builder ID, unsigned/tampered provenance, expired/revoked signing trust, unsupported offline SLSA-level claims, undocumented build nondeterminism, untrusted PR publication, missing explicit release/DOI authorization, mutable toolchain refs, and spoofed audit outcomes.
- [x] Document central contract, reuse boundaries, and deferred workflow wiring (`docs/release-supply-chain-standard.md`).
- [x] Wire `scripts/release_supply_chain.py` into `.github/workflows/supply-chain-evidence.yml` and reconcile `managed-files/templates/slsa-verification.yml` under workflow-owning review (with `docs/assurance-scorecards.md` and executable workflow/template negative-control tests in `tests/test_release_supply_chain.py`).
- [~] Run full hosted policy suite and independent code/security review on the exact receiving commit.
  - *Historical pre-fix baseline evidence (26 December 2026):* Receiving-`main` `Policy gate` [51961228114](https://github.com/edithatogo/repository-standards/actions/runs/51961228114) (job `160654743827`) passed on `64c36923787563bf2e93d0b2b4961787e300536b` (`CPython 3.15.1`, `modules=320/320 tests=4065 failures=0 errors=0 skipped=120`, `test_release_supply_chain.py` `40/40` pass). Dispatched `main` `F05 supply-chain canary` [52019274104](https://github.com/edithatogo/repository-standards/actions/runs/52019274104) (job `160839566003`, artifact `f05-supply-chain-canary-52019274104-1` id `17940590059`, `sha256:85037ffff04befc3309d528810150fdb45770c446320ce514184ef968c6dbf11`) passed on `64c36923787563bf2e93d0b2b4961787e300536b` with `write_authorized: false`, `publish_authorized: false`, and `hosted_attestation_verified: false`. Independent exact-head code and security review of `64c36923787563bf2e93d0b2b4961787e300536b` reported `0` Critical, `0` High, `4` Medium (`M1`–`M4`), and `8` Low (`L1`–`L8`) findings; `M1`–`M4` and `L1`–`L5`/`L7` (plus RFC 3339 timezone offset parity with `scripts/verify_receipt.py` in `managed-files/templates/slsa-verification.yml`) were remediated with regression tests in `scripts/release_supply_chain.py`, `managed-files/templates/slsa-verification.yml`, `.github/workflows/supply-chain-evidence.yml`, and `tests/test_release_supply_chain.py` (`schemas/release-supply-chain-v1.schema.json` and `.github/workflows/f05-supply-chain-canary.yml` unchanged; `L6` PR trigger paths and `L8` Draft 2020-12 header retained as low notes). Because those changes alter verifier, workflow-template, and test bytes, the `64c36923787563bf2e93d0b2b4961787e300536b` runs remain historical baseline evidence only; this gate stays open until applicable hosted qualification (`Policy gate` and `F05 supply-chain canary`) runs on the repaired receiving `main` commit. Earlier PR evidence (`#482`, `#496`, `#520`, `#633`) remains historical context. Items 2–4 below (live release tagging/Sigstore attestation, hosted Grype release-SBOM rescan, and downstream consumer canary consumption) remain strictly open.
- [ ] Execute live canary release tag/build and hosted Sigstore/OIDC attestation verification (`gh attestation verify` / `slsa-verifier`) against actual release artifacts.
  - *Status (26 December 2026):* Still open; `gh release list --repo edithatogo/repository-standards` returns no releases.
- [ ] Execute hosted Grype release-SBOM rescan (`grype-release-rescan.yml`) on a published immutable release SBOM asset.
  - *Status (26 December 2026):* Still open; no `grype-release-rescan.yml` or `supply-chain-evidence.yml` runs exist on this repository.
- [ ] Verify downstream consumer canary consumption, record full acceptance evidence, and archive track only after all preceding gates pass.

## 18 December — action pin coverage (increment 5)

Extend the existing workflow checks to composite action steps and route
manifest edits through preflight (`tests/test_workflow_pin_coherence.py`,
`scripts/agent_preflight.py` and `tests/test_agent_preflight.py`). Include
mutable references, linked manifests and directory links as negative controls. [Lockfile adoption](../../../docs/release-supply-chain-standard.md#workflow-and-composite-action-pins)
remains a separate experiment, not a change in updater or release authority.

## Blockers and recovery
API forbidden, unsupported entitlement, unstarted runners, stale branch, unmerged consumer PR and nondeterministic test are explicit unresolved states. Maintain retry bounds and no-false-green accounting. Do not claim estate deployment or SLSA certification when only local contract checks pass.
