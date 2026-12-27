# Continuous documentation and research publication profile

Status: central source, hosted native Typst PDF/HTML, Astro static site-build
canary, and optional Conductor track-template propagation received on main
(consumer rollout and native Typst HTML accessibility/navigation parity remain
open).
This profile extends the existing [typesetting acceptance](typesetting-acceptance.md),
[research evidence standard](research-experiment-evidence-standard.md),
[work-package contract](work-package-standard.md) and
[publication components](../publishing/README.md). It is not a replacement for
them. See the [Conductor delivery track](../conductor/tracks/continuous_publication_20261226/index.md),
[profile](../profiles/continuous-publication.json),
[projection schema](../schemas/publication-projection-v1.schema.json),
[review receipt schema](../schemas/publication-review-receipt-v1.schema.json),
and [CLI tool](../scripts/continuous_publication.py).

## Applicability and output selection

Keep existing working Astro Polyglot developer documentation, navigation, API
references and multilingual sites. Use Typst as the default typesetting candidate
for new academic reports, protocols, manuscripts, posters and presentations
where the receiving institution or journal permits it. Existing LaTeX, Quarto,
Word and other submission formats remain supported where required. Treat native
Typst HTML as optional until accessibility, navigation and export parity are
qualified. Share metadata and figures rather than duplicate prose by hand.
Retain existing Mermaid diagrams and use native data-derived accessible figures
with machine-readable tables. Do not migrate repositories merely to standardize
a renderer. A software-only repository need not add an academic manuscript.

## One evidence package, many views

Reconcile an approved result, milestone, dataset release or documentation change
against the existing Conductor and evidence manifests. The publication projection
references, rather than copies, the authoritative records: programme/stream/project
research-question IDs, requirements/MoSCoW, methods, design, dataset catalogue,
accepted aggregate results, limitations, citations, figure IDs and licences.
Capture exact source commit, immutable dataset revision, artifact checksum,
transformation receipt, approval status, audience and template/tool version.
Preserve distinctions between planned, observed, reviewed, accepted and released.
Only rights-cleared public material enters a public build. A missing, withdrawn,
restricted or stale source cannot silently become a published result. A change
in acceptance or rights invalidates any dependent candidate view.

## Deterministic publication lifecycle

```mermaid
flowchart LR
    A[Accepted source change] --> B[Reconcile manifests]
    B --> C[Select affected output graph]
    C --> D[Render review artifacts]
    D --> E[Validate evidence and formats]
    E --> F[Reviewed candidate receipt]
    F --> G[Existing release decision]
    G --> H[Versioned public artifact or private archive]
    R[Daily reconciliation] --> B
    E -->|Failed or unknown| Q[Hold with evidence]
```

1. Trigger on a verified relevant source change or daily metadata reconciliation.
   Ordinary PR builds produce review artifacts only; no automatic research rerun.
2. Maintain a declarative dependency DAG from input and template fingerprints to
   output IDs. Resolve exact identities and eligibility before planning; reject
   cycles, missing inputs and ambiguous owners. Compute the affected subgraph,
   reuse verified unchanged artifacts and record why each output was rebuilt.
3. Use reusable version-pinned builders for Astro Polyglot web docs and Typst
   documents; use existing adapters for required formats. Generate navigation,
   citations, figures, downloads and accessibility metadata from the same inputs.
4. Optional local CPU editorial models may propose non-authoritative wording,
   captions or lay summaries from eligible supplied evidence. Default off;
   no tool, network, shell, repository-write or release authority. A model
   cannot create a finding, modify its numerical meaning or approve itself.
   Compare deterministic baseline and reviewed drafts; withhold unsupported text.
   Reuse the existing [shadow-only local AI contract](local-ai-pr-review-standard.md)
   where applicable; separate evidence review is mandatory before acceptance.
5. Verify links, citations, numeric and table parity, source/figure provenance,
   layout, accessibility, licence/audience, deterministic inputs and output
   checksums. Failed, skipped and unknown gates are explicit, not passes.
6. Produce an immutable review receipt with source, template and output identities,
   validation and approval state. Use the existing review and release process;
   publication, journal submission, and clinical/institutional acceptance remain
   distinct. Keep private reports and restricted evidence out of public artifacts.
7. Retain bounded retry and resume semantics: one active writer per output scope,
   idempotent input keys, a finite retry budget for transient failures, preserved
   failed receipts, and verified reuse of last-known-good outputs. Avoid rerunning
   expensive analyses when a presentation or narrative changes. Never present
   a held previous output as current; label its last verified revision.

## Control-plane state and estate reporting

The existing Conductor owns planned work and receiving evidence. A publication
attempt has a separate, typed state: discovered, held, eligible, planned,
rendered, validated, reviewed, release-authorized, released or failed. Only
owner-authorized existing transitions may reach release. Record state,
timestamps, input fingerprint, dependency/output IDs, attempts and reason; never
infer scientific acceptance or approval from a successful build. The daily
reconciler reports drift, unsupported formats, blocked evidence, invalidation,
stale/cached output, an exact receipt and eligible profile coverage. Read-only
discovery and review do not grant new source, workflow or publishing authority.

## Adoption criteria

Central Standards first; qualify in an inert public canary using deterministic
fixtures and existing CI. Demonstrate no-op rebuild, selective invalidation,
reproducible outputs, missing-source hold, rights withdrawal, bounded recovery,
and preserved draft/release separation. Compare Astro and Typst outcomes for
eligible documents; test native outputs, not merely source formatting. Then
inventory all owned active public repositories and classify as software docs,
research/publication, hybrid, or explicitly not applicable/held. Roll out one
reviewed consumer work package per ownership boundary, retain existing docs and
CI, verify consuming revision and receiving checks, and track coverage by
repository. Unknown and failed qualification remain explicit. No default
private-data exposure, new model deployment, automatic external submission or
unapproved publishing is part of this profile.
