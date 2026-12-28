# Deterministic GitHub Maintenance Gap Analysis (28 December 2026)

Baseline commit: `28404ad` (working tree clean; zero mutating API calls during audit).  
Scope: 100% deterministic, rule-based, AST/LST-based, CLI-based, and policy-as-code solutions runnable on free-tier `ubuntu-latest`/`ubuntu-24.04` runners or local CLI. Non-deterministic local-LLM workflows (`local-agent-maintenance.yml`, `local-ai-pr-*.yml`) are out of scope.

## Repository Inventory Snapshot

- `.github/workflows/`: 89 workflows (25 `schedule:`, 25 `workflow_call:`).
- `.github/actions/`: 10 composite actions.
- `managed-files/`: `manifest.json`, 3 `.in` templates (`managed-files/maintenance/`), 7 template workflows (`managed-files/templates/`).
- `templates/`: 7 starters (`python`, `data`, `node`, `docs`, `latex`, `rust`, `typst`), 16 workflow files.
- `publishing/`: 3 publication templates (`arxiv`, `arxiv-latex`, `project-pages`), 12 workflow files.
- Existing deterministic controls: `renovate.json`, `renovate/default.json`, `.pre-commit-config.yaml`, `.github/actionlint.yaml`, `security-insights.yml`, `ast-grep/`, `tooling/openrewrite/`, `opengrep/`, `privacy/`, `.github/release.yml`, `scripts/f02_apply_settings.py`, `scripts/f02_enforcement_policy.py`, `scripts/fleet_rollout.py`, `scripts/audit_estate_conformance.py`, `scripts/audit_community_bootstrap.py`, `scripts/audit_repository_product_metadata.py`, `scripts/agent_preflight.py`, `scripts/issue_label_triage.py`, `scripts/stale_branch_audit.py`.

## 5-Pillar Gap Analysis Matrix

