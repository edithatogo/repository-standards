# Bounded model catalogue surveillance — 29 November 2026

Refs #192, F05/F06/F07 and the estate roadmap proposal #209. This is a
read-only discovery increment, not an inference experiment, admission,
benchmark, promotion or deployment. Preserve #196 separate security review,
#202 independent approval, F01/F02/F03 activation gates and existing
#209 ownership. Do not change their branches or active evaluation lanes.

## First slice

The proposed main-only workflow performs weekly, manual or path-limited
push discovery against Hugging Face public model metadata. Each of eleven
roles (embedding, reranking, decision, NLI, coding, language, reasoning,
graph, world, vision, verification) has three fixed keyword queries by
newest creation, latest revision and trending (33 requests, at most ten
rows each). Hub API parameter reference:
https://huggingface.co/docs/huggingface_hub/en/package_reference/hf_api.
Keyword discovery is intentionally bounded and incomplete: it misses
alternative names, tasks, new families and older strong models. Trending
is a discovery heuristic, never a performance measure. No inference API,
weights, model card content, remote code or private repository data.
No credentials are forwarded to Hub. Reuse bounded_process with fixed
HTTPS URL, no redirects, empty credential environment, fixed curl argv,
response byte cap and per-request deadline. Workflow is capped at 12
minutes. Reject missing or malformed identity/revision/access/timestamps,
duplicate JSON keys and page duplicates; exclude gated/private/disabled
models; report conflicting metadata/revisions within a role as a hold.
Only constrained public identifiers, revisions, dates and declared license
tags are retained. Missing license tags mean unknown. Licenses, ownership,
asset provenance, resource needs and role fitness remain unverified.
Provider failure or incomplete query set yields nonzero exit and a partial
report, never catalogue completeness or promotion eligibility.

## Evidence

Python 3.13.5 local focused missing-module RED then nine passing synthetic
methods (including duplicate/malformed metadata, access exclusions,
revision conflict, query coverage, partial collection and sanitization).
Exact tested Git blobs:
- script: 1a1e5994876aebd5a588cc4103975bb41b5b309c
- tests: 8ccfcb730beea457a03081040f3dd3bdcca1ef00

The full qualified policy suite, independent review and current-head
receiving checks are required. Actual Hub response compatibility, metadata
authenticity, schedule, coverage and durable observation retention are
not qualified by synthetic fixtures. The hosted main-push canary must
validate actual response fields/sorts, request/byte bounds, failure
accounting and public artifact contents. If it fails, diagnose without
relaxing validation or claiming completeness. 30-day artifact retention is
not a persistent catalogue. Existing F07 signed ingestion/private store
is the preferred future integration; do not duplicate it.

## Continuous reassessment sequence (planned; no automatic promotion)

1. Weekly candidate discovery by role and current pinned champion revision,
   adding reviewed alternative queries, model-card/license/provenance and
   upstream revision/withdrawal checks. Maintain explicit coverage and
   missing observations; do not trust remote text as instructions.
2. F05/F06: admit exact asset revisions, weight/tokenizer/config and runtime
   dependency digests, rights, isolation, hardware/budget envelope and
   reproducible tests. Keep admitted role-specific champion distinct from
   unqualified candidates. No download/inference experiments until the
   existing security hold and relevant qualification gates clear.
3. F04/F06/F07: monthly (and on approved model/runtime/policy change or
   drift) compare candidates, champion and deterministic baseline on
   frozen independent task-specific and sealed temporal holdouts. Embedding
   and reranking: relevant context recall/ranking and repair uplift; NLI:
   false preservation/contradiction and abstention; decision: calibrated
   harmful eligibility/abstention; code: independent tests and regression,
   cost per durable success; language: facts, references and executable
   documentation; reasoning/verification: plan validity, counterexamples,
   missed harmful changes; graph/world: temporal transition accuracy and
   calibrated uncertainty; vision: platform/browser/accessibility evidence.
   Use existing paired-maintenance evaluator and follow-up contracts where
   applicable. No actual benchmarking is introduced in this slice.
4. F07: record provenance, evaluation cohort, sample sizes/uncertainty,
   coverage, safety and compute, comparison against champion, disaggregated
   results, delayed adverse outcomes, expiry and drift. Detect missed
   surveillance/evaluation and stale or invalid qualification; suspend
   affected lane or retain explicitly qualified fallback.
5. Once independently authorized, shadow/canary compare, require
   predeclared safety and efficacy gates, separate policy/review and
   reversible versioned promotion PR. Never select on popularity, size
   or publication date alone, never permit the model to approve itself.
   Requalify affected roles when model, runtime, policy, prompt, retrieval
   corpus or evaluation changes. No automatic model updates now.

## Independent review correction

[Independent finding](https://github.com/edithatogo/repository-standards/pull/210#discussion_r4730583286)
on the original exact head identified an excluded-access observation being
discarded before reconciliation. Red reproduced seven failing cases/subcases
(public-to-gated, disabled or private and reverse order, and cross-role
contradiction). Corrected parser retains excluded identity/access state only
in memory and never emits it. A conflicting access observation invalidates
all affected roles, clears their candidates, and prevents healthy coverage;
stable exclusions remain omitted. Twelve focused synthetic test methods now
pass locally (Python 3.13.5); compilation passes. Exact corrected tested blobs:

- script: dc86682d0d8c7eae00f1dbe9f2287d2d3e8cea00
- tests: 789b9d7c0e587982d8b9c3652114467eecb4d67d

Original-head checks and review are historical, not acceptance of corrected
bytes. Require fresh full hosted checks, independent review of the correction
and receiving-main API canary; preserve all existing gates.
