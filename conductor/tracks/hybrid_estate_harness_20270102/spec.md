# Specification: Hybrid Estate Harness, Hugging Face & Medallion Integration

## Objective

Generalize the proven 4-part hybrid pattern from
[dynamic versioning](../../../docs/dynamic-versioning-standard.md) across the
GitHub and Hugging Face estates, unify observability and governance through a
**Bronze -> Silver (Unity Catalog) -> Gold (Hugging Face OIDC + CKAN)**
Medallion data plane, and feed drift back into the single F03/Conductor
self-maintenance control plane.

## Unified 4-Part Hybrid Pattern

Every capability delivered under this track follows the same architecture:

1. **Deterministic-first thin caller:** SHA-pinned reusable workflow under
   `.github/workflows/reusable-*.yml` that passes fast with zero LLM startup on
   the happy path.
2. **Tiered local-agentic fallback (zero cloud LLMs):** Invokes
   `.github/actions/setup-local-llm` against loopback `127.0.0.1:8080/v1`
   (`Qwen3.5-4B` fast / 12 steps for structured metadata & PR triage;
   `Qwen3.5-9B` accurate / 6 steps for refactoring). Agent processes run without
   `GH_TOKEN` or cloud API keys and emit structured outputs into `.agent-out/`
   that deterministic Python validators verify before any write.
3. **One-command migration & `multi-gitter` rollout:** Idempotent
   `scripts/migrate_*.py` (dry-run by default, `--apply`, optional
   `--allow-agent`) paired with bounded `fleet_rollout.py` / `multi-gitter`
   delivery.
4. **Ruleset & declarative enforcement:** Required status checks and repo
   settings enforced via F02 policy and centralized OpenTofu `for_each` (once a
   durable remote state backend is commissioned).

## Foundation Already Delivered (#929)

