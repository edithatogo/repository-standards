# Architecture Specification — Mini-SWE-Agent Consolidation (31 December 2026)

Baseline observed on `origin/main` at `b8e1703f`: **264 Python scripts / 98,553 LOC**
in `scripts/`.

## 1. Architectural Decision (Hooks, Not Heavy Runtimes)

Do **not** install `deepagents`, `open-swe`, or `langgraph` into Layer A
(`tooling/local-agent/requirements.in`). On free `ubuntu-latest` 4-vCPU runners
with local `llama-server` MTP weights (`Qwen3.5-4B` / `9B`, 6–12 step caps),
`mini-swe-agent`'s single ```` ```bash ```` text loop plus deterministic GitHub
Actions pre/post steps stays faster, lighter, and more reliable than multi-tool
JSON function calling or multi-agent servers.

Instead, cherry-pick only the high-value **pure-Python hook and middleware
patterns** (zero new PyPI dependencies):

| Source Inspiration | Hook / Pattern Cherry-Picked | Target Phase |
| --- | --- | --- |
| **Open SWE** | Pre-turn-1 two-layer context hydration (`AGENTS.md` + PR/issue comments & reviews into `$RUNNER_TEMP/context.json`) | Phase 1 |
| **Open SWE** | `ToolErrorMiddleware`-style compact recovery nudge when a bash step exits non-zero or hits format limits | Phase 1 |
| **Open SWE** | Deterministic `THREAD_ID` marker (`<!-- agent-thread:<id> -->`) in-place comment updates + `open_pr_if_needed` branch reuse (`agent/<slug>-pr-<N>`) | Phase 1 |
| **Deep Agents** | `FilesystemMiddleware`-style spill-to-disk (`$RUNNER_TEMP/tool_outputs/`) for command outputs >8k chars so the middle is inspectable via `rg`/`sed` | Phase 2 |
| **Deep Agents** | Progressive `.agents/skills/*/SKILL.md` frontmatter index in `$RUNNER_TEMP/context.json` (load full skill body only when relevant) | Phase 2 |
| **LangGraph** | Typed-state + `SqliteSaver`-style single stdlib `sqlite3` checkpoint/resume contract for any surviving multi-run Layer B loops | Phase 3 |

## 2. Governance & Operational Boundary

- The 39 `agent-*.yml` workflows compiled by `scripts/compile_aw.py` from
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

## 3. `ponytail` Upstream-OSS Replacement Catalogue (~40–55k LOC Target)

| Area | Current Custom Code (approx. LOC) | Maintained Upstream Replacement |
| --- | --- | --- |
| PR merge chaining, branch updates & automerge | `pr_automerge_guard.py`, `estate_pr_automerge.py`, `pr_overlap_check.py`, `auto-update-prs.yml` (~3.6k) | ~35-line `push: main` sequential merge-train workflow + `gh pr merge --auto` (or `kodiak-hq/kodiak` / `Mergifyio/mergify`) |
| Action SHA-pinning & workflow lint | Custom checks in `agent_preflight.py` (~1.7k) | `suzuki-shunsuke/pinact` + `zizmorcore/zizmor` + `rhysd/actionlint` |
| Stale branch & issue/PR cleanup | `stale_branch_audit.py`, `stale_items_audit.py`, `issue_label_triage.py` (~2.2k+) | GitHub native auto-delete head branches + `actions/stale` + `actions/labeler` |
| Multi-repo rollout & fan-out | `managed_remediation_canary.py`, `maintenance_rollout.py`, `maintenance_adoption.py`, `maintenance_upgrade.py`, `merge_conflict_batch.py`, `merge_conflict_install.py` (~3.0k+) | `lindell/multi-gitter` + `renovatebot/renovate` |
| SBOM, dependency graph & provenance | `build_dependency_graph.py`, `release_supply_chain.py`, `dependency_snapshot.py` (~3.2k) | `anchore/syft` + `anchore/grype` + `actions/attest-build-provenance` + `google/osv-scanner` |
| Project scaffolding & template sync | `create_project.py`, `audit_estate_conformance.py`, `audit_community_bootstrap.py` | `copier-org/copier` (`copier update`) |
| Secrets / privacy CLI wrappers | `secrets_scan.py` (676) | Direct `gitleaks/gitleaks` + `trufflesecurity/trufflehog` / `microsoft/presidio` action steps |
| GitHub repo settings / rulesets | `f02_enforcement_policy.py` (3,786) | OpenTofu + `integrations/terraform-provider-github` or `github/safe-settings` |
| Layer B custom agentic state machines | `merge_conflict_*` (14,672) + `issue_lifecycle_*` (8,060) + `maintenance_*` (6,714) + `conductor_*` (4,794) = ~34.2k | Layer A `mini-swe-agent` + `compile_aw.py` + single stdlib `sqlite3` checkpoint store (or `langgraph-checkpoint-sqlite` only if cross-job `interrupt()`/`Command(resume=...)` is required and Python 3.15 binary wheels exist) |
