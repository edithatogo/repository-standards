# Upstream-OSS Waves 3–6 & Phase 3 SHA-Pin Audit (1 January 2027)

Concise repository-verified disposition for Phase 4 Waves 3–6 and the remaining
Phase 3 Layer B consolidation items in `edithatogo/repository-standards`.

## Wave 3 — Stale & Label Cleanup (`-578` LOC deleted)

- **Already live via upstream OSS / native GitHub:**
  - `.github/workflows/stale.yml` (`actions/stale@5bef64f19d7facfb25b37b414482c7164d639639 # v9.1.0`)
  - `.github/workflows/pr-labeler.yml` (`actions/labeler@bf12e9b00b37c5c0ca2b87b79b2daf7891dbda13 # v7.0.0`)
  - `agent-auto-label.yml` and `agent-auto-triage.yml` (Layer A YOLO workflows)
  - Live repository setting `delete_branch_on_merge=true` confirmed on GitHub (note: `scripts/f02_apply_settings.py` still sets `STANDARD_REPO_PATCH["delete_branch_on_merge"] = False`, asserted by `tests/test_deterministic_maintenance_phase2.py`; untouched here).
- **Deleted in this wave (zero callers in `scripts/`, `managed-files/`, `profiles/`, or other `tests/`):**
  - `.github/workflows/stale-items-audit.yml` (88 LOC)
  - `scripts/stale_items_audit.py` (344 LOC)
  - `tests/test_stale_items_audit.py` (146 LOC)
- **Retained pending coordinated Layer B retirement:**
  - `scripts/stale_branch_audit.py` (1,248 LOC) — still referenced by `managed-files/maintenance/standards-automation.yml.in`, `.github/workflows/stale-branch-audit.yml`, and `tests/test_github_api.py`.
  - `scripts/issue_label_triage.py` (714 LOC) — still imported by `scripts/maintenance_event_receipt.py`, `scripts/maintenance_intake.py`, `managed-files/maintenance/standards-automation.yml.in`, and `tests/test_github_api.py`.

## Wave 4 — Multi-Repo Fan-Out (`multi-gitter` + `renovate`)

- **Already live:**
  - `scripts/fleet_rollout.py` + `docs/fleet-multi-gitter.md` wrapping `lindell/multi-gitter` (dry-run default, `-C 4`, `--skip-forks`, `--merge-type squash`).
  - `renovate.json` + `.github/workflows/renovate-config-validator.yml`.
- **Retained pending Phase 3 SHA-pin renewal:**
  - `scripts/maintenance_adoption.py` (460 LOC, SHA-pinned in `profiles/opengrep-frozen-admissions.json`), `scripts/maintenance_rollout.py` (243 LOC), `scripts/maintenance_delivery.py` (629 LOC), and `scripts/managed_remediation_canary.py` (687 LOC) remain wired into `.github/workflows/managed-remediation.yml`, `.github/workflows/estate-conformance.yml`, and SHA-pinned `scripts/issue_lifecycle_coordinator.py`. Retire only alongside coordinated digest renewal.

## Wave 5 — Supply-Chain & Secrets OSS

- **Already live in `.github/workflows/` / `.github/actions/`:**
  - `anchore/syft` (SBOM generation, e.g. `supply-chain-evidence.yml`, `offline-image-qualification.yml`)
  - `anchore/grype` (`.github/actions/grype-scan`, `.github/actions/grype-snapshot`, `grype-release-rescan.yml`)
  - `actions/attest-build-provenance` (10 workflow references)
  - `google/osv-scanner` (`reusable-osv-scanner.yml`)
  - `gitleaks` (secrets scanning)
- **Audited bespoke scripts (not drop-in duplicates of single-repo OSS scanners):**
  - `scripts/build_dependency_graph.py` (1,456 LOC) — cross-repo public estate dependency graph consumed by `.github/workflows/estate-dependency-graph.yml`.
  - `scripts/release_supply_chain.py` (1,052 LOC) — policy contract wired into `scripts/run_policy_gate.py`, `scripts/native_release_profile.py`, `f05-supply-chain-canary.yml`, and `supply-chain-evidence.yml`.
  - `scripts/secrets_scan.py` (676 LOC) — custom privacy/publication scanner wired into `scripts/run_policy_gate.py`, `scripts/privacy_guard.py`, and 25+ privacy qualification test modules.
  - All three remain intact.

## Wave 6 — Template Sync & Repository Settings Evaluation

- **Template sync (`copier-org/copier` vs `create_project.py` + `audit_estate_conformance.py`):**
  - **Recommendation:** Adopt `copier` selectively for **new** downstream project scaffolds (`copier copy` / `copier update`). Keep `scripts/fleet_rollout.py` (`multi-gitter`) for existing 80+ repositories to avoid forcing `.copier-answers.yml` migration churn across the estate.
- **Repository settings & rulesets (OpenTofu `integrations/terraform-provider-github` vs `github/safe-settings` vs `f02_enforcement_policy.py` [3,786 LOC]):**
  - **Recommendation:** Use **OpenTofu + `integrations/terraform-provider-github`** in a dedicated `infra/github-settings/` follow-on track (declarative HCL with `tofu plan`/`tofu apply` in GitHub Actions, no persistent `safe-settings` GitHub App to operate). Gate retirement of `f02_enforcement_policy.py` and `f02_apply_settings.py` on `tofu import` of existing rulesets and branch protections with zero drift.

## Phase 3 — OpenGrep SHA-Pin Renewal Gate

All surviving multi-run state consolidation targets and key Layer B rollout scripts are SHA-pinned in `profiles/opengrep-frozen-admissions.json` (OpenGrep `1.33.1`):

- `scripts/conductor_cycle.py` (1,696 LOC — 7 pin hits)
- `scripts/issue_lifecycle_coordinator.py` (407 LOC — 1 pin hit)
- `scripts/maintenance_state.py` (374 LOC — 1 pin hit)
- `scripts/merge_conflict_wakeups.py` (369 LOC — pinned)
- `scripts/maintenance_adoption.py` (460 LOC — pinned)

Migrating callers onto `scripts/agent_checkpoint_store.py` (landed in `#879`) or deleting SHA-pinned Layer B scripts requires a dedicated coordinated `profiles/opengrep-frozen-admissions.json` digest-renewal PR outside this change.
