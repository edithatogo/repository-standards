# Sequenced Delivery Plan — Mini-SWE-Agent Consolidation

## Phase 0 — Transpiler & 39 YOLO Workflows (Complete)
- [x] Build `scripts/compile_aw.py` + `tests/test_compile_aw.py` (`#855`, `473e8ecf`).
- [x] Enable full-write mode (`dry_run: false`, `workflow_call`, scoped live triggers, repo-label filtering, `check-diff`) (`#858`, `5b1c5a46`).
- [x] Add YOLO `--write-pr` mode + deterministic-first `merge-conflict-helper` resolver + `documentation-checker` canary (`#859`, `933ca199`).
- [x] Roll out Batches 1–5 across 38 remaining Tier 1 + Tier 2 templates (`#861`–`#865`). Defer 17 Tier 3 community/digest templates.
- [x] Cancel 38 wedged `pending` runs on legacy `merge-conflict-reconcile.yml` and dismiss stale code-scanning alerts `#124` and `#125`.

## Phase 1 — Open SWE Hook Cherry-Picks (Prereq: Phase 0)
- [x] Pre-turn-1 hydration hook in `scripts/compile_aw.py`: embed budgeted `AGENTS.md` excerpt + PR/issue `comments` (and PR `reviews`) in `$RUNNER_TEMP/context.json`.
- [x] `ToolErrorMiddleware`-style compact recovery nudge in generated `config/mini-swe-agent/*.yaml`.
- [x] Deterministic `THREAD_ID` marker comment-update hook and `open_pr_if_needed` branch-reuse hook (`agent/<slug>-pr-<N>`) in `_build_publish_script`.
- [x] Regenerate affected `agent-*.yml` workflows and verify with `unittest`, `zizmor`, `actionlint`, and `policy-gate`.

## Phase 2 — Deep Agents Hook Cherry-Picks (Prereq: Phase 1)
- [x] `FilesystemMiddleware`-style tool-output spill hook (`$RUNNER_TEMP/tool_outputs/`) for outputs >8k chars so full logs remain searchable via `rg`/`sed`.
- [x] Progressive `.agents/skills/*/SKILL.md` frontmatter index hook in `$RUNNER_TEMP/context.json`.
- [x] Verify token budgets and step completion across representative 4B and 9B workflows (live dry-runs `53114777347` 4B and `53114779917` 9B both succeeded end-to-end after `#880`).

## Phase 3 — Layer B State-Machine Consolidation (Prereq: Phases 1–2 live-validated + SHA-pin renewal plan)
- [x] Inventory all SHA-pinned `scripts/merge_conflict_*.py`, `scripts/issue_lifecycle*.py`, `scripts/maintenance_*.py`, and `scripts/conductor_*.py` entries in `profiles/opengrep-frozen-admissions.json`.
- [ ] Retire superseded claim-journal/canary/qualification scaffolding replaced by Layer A YOLO workflows (Wave 1 deleted 4 dead script/test pairs in `#879`, `-888` net LOC; remaining active/pinned scripts gated on coordinated `profiles/opengrep-frozen-admissions.json` SHA-pin renewal — see `layer-b-retirement-audit.md` and `upstream-oss-wave4-6-audit.md`).
- [ ] Unify surviving multi-run state (`conductor_cycle.py` + `issue_lifecycle_coordinator.py` + `maintenance_state.py`) onto a single stdlib `sqlite3` checkpoint/resume contract (`scripts/agent_checkpoint_store.py` landed in `#879` with WAL + `BEGIN IMMEDIATE` + `interrupt`/`resume`; caller migration gated on coordinated `profiles/opengrep-frozen-admissions.json` SHA-pin renewal).

## Phase 4 — Upstream-OSS Custom-Code Deletion Waves (Prereq: Phase 0; incremental, lowest-risk / highest-LOC first)
- [x] Wave 1: Add ~35-line `push: main` sequential PR merge-train workflow (using `secrets.GH_PAT` + `gh pr merge --auto`); simplify `auto-update-prs.yml` / `pr_automerge_guard.py`.
- [x] Wave 2: Add SHA-verified `suzuki-shunsuke/pinact` v5.0.2 check scoped to `agent-*.yml` and `pinact-verify.yml` (`#881`, `7f5747dd`, zero legacy false positives).
- [x] Wave 3: Confirmed `actions/stale@v9.1.0`, `actions/labeler@v7.0.0`, and `delete_branch_on_merge=true` live; deleted redundant `stale-items-audit` trio (`-578` LOC). Retained `stale_branch_audit.py` and `issue_label_triage.py` until Layer B callers migrate (see `upstream-oss-wave4-6-audit.md`).
- [x] Wave 4: Confirmed `scripts/fleet_rollout.py` (`lindell/multi-gitter`) + `renovate.json` live; documented why pinned/wired rollout scripts stay intact pending Phase 3 SHA-pin renewal (see `upstream-oss-wave4-6-audit.md`).
- [x] Wave 5: Confirmed `anchore/syft`, `anchore/grype`, `actions/attest-build-provenance`, `google/osv-scanner`, and `gitleaks` live; documented why estate/policy scripts (`build_dependency_graph.py`, `release_supply_chain.py`, `secrets_scan.py`) remain intact (see `upstream-oss-wave4-6-audit.md`).
- [x] Wave 6: Evaluated `copier-org/copier` (new scaffolds only) and OpenTofu `integrations/terraform-provider-github` (recommended follow-on `infra/github-settings/` track) vs `github/safe-settings` and `f02_enforcement_policy.py` (see `upstream-oss-wave4-6-audit.md`).
