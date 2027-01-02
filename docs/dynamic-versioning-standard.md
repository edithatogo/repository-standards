# Hybrid Deterministic + Local-Agentic Dynamic Versioning Standard

This standard defines a **deterministic-first, zero-cloud-LLM, local-agentic-fallback**
dynamic versioning pipeline across `edithatogo` repositories using `llama.cpp`
(`llama-server` with MTP speculative decoding) and `mini-swe-agent`.

## Architecture

1. **Zero cloud LLMs:** Local agent jobs boot `.github/actions/setup-local-llm` against
   `http://127.0.0.1:8080/v1` with GitHub and cloud API tokens stripped from the agent process.
2. **Tiered local model routing:**
   - **Lightweight** (`Qwen3.5-4B-Q4_K_M`, MTP, `step_limit: 12`): PR title repair
     (`configs/mini-swe-agent/version-pr-triage.yaml`) and release changelog synthesis
     (`configs/mini-swe-agent/changelog-polish.yaml`).
   - **Refactoring** (`Qwen3.5-9B-Q4_K_M`, MTP, `step_limit: 6`): legacy/non-standard VCS
     version migration (`configs/mini-swe-agent/migrate-vcs-version.yaml`).
3. **Decoupled mutations:** `mini-swe-agent` never runs `gh`, `git push`, or `git tag`.
   It writes structured outputs under `.agent-out/`, which deterministic Python validators
   check before any `gh pr edit` or comment step runs.

## Reusable Workflows (Thin Callers)

### `.github/workflows/pr-gate.yml`

```yaml
name: PR Version Gate
on:
  pull_request:
    types: [opened, edited, synchronize, reopened]
  issue_comment:
    types: [created]
permissions:
  contents: read
  pull-requests: write
jobs:
  version-gate:
    uses: edithatogo/repository-standards/.github/workflows/reusable-pr-version-gate.yml@<40-char-sha>
    with:
      standards_ref: <40-char-sha>
      auto_fix_title: false
      pr_number: ${{ github.event.pull_request.number || github.event.issue.number || '' }}
      pr_title: ${{ github.event.pull_request.title || '' }}
      pr_body: ${{ github.event.pull_request.body || '' }}
      base_ref: ${{ github.event.pull_request.base.ref || 'main' }}
      comment_body: ${{ github.event.comment.body || '' }}
```

- Passes fast and never boots `llama-server` when the PR title is valid Conventional Commits
  and `scripts/versioning/detect_breaking_api.py` finds no undeclared breaking API/CLI/schema
  changes.
- Commenting `/agent-version` on a PR explicitly invokes the local `Qwen3.5-4B` triage job.

### `.github/workflows/release.yml`

```yaml
name: Dynamic Release
on:
  push:
    branches: [main]
  workflow_dispatch: {}
permissions:
  contents: write
  pull-requests: write
jobs:
  release:
    uses: edithatogo/repository-standards/.github/workflows/reusable-dynamic-release.yml@<40-char-sha>
    with:
      standards_ref: <40-char-sha>
      release_mode: release-please # or tag-only (svu + git-cliff)
      enrich_changelog: false
```

- If no `v*` tag exists yet, baseline tag safety proposes `v0.1.0` instead of failing.
- When `enrich_changelog: true`, `scripts/versioning/validate_changelog.py` verifies every
  commit SHA and backticked symbol in `.agent-out/release_summary.md` exists in
  `git log <prev_tag>..HEAD` before updating the Release PR body.

## Local Migration & Estate Rollout

```bash
# Audit a single repository (dry-run by default)
python3 scripts/versioning/migrate_dynamic_versioning.py --repo path/to/repo

# Apply deterministic PEP 621 -> hatch-vcs / setuptools-scm migration
python3 scripts/versioning/migrate_dynamic_versioning.py --repo path/to/repo --apply

# Allow Qwen3.5-9B local-agent fallback for legacy setup.py / custom version layouts
python3 scripts/versioning/migrate_dynamic_versioning.py --repo path/to/repo --apply --allow-agent

# Roll out thin callers via multi-gitter (dry-run by default)
bash scripts/estate/rollout_dynamic_versioning.sh --repo voiage --standards-ref <40-char-sha>

# Audit/enforce squash-merge PR_TITLE, rulesets, and baseline v* tags (dry-run by default)
python3 scripts/estate/enforce_version_rulesets.py --repo voiage
```

## Ruleset & Merge Requirements

To keep `main` history 100% Conventional Commit compliant:

- Configure **Squash Merge only** with `squash_merge_commit_title = "PR_TITLE"`.
- Require the `Deterministic PR Version Gate` status check on `~DEFAULT_BRANCH`.
- Ensure every package repository has a baseline `v0.1.0` (or higher) SemVer tag.
