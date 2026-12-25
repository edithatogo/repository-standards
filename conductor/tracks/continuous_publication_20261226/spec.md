# Specification

## Outcome

Provide an optional reusable continuous publishing profile that reconciles
approved evidence into versioned documentation and academic review artifacts,
rather than asking agents to manually curate each output. Preserve working
Astro Polyglot repos and prefer Typst for appropriate academic outputs.

## MoSCoW

- Must: one source-bound evidence projection, deterministic DAG and incremental
  build plan, rights/acceptance gates, existing renderer reuse, immutable receipts,
  explicit failure/unknown state and no implied research or release acceptance.
- Must: preserve existing source, renderer, approval, publication and privacy
  boundaries; use only eligible public data in public CI.
- Should: daily read-only drift and missing-artifact reconciliation, estate
  applicability dashboard, accessible diagrams/tables, versioned consumer
  integration and independent review.
- Could: additional native Typst HTML, slides, DOCX or journal-specific
  renderers where qualified; optional shadow-only local editorial assistance.
- Won't: automatic scientific analysis or claim generation, new autonomous
  repository writers, submission, indiscriminate migration, or new paid compute.

## Acceptance

Exact source/dataset/template identities and output hashes are reproducible.
A no-change input repeats the same logical result without unnecessary work.
A change invalidates exactly the affected views; missing or restricted inputs
remain held. The canary builds only fictional fixtures, reports failures and
does not publish. Acceptance and reporting preserve current gating conventions.
Per-consumer receiving CI and declared non-applicability are separately verified.