This track builds directly on top of
[`estate_standards_recipes_20270102`](../estate_standards_recipes_20270102/index.md)
([PR #929](https://github.com/edithatogo/repository-standards/pull/929)), which
already delivered `profiles/standards-recipes.json`,
`scripts/standards/resolve_recipes.py`,
`.github/workflows/reusable-standards-recipe.yml`,
`scripts/standards/audit_ci_hygiene.py`,
`scripts/standards/sync_citation_metadata.py`,
`scripts/standards/enforce_estate_baseline.py`,
`.github/workflows/reusable-publish-artifact.yml`,
`scripts/standards/check_task_runner.py`,
`scripts/standards/check_readme_contract.py`, and
`scripts/standards/check_renovate_and_rights.py`.

Work below covers the **net-new delta**: Astral `ty` `1.5.0` Python typing
standardization, Action-pinning/OIDC & provenance gates, API/CLI docs-sync,
bi-directional Hugging Face Hub governance & Dynamic Dataset Versioning,
Medallion Bronze/Silver/Gold Unity Catalog + CKAN tables, HF synthetic
benchmarks, and closed-loop F03 intake.

## Ten GitHub Estate Hybrid Capabilities

Capabilities complement (and do not duplicate) existing `reusable-vulture`,
`reusable-knip`, `reusable-cargo-machete`, `reusable-opengrep-sast`,
`reusable-osv-scanner`, `reusable-ast-autofix`, and
`reusable-merge-conflict-reconcile`.

| # | Capability | Owner | Deterministic Gate | Local-Agent Fallback |
| --- | --- | --- | --- | --- |
| 1 | CI Efficiency & 20-Job Concurrency Hygiene | F02/F07 | Enforce `concurrency:`, `timeout-minutes:`, `paths-ignore:`, and duplicate `push`/`pull_request` suppression | `Qwen3.5-4B` patches legacy workflows into `.agent-out/`, verified by `actionlint` |
| 2 | Action-Pinning & Supply-Chain / OIDC Gate | F05/F02 | Enforce SHA-pinned actions (`pinact`), `zizmor`, pinned container digests, minimal `permissions:`, OIDC Trusted Publishing | `Qwen3.5-4B`/`9B` refactors unsafe triggers/shell interpolation, verified by `zizmor` + `actionlint` |
| 3 | Classic BP -> Single F02 Ruleset & OpenTofu Convergence | F02 | Centralized OpenTofu `for_each` drift plan + `migrate_rulesets.py` reconciling overlapping classic BP + rulesets | `Qwen3.5-4B` classifies repository-specific check context mappings for review |
| 4 | Commit & PR Provenance Hygiene Gate | F06/F07 | Validate `Agent-Model`, `Agent-Session`, `Agent-Logs-Url` trailers; block local operator paths (`file:///Users/...`) in public commits; check signatures | `Qwen3.5-4B` drafts concise change/provenance summary verified against `git diff --stat` |
| 5 | FAIR Metadata & Citation Sync | F04/F01 | `cffconvert --validate` + parity across `CITATION.cff`, `pyproject.toml`/`Cargo.toml`/`DESCRIPTION`, `codemeta.json`, `.zenodo.json` | `Qwen3.5-4B` extracts missing citation metadata from `README.md` + `git log` |
| 6 | License, SPDX & Third-Party Attribution Gate | F05 | Manifest SPDX vs `LICENSE`, dependency license allowlist (`reuse`/`cargo-deny`/`pip-licenses`), `THIRD_PARTY_NOTICES.md` freshness | `Qwen3.5-4B` classifies non-standard notices and drafts SPDX headers |
| 7 | Packaging, Linter & `ty` Typing Modernization | F04/F03 | PEP 621 `pyproject.toml` + `uv` + `ruff` + Astral **`ty` (`1.5.0`)** as the standard Python type checker across all non-fork repos (replacing `mypy`/`pyright`/`basedpyright`) + toolchain parity (`.python-version`, `rust-toolchain.toml`, `.nvmrc` vs CI) | `Qwen3.5-9B` migrates legacy `setup.py`/`setup.cfg`/type-checker/linter configs and verifies via native tests |
| 8 | Public API, CLI & Schema Docs-Sync Gate | F04 | Extend `scripts/versioning/detect_breaking_api.py` to diff CLI `--help`, JSON Schemas, and exported symbols against checked-in docs | `Qwen3.5-4B` proposes minimal doc/example updates verified by re-running sync + doctests |
| 9 | Release Attestation & Downstream Tap Publisher | F05 | `actions/attest-build-provenance`, CycloneDX SBOM, immutable GitHub Releases, automated PR bumps to `homebrew-*`/`scoop-*` | `Qwen3.5-4B` repairs non-standard tap formula templates before deterministic validation |
| 10 | Research Data & Privacy / Dataset Contract Gate | F02/F04 | Block raw large CSV/Parquet/SQLite commits, scan NZ/AU health IDs (NHI, Medicare), validate Frictionless `datapackage.json` + synthetic declarations | `Qwen3.5-4B` drafts missing data-dictionary descriptions validated against JSON Schema |

## Bi-Directional Hugging Face Integration

### Direction A — Governing Hugging Face Hub Assets (108+ Datasets)

Extend `.github/workflows/huggingface-registry.yml` (OIDC-authenticated, zero
static write tokens) with deterministic-first Hub validators and local-agent PR
proposals (never direct unreviewed pushes):

- YAML dataset card schema & completeness validation.
- `croissant.json` and `CITATION.cff` <-> BibTeX parity checks.
- License, gated/public visibility, and access parity against
  `estate.governance.assets`.
- Parquet integrity and checksum checks.
- **Dynamic Dataset Versioning (`detect_breaking_dataset_schema.py`):** Compare
  dataset column/type/nullability schemas between revisions, derive SemVer Hub
  tags (`vMAJOR.MINOR.PATCH`), generate schema changelogs, and sync updates into
  `datasets/edithatogo/dataset-estate-registry`.

### Direction B — Medallion Governance Data Plane (Bronze -> Silver -> Gold)

Leverage the existing operator-host Unity Catalog (`:18081`) and CKAN portal
(`:5080`) stack documented in
[dataset-catalogue.md](../../../docs/dataset-catalogue.md) and
[catalogue-ckan.md](../../../docs/catalogue-ckan.md):

| Layer | Storage / Runtime | Contents | Access & DLP Boundary |
| --- | --- | --- | --- |
| **Bronze** | Immutable run receipts & artifacts | Workflow receipts, `gh-aw-eval-gate` verdicts, `policy-gate` coverage, `estate-howfairis-sweep` JSONs, OpenTofu `inspect_settings.py` drift plans, redacted provenance inventories | Raw/private receipts stay operator-local (`0700`) |
| **Silver** | Unity Catalog `estate.governance.*` (loopback `:18081`) | Normalized Parquet tables: `ci_hygiene`, `supply_chain_pins`, `ruleset_drift`, `provenance_audit`, `fair_citations`, `license_sbom`, `hub_dataset_health`, `agent_eval_benchmarks` joined with existing `assets`, `candidates`, `sources` | Single-operator trusted host; read-only SQL wrapper |
| **Gold** | Hugging Face Hub via OIDC + local CKAN portal (`:5080`) | Public-safe aggregate estate health telemetry, benchmark leaderboards, and approved dataset metadata indexed alongside `hf-physiology-medallion` and `research.governance.*` | Strict allowlisted public-only projection; zero tokens, local paths, or PII |

### Hugging Face Synthetic Maintenance Benchmark Hub

Publish deterministic synthetic maintenance benchmark datasets (extending the
`toolcall_synthetic`, `foi_synthetic`, and `voiage_synthetic` patterns) on
Hugging Face Hub so `.github/workflows/local-integration-model-benchmark.yml`
continuously scores pinned local GGUF candidates (`Qwen3.5-4B`, `Qwen3.5-9B`,
`Qwen3-Coder`) against real harness tasks with deterministic oracles. Gold
benchmark scores flow back into Unity Catalog + CKAN to inform F06 admission
decisions.

## Closed-Loop Self-Maintenance

Reuse the **single** F03/Conductor control plane (no second scheduler or writer):

1. Unity Catalog Silver drift queries emit normalized, read-only findings.
2. `scripts/maintenance_intake.py` deduplicates and prioritizes findings into
   F03 work items.
3. `scripts/conductor_cycle.py` executes bounded implementation/review cycles.
4. `scripts/fleet_rollout.py` / `multi-gitter` opens scoped PRs on opted-in
   public repos respecting the 20-job free-tier cap.
5. `gh-aw-eval-gate` + deterministic reusable gates verify each PR.
6. `estate-pr-automerge.yml` merges only opted-in, exact-head passing PRs.
7. Paired `scripts/catalogue_with_portal.sh refresh` / `verify` updates Unity
   Catalog, CKAN, and approved public Hugging Face projections.

## Non-Negotiable Trust & Safety Boundaries

- **Zero cloud LLM APIs** in any PR gate, agent fallback, or benchmark lane.
- **Single writer:** No duplicate merge, branch-update, or cancellation writers.
- **Strict DLP / public-only export:** Reject private repo metadata, operator
  paths (`file:///Users/...`), tokens, and health/PII fields before any HF Hub
  or CKAN projection.
- **Free-tier concurrency cap:** Respect the 20 concurrent Actions jobs limit.
- **Solo-maintainer invariant:** Preserve `required_human_approvals == 0`, strict
  status checks, and no force-push/deletion rulesets.
