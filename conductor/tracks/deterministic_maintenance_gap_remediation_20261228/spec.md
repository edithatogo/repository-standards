# Scope and acceptance contract

## Objective

Close deterministic GitHub maintenance gaps identified in the 28 December 2026
read-only audit ([gap-analysis-20261228.md](gap-analysis-20261228.md)) across
workflow hygiene, supply-chain pinning, formatting/linting, AST checking,
dead-code/unused-dependency checks, license compliance, policy reconciliation,
and PR/issue lifecycle automation.

## Constraints

- **100% deterministic:** Rule-based, AST/LST-based, CLI-based, and
  policy-as-code solutions only. No LLM, AI-agentic, or cloud-API tooling.
- **Free-tier & open-source:** Prefer OSS tools runnable on standard GitHub
  Actions `ubuntu-latest`/`ubuntu-24.04` runners or local CLI. Respect
  [docs/tooling-exclusions.md](../../../docs/tooling-exclusions.md).
- **Solo-maintainer compatible:** Zero mandatory human approvals or blocking
  `CODEOWNERS` review requirements ([AGENTS.md](../../../AGENTS.md)).
- **Preserve existing safety contracts:**
  - Respect `tests/test_workflow_pin_coherence.py::EXCLUDED_LEGACY_PINS` unless
    the owning offline-image/PR tracks explicitly authorize rebuilds.
  - Keep `scripts/f02_apply_settings.py` and
    `scripts/pr_cron_pilot.py::settings_verified()` aligned in the same reviewed
    boundary. Current source uses `delete_branch_on_merge: True` in both,
    covered by `test_deterministic_maintenance_phase2.py`; this supersedes the
    original false-setting hold, not the separate live settings acceptance.
  - Never modify or bypass required CI checks, push directly to `main`, or
    activate uncommissioned cross-repository writers (`F03` apply mode and
    external consumer rollouts remain separately gated).

## Acceptance criteria

- Every implemented workflow/action change passes `agent_preflight.py`,
  relevant unit tests, `sync_conductor_views.py --check`, and hosted PR checks.
- All tool binaries downloaded in CI are pinned by version and SHA-256 digest.
- Advisory-first checks (`ruff format --check`, dead-code/unused-dep pilots,
  stale issue/PR audit) are clearly separated from blocking gates until verified
  clean against repository fixtures.
- External consumer rollouts (`multi-gitter` applies, `edithatogo/renovate-config`
  changes, live GitHub repo settings patches, release tagging) remain explicitly
  recorded as open external gates until executed with authorized credentials and
  observed receipts.
