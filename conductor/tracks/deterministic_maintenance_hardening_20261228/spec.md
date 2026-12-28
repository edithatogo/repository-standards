# Specification: Deterministic GitHub Maintenance Hardening & Local Hermes Variation

## Overview

Close the deterministic maintenance gaps identified in the 2026-12-28 read-only
audit of `edithatogo/repository-standards` (`a5f4bb0`) across two aligned
execution environments:

1. **Central / Hosted (`ubuntu-latest` free-tier GitHub Actions)** — zero paid
   enterprise tiers, zero AI/LLM dependencies for deterministic stages.
2. **Local Variation (`pleiadesnas` via Hermes Agent)** — deterministic-first
   CLI, systemd timer, and Hermes cron execution that offloads work from the
   20-job GitHub Actions free-tier concurrency cap and gates any subsequent
   agentic stages strictly behind deterministic checks.

## Functional Requirements

### A. Central Repository & Hosted Hardening (Phases 1–3)

#### Phase 1: Quick Wins
1. Pin all mutable hook revisions in `.pre-commit-config.yaml` (`gitleaks`,
   `jumanjihouse/pre-commit-hooks`, `pre-commit/pre-commit-hooks`) to 40-char
   immutable commit SHAs.
2. Add top-level `concurrency:` blocks to the 21 workflows missing them
   (`coverage-evidence.yml`, `data-ci.yml`, `docs-ci.yml`,
   `grype-release-rescan.yml`, `latex-ci.yml`, `maintenance-hosted.yml`,
   `node-ci.yml`, `python-ci.yml`, `python-quality.yml`, `python-test.yml`,
   `reusable-ai-sec-apple.yml`, `reusable-ai-sec-dapane.yml`,
   `reusable-ai-sec-pipeline.yml`, `reusable-merge-conflict-reconcile-uv.yml`,
   `reusable-merge-conflict-reconcile.yml`, `reusable-opengrep-sast.yml`,
   `reusable-repository-maintenance.yml`, `rust-audit.yml`, `rust-ci.yml`,
   `rust-dependency-policy.yml`, `typst-ci.yml`), using `cancel-in-progress: true`
   only for non-mutating check/PR workflows.
3. Move top-level write permissions in `maintenance-hosted.yml`
   (`contents`, `pull-requests`, `issues`), `coverage-evidence.yml`
   (`id-token`), and `rust-ci.yml` (`id-token`) down to job-level scopes with
   top-level `permissions: {}` or `contents: read`.
4. Add `.github/labeler.yml` and a SHA-pinned `actions/labeler` workflow for
   deterministic path-based PR labeling alongside `issue-label-triage.yml`.

#### Phase 2: Core Hygiene & Supply-Chain Hardening
5. Add conservative stale issue/PR lifecycle management (`actions/stale` or a
   deterministic `gh` CLI workflow) and reconcile the
   `delete_branch_on_merge: False` coupling between
   `scripts/f02_apply_settings.py` and `scripts/pr_cron_pilot.py`.
6. Add automated conventional-commit versioning and changelog tooling
   (`release-please` in manifest mode, or `git-cliff` + `commitlint`) to replace
   manual `CHANGELOG.md` updates.
7. Add opt-in reusable deterministic dead-code / unused-dependency workflows
   (`vulture` for Python, `knip` for JS/TS, `cargo-machete` for Rust) and
   extend license compliance checks to Python and Node templates.
8. Add a `renovate-config-validator` CI gate for `renovate.json` changes and
   rationalize overlapping legacy/canary workflows among the 89 workflows in
   `.github/workflows/`.

#### Phase 3: Fleet-Wide Sync & AST Automation
9. Expand `managed-files/manifest.json` (or `community-bootstrap` profile) to
   propagate `.editorconfig`, `.gitignore`, `CODEOWNERS`,
   `.github/ISSUE_TEMPLATE/`, and `.github/pull_request_template.md`
   idempotently across public downstream repositories.
10. Add reusable deterministic `ast-grep` / `Biome` / `Ruff` autofix workflows
    paired with `scripts/fleet_rollout.py` (`multi-gitter`) for bounded,
    dry-run-first cross-repo structural migrations.
11. Schedule consolidated read-only F02 settings and product-metadata drift
    reporting (`scripts/f02_apply_settings.py` +
    `scripts/audit_repository_product_metadata.py`).

### B. Local Variation — Hermes Agent Deployment on `pleiadesnas` (Phase 4)

