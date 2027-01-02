# Delivery Plan: Declarative Estate Standards Recipes

Central source implementation is distinct from downstream estate rollout.

- [x] **Phase 0:** Branch setup, coordinating issue #928, Conductor track creation, and `origin/main` (`3d3bd70`) reconciliation
- [x] **Phase 1:** Declarative recipe schema (`schemas/standards-recipe-v1.schema.json`), catalog (`profiles/standards-recipes.json`), resolver (`scripts/standards/resolve_recipes.py`), dispatcher (`.github/workflows/reusable-standards-recipe.yml`), and docs (`docs/declarative-standards-recipes.md`)
- [x] **Phase 2 (Rec #1):** CI concurrency, path-filtering, and staggered-cron auditor (`scripts/standards/audit_ci_hygiene.py`)
- [x] **Phase 3 (Rec #2):** Single-source metadata sync (`scripts/standards/sync_citation_metadata.py`)
- [x] **Phase 4 (Rec #3):** Unified solo-maintainer repo settings & rulesets-as-code (`scripts/standards/enforce_estate_baseline.py`)
- [x] **Phase 5 (Rec #4):** OIDC trusted publishing + SBOM/attestation workflow (`.github/workflows/reusable-publish-artifact.yml`)
- [x] **Phase 6 (Rec #5):** Uniform 5-target `justfile` task runner contract (`scripts/standards/check_task_runner.py`)
- [x] **Phase 7 (Rec #6):** Hybrid README contract checker (`scripts/standards/check_readme_contract.py`) + local-agent fixer config (`configs/mini-swe-agent/readme-contract-fixer.yaml`)
- [x] **Phase 8 (Rec #7 & #8):** Renovate governance, frozen-environment exclusions, SPDX/REUSE, and FAIR² Croissant checker (`scripts/standards/check_renovate_and_rights.py`)
- [x] **Phase 9:** Workflow pairing registry updates, offline unit tests (`tests/test_standards_recipes.py`), lint/YAML verification, and central PR
- [ ] **Downstream Rollout (separate gate):** Paced consumer adoption of `.github/standards.json` + thin `.github/workflows/standards.yml` callers
