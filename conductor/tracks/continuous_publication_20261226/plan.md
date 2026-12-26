# Implementation plan

## Phase 1: Profile and ownership
- [~] Receive the proposed profile, classify existing tools and reserve owners
  for evidence, builders, release receipts and estate coverage.
  - *Evidence:* `profiles/continuous-publication.json` (`continuous-publication-v1`) reserves owners across F04, template consolidation, F05, and this track without duplicating existing engines; awaiting protected reception on `main`.
- [x] Reuse current templates, publishing workflows, evidence schema and
  work-package interfaces; inventory existing Astro Polyglot and Typst consumers.
  - *Evidence:* `profiles/continuous-publication.json` links existing templates/publishing components and `applicability-inventory-20261226.json` records 90 active public non-fork non-archived repositories with explicit provenance.

## Phase 2: Evidence projection and build planning
- [x] Define a typed publication projection of existing accepted evidence;
  include immutable source/data identity, rights, status and limitations.
  - *Evidence:* `schemas/publication-projection-v1.schema.json` (strict Draft-07 with non-all-zero digests and bounded unique arrays) and `scripts/continuous_publication.py:validate_projection`.
- [x] Implement and test a deterministic dependency planner, selective
  invalidation, cycle/missing-input diagnostics, cache integrity and no-op replay.
  - *Evidence:* `scripts/continuous_publication.py:plan_publication_build` and `tests/test_continuous_publication.py` on Python 3.15.1 (including cache-byte verification, global hold propagation, and full fingerprint inputs).

## Phase 3: Renderers and validation
- [~] Restore [the shared Typst check](https://github.com/edithatogo/repository-standards/actions/runs/51937335792)
  for the synthetic brief. The pinned formatter found one missing trailing
  comma. Include Typst files outside the starter tree in the PR filter because
  the formatter checks the whole checkout. Verify the receiving build separately.
- [~] Qualify existing pinned Typst and Astro Polyglot adapters on inert fixtures;
  preserve existing manuscript and journal-specific formats.
  - *Evidence:* `tests/fixtures/continuous-publication/` and `qualify_inert_fixtures` validate inert Typst and Astro Polyglot source fixtures offline while keeping legacy LaTeX/Quarto/Word supported and native Typst HTML optional/unqualified; native Typst/Astro compiler invocation remains pending.
- [x] Build cross-format citation, numeric, figure, layout, accessibility and
  audience/rights checks with immutable review receipts.
  - *Evidence:* `schemas/publication-review-receipt-v1.schema.json` (with cross-field state invariants) and negative controls covering rendered numeric drift, missing citation, missing alt text, broken heading hierarchy/relative links/images, and restricted sources/figures.
- [x] Document optional model editorial assistance as shadow-only; compare
  reviewed drafts with deterministic baselines before any separate admission.
  - *Evidence:* `profiles/continuous-publication.json` (`default_enabled: false`, `mode: "shadow_only"`) and `scripts/continuous_publication.py:compare_editorial_shadow`.

## Phase 4: Reconciliation and acceptance
- [x] Add a bounded event/daily metadata-only reconciliation interface; verify
  deduplication, bounded retry, failed-state retention, and last-valid receipt.
  - *Evidence:* `scripts/continuous_publication.py:reconcile_publication_state` verified by `ContinuousPublicationReconcilerAndEstateTests` (strict `prior_state`, RFC 3339 calendar checks, terminal failure locks, and finite attempts).
- [~] Qualify a public documentation-only canary using existing CI and recorded
  source/receiving checks, with no deployment or research execution.
  - *Evidence:* `tests/fixtures/continuous-publication/` exercised offline via `tests/test_continuous_publication.py` and CLI `qualify-fixtures`; hosted PR qualification and receiving-main check URL remain pending.
- [ ] Incorporate optional profile selection and acceptance receipts into
  Conductor's existing track-template/status contracts after central reception.
  - *Open:* Central reception on `main` must precede Conductor template integration.

## Phase 5: Consumer rollout
- [x] Inventory active public repos and produce an applicability/ownership map;
  preserve unavailable/unknown and explicit non-applicable results.
  - *Evidence:* `applicability-inventory-20261226.json` (90 active public non-fork non-archived repos captured via GitHub REST API with `generated_at` and `source` provenance; `portfolio_acceptance_open: true`).
- [ ] Receive independently reviewed, non-overlapping consumer adaptations in
  dependency order; verify exact receiving CI and preserve each existing site.
- [~] Generate the estate coverage and outstanding-gate report from actual
  receipts. Keep portfolio acceptance open until the denominator reconciles.
  - *Evidence:* `scripts/continuous_publication.py classify-estate` classifies public repo metadata with explicit denominator counts, `receipts_evaluated: false`, `portfolio_acceptance_open: true`, and `consumer_rollout_verified: false`; receipt-backed rollout coverage awaits consumer PRs.