Each central deterministic control maps to a local NAS equivalent so routine
maintenance runs with zero Actions runner pressure and gates agentic follow-up:

| Control Area | Central (`ubuntu-latest`) | Local NAS (`pleiadesnas` / Hermes Agent) |
|---|---|---|
| Actions/workflow hygiene | `zizmor.yml`, `actionlint.yaml`, SHA pinning | `/Volume1/Toolchains/bin/{actionlint,zizmor}` + `pinact` pre-flight check |
| Secrets / SAST / SBOM | `privacy-secrets.yml`, `reusable-opengrep-sast.yml`, `grype-scan`, `cargo-lock-sbom` | `/Volume1/Toolchains/bin/{gitleaks,opengrep,syft,grype}` |
| Formatting / AST | `python-quality.yml`, `ast-grep/`, `tooling/openrewrite/` | `/Volume1/Toolchains/bin/{ruff,ast-grep,typos,prek}` + `multi-gitter` wrapper (`fleet_rollout.py`) |
| Dead code / releases | Opt-in `vulture` / `knip` / `cargo-machete` / `git-cliff` | Install pinned CLI binaries into `/Volume1/Toolchains/bin/` |
| Actions cap & pruning | Single-job central workflows | `github-prune-runs.timer` running `/Volume1/Toolchains/bin/prune-unneeded-runs.py --apply` |
| Settings & metadata drift | `f02-enforcement-canary.yml`, `product-metadata-audit.yml` | Dry-run drift report appended to `hermes-pdsa-daily.service` |
| Sequential estate queue | `estate-pr-automerge.yml`, `estate-merge-conflicts.yml`, `issue-label-triage.yml` | Hermes cron: Stage 1 (`github-pr-ci-maintainer`, `lane-github-merge-conflicts`) → Stage 2 (`lane-failing-main-actions` via `lane_failing_main.py`) → Stage 3 (`lane-github-issues-queue` via `lane_issue_queue.py` calling `issue_label_triage.py`) |
| RAG & config safety | Repo docs in git | `local-rag-index.timer`, `hermes-config-backup.timer`, `fleet_provider.py` read-only circuit breaker |

NAS-specific requirements:
12. Provision and version-pin missing deterministic CLI tools (`multi-gitter`,
    `pinact`, `vulture`, `knip`, `cargo-machete`, `git-cliff`,
    `renovate-config-validator`) into `/Volume1/Toolchains/bin/`.
13. Sync `skills/github-estate-maintenance` from `repository-standards` `main`
    to `/var/lib/hermesagent/hermes/skills/` (already synced at `a5f4bb0`) and
    verify blob hash parity during `hermes-pdsa-weekly.service`.
14. Keep all NAS maintenance scripts **dry-run by default**, **public repos
    only** (non-fork, non-archived), respecting `rare-venomics#228` human review
    hold and `fleet_provider.py`'s circuit breaker before waking any LLM.
15. Never overwrite `config.yaml`'s `model` via `hermes-model-eval.timer` while
    pinned to `google-ai-ultra / gemini-helium`.

## Non-Functional Requirements

- **100% deterministic stages:** Zero cloud LLM calls or paid SaaS APIs in
  pre-checks, triage, audits, pinning, linting, or drift reporting.
- **Safety:** Never bypass branch protection, never run `git rebase -i`, never
  push directly to `main`, never push to private repositories while private
  Actions spending limits apply.
- **Idempotency:** Repeated runs produce zero duplicate PRs or commits.
- **Free-tier budget:** Stay well under GitHub's 20 concurrent job account cap.

## Acceptance Criteria

- All 89 workflows and 10 composite actions remain 100% SHA-pinned;
  `.pre-commit-config.yaml` is 100% SHA-pinned.
- 0 workflows lack top-level `concurrency:` (mutating jobs use
  `cancel-in-progress: false`).
- 0 workflows grant unnecessary top-level write permissions.
- Deterministic policy tests pass under `conductor/workflow.md`'s validation
  command (`PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v`).
- On `pleiadesnas`, `hermes cron doctor` reports no actionable errors,
  `fleet_provider.snapshot()` validates all 4 core maintenance lanes, Stage 2
  and Stage 3 scripts run deterministically before waking any agent, and
  `hermes-config-backup.service` passes.

## Out of Scope

- Enabling GitHub Organization-only features (`Safe-Settings`, Org rulesets).
- Modifying private repositories or releasing `rare-venomics#228` hold.
- Changing Hermes's primary LLM provider (`google-ai-ultra / gemini-helium`).
