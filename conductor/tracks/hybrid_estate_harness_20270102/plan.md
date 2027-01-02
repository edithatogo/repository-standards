# Plan: Hybrid Estate Harness, Hugging Face & Medallion Integration

All tasks remain unchecked until verified by concrete source, hosted CI, and
consumer/operator receipts. No task claims live admission or estate rollout
without independent readback.

## Phase 1: CI Efficiency & Action-Pinning Supply-Chain Gates (F02 / F05 / F07)

- [ ] Author `.github/workflows/reusable-ci-hygiene-gate.yml` checking `concurrency:`, `timeout-minutes:`, `paths-ignore:`, and duplicate `push`/`pull_request` suppression with optional local `Qwen3.5-4B` patch fallback into `.agent-out/` verified by `actionlint`.
- [ ] Author `scripts/migrate_ci_hygiene.py` (dry-run by default, `--apply`, `--allow-agent`) and unit tests.
- [ ] Author `.github/workflows/reusable-action-pin-gate.yml` enforcing SHA pins (`pinact`), `zizmor`, container digests, minimal `permissions:`, and OIDC Trusted Publishing checks.
- [ ] Author `scripts/migrate_action_pinning.py` and verify dry-run against pilot public repositories.

## Phase 2: Provenance Hygiene & Centralized OpenTofu / Ruleset Convergence (F02 / F06)

- [ ] Author `.github/workflows/reusable-provenance-gate.yml` validating `Agent-Model`, `Agent-Session`, `Agent-Logs-Url` trailers, blocking public-commit local paths (`file:///Users/...`), and checking commit signatures.
- [ ] Commission a durable, locked remote state backend for `infra/github-settings/` and verify locking + backup/restore.
- [ ] Expand `infra/github-settings/` with `for_each` over reviewed `published`/`high_risk` repositories starting with the 10 overlapping classic-BP + ruleset repositories (`tofu plan -detailed-exitcode` read-only first).
- [ ] Author `scripts/migrate_rulesets.py` to retire redundant classic branch protection rules into single F02 rulesets with zero downtime.

## Phase 3: FAIR Citations, License/SPDX, Packaging & Docs-Sync (F04 / F05)

- [ ] Author `.github/workflows/reusable-fair-citation-gate.yml` (`cffconvert`, `CITATION.cff` <-> manifest <-> `codemeta.json` <-> `.zenodo.json`) with `Qwen3.5-4B` extraction fallback, promoting `estate-howfairis-sweep.yml` from advisory to PR remediation.
- [ ] Author `.github/workflows/reusable-license-spdx-gate.yml` (`reuse`, `cargo-deny`, `pip-licenses`, `THIRD_PARTY_NOTICES.md` freshness).
- [ ] Author `scripts/migrate_packaging_modernization.py` (PEP 621 `pyproject.toml` + `uv` + `ruff` + Astral `ty` `1.5.0` replacing `mypy`/`pyright`/`basedpyright` in all non-fork Python repos + toolchain matrix parity) with `Qwen3.5-9B` fallback gated by native test suites.
- [ ] Standardize central Python typing on `ty` `1.5.0` (`python-quality.yml`, `reusable-ty-check.yml`, `scripts/typing/migrate_ty.py`, `scripts/estate/rollout_ty.sh`) and roll out to non-fork Python repositories in bounded 5-repo waves.
- [ ] Extend `scripts/versioning/detect_breaking_api.py` and author `.github/workflows/reusable-docs-sync-gate.yml` keeping CLI `--help`, JSON Schemas, and README examples synchronized.

## Phase 4: Hugging Face Hub Self-Maintenance & Data Contracts (F01 / F02 / F04)

- [ ] Author `scripts/versioning/detect_breaking_dataset_schema.py` comparing Parquet/CSV/JSONL column schemas across revisions to drive SemVer Hub tags and dataset changelogs.
- [ ] Extend `.github/workflows/huggingface-registry.yml` with deterministic YAML card, `croissant.json`, `CITATION.cff` <-> BibTeX, license/access parity, and Parquet integrity checks opening OIDC-authenticated Hub PRs (never unreviewed direct pushes).
- [ ] Author `.github/workflows/reusable-data-contract-gate.yml` blocking oversized raw binaries/CSVs, scanning NZ/AU health-ID/PII patterns (NHI, Medicare), and validating Frictionless `datapackage.json` + synthetic-data provenance declarations.
- [ ] Verify dry-run and one opt-in Hub dataset PR end-to-end with readback.

## Phase 5: Medallion Governance Data Plane (Bronze -> Silver -> Gold) (F01 / F07)

- [ ] Define Bronze immutable receipt schemas for `ci_hygiene`, `supply_chain_pins`, `ruleset_drift`, `provenance_audit`, `fair_citations`, `license_sbom`, `hub_dataset_health`, and `agent_eval_benchmarks`.
- [ ] Register corresponding Silver Parquet tables under `estate.governance.*` in the operator Unity Catalog (`:18081`), joined with `assets`, `candidates`, and `sources`.
- [ ] Define strict DLP public-only Gold projection allowlists and publish approved aggregate telemetry to Hugging Face Hub via OIDC (`datasets/edithatogo/dataset-estate-registry` or companion telemetry dataset).
- [ ] Index Gold public projections in local CKAN (`:5080`) via `scripts/catalogue_with_portal.sh` (`pair refresh` / `pair verify`) and confirm zero-write replay idempotency.

## Phase 6: Closed-Loop Self-Maintenance, HF Benchmarks & Release/Tap Publisher (F03 / F05 / F06)

- [ ] Connect Unity Catalog Silver drift queries to `scripts/maintenance_intake.py` -> `scripts/conductor_cycle.py` -> bounded `scripts/fleet_rollout.py` PRs under the 20-job concurrency cap.
- [ ] Publish synthetic maintenance benchmark datasets on Hugging Face Hub (extending `toolcall_synthetic` / `foi_synthetic` / `voiage_synthetic`) and wire `.github/workflows/local-integration-model-benchmark.yml` to score pinned local GGUF candidates deterministically, writing Gold metrics back to Unity Catalog + CKAN for F06 admission.
- [ ] Author `.github/workflows/reusable-release-attestation-tap.yml` (`actions/attest-build-provenance`, CycloneDX SBOM, immutable GitHub Releases, automated PR bumps for `homebrew-*`, `scoop-*`, and `authentext-distribution`).
- [ ] Complete end-to-end loop verification on at least one opted-in public consumer repository before updating `hosted_canary_verified` or `estate_rollout_verified`.

## Verification Commands

```bash
PYTHONPATH=scripts python3 scripts/sync_conductor_views.py --check
PYTHONPATH=scripts python3 -m unittest -v tests/test_conductor_runtime.py tests/test_conductor_cycle.py tests/test_policy_control_plane.py
```
