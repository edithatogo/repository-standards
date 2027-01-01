# Implementation plan

Baseline: `28404ad` (28 December 2026). See
[gap-analysis-20261228.md](gap-analysis-20261228.md) for full evidence.

The [1 January autonomous-maintenance reconciliation](../mini_swe_agent_consolidation_20261231/autonomous-maintenance-qualification-20270101.md)
links shared coverage, receiving and replacement work. This track remains model-free;
fleet/model readiness belongs to the existing mini-SWE/F03/F06/F07 owners.

## Phase 1: Quick Wins (low friction, zero breaking changes)

- [x] Harden `managed-files/templates/zizmor.yml` (`persist-credentials: false`), add `timeout-minutes` to the 7 `publishing/` jobs missing timeouts, and add `concurrency:` to standalone caller workflows (`templates/{data,node,python,rust}/.github/workflows/ci.yml`, `publishing/arxiv/.github/workflows/renovate-validation.yml`, `.github/workflows/grype-release-rescan.yml`).
- [x] Resolve config/doc contradictions and staleness: remove `python`/`javascript_typescript`/`go` from `openrewrite.supported_ecosystems` in `registry/toolchain-standards.json`, reconcile `templates/node/.pre-commit-config.yaml` (`biomejs/pre-commit` SHA pin matching `toolchain-standards.json`), refresh `security-insights.yml` review dates, and document intentional test-pinned Python `3.15.1`/`3.15.2`/`3.15.3` split (do not alter asserted patches).
- [x] Add SHA-256-verified `actionlint` (`kjanat/actionlint` `v1.17.1`, honoring `.github/actionlint.yaml`) to `.github/workflows/source-quality.yml`, add root `ruff.toml` with advisory `ruff format --check` (584 files pending reformat at baseline; `shfmt -d` remains advisory pending cleanup).
- [x] Add deterministic PR file-path labeling (`actions/labeler` v7.0.0 + `.github/labeler.yml` aligned with `.github/release.yml`) and a read-only/dry-run stale issue/PR audit script + workflow (`scripts/stale_items_audit.py`, `.github/workflows/stale-items-audit.yml`, exempting `external-hold`, `conformance`, `frontier`, `scientific-hold`, `do-not-merge`, `manual-review`, `hold`, `security`, `pinned`).
- [x] Port `inputs.source_path` traversal/symlink validation from `.github/workflows/reusable-opengrep-sast.yml` into `.github/workflows/reusable-osv-scanner.yml` (`scan-dir`).

## Phase 2: Core Hygiene & Supply-Chain Hardening

- [ ] Align drifted SHA pins across non-excluded workflows, actions, `managed-files/templates/`, `templates/`, and `publishing/` (preserving `tests/test_workflow_pin_coherence.py::EXCLUDED_LEGACY_PINS`), repin `zizmor-action` from `# main` to a release tag SHA, SHA-pin mutable tags in root `.pre-commit-config.yaml`, `publishing/arxiv-latex/.pre-commit-config.yaml`, and `templates/node/.pre-commit-config.yaml`, and expand root `.pre-commit-config.yaml` with deterministic hygiene hooks.
- [x] Add deterministic action-pin verification in CI: Pinact v5.0.2 is source-delivered for its scoped fleet/named-workflow set through mini-SWE Phases 4/6/7, reconciled in #895.
- [ ] Extend pin verification to the remaining applicable estate/template workflows and complete the external `edithatogo/renovate-config` `pinDigests: true` follow-up. Existing scoped checks do not establish complete coverage.
- [ ] Isolate remaining broad top-level permissions (`rust-ci.yml` `id-token: write` split into a coverage job, `scorecard.yml` and `managed-files/templates/scorecard.yml` `permissions: {}` with job-scoped grants, `maintenance-hosted.yml` job-scoped writes, `templates/{python,data}/.github/workflows/ci.yml` job-level `id-token: write`), replace uncached `cargo install cargo-llvm-cov` in `rust-ci.yml`, and pin `pytest` in `publishing/arxiv-latex/.github/workflows/required-gate.yml`.
- [ ] Reduce PR-polling cron overlap and Monday `04:xx UTC` schedule clustering across `auto-update-prs.yml`, `pr-cron-pilot.yml`, `pr-automerge-when-clean.yml`, `estate-pr-automerge.yml`, and `pr-integration-plan.yml`.
- [ ] Add deterministic license-policy checks (`actions/dependency-review-action` license rules + cross-ecosystem guidance/audit) and extend settings coverage for `security_and_analysis` flags (`vulnerability-alerts`, `automated-security-fixes`, `private-vulnerability-reporting`, secret scanning/push protection), `topics` and `description`. Preserve the received `delete_branch_on_merge: True` alignment in `f02_apply_settings.py` and `pr_cron_pilot.py`, covered by `test_deterministic_maintenance_phase2.py`; remaining settings/OpenTofu commissioning is separate.

## Phase 3: Fleet-Wide Sync & AST Automation

- [x] Activate SHA-256-verified `ast-grep scan` and `ast-grep test` in `.github/workflows/source-quality.yml`, populate `testConfigs` in `ast-grep/sgconfig.yml`, and expand deterministic rules with positive/negative test fixtures.
- [x] Pilot advisory-first dead-code and unused-dependency checks (`vulture`/`deptry` for Python, `knip` for Node/TS, `cargo-machete` for Rust) with explicit dynamic-entrypoint allowlists.
- [x] Pin/document verified `multi-gitter` rollout bundles (`scripts/fleet_rollout.py`), evaluate `copier` for newly scaffolded starters, and document/add optional Conventional Commit validation + `git-cliff`/`release-please` draft changelog configuration tied to `supply-chain-evidence.yml` (external consumer rollout and live release tagging remain gated).
