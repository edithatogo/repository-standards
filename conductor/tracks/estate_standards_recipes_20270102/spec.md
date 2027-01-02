# Spec: Declarative Central Standards Recipes & 8-Capability Quality Rollout

## Problem

Maintaining separate CI workflows and helper scripts across ~93 active public
repositories causes drift, duplicates maintenance effort, and risks saturating
GitHub's 20-job free-tier Actions concurrency cap.

## Architectural Decision

Introduce a **declarative recipe model** alongside (without modifying) frozen F03
artifacts (`profiles/maintenance-capabilities.json`,
`schemas/maintenance-consumer-v1.schema.json`):

1. Downstream repositories declare what they consume in a small
   **`.github/standards.json`** manifest validated by
   `schemas/standards-recipe-v1.schema.json`.
2. Central **`profiles/standards-recipes.json`** maps archetype profiles
   (`python-research`, `python-library`, `rust-library`, `node-cli`,
   `data-pipeline`, `documentation`, `generic-software`) to recipe bundles.
3. A single **`.github/workflows/reusable-standards-recipe.yml`** dispatcher
   resolves the manifest at the pinned 40-char `standards_ref` SHA and executes
   all enabled `kind == "check"` recipes in **one runner job**, eliminating
   drift and keeping concurrency low.

## Capability & Issue Cross-Reference

| # | Recipe slug | Kind | Entrypoint | Owning issues |
| --- | --- | --- | --- | --- |
| 0 | (recipe engine) | dispatcher | `.github/workflows/reusable-standards-recipe.yml` | #16, #18, #23, #61 |
| 1 | `ci-concurrency-guard` | `check` | `scripts/standards/audit_ci_hygiene.py` | #17, #61 |
| 2 | `metadata-sync` | `check` | `scripts/standards/sync_citation_metadata.py` | #11, #13, #167 |
| 3 | `estate-baseline-rulesets` | `estate` | `scripts/standards/enforce_estate_baseline.py` | #17, #22, #24 |
| 4 | `trusted-publish` | `workflow` | `.github/workflows/reusable-publish-artifact.yml` | #20, #25 |
| 5 | `task-runner-contract` | `check` | `scripts/standards/check_task_runner.py` | #61, #63, #64, #65 |
| 6 | `readme-contract` | `check` | `scripts/standards/check_readme_contract.py` + `configs/mini-swe-agent/readme-contract-fixer.yaml` | #10, #15 |
| 7 | `renovate-governance` | `check` | `scripts/standards/check_renovate_and_rights.py` | #2 |
| 8 | `reuse-fair2-hygiene` | `check` | `scripts/standards/check_renovate_and_rights.py` | #12, #21 |
| - | `pr-version-gate` | `workflow` | `.github/workflows/reusable-pr-version-gate.yml` | #13, #17 |
| - | `dynamic-release` | `workflow` | `.github/workflows/reusable-dynamic-release.yml` | #13, #20 |

## Non-Negotiable Constraints

- Zero cloud LLMs; any agentic fallback uses local `llama-server` (`Qwen3.5-4B` MTP)
  with tokens stripped.
- Never fabricate licenses, DOIs, registries, or Responsible AI claims.
- Dry-run by default for every mutating script (`--apply` required).
- Central source reception is tracked separately from downstream estate rollout.
