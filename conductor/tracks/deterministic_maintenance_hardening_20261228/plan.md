# Implementation Plan: Deterministic GitHub Maintenance Hardening & Local Hermes Variation

Follows [workflow.md](../../workflow.md): isolated branch, failing behavioral
tests before implementation, focused validation plus full policy suite at each
milestone, and explicit phase checkpoints.

## Phase 1: Quick Wins (Hosted Workflow & Pre-Commit Hardening)

- [ ] Task: Write failing policy tests for Phase 1 invariants
  - [ ] Assert all hook revisions in `.pre-commit-config.yaml` are 40-char SHAs.
  - [ ] Assert all `.github/workflows/*.yml` declare top-level `concurrency:` with safe `cancel-in-progress` rules.
  - [ ] Assert `maintenance-hosted.yml`, `coverage-evidence.yml`, and `rust-ci.yml` do not grant top-level write permissions.
  - [ ] Assert `.github/labeler.yml` matches the repository directory layout.
- [ ] Task: Pin `.pre-commit-config.yaml` hook revisions to 40-char immutable SHAs (`gitleaks`, `shellcheck`, `pre-commit-hooks`).
- [ ] Task: Add top-level `concurrency:` blocks to the 21 workflows missing them (`cancel-in-progress: true` only for non-mutating check/PR workflows).
- [ ] Task: Scope top-level write permissions in `maintenance-hosted.yml`, `coverage-evidence.yml`, and `rust-ci.yml` down to job-level scopes.
- [ ] Task: Add `.github/labeler.yml` and a SHA-pinned `actions/labeler` workflow.
- [ ] Task: Phase Verification & Checkpoint (Refer to `workflow.md`)

## Phase 2: Core Hygiene & Supply-Chain Hardening

- [ ] Task: Write failing policy tests for stale lifecycle, `delete_branch_on_merge` alignment, and `renovate.json` validation.
- [ ] Task: Add conservative stale issue/PR workflow (`actions/stale` SHA-pinned or deterministic `gh` CLI script).
- [ ] Task: Resolve `delete_branch_on_merge: False` coupling between `scripts/f02_apply_settings.py` and `scripts/pr_cron_pilot.py` and update tests.
- [ ] Task: Add automated conventional-commit versioning and changelog configuration (`release-please` manifest mode or `git-cliff` + `commitlint`).
- [ ] Task: Add opt-in reusable dead-code / unused-dependency workflows (`vulture`, `knip`, `cargo-machete`) and extend license compliance checks to Python/Node templates.
- [ ] Task: Add `renovate-config-validator` CI gate for `renovate.json` changes and inventory/retire redundant canary/pilot workflows among the 89 `.github/workflows/*.yml` files.
- [ ] Task: Phase Verification & Checkpoint (Refer to `workflow.md`)

## Phase 3: Fleet-Wide Sync & AST Automation

- [ ] Task: Write failing tests for expanded `managed-files/manifest.json` entries and dry-run-first `ast-grep`/`Biome`/`Ruff` autofix wrapper behavior.
- [ ] Task: Expand `managed-files/manifest.json` (or `community-bootstrap` profile) to propagate `.editorconfig`, `.gitignore`, `CODEOWNERS`, `.github/ISSUE_TEMPLATE/`, and `.github/pull_request_template.md`.
- [ ] Task: Add reusable deterministic `ast-grep` / `Biome` / `Ruff` autofix workflows integrated with `scripts/fleet_rollout.py` (`multi-gitter`).
- [ ] Task: Add scheduled read-only consolidated F02 settings and product-metadata drift reporting (`scripts/f02_apply_settings.py` + `scripts/audit_repository_product_metadata.py`).
- [ ] Task: Phase Verification & Checkpoint (Refer to `workflow.md`)

## Phase 4: Local Variation — Hermes Agent Deployment on `pleiadesnas`

- [ ] Task: Add deterministic verification script/test checking required CLI binaries and blob-hash parity for `skills/github-estate-maintenance` on `pleiadesnas`.
- [ ] Task: Install and pin missing deterministic CLI tools (`multi-gitter`, `pinact`, `vulture`, `knip`, `cargo-machete`, `git-cliff`, `renovate-config-validator`) into `/Volume1/Toolchains/bin/`.
- [ ] Task: Wire read-only local `f02_apply_settings.py`, `audit_repository_product_metadata.py`, and `.pre-commit-config.yaml` SHA-pin drift checks into `hermes-pdsa-daily.service` / `hermes-pdsa-weekly.service`.
- [ ] Task: Extend Stage 2 (`lane_failing_main.py`) and Stage 3 (`lane_issue_queue.py`) pre-checks to run deterministic `actionlint`/`zizmor`/`issue_label_triage.py` checks locally before waking any LLM.
- [ ] Task: Verify all NAS gates (`hermes cron doctor`, `fleet_provider.snapshot()`, `hermes-config-backup.service`, `local-rag-index.service`, `systemctl --failed` empty).
- [ ] Task: Phase Verification & Checkpoint (Refer to `workflow.md`)
