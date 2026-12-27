# Bounded Execution, Merkle Lineage and Metamorphic Property Standards Plan

**Goal:** Codify PGID-scoped resource-bounded execution, two-tier Merkle provenance manifests, and deterministic metamorphic property gates across the scientific repository estate.

**Spec:** [spec.md](spec.md).
**Canonical Standard:** [docs/bounded-execution-merkle-lineage.md](../../../docs/bounded-execution-merkle-lineage.md).
**Lineage Schema:** [schemas/two-tier-merkle-lineage-v1.schema.json](../../../schemas/two-tier-merkle-lineage-v1.schema.json).

> **Claim boundary:** The 5 central policy deliverables below are complete and verified locally against central schemas and policy unit tests. Track status remains `in_progress` because downstream consumer runtime acceptance, consumer byte-encoding parity, and empirical/hosted consumer receipts remain separate and open.

## B01 — PGID-scoped process-group resource guard standard

- [x] Document the canonical `run_bounded.py` contract (isolated session/PGID, `ps -g <pgid>` RSS sampling, serial heavy-runner discipline, fail-closed budget breach diagnostics, and child-group cleanup) in `docs/` and `profiles/scientific-native.json`.
  - *Observed evidence:* Documented in `docs/bounded-execution-merkle-lineage.md` (`B01`) and bound in `profiles/scientific-native.json` (`bounded_execution_and_lineage.bounded_execution`) reusing `scripts/bounded_process.py` and `scripts/bounded_execution_conformance.py` defaults (`4 GiB` RSS / `40 minutes` workstation ceilings, `start_new_session=True`, `ps -o pid=,rss= -g <pgid>`, serial heavy-runner discipline, streaming logs to disk, fail-closed budget diagnostics, and `os.killpg` cleanup with zero automatic retries).
- [x] Add unit tests in `tests/` verifying that estate conformance checks distinguish PGID-scoped group RSS sampling from single-PID polling.
  - *Observed evidence:* Added read-only subprocess-argument AST conformance checker `scripts/bounded_execution_conformance.py:assess_pgid_runner_conformance` and positive/negative fixture tests in `tests/test_bounded_process.py` (`PgidConformanceTests`) distinguishing PGID-scoped `ps -o pid=,rss= -g <pgid>` + `start_new_session=True` + `os.killpg` runners from single-PID `ps -p`, comment-spoofed `ps -p`, unaggregated `psutil.Process.memory_info()`, `/proc/<pid>/status`, and `resource.getrusage` pollers.

## B02 — Two-tier Merkle lineage manifest policy

- [x] Specify the two-tier Merkle lineage schema separating `runner_closure_sha256` from `evidence_registry_merkle_root`, aligned with `edithatogo/tobac` (`scripts/hosted_lineage.py`) and `edithatogo/archive-govt-nz` (`tobac_merkle_lineage_provenance_20261110`).
  - *Observed evidence:* Added strict Draft-07 schema `schemas/two-tier-merkle-lineage-v1.schema.json` (pinning candidate algorithm `sha256-merkle-candidate-v1` without overclaiming consumer parity), wired schema validation into `scripts/lineage_manifest.py:validate_manifest_schema`, documented B02 in `docs/bounded-execution-merkle-lineage.md`, and bound it in `profiles/scientific-native.json` (`bounded_execution_and_lineage.two_tier_merkle_lineage`).
- [x] Add cycle-detection and tamper-rejection fixture tests to the central policy test suite.
  - *Observed evidence:* Extended `tests/test_lineage_manifest.py` (`TwoTierSchemaAndTamperTests`) covering schema validation, overclaimed algorithm rejection, self-referential (`a -> a`), 2-node (`a -> b -> a`), and 3-node (`a -> c -> b -> a`) dependency cycles, self-referential manifest byte embedding, overlapping cross-tier and case-folded path collisions, mutated raw/extract digests, and tampered `runner_closure_sha256` / `evidence_registry_merkle_root` roots.

## B03 — Deterministic metamorphic property gate

- [x] Record the scientific metamorphic property testing standard (semigroup subdivision, mass conservation, dominance monotonicity, and Blackwell garbling non-negativity under `derandomize=True`) and cross-reference `edithatogo/tobac` (`tests/engineering/test_properties.py`), `edithatogo/voiage`, `edithatogo/innovate`, and `edithatogo/kairos`.
  - *Observed evidence:* Recorded in `docs/bounded-execution-merkle-lineage.md` (`B03`), bound in `profiles/scientific-native.json` (`bounded_execution_and_lineage.metamorphic_property_gate` with `@settings(derandomize=True, deadline=None)` and deterministic `proptest` seeds), and verified by central policy tests in `tests/test_bounded_execution_standard.py`.

## 26 December 2026 reconciliation

- Merged public consumer PRs: [rcagent#260](https://github.com/edithatogo/rcagent/pull/260) (`f28cf70fe33f57b89a5cadd612ce5f04eb17456f`, `2026-12-12`) and [rcagent#261](https://github.com/edithatogo/rcagent/pull/261) (`a9a322a0938d5f2f84b132163681f1fb37efecaa`, `2026-12-12`).
- Central issue [#19](https://github.com/edithatogo/repository-standards/issues/19) is `closed` (`completed`, `2026-12-08T08:33:43Z`).
- Downstream consumer runtime acceptance (`consumer_runtime_accepted: false`) and cross-repository byte-encoding parity beyond `sha256-merkle-candidate-v1` remain open.
