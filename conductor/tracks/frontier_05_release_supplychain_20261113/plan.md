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
- [ ] Run full hosted policy suite and independent code/security review on the exact receiving commit.
  - *Observed evidence (26 December 2026):* Full hosted `policy-gate.yml` push runs passed on `main` using CPython `3.15.1` (the current pin in `.github/workflows/policy-gate.yml`): [run 51930416108](https://github.com/edithatogo/repository-standards/actions/runs/51930416108) on `d6af91bafc69b41fff95175468e46a078c0381f5` (`modules=316/316 tests=3939 failures=0 errors=0 skipped=106`) and [run 51931782699](https://github.com/edithatogo/repository-standards/actions/runs/51931782699) on `55b95ffb9e0589f5b027f1ee36c95f82b3e37324` (`modules=317/317 tests=3956 failures=0 errors=0 skipped=115`, including `test_release_supply_chain.py`, `40` tests pass). Latest `f05-supply-chain-canary.yml` [run 50613331366](https://github.com/edithatogo/repository-standards/actions/runs/50613331366) (CPython `3.15.1`, `pull_request` on `#633` head `a7e5876f746d807b96d73102a52fd419869c53dd`, merge ref `69070cf2f00cafce7b172d700816ad18b25a3bce`, merged as `63bc3cb879fedd23a1f924a5b80913bf791d4702`) passed `40` tests in `4.035s` and CLI negative controls with `hosted_attestation_verified: false`, `publish_authorized: false`, and `write_authorized: false`; that workflow triggers only on `pull_request` and `workflow_dispatch`, so there is no `push` run on `main`. Earlier PR checks passed: `#482` (`49528754991`, CPython `3.15.2`, `2434` tests OK, `66` skipped), `#496` (`49549347907`, `33` tests OK; `policy-gate` `49549347498` success), `#520` (`49767474687`, `40` tests OK; `49767474487`, CPython `3.15.2`, `2880` tests across `239/239` modules, `68` skipped), and `#633` (`50613331421`, CPython `3.15.1`, `3825` tests across `306/306` modules, `100` skipped; push `50617411579` on `63bc3cb8` was cancelled). Remains `[ ]` open because exact receiving-commit independent code/security review is incomplete: automated reviews on `#482` (`45d13708`), `#496` (`ff69f700`), and `#520` (`05f4bc02`) bound to earlier commits (`#482`/`#520` had unresolved findings; `security_review: null` on all three), and `#633`'s exact-head Codex receipt reports `code_review` clean (`has_any_findings: false`) but `security_review.has_any_findings: null` (scoped only to `step-security/harden-runner` removal). Local `.venv` (Python `3.12.16`): `test_release_supply_chain` `40/40` OK.
  - [PR #520](https://github.com/edithatogo/repository-standards/pull/520) passed the policy and estate conformance checks. The available reviews cover an earlier revision, so independent review of the receiving commit remains open.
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
