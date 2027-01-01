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
- [x] Wave 3: Confirmed `actions/stale@v9.1.0`, `actions/labeler@v7.0.0`, and `delete_branch_on_merge=true` live; deleted redundant `stale-items-audit` trio (`-578` LOC, `#883`, `b5f041e0`). Retained `stale_branch_audit.py` and `issue_label_triage.py` until Layer B callers migrate (see `upstream-oss-wave4-6-audit.md`).
- [x] Wave 4: Confirmed `scripts/fleet_rollout.py` (`lindell/multi-gitter`) + `renovate.json` live; documented why pinned/wired rollout scripts stay intact pending Phase 3 SHA-pin renewal (see `upstream-oss-wave4-6-audit.md`).
- [x] Wave 5: Confirmed `anchore/syft`, `anchore/grype`, `actions/attest-build-provenance`, `google/osv-scanner`, and `gitleaks` live; documented why estate/policy scripts (`build_dependency_graph.py`, `release_supply_chain.py`, `secrets_scan.py`) remain intact (see `upstream-oss-wave4-6-audit.md`).
- [x] Wave 6: Evaluated `copier-org/copier` (new scaffolds only) and OpenTofu `integrations/terraform-provider-github` (recommended follow-on `infra/github-settings/` track) vs `github/safe-settings` and `f02_enforcement_policy.py` (`#883`, see `upstream-oss-wave4-6-audit.md`).
- [x] Activated live triggers and reachable idempotent write invocations across all `agent-*.yml` workflows (`#884`, `d662ffd9`).

## Phase 5 — Operational Hardening, Live Write Verification & Estate Rollout (Prereq: Phase 4)
- [x] Phase 5a (Immediate P0/P1 Unblockers (`#886`, `a67b01d8`, 32 live `agent:*` labels seeded) — `G1`, `G2`, `G3`, `G7`): Switch PR-creating publish steps to `GH_TOKEN: ${{ secrets.GH_PAT || github.token }}` + declare `workflow_call.secrets.GH_PAT`; set `fetch-depth: 0` on 5 history-dependent workflows; delete redundant `agent-stale-issue-closer`; add pure-Python `scripts/compile_aw.py --list-labels` and seed missing `agent:*` labels on `edithatogo/repository-standards`.
- [x] Phase 5b (Live E2E Write Verification — `G4`, runs `53140494764` `agent-cve-tracker` and `53140497597` `agent-setup-validator`): Run and record 1 comment+label canary and 1 PR-creating canary (`dry_run: false`) proving required CI checks trigger on agent-opened PRs and feed `pr-merge-chain.yml`.
- [x] Phase 5c (Downstream Estate Rollout — `G5`, octopus-merged from `#887`): Add `managed-files/templates/agent-fleet-caller.yml` (`workflow_call` pinned to reviewed SHA) and propagate to active `edithatogo/*` repos via `scripts/fleet_rollout.py` (`multi-gitter`).
- [x] Phase 5d (Action-to-Name Fidelity & CI-Failure Fixer — `G6`, `G8`, octopus-merged from `#889`, `agent:ci-failure-fixer` seeded): Add deterministic post-step mutations for `auto-assign-reviewer` (`--add-reviewer`), `milestone-assigner` (`--milestone`), `duplicate-detector` / `security-review-requester` labels, and add `agent-ci-failure-fixer` (`mini-swe-agent` 9B edit+PR).
- [x] Phase 5e (Settings Drift & Signed Commits — `G8`, octopus-merged from `#888` & `#889`): Stand up OpenTofu `infra/github-settings/` + reconcile F02 `delete_branch_on_merge`, and add optional GraphQL `createCommitOnBranch` signing for downstream repos enforcing `required_signatures`.
- [x] Phase 5f (Bidirectional Deterministic <-> Agentic Pairing): Added `config/workflow-pairing-registry.json`, `.github/workflows/deterministic-agent-escalation.yml` (`workflow_run` router capped at 40 active workflows and `<12` active runs), uniform `steps.prepare.outputs.needs_agent != 'false'` pre-gate + `preceding_deterministic_workflow` hydration across all 39 `agent-*.yml` workflows, and `tests/test_workflow_pairing.py`.
- [x] Phase 5g (Tier 1/2 Deterministic Maximization): Added native `.github/CODEOWNERS`, `.github/workflows/deterministic-health-suite.yml` (`reusable-vulture` + `reusable-osv-scanner`), `.github/workflows/opentofu-validate.yml` (`opentofu/setup-opentofu`), and `.github/workflows/changelog-preview.yml` (`orhun/git-cliff-action`), all registered in `config/workflow-pairing-registry.json` (`107` deterministic <-> `39` agentic).

