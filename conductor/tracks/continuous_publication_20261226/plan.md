# Implementation plan

## Phase 1: Profile and ownership
- [x] Receive the proposed profile, classify existing tools and reserve owners
  for evidence, builders, release receipts and estate coverage.
  - *Evidence:* `profiles/continuous-publication.json` (`continuous-publication-v1`) reserves owners across F04, template consolidation, F05, and this track without duplicating existing engines; received on `main` via [#677](https://github.com/edithatogo/repository-standards/pull/677) (`38295e05a5cd4e7ea8a7953069f359264183223b`) and [#680](https://github.com/edithatogo/repository-standards/pull/680) (`d95182c4b35b4834b43706b8c893e1fa131ab541`).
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
  - *Evidence:* `tests/fixtures/continuous-publication/` (including `refs.bib` referenced by `typst-brief.typ` and `astro-site/` rendering `astro-page.md`) and `qualify_inert_fixtures` validate inert Typst and Astro Polyglot fixtures offline while keeping legacy LaTeX/Quarto/Word supported and native Typst HTML optional/unqualified (`profiles/continuous-publication.json`). [#692](https://github.com/edithatogo/repository-standards/pull/692) (`64c36923787563bf2e93d0b2b4961787e300536b`) added and executed `.github/workflows/continuous-publication-canary.yml` on receiving `main` ([run 51961228030](https://github.com/edithatogo/repository-standards/actions/runs/51961228030), artifact `continuous-publication-canary-51961228030-1` id `17917277483`, `sha256:b031c0412f5ef5841e157059ca63a5b3e2dc0089026ff7d2d4aaafb2ca3986db`): checksum-pinned native `typst v0.15.1` reproducible PDF (`typst_pdf_sha256: 6f68448f3a6d5e3526768b0e51ce7388e987ea3a32636da8f3450e8002f6eb08`), `typstyle v0.15.4 --check`, `qpdf --check`, `pdftotext`, Node `26.15.0` pinned `templates/docs` `markdownlint-cli2 v0.24.2`, Python `3.15.1` CLI, and `#684` Conductor hook validation all passed (`deployment_performed: false`, `write_authorized: false`, `release_authorized: false`, `scientific_acceptance_inferred: false`). The follow-up canary increment adds a pinned `astro@7.5.3` static site build (zero `npm audit` findings via scoped overrides for `css-what@8.1.0`, `css-select@7.0.0`, and `domutils@4.1.2`; byte-for-byte reproducible across two builds) plus a reproducible native `typst v0.15.1 --features html --format html` probe on `typst-brief.typ`. Kept `[~]` pending full accessibility/navigation export parity review for native Typst HTML and live consumer Starlight/Polyglot verification.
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
- [x] Qualify a public documentation-only canary using existing CI and recorded
  source/receiving checks, with no deployment or research execution.
  - *Evidence:* `tests/fixtures/continuous-publication/` exercised offline via `tests/test_continuous_publication.py` and CLI `qualify-fixtures`; hosted checks passed on [#677](https://github.com/edithatogo/repository-standards/pull/677) (`38295e05a5cd4e7ea8a7953069f359264183223b`, PR `Policy gate` [51936894858](https://github.com/edithatogo/repository-standards/actions/runs/51936894858), `Estate conformance` [51936894848](https://github.com/edithatogo/repository-standards/actions/runs/51936894848), `Source quality` [51936894999](https://github.com/edithatogo/repository-standards/actions/runs/51936894999), `Conductor runtime` [51936894849](https://github.com/edithatogo/repository-standards/actions/runs/51936894849); push `Policy gate` [51937335777](https://github.com/edithatogo/repository-standards/actions/runs/51937335777)). `#677`'s initial `Starter catalogue` `typstyle` failure (`Shared Typst workflow qualification / build`, PR [51936894892](https://github.com/edithatogo/repository-standards/actions/runs/51936894892) / push [51937335792](https://github.com/edithatogo/repository-standards/actions/runs/51937335792), job `160579781080`) was repaired by [#680](https://github.com/edithatogo/repository-standards/pull/680) (`d95182c4b35b4834b43706b8c893e1fa131ab541`, PR `Policy gate` [51940249791](https://github.com/edithatogo/repository-standards/actions/runs/51940249791), `Source quality` [51940249974](https://github.com/edithatogo/repository-standards/actions/runs/51940249974); push runs `51940392390`/`51940392361` were cancelled/superseded by later pushes). Subsequent `main` `620c0aa82d3f3c872050d485047d9719d325474f` passed both `Policy gate` [51940816725](https://github.com/edithatogo/repository-standards/actions/runs/51940816725) and `Starter catalogue` [51940816803](https://github.com/edithatogo/repository-standards/actions/runs/51940816803). Independent review and Codex hardening fixes were received in [#686](https://github.com/edithatogo/repository-standards/pull/686) (`e039110f7c27d25cefc6933f58a1917d44af8589`, all PR checks green, WP1 re-review 0 High/Medium). Native Typst/docs canary execution was received in [#692](https://github.com/edithatogo/repository-standards/pull/692) (`64c36923787563bf2e93d0b2b4961787e300536b`, `Continuous publication canary` [51961228030](https://github.com/edithatogo/repository-standards/actions/runs/51961228030)). Consumer rollouts remain open.
- [x] Incorporate optional profile selection and acceptance receipts into
  Conductor's existing track-template/status contracts after central reception.
  - *Observed evidence (26 December 2026):* Central reception is complete (`#677`/`#680`/`#686`/`#692`); [#684](https://github.com/edithatogo/repository-standards/pull/684) (`a922531e379b68294db0fd430295f568cc07e9cc`) received optional pure-stdlib `publication_profile` and core `publication-review-receipt-v1` invariant validation in `scripts/conductor_runtime.py` and `scripts/sync_conductor_views.py` (receiving `Conductor runtime` [51948564937](https://github.com/edithatogo/repository-standards/actions/runs/51948564937), `Source quality` [51948564984](https://github.com/edithatogo/repository-standards/actions/runs/51948564984), `policy-gate` job `160615023293`); and this work package adds opt-in `--publication-profile` propagation in `scripts/create_project.py` (pure stdlib, strict `O_NOFOLLOW` single-link bounded profile resolution, omitting by default, verified by `tests/test_create_project.py` with `conductor_runtime` and `sync_conductor_views` round-trip checks).

## Phase 5: Consumer rollout
- [x] Inventory active public repos and produce an applicability/ownership map;
  preserve unavailable/unknown and explicit non-applicable results.
  - *Evidence:* `applicability-inventory-20261226.json` (90 active public non-fork non-archived repos captured via GitHub REST API with `generated_at` and `source` provenance; `portfolio_acceptance_open: true`).
- [ ] Receive independently reviewed, non-overlapping consumer adaptations in
  dependency order; verify exact receiving CI and preserve each existing site.
- [~] Generate the estate coverage and outstanding-gate report from actual
  receipts. Keep portfolio acceptance open until the denominator reconciles.
  - *Evidence:* `scripts/continuous_publication.py classify-estate` classifies public repo metadata with explicit denominator counts, `receipts_evaluated: false`, `portfolio_acceptance_open: true`, and `consumer_rollout_verified: false`; receipt-backed rollout coverage awaits consumer PRs.
