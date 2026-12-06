# Aggregate System One probe campaign — 6 December 2026

Refs #192, #331, #332, #334 and #336. D05 early offline increment of the
[System One frontier extension](systemone-frontier-20261206.md).
Receive D01–D04 first. Reconciled disjoint recovery-arbitration main
c7596607a0271b2d8b19089385b7dee778e2981f into the parent stack; the
new F03 ledger at that revision is recovery-specific, not a paid inference
budget store. Do not misuse its repository recovery fence as a model-spend
reservation or add another database. Preserve #330, #333, #335, #320 and
the existing inference/admission holds.

## Offline candidate manifest and accounting

- Preferred model only by default; explicit d1.2-ultra, d1.2 and d1.1
  comparators in stable order. If d1.3-ultra is held, none becomes a fallback.
  One fixed synthetic D04 request per selected model, zero default spend,
  aggregate microdollar ceiling shared across all candidates.
- Reuse D04 evidence-shape and cost validation. Compute arithmetic candidate
  reservations only within the unallocated ceiling, bind campaign ID,
  model, fixed request and evidence digest, proposed cap and planning clock
  into exact operation identities. Digest the ordered manifest; reproducible
  plan is not persisted idempotency, concurrency exclusion or authority.
- Recompute and compare against an independently retained manifest digest;
  refuse foreign records, wrong operation identities and duplicate billing
  receipt claims. D04 validates observations; transport refusals and missing,
  invalid and unavailable results remain visible. Reported usage over a
  candidate bound or reported charge over reservation is held. Missing
  billing is unknown, not zero; keep unreconciled planned ceilings visible.
  Duplicate receipt claims cannot count twice. Actual billing remains null,
  all authenticity/authority flags false, and no reservation is released.
- No live API transport, credential access, workflow, ledger mutation,
  admission, retry, or cost incurred.

## Validation and remaining gates

Local test-first RED missing module; GREEN seven focused methods and
all 37 staged System One methods passed; compileall passed, Python 3.13.5.
Exact tested source/test blobs 5fc878277139791cda2d96b5a9d932693fb28b70 and
d6dde0c98324764186d49b87ef966ee27b6650f3. Required hosted Python 3.15.2 full
suite, independent review and receiving-main verification remain separate.

Next, jointly with F03/F07 owners, authenticate independently obtained
provider terms, model version, billing and execution evidence using
the existing attestation boundary; establish a narrowly scoped durable
reservation for request/spend operations within the existing controller
ledger, with atomic consume-once and terminal billing reconciliation.
No second writer/scheduler. Never reissue a possibly charged unknown
request merely because the client timed out. Reserve against an
independent provider-enforced ceiling and hold on unverifiable charges.
Separate authenticated trial approval, isolated fixed-input collection,
fresh identity checks and aggregate cost acceptance are still required.
No assertion that a model has run, a provider-side cap is enforced,
actual expenses are known, or an operator has approved nonzero spend.
