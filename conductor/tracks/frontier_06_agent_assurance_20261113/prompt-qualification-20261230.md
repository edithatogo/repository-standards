# D03 prompt qualification — 30 December 2026

Status: additive implementation and evidence-receiving candidate. New logical
renderers and advisory calibration code are not native task qualification.
This record extends F06 D03 and F03 SM03/SM08; it creates no competing track,
qualification registry, executor or scheduler. F03 owns operational policy and
maintenance, F06 owns semantic rendering and scientific assurance, and Models
Lang QS-03 owns native conditions, datasets and the existing qualification registry.

## Baseline and preserved evidence

The reconciled source bases are Repository Standards `6874349bd7089e488f40b107d9d3417fb01d1788`
and Models Lang `8284121a5d3799e1cb4a7e7744a7d2eb3fa71fe2`. The earlier PRs
listed in the programme request were received and subsequently extended. Reuse
the existing compiler, native contracts, conditional reranker and wave evaluator.
The [Models Lang companion record](https://github.com/edithatogo/models_lang/blob/feat/prompt-qualification-20261230/conductor/tracks/qualification-system_20261229/prompt-receiving-20261230.md)
is the candidate evidence handoff; its publication and checks remain separate.

[Fresh historical replay 52736793503](https://github.com/edithatogo/models_lang/actions/runs/52736793503)
reproduced all 17 members of original replay 52468582497 byte for byte. ZIP
container hashes differ and remain separate. The original ten native responses,
111 answers, four controls, nine residual abstentions, one quarantine-review
disposition and zero eligible reranker cases remain preserved. No new inference
was needed for this replay; local checks verified receipt and file bindings.

[Complete-wave replay 52572931483](https://github.com/edithatogo/models_lang/actions/runs/52572931483)
had already evaluated all 360 native observations from run 52557266059 in
Actions: 20 base, 20 rubric, 64 duplicate-pair and 256 ranking observations.
The current candidate receives that output instead of repeating collection.
All original failed waves and runtime/terminal-memory evidence remain history.
The prompt candidate appends four functional wave records to the original 20.
Concurrent Models Lang PR92 appends two separate greedy-development failure/
blocked records. Reconciliation preserves all 26: 13 passed, eight failed,
five blocked and **zero task-qualified**. These are functional records, not
26 independent quality experiments, and the original 20 remain unchanged.

Legacy P00/P01/P02/P03 category correctness is 10/10, 9/10, 10/10 and 10/10;
category Brier is 0.1300668757, 0.2158760827, 0.0087194519 and 0.1300668757
on the retained 0–2 convention. All four retain nine residual abstentions.
Explicit category definitions improve the observed distribution, but remaining
content, tracker, completeness and category gates still prevent acceptance.
Qwen R00–R03 each rank the proposed match first in 12/12 positive development
families, compared with lexical 6/12. Four no-match families stay separate;
all eight duplicate-confirmation simulations remain zero-eligible at 0.95.
The companion report retains paired exploratory intervals and full denominators.
These authored, exposed cases do not establish calibration, holdout accuracy,
retrieval recall or an operational cascade benefit.

## Requirements and implementation boundary

| Requirement | Current implementation or acceptance evidence |
| --- | --- |
| Preserve historical identity | Frozen compiler/evaluator bytes, request hashes, original ZIPs and independently checked import/replay bindings |
| Version semantic experiments | [Registry v2](../../../profiles/issue-prompt-registry-v2.json), [logical renderer](../../../scripts/issue_prompt_registry.py) and behavioral tests; semantic closure and implementation digests |
| Separate task, wording and policy | Task/category/criterion definitions, wordings, native/generative/ranker renderers, state, calibration and unchanged policy references |
| Preserve native score meaning | Liquid distributions/ordinal median, generative discrete/null and Qwen logit margins remain distinct; unavailable adapters cannot fall back silently |
| Isolate calibration and missingness | [Advisory calibration implementation](../../../docs/issue-prompt-calibration.md); calibration-only fits, family support, input bindings and explicit missing/held outcomes |
| Group and adjudicate the new benchmark | Existing Models Lang dataset contract; 36-family pilot, preserved authored snapshot and separate blind AI-adjudicated v1.1 version; agreement measured in Actions run 52748033238 with original report retained |
| Bind empirical claims to execution | Actual new panels, benchmark responses and calibration fits require reviewed Actions conditions and original resource receipts |
| Receive and integrate independently | Independent source findings resolved; candidate policy validation passed 5,130 tests with 155 skips; remaining hosted/receiving gates stay open |

The registry is a prompt-definition manifest within the existing programme;
qualification evidence and admission remain in Models Lang's existing registry.
Its renderer emits logical inputs only. Native tokens, model identity, runtime,
permissions and resource fit must be established by the existing executor.
Incomplete or incorrectly typed completeness inputs now fail before rendering.
All model, write, promotion and policy authority flags remain false.

## Versioned panel mapping

Use `maintenance-prompts-v2/Pxx`, version 2.0.0, for the requested programme.
Never overwrite the meaning of `d03-prompt-panels-v1/Pxx` in saved evidence.
Legacy P02 means category definitions; new P02 means applicability. Legacy P12
means duplicate-scope wording; new P12 means candidate-context isolation.

| New ID | Implemented source or explicit hold | Historical comparator |
| --- | --- | --- |
| P00 | Exact native request bytes; historical match requires its original hash | P00 |
| P01 | Instruction-only, definitions-only and combined conditions | P01 and P02 as separate ablations |
| P02 | Applicability plus substantive category, preserving an indeterminate pathway | P07 |
| P03 | Holistic completeness or 23 separate evidence components | P03 holistic |
| P04 | Compact JSON, pretty JSON and plain-text fields | P04 covered JSON formatting only |
| P05 | Stable seeded option ordering with unchanged labels/descriptions | P05-r01 through r08 were cyclic rotations |
| P06 | Bundled versus isolated questions | P06 |
| P07 | Deferred pending independent development examples and leakage review | P08 was deferred |
| P08 | R00–R03 instructions in the existing Qwen body format | R00–R03 |
| P09 | Separate temperature/logistic/isotonic calibration code; no empirical fit | No fitted historical calibrator |
| P10 | Deferred: sequential/parallel advisory architecture condition | No equivalent; old P10 was content wording |
| P11 | Deferred: reviewed hierarchy and equivalent native scoring | No equivalent; old P11 was tracker wording |
| P12 | Matched isolated questions with/without candidate context | P09, compared with P06 |
| P13 | Explicit evidence-present/evidence-absent completeness wording | New logical condition |
| P14 | Category-instruction paraphrase and state formatting | New logical conditions |
| P15 | Full/concise rubrics and measured byte counts; tokens unknown | New logical conditions |

Each condition remains unqualified. A supported renderer is not proof that all
its panel instances were executed, that paraphrases are semantically equivalent,
or that a higher confidence value is preferable.

## Staged experiments and applicable models

The [literature register](prompt-literature-20261230.md) separates published
results, provider recommendations and local hypotheses. Start with P00 and
single-factor P01/P03 comparisons; preserve instruction-only and definition-only
ablations before testing their combination. Test representation, order,
bundling and candidate-context changes on matched source families. Advance
P13–P15 only after these screens; few-shot examples must come from development.
Fit P09 after prompt selection on a separate calibration partition. Freeze the
selected configuration before inspecting holdout results. Treat architecture
and hierarchy as separate reviewed factors, not part of an uncontrolled grid.

| Model or baseline | Applicable task | Current compatibility and permission boundary |
| --- | --- | --- |
| Liquid d1-2B GGUF | Category, binary completeness and duplicate assessment | Existing exact Q4_0 CPU condition has native development evidence; new conditions need review; ordinal median is retained |
| Liquid d1-2B BF16 | Native decisions | Separate checkpoint; GGUF results do not qualify it |
| BaseLabs Joey/Bison | Declared SystemOne decision comparison | Pinned metadata; exact runtime/readout/licence/task admission outstanding |
| BaseLabs Elephant/Mammoth | OneJev decision primitives | CUDA/checkpoint-specific runtime; not admitted to the 6 GiB CPU condition |
| Nemotron 3.5 Decision 8B BF16 | Native decision comparison | Failed CPU canary retained: three responses, fourth timeout; no passed comparator |
| Qwen3-Reranker-0.6B | Query/candidate ranking | Exact CPU condition has 256 full-wave scores; margins are not calibrated duplicate probabilities |
| Registered MiniLM2/DeBERTa/ModernBERT NLI | Entailment/contradiction | Different native role; not an additional qualified decision or reranker cohort |
| Deterministic controls/title-token Jaccard | Control and lexical ranking | Existing fixed baselines; within-pool ranking does not measure retrieval recall |

This matrix follows the existing producer catalogue/conditions and companion
record. The broad model inventory is not an installed or enabled execution
queue. No model is task-qualified for the new corpus.

## New benchmark, cadence and remaining acceptance

The new Models Lang candidate at
`catalog/datasets/maintenance-prompt-qualification-20261230/` contains **36
declared source families**, 72 issue presentations, 16 ranking sets and 64
candidate slots, represented by 88 manifest rows. Its deterministic label-blind
split assigns 18/9/9 families to development/calibration/holdout. Every
presentation and candidate stays with its source family; extra presentations
do not increase independent n. The split is not category-stratified.

Two fresh blind AI rater contexts and a separate adjudicator supplied complete
references without author labels or model outputs. Their original files and
external blind freeze are preserved. A new v1.1 manifest binds each full case,
definition and reference while retaining the authored manifest unchanged.
This is independent AI annotation, with no human task-owner validity claim.
Agreement was measured by the new reporter in Models Lang
[Actions run 52748033238](https://github.com/edithatogo/models_lang/actions/runs/52748033238)
at `8a66f716147604cb2480d91886b415f8c298e343`. Category, auxiliary
applicability, auxiliary completeness and abstention labels agree in 72/72
presentations each (nominal kappa 1). Candidate relations agree in 63/64 pairs
(98.4375%, kappa 0.97812). There are no missing judgments. This is descriptive
AI-agent agreement, not correctness or independent human validity; correlated
presentations and candidates do not support IID uncertainty intervals.

The pilot's applicability and completeness labels are auxiliary and differ
from new P02 and historical/P03 respectively; direct scoring across those
contracts is held. All candidate titles are identical, so the next ranking
experiment needs a frozen full-text lexical baseline. Nine calibration
families fall below the 20/40/100 family minimums, which themselves are not
power guarantees. Error tolerances, resource budgets, the exact experiment
condition and the unmet holdout precision target remain blockers. No native
response or fitted calibrator exists for this new cohort.

[Hosted policy validation 52741679981](https://github.com/edithatogo/repository-standards/actions/runs/52741679981)
passed at candidate `4c1b88264e91f63aa5bbf00896c5f1abe79ee483`: 5,130
tests, 155 skips, zero failures/errors across 387 modules. The
[original artifact and receipt](evidence/prompt-qualification-20261230/hosted-validation-52741679981.json)
are retained. This does not claim all PR checks or protected receiving.
The earlier local Unix-socket capability failures are preserved separately;
the hosted run exercises those tests without altering them.

The [fresh review-cost observation](evidence/prompt-qualification-20261230/review-cost-controls-verified-20261230.json)
supersedes the earlier unknown-setting hold. Visible GitHub settings in both
repositories have no automatic Copilot review rulesets and all AI review,
security-scan and autofix features disabled. No settings were changed. The
provider-neutral policy does not require an inaccessible Codex account page
when inspection identifies no additional automatic provider. Ordinary required checks and
protected receiving remain mandatory. Later main revisions and PR92 are
reconciled as dependencies; candidate validation never implies a received tree.

The [natural cadence receipt](evidence/prompt-qualification-20261230/cadence-observation.json)
retains four successful RS `schedule` runs: 52404089585, 52474928040,
52607327256 and 52701969788. Model startup, the mini-SWE loop and publication
were skipped after deterministic prechecks. The configured cron is
`43 0,12 * * *` (10:43 and 22:43 Brisbane), but individual cron-slot identity
was not returned. This proves observed natural dispatch, not both scheduled
semantic workloads or sustained twice-daily advisory service. The Models Lang
caller is manual-only. Experiments remain separate from routine workloads.

| Remaining gate | Owner | Concrete next action |
| --- | --- | --- |
| Reviewed source and protected receiving | F06 integrator; QS-03 for producer | Resolve review findings, run prescribed native/hosted checks, receive exact heads and verify resulting trees |
| Annotation agreement and reference validity | QS-03 dataset owner with scientific panel | Execute and retain agreement statistics for the preserved raters; review AI-reference limitations and expand support before model selection |
| New bounded native condition | QS-03 runtime owner | Bind selected prompts, model/checkpoint/runtime, exact inputs, token limits, resource budgets and original receipts; execute in Actions |
| Calibration and selection evidence | F06 statistics owner | Use calibration data only, explicit error costs and disjoint holdout; retain sample-support holds and uncertainty |
| Conditional/parallel ranking benefit | F03 policy and F06 | Compare truly competing independently labelled candidates; preserve zero-eligible outcomes and existing holds |
| Operational schedule delivery | F03 SM02 | Observe eligible advisory tasks at both natural schedules and report delivered work, skips and resource use separately |
| Existing-registry task admission | QS-03 and F06 | Admit only reviewed task evidence after all dependencies; source tests and functional receipts cannot promote a model |

No current acceptance marker closes F03 SM03/SM08, F06 D03 or QS-03 scientific
qualification. Calibration/architecture benefit, broader model superiority and
deployment readiness remain unknown until the corresponding evidence exists.