| Pillar | Capability | Status | Evidence | Recommended Deterministic Tooling | Effort |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1. Repo Settings & Policy | Branch protection / GitHub Rulesets | Partial | `scripts/f02_enforcement_policy.py`, `scripts/audit_estate_conformance.py` | Extend `gh api` ruleset drift checks against rendered F02 tiers (preserving personal-account limits) | Med |
| 1. Repo Settings & Policy | Repo metadata & feature standardization | Partial | `scripts/f02_apply_settings.py` (`delete_branch_on_merge: False` for `scripts/pr_cron_pilot.py`), `scripts/audit_repository_product_metadata.py` | Extend `f02_apply_settings.py` with `topics`/`description`/`homepage` drift checks | Low |
| 1. Repo Settings & Policy | Security posture enforcement | Partial | `scripts/estate_audit_credential.py`, `scripts/repo_hygiene_audit.py` (alerts only) | Add `gh api` checks/reconcilers for `vulnerability-alerts`, `automated-security-fixes`, `private-vulnerability-reporting`, `security_and_analysis` | Med |
| 1. Repo Settings & Policy | Policy-as-code / drift detection | Partial | `scripts/f02_apply_settings.py`, `.github/workflows/estate-conformance.yml` | Wire dry-run `f02_apply_settings.py` drift reporting into scheduled audit; retain `gh api` over org-only Safe-Settings/Allstar | Med |
| 2. Dependency & Supply-Chain | Automated dependency updates | Partial | `renovate.json`, `renovate/default.json` | Keep Renovate; add deterministic checksum helper for Typst/Typstyle sidecars; audit external `edithatogo/renovate-config` | Low |
| 2. Dependency & Supply-Chain | Immutable GitHub Actions SHA pinning | Partial | Active workflows SHA-pinned (`tests/test_workflow_pin_coherence.py`); `pinact` not run in CI; root `.pre-commit-config.yaml` uses tags | Enforce `pinact run --check` (or static verifier), SHA-pin `.pre-commit-config.yaml`, enable `pinDigests: true` globally in Renovate preset | Low |
| 2. Dependency & Supply-Chain | CI workflow security hardening & static analysis | Partial | `.github/workflows/zizmor.yml` (`# main` ref), `managed-files/templates/zizmor.yml:22` (missing `persist-credentials: false`), `.github/actionlint.yaml` not invoked in root CI | Add SHA-256-verified `actionlint` to `source-quality.yml`; repin `zizmor-action` to release tag; fix `persist-credentials: false` | Low |
| 2. Dependency & Supply-Chain | License compliance & SBOM generation | Partial | SBOMs strong (`supply-chain-evidence.yml`, `grype_scan.py`, `cargo-lock-sbom`); license allowlist only in Rust (`deny.toml`) | Configure `actions/dependency-review-action` license rules and cross-ecosystem license/SPDX checks | Med |
| 3. Code Quality, Formatting & AST | Deterministic formatting & linting | Partial | `python-quality.yml` (`ruff check .`, no root config, no `ruff format --check`); `source-quality.yml` (`shfmt -d` advisory); `templates/node/` lacks Biome/Oxlint | Add root `ruff.toml`/`pyproject.toml` + `ruff format --check`, promote `shfmt -d`, align `templates/node/` with `toolchain-standards.json` | Low |
| 3. Code Quality, Formatting & AST | AST-based structural refactoring & autofixes | Partial | `ast-grep/` (2 rules, `testConfigs: []`, no CI job); `tooling/openrewrite/` (Apache-2.0 Gradle only); `reusable-opengrep-sast.yml` (read-only) | Wire `ast-grep scan` + `ast-grep test` into `source-quality.yml`, expand rules/tests, fix `openrewrite.supported_ecosystems` contradiction | Med |
| 3. Code Quality, Formatting & AST | Dead code & unused dependency detection | Missing | Docs only (`docs/language-maintenance-assurance.md`, `docs/scientific-native.md`) | Pilot advisory-first `vulture`/`deptry` (Python), `knip` (Node/TS), `cargo-machete` (Rust) | Med |
| 4. Fleet-Wide File & Template Sync | Baseline governance/config file propagation | Partial | `managed-files/manifest.json`, `scripts/audit_community_bootstrap.py`; starters lack `.github/ISSUE_TEMPLATE/`, `templates/latex/` lacks PR template, starters lack `zizmor.yml` | Clarify account inheritance contract; evaluate PR template & `zizmor.yml` parity; keep `CODEOWNERS` approval-free per `AGENTS.md` | Low |
| 4. Fleet-Wide File & Template Sync | Cross-repo mass-migration capability | Partial | `scripts/fleet_rollout.py` (`multi-gitter` local CLI), `scripts/create_project.py` | Pin `multi-gitter` version/checksum; evaluate `copier` for newly scaffolded starters | High |
| 4. Fleet-Wide File & Template Sync | Drift detection & idempotent PR creation | Partial | `estate-conformance.yml`, `maintenance_inventory.py`; F03 apply gated | Pair read-only drift matrix with reproducible `fleet_rollout.py` bundles | High |
| 5. PR, Issue & Branch Lifecycle | Automated PR branch updating, rebasing & merging | Implemented | `auto-update-prs.yml`, `pr-automerge-when-clean.yml`, `estate-pr-automerge.yml`, `pr-cron-pilot.yml`, `pr-integration-plan.yml` | Consolidate/stagger the 5 overlapping PR-polling cron workflows | Low |
| 5. PR, Issue & Branch Lifecycle | Stale issue/PR cleanup & branch deletion | Partial | `stale-branch-audit.yml` + `scripts/stale_branch_audit.py`; no stale issue/PR workflow | Add dry-run-first stale issue/PR audit script/workflow with governance exemptions | Low |
| 5. PR, Issue & Branch Lifecycle | Deterministic labeling | Partial | `issue-label-triage.yml` (issue titles only) | Add SHA-pinned `actions/labeler` + `.github/labeler.yml` aligned with `.github/release.yml` | Low |
| 5. PR, Issue & Branch Lifecycle | Automated versioning, changelog & release publishing | Partial | `.github/release.yml`, `CHANGELOG.md`; no release PR/tag automation | Evaluate `git-cliff` / `release-please` with Conventional Commits + `supply-chain-evidence.yml` | Med |

## Reconciled Nuances (Post-Audit Verification)

- **Legacy pin allowlist:** `tests/test_workflow_pin_coherence.py::EXCLUDED_LEGACY_PINS` explicitly permits legacy SHAs in `offline-image-qualification.yml`, `reusable-ai-sec-dapane.yml`, `reusable-ai-sec-pipeline.yml`, and `opengrep-explicit-targets-canary.yml` to avoid unnecessary offline image rebuilds and PR #490/#494 conflicts. Pin convergence must preserve those exclusions until their owning tracks authorize rebuilds.
- **Branch deletion setting:** `scripts/f02_apply_settings.py` keeps `delete_branch_on_merge: False` to preserve the contract asserted by `scripts/pr_cron_pilot.py::settings_verified()`. Changing that requires coordinated updates in both places.
- **`CODEOWNERS`:** Omitted intentionally across this repository and starters under the solo-maintainer operating model in `AGENTS.md`.
- **`pull_request_target` triggers:** The 4 `merge-conflict-reconcile.yml` template/publishing files annotate `# zizmor: ignore[dangerous-triggers]`, restrict permissions to read-only, and execute central source only. Retain under regression checks.
