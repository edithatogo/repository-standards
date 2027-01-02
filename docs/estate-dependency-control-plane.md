# Estate Dependency & Toolchain Control Plane

This document defines the simplest, lowest-maintenance architecture for standardizing and continuously governing Python (and polyglot) dependencies across the `edithatogo` GitHub estate.

## 1. Three-Layer Control Plane

1. **Continuous Version Convergence (Renovate):**
   - One central preset (`github>edithatogo/renovate-config`) manages version bumps, grouped Astral updates, 40-character SHA action pinning, and `replacementName` deprecations — removing duplicate `.github/dependabot.yml` files.
2. **Thin Reusable Workflow Callers (`repository-standards`):**
   - Consumer repositories contain thin `.github/workflows/*.yml` callers pinned to full commit SHAs of:
     - [reusable-python-astral-ci.yml](../.github/workflows/reusable-python-astral-ci.yml) (`uv`, `ruff`, `ty`, `pytest`)
     - [reusable-python-matrix.yml](../.github/workflows/reusable-python-matrix.yml) (cross-OS/arch matrix)
     - [reusable-publish-artifact.yml](../.github/workflows/reusable-publish-artifact.yml) (`uv build`, Syft SBOM, `astral-sh/attest-action` PEP 740 attestations)
3. **Weekly Graph Analyzer + Local `mini-swe-agent` Advisor:**
   - [estate-dependency-graph.yml](../.github/workflows/estate-dependency-graph.yml) builds the live public graph via [build_dependency_graph.py](../scripts/build_dependency_graph.py) and immediately runs [analyze_dependency_graph.py](../scripts/estate/analyze_dependency_graph.py).
   - Outputs `estate-dependency-advisory.json` and `estate-dependency-advisory.md` (retired tools, unpinned Actions, version spread, data-plane/pytest-plugin gaps, and prioritized 5-repo rollout waves).
   - Paired read-only [agent-dependency-update-summary.yml](../.github/workflows/agent-dependency-update-summary.yml) runs `mini-swe-agent` against a local `llama-server` (`openai/qwen3.5-4b-mtp` on `http://127.0.0.1:8080/v1`) to synthesize diagnostics, risks, and rollout options without cloud LLM calls or tracked-file mutations.
   - Rollout consumes the prioritized queue directly via `bash scripts/estate/rollout_astral_stack.sh --from-graph <advisory.json> --wave 1`.

## 2. Canonical Python Policy & Support Window

- **Package & environment manager:** `uv` (`pyproject.toml` + `uv.lock`, `[dependency-groups]`). Never `pip`, `poetry`, or `pipenv` for new/migrated repos.
- **Python support window:** Current release + **at most one previous minor** (`3.15` and `3.14`).
- **`tox` / `nox` policy:** Retire `tox` and `nox` for standard repos; use `uv run --python 3.14` / `uv run --python 3.15`, `just` (5-target task runner), and the reusable GitHub Actions matrix. Retain `nox` only for published libraries with complex non-Python multi-axis matrices.
- **Data plane:** Standardize tabular/ETL/analytical workloads on **Arrow (`pyarrow`), Parquet, `polars`, and `duckdb`** (plus `deltalake` where lakehouse versioning is needed). Keep `pandas` only where required by `statsmodels`/`scikit-learn`.
- **Friction-reducing `pytest` plugins:**
  - `pytest-xdist` (parallel runs)
  - `pytest-randomly` (order-independence detection)
  - `pytest-timeout` (hang guard)
  - `pytest-testmon` (affected-test-only local inner loop)
  - `pytest-picked` (changed-file local loop)
  - `pytest-icdiff` (readable diffs)
  - `inline-snapshot` & `dirty-equals` (less brittle assertions)
  - `polyfactory` (Pydantic/dataclass test factories)
  - `respx` (`httpx` mocking)
  - `time-machine` (deterministic clock control)
  - `hypothesis` (property tests) & `pytest-gremlins` (mutation testing, replacing `mutmut`)

## 3. Cross-OS & Cross-Architecture CI Matrix

[reusable-python-matrix.yml](../.github/workflows/reusable-python-matrix.yml) enforces the 2-version Python window (`3.15`, `3.14`) with bounded concurrency under the 20-job free-tier cap:

| Tier | Platforms | Trigger |
| --- | --- | --- |
| Fast PR default (`enable-arm: true`) | `ubuntu-24.04` (`x86_64`), `ubuntu-24.04-arm` (`arm64`), `macos-15` (`arm64`), `windows-2025` (`x86_64`), `windows-11-arm` (`arm64`) | PR / push |
| Opt-in `riscv64` (`enable-riscv: true`) | `linux/riscv64` via `docker/setup-qemu-action` (emulated) | Release / schedule / `workflow_dispatch` |

## 4. Agentic Skills & Workflows Integration

- **Read-only advisors** (`github-estate-maintenance` skill + `agent-dependency-update-summary.yml`): inspect the weekly advisory artifact, highlight breaking upgrades and missing data-plane/pytest-plugin gaps, and draft prioritized issue summaries.
- **Deterministic writers** (`migrate_astral_stack.py`, `rollout_astral_stack.sh --from-graph`, Renovate): apply exact mechanical migrations in bounded 5-repo PR waves, leaving verification and merge gates to CI.