## Phase 6 — Operational Polish, Pre-Scan Context, Docs Sync & Estate Rollout (Prereq: Phase 5)
- [x] Phase 6a (`#892` / `e68d680a`): Add deterministic `deterministic_scan` pre-hydration for repo-wide CVE/dependency/setup agents, harden `upsert_comment()` with `jq -r --arg marker "$MARKER"`, and extend `pinact-verify.yml` to cover `deterministic-agent-escalation.yml`, `deterministic-health-suite.yml`, `opentofu-validate.yml`, and `changelog-preview.yml`.
- [x] Phase 6b (`#892` / `e68d680a`): Sync `README.md`, `docs/agent-workflows-standard.md` (moved out of OpenGrep SHA-pinned `docs/local-agentic-maintenance-standard.md`), and `docs/interface-reference.md` with the 4-layer architecture map, `config/workflow-pairing-registry.json` (`107` ↔ `39`), `agent-fleet-caller.yml`, `agent-ci-failure-fixer.yml`, and `infra/github-settings/`.
- [x] Phase 6c (code merged `#893`; live canary re-verification pending post-merge): Remediate empty `if/fi` pre-gate in repo-context `agent-*.yml`, restore OpenGrep-pinned `docs/local-agentic-maintenance-standard.md` bytes, and scope `deterministic-agent-escalation.yml` to `branches: [main]` with 40 priority core workflows.
- [ ] Phase 6d: Downstream estate rollout via `scripts/fleet_rollout.py` (`multi-gitter`) deploying pinned `agent-fleet-caller.yml`, `pr-merge-chain.yml`, `.github/CODEOWNERS`, and `agent:*` labels + OpenTofu remote backend and `tofu import`.
- [ ] Phase 6e: Consolidate `*-privacy-qualification` / `*-canary` workflow sprawl, retire wedged `merge-conflict-reconcile.yml` alongside Phase 3 OpenGrep `1.33.1` SHA-pin renewal, and triage completed/superseded tracks in `conductor/tracks.md`.

## Phase 7 — OpenSSF Scorecard Maximization & Repository Standards Harness (Prereq: Phase 6c)
- [x] Phase 7a: (`#894` / `c2cbc6ff`) Add `.alint.yml` + reusable `.github/workflows/repo-standards-harness.yml` (`zeropier/alint`, SHA-verified `spbuilds/repohealth` v0.5.3 with threshold `70`, `editorconfig-checker`, and OpenSSF `security-insights.yml` v2.2.0 check).
- [x] Phase 7b: (`#894` / `c2cbc6ff`) Add `.github/workflows/release-provenance.yml` (deterministic tarball + `SHA256SUMS`, `actions/attest-build-provenance`, `softprops/action-gh-release`), run fast CodeQL `Analyze (actions)` on PRs/merge_group for 30/30 SAST coverage, and enable `dismiss_stale_reviews_on_push: true` across OpenTofu, F02, and live ruleset `29688322`.
- [x] Phase 7c: (`#894` / `c2cbc6ff`) Pair `repo-standards-harness.yml` and `release-provenance.yml` in `config/workflow-pairing-registry.json` and cover them in `pinact-verify.yml`.
- [ ] Phase 7d: Cut signed tag `v2027.01.01` to publish the first SLSA-attested release, re-run `scorecard.yml`, and verify live `repo-standards-harness.yml` + Phase 6c read+write canaries.
