# Declarative Central Standards Recipes

Instead of copying separate CI workflows and helper scripts into every repository
(where they drift over time), repositories declare which central standards they
consume in a single **`.github/standards.json`** manifest and call one thin
reusable dispatcher workflow.

## Consumer Setup (Two Small Files)

### 1. `.github/standards.json`

```json
{
  "schema_version": 1,
  "standards_ref": "<40-char-repository-standards-commit-sha>",
  "profile": "python-research",
  "exclude_recipes": [],
  "overrides": {
    "release_mode": "release-please",
    "frozen_paths": ["paper/reproduction-environment/**"]
  }
}
```

### 2. `.github/workflows/standards.yml`

```yaml
name: Standards
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
concurrency:
  group: standards-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: true
jobs:
  standards:
    uses: edithatogo/repository-standards/.github/workflows/reusable-standards-recipe.yml@<40-char-sha>
    with:
      standards_ref: <40-char-sha>
```

Because every `kind == "check"` recipe runs inside **one single runner job**,
this avoids multiplying per-repo jobs under GitHub's 20-job free-tier cap.

## Profiles (`profiles/standards-recipes.json`)

| Profile | Included recipes |
| --- | --- |
| `python-research` | `ci-concurrency-guard`, `metadata-sync`, `task-runner-contract`, `readme-contract`, `renovate-governance`, `reuse-fair2-hygiene`, `pr-version-gate`, `dynamic-release` |
| `python-library` | Same as `python-research` + `trusted-publish` |
| `rust-library` | `ci-concurrency-guard`, `metadata-sync`, `task-runner-contract`, `readme-contract`, `renovate-governance`, `reuse-fair2-hygiene`, `pr-version-gate`, `dynamic-release` |
| `node-cli` | `ci-concurrency-guard`, `metadata-sync`, `task-runner-contract`, `readme-contract`, `renovate-governance`, `pr-version-gate`, `dynamic-release` |
| `data-pipeline` | `ci-concurrency-guard`, `metadata-sync`, `task-runner-contract`, `readme-contract`, `renovate-governance`, `reuse-fair2-hygiene` |
| `documentation` | `ci-concurrency-guard`, `readme-contract`, `renovate-governance` |
| `generic-software` | `ci-concurrency-guard`, `metadata-sync`, `task-runner-contract`, `readme-contract`, `renovate-governance`, `pr-version-gate` |

## Relationship to Existing F03 Contracts

This declarative recipe engine complements — and intentionally does not modify —
frozen F03 artifacts (`profiles/maintenance-capabilities.json`,
`schemas/maintenance-consumer-v1.schema.json`, and `managed-files/maintenance/*`).
See Conductor track
[`conductor/tracks/estate_standards_recipes_20270102/`](../conductor/tracks/estate_standards_recipes_20270102/index.md)
and tracking issue `#928`.
