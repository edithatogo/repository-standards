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

## Receiving-main API compatibility correction

[#210](https://github.com/edithatogo/repository-standards/pull/210) merged
at 3530d88afb2815822af054c8387be9888ba842b0 after eight successful refreshed
exact-head checks, independent no-finding review and resolved original access
race. Five of six observed receiving-main checks passed; the actual catalogue
[run 46242140013](https://github.com/edithatogo/repository-standards/actions/runs/46242140013)
failed after all 12 focused controls passed. Downloaded artifact 15301614189
is 13883 bytes; independently computed SHA-256 matches provider metadata:
32c846fc07e8bcecc2da1bb741b89d8a14fdc28d2ca6b1b8b45d88812755ff3a.
29/33 queries were observed, with trending queries unavailable for NLI, graph,
world and verification. No raw historical responses or failure codes were
retained, so exact historical causes cannot be reconstructed. Independently
retrieved subsequent public responses for all four query URLs reproduced
creation timestamps on 2022-03-02 at 23:29:04 or 23:29:05 UTC with last
modification before that instant. The original parser rejects these pages as
invalid chronology. The Hub ModelInfo documentation explains the creation-date
floor: https://huggingface.co/docs/huggingface_hub/en/package_reference/hf_api#huggingface_hub.ModelInfo .

This correction recognizes only the two exact observed backfill instants.
Schema v2 retains the reported timestamp, marks possible legacy backfill,
sets usable created_at to null, and keeps ordinary inverted chronology invalid.
No assertion of true publication date or role fitness is made. Other access,
identity, size and validation controls remain. Per-query diagnostic reason
codes are allowlisted, never raw provider text. A failed query still fails
collection; no blind retry, inferred completeness, admission or promotion.
Transport failures remain bounded and safely categorized.

Python 3.13.5: verified original source and test blobs, added four regression
methods, RED with four failing subcases and three errors, then all 16 focused
methods passed and compileall passed. Exact corrected tested blobs:
- script: 4479206bd2a252c124944e3b50f3de71c9b3b527
- tests: 38cb036c2014efe49012abe19e09431c67796194

Receiving-main native requalification required, including independent artifact
readback. Do not claim real API compatibility from fixture results. #212 is
the existing paired candidate-review owner; #213 is the separate role admission
candidate. Keep scope to this compatibility correction before adding curated
model revision checks and three extra discovery roles from #211. No inference
or authority change; preserve #196/#202 and operator gates.

## Canonical role coverage and curated revision surveillance

Receiving #213 at f5c1c22eb63210a0b91c86118fc8d3bcad50ff5c had all five
receiving checks green. #215 merged independently at 1a9c193d72549c0dccd4da76dae834a8fa8effa1;
runtime qualification remains its owner's scope. #214 native catalogue run
46243080648 observed all 33 queries, 249 distinct model/revision pairs,
13 legacy creation-date unknowns; independently verified archive in #214
closeout. This change extends that single catalogue, not the superseded
#211 implementation.

Schema v3 uses the canonical paired evaluator ROLE_METRICS taxonomy, adds
CI diagnosis, privacy detection and security review, and observes 14 roles
with 42 search requests plus ten fixed exact-model requests (52 total).
Each exact observation checks the requested identity. The observed current
public MiniLM repository revision b95119ce93d3e065de6214e38cd4a97b0f2f2c6d
differs from the held experimental pin c847a3c0e1cad93a5343183ef183f3044e3fc7c2
(#196). No change to that pin or hold. Ten public exact endpoints were
separately retrieved; all ten had expected identity and public access on
this observation. These are curated discovery hypotheses, not measured
winners. Graph/world roles retain deterministic state/graph baselines;
keyword candidates are not demonstrated relevant. Exact requests use
the existing anonymous bounded transport and no arbitrary URL input.

Catalogue rows now retain constrained pipeline, format and safetensors
parameter-count hints, with explicit licence/custom-code/format/size
review holds and an initial >8B screening heuristic. Safetensors total
is a metadata hint, not verified total architecture parameters, weight
bytes or memory fit. Missing values stay unknown; GGUF-only repositories
may have no safetensors count. No licence or executable-format admission
is inferred even if no screening hold is present. LiquidAI's licence
metadata was 'other', and the guard model advertised custom_code; these
require further review. Search role labels, popularity and size never
establish task performance. Full rights text, exact asset hashes, runtime
closure, resource benchmarks and independent qualification remain gated.

Cross-role revision and access changes and within-role metadata conflicts
invalidate affected roles. Exact lookup exclusions remain omitted from
candidate rows; conflicting seed revisions are suppressed. Reports
separate search coverage, exact observation coverage, all-source coverage
and benchmark_state=not_run. Access exclusion is a known observation, not
admission. Missing exact observations fail all-source coverage. Workflow
uses 16-minute ceiling to accommodate 52 bounded requests (each <=15s),
with no weights or credentials. Schema v3 supersedes v2 for new reports;
no migration or durable ingestion claims.

Local Python 3.13.5: original source/test and evaluator dependencies matched
merged blobs; added six focused methods and updated role/schema assertions.
RED: 22 methods, 6 failing assertions/subcases and 5 errors. GREEN: all 22
methods passed, compileall passed. Exact tested source and test blobs:
- b0e767f23cc3cdbf443ee3d5e66add89e96c0edb
- 8a5c2477a4bb8f6bc4d1604ccb2af7a4203bcfc5

Require complete hosted policy, independent exact-head review, actual
receiving-main canary and verified artifact. Weekly recurrence, durable
signed retention, full candidate admission, benchmark scheduling, actual
role oracles and model replacement remain open. Preserve #196/#202 and
operator prerequisites; no new inference experiment or writer activation.

### Additional adverse qualification

Before integration, added controls for contradictory same-revision licence
metadata across roles and missing exact sources within otherwise observed
roles. Both reproduced defects on the original #216 head: one assertion
failure and one missing-field error. Metadata comparisons now span all roles
and exact sources; distinct same-revision metadata_conflict is separated from
revision_conflict and access_conflict. Every role exposes its fixed seed
source dispositions and all_sources_observed; global source completeness
still fails for any unresolved observation. No failed query is recast as
healthy. All 24 focused tests and compileall passed locally (Python 3.13.5).
Corrected exact tested blobs:

- script: cb843cd671fb9ae2d82497c5ca2da8156fc6f861
- tests: 272cbc87b5264ea4a948c8addad1afcf5d35cce5

Original exact-head CI and no-finding independent review are historical.
Fresh hosted and independent current-head qualification plus native API
readback remain necessary. No new authority.

## 5 December 2026 — specialist decision seed increment

Refs #192 and [comparison plan PR #297](https://github.com/edithatogo/repository-standards/pull/297).
The existing anonymous Hub metadata producer gains two exact source seeds:
`LiquidAI/d1-2B` and `baselabs/bison-1` for the existing decision role.
No pinned revision is claimed until observed. Discovery is unqualified;
Bison's 31B size is outside the initial CPU parameter budget, and the
combined MIT/Apache-2.0 licence terms require separate review regardless
of a single metadata tag. Hosted `liquid/d1.3-ultra` is not a Hub model
identity and must not be substituted into this catalogue or free router.
The paired hosted development path is separately proposed in
[standards_check #205](https://github.com/edithatogo/standards_check/pull/205).

Reuse existing bounded GETs, source-disposition accounting and signed
readiness verifier. Two extra exact metadata requests only; no scheduler,
workflow, role registry, inference, budget, paid route or mutation change.
Update producer pins to exact changed source/test blobs; prior receipts
are historical, and fresh independent review, full exact-head checks and
receiving-main signed catalogue observation are required. Source:
https://huggingface.co/LiquidAI/d1-2B ;
https://huggingface.co/baselabs/bison-1 .

Isolated Python 3.13.5 SEEDS-excerpt regression failed on both absent
keys and passed after addition; full catalogue fixture regression added
but not executed locally because the full checkout is unavailable.
Actual source/test blobs: `4da6e88a2f9bdc446aa80ecefc8289605f20f5ca` and
`8668a6d805b23acc968ac90aadf857fd5161dbec`. No runtime qualification or model promotion.

### Review correction — 5 December 2026

Hub metadata now directly observed for Bison `bf8350b2c59eb6c36e95d02a2af870aec18724a7`
and Liquid d1-2B `8d1a2371d74692795ed438fef5c425f2978c80f0` (both licence:other;
Liquid also custom_code). The signed discovery seed remains deliberately
unpinned to observe change; admission and execution require independent exact
revision and rights/runtime evidence. The test now represents the actual
licence tags and checks both licence holds, Liquid custom-code hold and
Bison's initial CPU size hold. Bison's publisher LICENSE/NOTICE distinguish
MIT modifications and Apache-2.0 base; no licence or runtime admission.
Source unchanged; test blob `20a0e23580d8ad146f464fa939bad186f62a61b3` and verifier updated together.
Earlier green workflow [47491083639](https://github.com/edithatogo/repository-standards/actions/runs/47491083639)
is historical; fresh exact-head suite, review and signed receiving evidence
required. No local full-suite execution or model inference in this correction.

### Compact Joey decision model — 5 December 2026

Refs #192, #298 and #299. Add one exact Hub metadata seed through the existing
decision role, not another catalogue or schedule. Public Hub metadata directly
observed: `baselabs/joey-1`, revision `87eb48acc94c1ed7ebc7bff6c66ca326ce578bf9`,
2,721,801,024 BF16 parameters, Qwen3.5-2B base, licence tag other. The pinned
[publisher licence](https://huggingface.co/baselabs/joey-1/blob/87eb48acc94c1ed7ebc7bff6c66ca326ce578bf9/LICENSE)
states MIT modifications and Apache-2.0 base, both required. Full rights,
asset/runtime closure, resource and parity qualification remain held.
No CPU runner support inferred from size; no model downloaded or executed.
Discovery deliberately observes revision changes; admission requires exact pins.

Hosted RED at `65b9ad744b1206d14c48128df0e43661ce8fa178`,
[Policy gate job 145590056422](https://github.com/edithatogo/repository-standards/actions/runs/47493098770/job/145590056422):
missing joey_decision (KeyError), and changed test producer pin refused as
expected. The subsequent minimal source and matching pin correction binds
source blob `497ef648ff70e822e85febd0e04f330449deab74` and test blob `ba93ea1bb8eabd600954469a90b52031e70c1af7`. Fresh full policy,
review and signed receiving-main discovery/readiness remain required.
No hosted inference, new credential, promotion, write authority or spend.

Receiving reconciliation: original #299's corrected head
`57fdd97a4f0b3a0655d507a6c021046e37de5753` passed policy/privacy/Actions lint.
Current main `bfa46dff18c0e182e735c199c571f60e6f279087` independently changed the readiness verifier and
review queue. Keep those changes; apply only the Joey source/test pins
to the current verifier. The three unchanged source/test/documentation
preimages were verified; fresh combined-head checks and signed observation
remain required. This is no admission or execution authority.
