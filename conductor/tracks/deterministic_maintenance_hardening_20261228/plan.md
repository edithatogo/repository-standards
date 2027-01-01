# Implementation Plan: Deterministic GitHub Maintenance Hardening & Local Hermes Variation

## npm and privacy receiving for PRs 827 and 828

- [x] Confirm [#846](https://github.com/edithatogo/repository-standards/pull/846) received all 29 #827 files and the #828
  catalogue, configuration and evidence. Its privacy registry kept the 1,010
  received records and added the unique `61a8ddcb` occurrence. #843 already
  covered `16751f50`. The maintainer closed both drafts in favor of #846.
- [x] Verify [#849's enrolled caller](https://github.com/edithatogo/repository-standards/actions/runs/52859516636/job/163637167493)
  and [the later enrolled run](https://github.com/edithatogo/repository-standards/actions/runs/52862543983/job/163647466811).
  [#854](https://github.com/edithatogo/repository-standards/pull/854) received the bounded downloader and its own digest update.
- [x] Confirm the [distribution and starter checks](../template_consolidation_20261212/plan.md#npm-distribution-and-generated-starters-after-pr-854) and
  [full policy gate](https://github.com/edithatogo/repository-standards/actions/runs/52862543934/job/163647466504) on `f136eaed`.

The [privacy selection](../../evidence/privacy-review-qualification-846.json)
pins the received #846 action for the root workflow and matching managed template.
Downstream rollout remains separate.

Follows [workflow.md](../../workflow.md): isolated branch, failing behavioral
tests before implementation, focused validation plus full policy suite at each
milestone, and explicit phase checkpoints.

## Phase 1: Quick Wins (Hosted Workflow & Pre-Commit Hardening)

- [x] Task: Write failing policy tests for Phase 1 invariants
  - [x] Assert all hook revisions in `.pre-commit-config.yaml` are 40-char SHAs.
  - [x] Assert all `.github/workflows/*.yml` declare top-level `concurrency:` with safe `cancel-in-progress` rules.
  - [x] Assert `maintenance-hosted.yml`, `coverage-evidence.yml`, and `rust-ci.yml` do not grant top-level write permissions.
  - [x] Assert `.github/labeler.yml` matches the repository directory layout.
- [x] Task: Pin `.pre-commit-config.yaml` hook revisions to 40-char immutable SHAs (`gitleaks`, `shellcheck`, `pre-commit-hooks`).
- [x] Task: Add top-level `concurrency:` blocks to the 21 workflows missing them (`cancel-in-progress: true` only for non-mutating check/PR workflows).
- [x] Task: Scope top-level write permissions in `maintenance-hosted.yml`, `coverage-evidence.yml`, and `rust-ci.yml` down to job-level scopes.
- [x] Task: Add `.github/labeler.yml` and a SHA-pinned `actions/labeler` workflow.
- [x] Task: Phase Verification & Checkpoint (Refer to `workflow.md`)

### Reusable workflow concurrency correction, 30 December 2026

- [x] Reproduce the shared caller/ref concurrency group across 24 reusable
  workflows. GitHub gives called workflows the caller's `github.workflow`
  value, so these groups could cancel or displace each other.
- [x] Prefix each affected group with its callee name. Retain the original
  cancellation choices and all other workflow values, including permissions,
  action pins and the separate Conductor repository lock.
- [x] Verify the regression and 63 focused tests on CPython 3.15.1 with the
  declared PyYAML 6.0.4 pure Python build. Preserve the initial dependency
  failure and the separate behavioral failure before the fix.
- [x] Run the declared full suite and preserve its result: 5,090 tests,
  three failures, two errors and 154 skips. Preserve the earlier disk-full
  interruption separately. This executor has not passed the full suite.
- [x] Normalize only the expected callee prefix in the existing standard/uv
  observer parity test, retaining its whole-contract equality assertion.
  All 35 affected-module tests pass after this correction and disk recovery.
  The three Unix-socket outcomes remain unsupported executor capabilities;
  their safeguards and tests are unchanged.
- [x] Pass full-baseline and changed-path preflight, including blob-pin
  integrity, workflow hygiene, Conductor coherence and bytecode/diff checks.
- [x] Complete three independent source-panel reviews and preserve their exact
  source/tree bindings in `concurrency-panel-20261230.json`.
- [x] Collect the original hosted checks for receiving head
  `f14c833617086707ad373495822147efb4bf5a15`: all three required contexts pass;
  `policy-gate` reports 5,149 tests with zero failures/errors and 154 skips.
  Preserve the applicable Node/Docs failures, DAPANE image advisory refusal,
  and the separate zero-job public `pull_request_target` startup refusal.
- [x] Receive the existing owners' dependency, advisory and platform-policy
  resolutions, obtain passing applicable hosted checks on the final head, and
  complete ordinary protected receiving. Enforced required checks alone do
  not override the written receiving policy. Digital Equity retains its
  separately qualified producer `28404ad0200f1b4e63cb715347c0c9a5f5d3068e`;
  a later adoption needs a versioned Track 15 handoff and its own qualification.

The [source and test receipt](concurrency-20261230.json) records the exact
affected files and holds. The [hosted receiving record](concurrency-hosted-20261230.json)
preserves the distinction between source qualification, enforced-check success
and unresolved applicable failures, with a versioned handoff to their existing
owners. This source check does not claim a hosted concurrency
trial, scheduled-run acceptance, branch publication or controller commissioning.
See GitHub's [reusable workflow context](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations#github-context)
and [concurrency documentation](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency).

## Phase 2: Core Hygiene & Supply-Chain Hardening

The owner's current CI efficiency and consumer assurance continuation is recorded
in [CI efficiency and receiving](ci-efficiency-20261231.md), including bounded
ownership, failed-attempt retention and the remaining hosted acceptance gates.

- [x] Task: Write failing policy tests for stale lifecycle, `delete_branch_on_merge` alignment, and `renovate.json` validation.
- [x] Task: Add conservative stale issue/PR workflow (`actions/stale` SHA-pinned or deterministic `gh` CLI script).
- [x] Task: Resolve `delete_branch_on_merge: False` coupling between `scripts/f02_apply_settings.py` and `scripts/pr_cron_pilot.py` and update tests.
- [x] Task: Add automated conventional-commit versioning and changelog configuration (`release-please` manifest mode or `git-cliff` + `commitlint`).
- [x] Task: Add opt-in reusable dead-code / unused-dependency workflows (`vulture`, `knip`, `cargo-machete`) and extend license compliance checks to Python/Node templates.
- [x] Task: Add `renovate-config-validator` CI gate for `renovate.json` changes and inventory/retire redundant canary/pilot workflows among the 89 `.github/workflows/*.yml` files.
- [x] Task: Phase Verification & Checkpoint (Refer to `workflow.md`)

## Phase 3: Fleet-Wide Sync & AST Automation

- [x] Task: Write failing tests for expanded `managed-files/manifest.json` entries and dry-run-first `ast-grep`/`Biome`/`Ruff` autofix wrapper behavior.
- [x] Task: Expand `managed-files/manifest.json` (or `community-bootstrap` profile) to propagate `.editorconfig`, `.gitignore`, `CODEOWNERS`, `.github/ISSUE_TEMPLATE/`, and `.github/pull_request_template.md`.
- [x] Task: Add reusable deterministic `ast-grep` / `Biome` / `Ruff` autofix workflows integrated with `scripts/fleet_rollout.py` (`multi-gitter`).
- [x] Task: Add scheduled read-only consolidated F02 settings and product-metadata drift reporting (`scripts/f02_apply_settings.py` + `scripts/audit_repository_product_metadata.py`).
- [x] Task: Phase Verification & Checkpoint (Refer to `workflow.md`)

## Phase 4: Local Variation — Hermes Agent Deployment on `pleiadesnas`

- [x] Task: Add deterministic verification script/test checking required CLI binaries and blob-hash parity for `skills/github-estate-maintenance` on `pleiadesnas`.
- [x] Task: Install and pin missing deterministic CLI tools (`multi-gitter`, `pinact`, `vulture`, `knip`, `cargo-machete`, `git-cliff`, `renovate-config-validator`) into `/Volume1/Toolchains/bin/`.
- [x] Task: Wire read-only local `f02_apply_settings.py`, `audit_repository_product_metadata.py`, and `.pre-commit-config.yaml` SHA-pin drift checks into `hermes-pdsa-daily.service` / `hermes-pdsa-weekly.service`.
- [x] Task: Extend Stage 2 (`lane_failing_main.py`) and Stage 3 (`lane_issue_queue.py`) pre-checks to run deterministic `actionlint`/`zizmor`/`issue_label_triage.py` checks locally before waking any LLM.
- [x] Task: Verify baseline NAS gates (`hermes cron doctor`, `systemctl --failed` empty, skill SHA-256 parity).
- [x] Task: Phase Verification & Checkpoint (Refer to `workflow.md`)
