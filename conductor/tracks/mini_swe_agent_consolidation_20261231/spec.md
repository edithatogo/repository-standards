# Architecture Specification — Mini-SWE-Agent Consolidation (31 December 2026)

Baseline observed on `origin/main` at `b8e1703f`: **264 Python scripts / 98,553 LOC**
in `scripts/`.

## 1. Architectural Decision (Hooks, Not Heavy Runtimes)

Do **not** install `deepagents`, `open-swe`, or `langgraph` into Layer A
(`tooling/local-agent/requirements.in`). On free `ubuntu-latest` 4-vCPU runners
with local `llama-server` MTP weights (`Qwen3.5-4B` / `9B`, 6–12 step caps),
`mini-swe-agent`'s single ```` ```bash ```` text loop plus deterministic GitHub
Actions pre/post steps is the current bounded implementation choice. Comparative
speed, resource use and reliability are hypotheses for the
[paired qualification protocol](autonomous-maintenance-qualification-20270101.md#comparative-qualification-and-the-frontier-claim),
not established superiority over alternative runtimes.

Instead, cherry-pick only the high-value **pure-Python hook and middleware
patterns** (zero new PyPI dependencies):

| Source Inspiration | Hook / Pattern Cherry-Picked | Target Phase |
| --- | --- | --- |
| **Open SWE** | Pre-turn-1 two-layer context hydration (`AGENTS.md` + PR/issue comments & reviews into `$RUNNER_TEMP/context.json`) | Phase 1 |
| **Open SWE** | `ToolErrorMiddleware`-style compact recovery nudge when a bash step exits non-zero or hits format limits | Phase 1 |
| **Open SWE** | Deterministic `THREAD_ID` marker (`<!-- agent-thread:<id> -->`) in-place comment updates + `open_pr_if_needed` branch reuse (`agent/<slug>-pr-<N>`) | Phase 1 |
| **Deep Agents** | `FilesystemMiddleware`-style spill-to-disk (`$RUNNER_TEMP/tool_outputs/`) for command outputs >8k chars so the middle is inspectable via `rg`/`sed` | Phase 2 |
| **Deep Agents** | Progressive `.agents/skills/*/SKILL.md` frontmatter index in `$RUNNER_TEMP/context.json` (load full skill body only when relevant) | Phase 2 |
| **LangGraph** | Typed-state/checkpoint interface; qualify existing stdlib SQLite where appropriate while preserving witnessed remote-store and source-bound ledger guarantees | Phase 3 |

## 2. Governance & Operational Boundary

- The 39 active `agent-*.yml` workflows compiled by `scripts/compile_aw.py` (38 upstream roles plus `ci-failure-fixer`; `agent-stale-issue-closer` pruned as redundant with `stale.yml`) from
  `OneRose328/awesome-agentic-workflows@00f7e9d076c6b157fc0ffba75f95696094f32a2d`
  operate as an owner-approved **YOLO read-and-write lane**:
  - `agent.mode: yolo`, `agent.confirm_exit: false`, `dry_run: false` by default.
  - All GitHub mutations remain decoupled in deterministic post-steps (`gh pr comment`,
    repo-label-filtered `gh pr/issue edit --add-label`, `gh issue create`, and
    `check-diff`-gated candidate PR creation).
  - Live triggers stay scoped (`agent:<slug>` labels, `documentation-checker` on
    `ready_for_review` + path filter, `auto-triage` on `issues: [opened]`, plus
    `workflow_dispatch` and `workflow_call`).
- SHA-pinned core files (`local-agent-maintenance.yml`, `config/mini_swe_agent.yaml`,
  `scripts/local_agent_maintenance.py`, and frozen `scripts/merge_conflict_*.py`)
  are preserved untouched.
- Governance and Conductor agents must **not** revert `agent-*.yml` to read-only
  to satisfy F03's separate scheduled-preview policy.
- `deterministic_maintenance_gap_remediation_20261228` remains strictly model-free.

## 3. Ponytail replacement decisions and measured scope

The initial 40–55k-line catalogue was a broad historical inventory, not achieved
or guaranteed deletion. Its policy/scanner/state totals included behavior that
upstream transport and storage libraries do not replace. The
[1 January library assessment](library-replacement-assessment-20270101.md) now
defines LIB01–LIB11 with current function/caller boundaries, retained contracts,
existing-versus-new dependency status and qualification requirements.

Prioritize a real JSON5 parser, a bounded maintained PR-publisher canary and
static helpers replacing nested executable strings. Reuse PyYAML, fastjsonschema,
multi-gitter, Renovate, OpenTofu, existing scanners and the state/evaluation
contracts before adding a framework. Hypothesis and packageurl-python are scoped
canaries; DBOS/Temporal require demonstrated need and owned operating capacity.

Report measured deleted source and added adapters, tests, configuration and
operating burden. Preserve F02 policy evaluation, independent receiving,
provenance/completeness/privacy checks and witnessed storage guarantees. The
dated Wave 4–6 and Layer B audits remain historical evidence; they do not by
themselves authorize deletion of every listed file.

## 4. Operational Coverage & Gap Remediation Architecture (Phase 5)

All 8 verified operational gaps (`G1`–`G8`) map directly onto the single-job
`mini-swe-agent` architecture (zero cloud LLMs, `env -u GH_TOKEN` inside the
LLM loop, decoupled deterministic post-steps):

| Gap | Finding (`origin/main` at `d662ffd9`) | `mini-swe-agent` Design Remediation | Phase |
| --- | --- | --- | --- |
| `G1` | 30/39 workflows gated on missing `agent:*` trigger labels (only `agent:hold` exists live) | `scripts/compile_aw.py --list-labels` prints all required `agent:*` trigger labels (pure Python, zero subprocesses) for idempotent seeding via `gh label create --force` | 5a |
| `G2` | `GITHUB_TOKEN`-created candidate PRs suppress `pull_request` CI checks and deadlock `required_status_checks` | Declare `workflow_call.secrets.GH_PAT: {required: false}` and use `GH_TOKEN: ${{ secrets.GH_PAT || github.token }}` only in the `Publish deterministic outputs` step of PR-creating workflows; keep `env -u GH_TOKEN` inside `run-agent` | 5a |
| `G3` | `fetch-depth: 1` truncates git history and tags on 5 release/dependency workflows | Set `fetch-depth: 0` for `REPO_HISTORY_SLUGS` (`release-notes-generator`, `migration-guide-generator`, `release-checklist`, `dependency-update-summary`, `dependency-vulnerability-alert`) | 5a |
| `G4` | 0/39 workflows have recorded live `dry_run: false` end-to-end write runs | Run and record 1 comment+label canary and 1 PR-creating canary proving CI triggers and feeds `pr-merge-chain.yml` | 5b |
| `G5` | 0 downstream repos receive `agent-*.yml` (`managed-files/` references only legacy `local-agent-maintenance.yml`) | Add `managed-files/templates/agent-fleet-caller.yml` calling pinned `workflow_call` entrypoints and roll out via `scripts/fleet_rollout.py` (`multi-gitter`) | 5c |
| `G6` | Several agents only comment instead of mutating GitHub state | Add deterministic JSON-output post-step mutations for `auto-assign-reviewer` (`gh pr edit --add-reviewer`), `milestone-assigner` (`gh issue edit --milestone`), `duplicate-detector` (`duplicate` label), and `security-review-requester` (`security-review` label) | 5d |
| `G7` | Duplicate/overlapping workflows (`agent-stale-issue-closer` vs `stale.yml`; `auto-triage` vs `issue-label-triage`; legacy `local-agent-maintenance.yml`) | Delete `agent-stale-issue-closer`; document `auto-triage` vs `issue-label-triage` scope; retire twice-daily read-only `local-agent-maintenance.yml` alongside Phase 3 SHA-pin renewal | 5a / 3 |
| `G8` | Uncovered tasks: CI-failure diagnosis/fix PRs, settings drift remediation, signed commits on `required_signatures` repos | Add `agent-ci-failure-fixer` (`mini-swe-agent` 9B edit+PR); stand up OpenTofu `infra/github-settings/` + reconcile F02 `delete_branch_on_merge`; support optional GraphQL `createCommitOnBranch` signing in post-step | 5d–5e |

## 5. Bidirectional Deterministic ↔ Agentic Workflow Pairing

- `config/workflow-pairing-registry.json` maps workflow filenames to contingent agents. At received `c2cbc6f` it contains 109 mappings (81 standalone and 28 reusable-only), while `.github/workflows/deterministic-agent-escalation.yml` subscribes to 40 priority workflow names on `main`. Mapping is not event coverage. The current `>=12` active-run guard does not persist deferred work; AM-WP2 qualifies explicit coverage dispositions and durable delivery.
- Every `agent-*.yml` maps back to its primary preceding deterministic workflow (`agent_to_deterministic`), hydrates `preceding_deterministic_workflow` into `$RUNNER_TEMP/context.json`, and gates `Start local llama-server (MTP)`, `Run bounded mini-swe-agent loop`, and `Publish deterministic outputs` on `steps.prepare.outputs.needs_agent != 'false'`.
- Deterministic-first Tier 1/2 maximization (zero custom code): native `.github/CODEOWNERS`, `.github/workflows/deterministic-health-suite.yml` (existing `reusable-vulture.yml` + `reusable-osv-scanner.yml`), `.github/workflows/opentofu-validate.yml` (`opentofu/setup-opentofu`), and `.github/workflows/changelog-preview.yml` (`orhun/git-cliff-action`).

## 6. Operational Polish, Pre-Scan Context, Docs Sync & Estate Rollout (Phase 6)

- **Pre-computed `deterministic_scan` context:** Hydrate Dependabot alerts, code-scanning alerts, manifest paths, and setup metadata inside `Prepare` before booting `llama-server` MTP so 4B/9B repo-wide workflows finish within 6–12 steps instead of hitting `LimitsExceeded`.
- **Hardening & pin verification:** Use `jq -r --arg marker "$MARKER"` in `upsert_comment()` and cover all 4 Tier 1/2 deterministic workflows in `pinact-verify.yml`.
- **Docs synchronization:** Keep `README.md`, `docs/agent-workflows-standard.md`, and `docs/interface-reference.md` aligned with the current fleet. Preserve the separately frozen `docs/local-agentic-maintenance-standard.md` bytes and admission pins.
- **Follow-on estate & consolidation waves:** Live read+write re-verification of `agent-cve-tracker` (4B) and `agent-setup-validator` (9B), downstream `multi-gitter` rollout, OpenTofu remote backend + `tofu import`, workflow sprawl consolidation across single-repo `*-privacy-qualification`/`*-canary` workflows, retiring wedged `merge-conflict-reconcile.yml` alongside Phase 3 OpenGrep `1.33.1` SHA-pin renewal, and `conductor/tracks.md` triage.
