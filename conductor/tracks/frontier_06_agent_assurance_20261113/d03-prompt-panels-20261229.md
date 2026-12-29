# Prompt-panel research programme — 29 December 2026

Owner: F06 decision/model assurance (D03), shared F03 SM03/SM08; producer models_lang QS-03.
Status: offline panel implementation candidate; no new inference, admission or
operational policy change. The original frozen canaries and replay are immutable.

## Evidence and research question

The D03 producer run [52467004338](https://github.com/edithatogo/models_lang/actions/runs/52467004338)
and [exact saved consumer replay](https://github.com/edithatogo/models_lang/actions/runs/52468582497)
record ten valid responses and 111 native answers. Nine residual dispositions
abstained, one rejected; all ten top-category predictions matched the authored
category labels, but none met the 0.90 category-confidence gate. The mean winning
category probability was approximately 0.725. There were zero conditional
reranker requests. The single candidate-bearing case had category probability
0.571367 and duplicate probability about 0.9483, below 0.95. None of these
observations establish calibration, independent accuracy or ranking benefit.

We must distinguish model capability, wording, label definitions, formatting,
position bias, decision thresholds and policy composition. Improving confidence
alone is not success. Do not relax thresholds simply to increase coverage.

## MoSCoW requirements

| Priority | Requirement | Evidence/acceptance |
| --- | --- | --- |
| Must | Preserve the received D03 baseline and its four zero-request controls | P00 byte equality; fixed source and case bindings; no writes or transport |
| Must | Use named, versioned panels, exact prompt identities and matched cases | Reproducible request and logical-input hashes; source/revision/model/runtime/adapter receipts |
| Must | Retain missing, invalid, timeout, refused and abstaining outcomes | Existing evaluator; complete denominators; no synthetic replacement observations |
| Must | Separate development, calibration and locked evaluation by independent source/issue family | Freeze independent adjudication and label definitions before evaluating; original D03 is exposed development material |
| Must | Preserve operational thresholds, model admission, budget, rights and authority boundaries | No implicit activation, threshold mutation, live data acquisition, security actions or model fallback |
| Should | Compare semantics across native choice/noul/score and structured-generative outputs | Identical task, state, label IDs, prompt variant and case; discrete correctness/coverage shared, probability metrics only where valid native distributions exist |
| Should | Compare instruction-aware rankers, embedders, NLI and other supported roles with suitable task-local baselines | Fixed candidate retrieval inventory, task-local outcome measures and independent labels |
| Should | Quantify prompt sensitivity, runtime, resource and cost tradeoffs | Balanced category positions; paired uncertainty by family, reported latency/bytes/tokens and failure rates |
| Could | Few-shot development examples, selected combined wording, prompt-specific calibration and read-only parallel evidence | New frozen conditions only after predeclared selection; no production activation |
| Won't | Treat all models/roles as interchangeable, fit on historical diagnostic and claim holdout, or alter security gates | Explicit non-comparability and no promotion |

## Experimental panels

The deterministic compiler in [scripts/issue_prompt_panels.py](../../../scripts/issue_prompt_panels.py)
accepts only the exact historical D03 collection SHA-256
8c8f94a797e88daa6e5442ea26b88ff1cca1c4744c30b34449a5dde94af7c1c2, prepared
at consumer revision f295b29315cc1763f73ed2d7b05212f6ed9cc52d.
No arbitrary input is accepted. Its output is a plan, not an admitted execution
bundle. Source question IDs and candidate order are preserved.

| Panel | Variable | Matched comparator |
| --- | --- | --- |
| P00 | Unchanged original full request | Historical receipt |
| P01 | Explicit primary intent question | P00 |
| P02 | More discriminating category definitions | P00 |
| P03 | Named, operational completeness rubric | P00; rubric interpretation requires adjudication |
| P04 | Structured JSON formatting | P00 |
| P05-r01 through r08 | Eight cyclic category orders plus original, all nine positions represented | P00, not nine independent cases |
| P06 | One question per request | P00 question-wise |
| P07 | Explicit applicability plus substantive category without unknown | Separate applicability-label condition, not equivalent to the 111-answer arm |
| P08 | Few-shot examples | Deferred until independent development examples frozen |
| P09 | Exclude candidate context for non-duplicate isolated questions | P06, not P00; effect localized to candidate-bearing state |
| P10 | Distinguish active request from legitimate quotation in content-assessment question | P00; static synthetic classification only |
| P11 | Explicit tracker relationship and subject | P00 |
| P12 | Duplicate requested-outcome/scope rubric | P00; only one candidate pair currently |
| P13 | Combine prespecified selected variants | Deferred; select on development, not holdout |
| G00/G01/G02 | Discrete output, explicit output domains, answer+evidence excerpt | Each exact native semantic panel and question inventory |
| R00/R01/R02/R03 | Original and three relevance-instruction alternatives | Identical separately frozen candidate pairs; no change to conditional eligibility |

Local test-first preparation exercised the exact archived collection and all
five focused tests passed, including a RED/GREEN regression for the matched
generative arms. Local candidate compiler/test SHA-256 identities:
9cf90d8c24bfa2496d9d4054221eff25b8faded6ad7eac615086f4cd0c410015 /
983a5484d73382abfcc86783b057b2ecc5176142b7cbd370a8368b74226422ed.
The compiled plan has 19 native arms, 392 request instances (272 distinct wire
hashes), 2,018 planned answers, 1,176 logical generative instances (816 distinct
prompt hashes) and four logical reranker inputs over a single candidate pair.
The four deterministic controls are excluded. The plan's SHA-256 is
fcf805f32e2cf490c1a7fed6ba28d7ad129059574132f6fed1108ef6f1950530.
These are planned instances, not executed observations. Plan hashes alone do
not establish rendered model-specific tokenization or runtime qualification.
Whole-request duplicates should be reused only with matching model, runtime,
rendering, sampling and repeat identities; retain logical panel denominators.
Do not turn duplicates or question splits into independent cases.
The actual artifact is retained outside Git; no raw responses or evidence files
are added to the source tree. The exact-collection integration test requires a
caller-supplied preserved collection via PROMPT_PANEL_COLLECTION; ordinary
offline tests need no artifact access. No model inference ran.

## Study design and decisions

1. Preserve P00 as the baseline. Start with P01, P02, P03 on the qualified
   historical Liquid identity in a *separate* reviewed experimental condition.
   Compile model-specific prompt/token bindings and preflight capacity; use
   sequential bounded waves under the existing zero-spend and data gates.
2. Compare question wording and label definitions separately. For P07 obtain
   explicit applicability labels; for P03/P12 ensure equivalence of rubric
   meanings before scoring. Test P04/P05/P06/P09 on matched inputs and report
   position/format dispersion, not just best-case accuracy.
3. Compare native Liquid, BaseLabs and Nemotron candidates only where actual
   checkpoint/readout/runtime are independently qualified. Compare generative
   models on the same semantic items using G arms, with native probability
   measures separate. Generated confidence is not a native probability.
4. Rankers get separately adjudicated positive, related-but-distinct and
   parent/child candidates plus no-match controls with multiple candidates.
   Report retrieval recall separately from rank quality, and decision policy
   outcomes separately from ranking. R arms are shadow research designs, not
   a route to score otherwise ineligible operational cases. One candidate
   cannot measure ordering improvement.
5. Freeze source-disjoint families, independent labels (including
   disagreement/ambiguity), task relevance, costs and selection criteria.
   Use development for panel selection; calibration only for probability
   mapping and threshold choice; report locked holdout once. Use family-level
   paired differences and confidence intervals rather than treating repeated
   questions or permutations as independent. Report both frozen-population and
   eligible/observed denominators. Include baseline and full risk/coverage,
   false acceptance/rejection, macro-F1, Brier/log loss when meaningful,
   resource/failure and cost measures. Do not pick acceptance tolerances
   post hoc. Require task-owner-defined bounds before holdout.
6. Compare the existing conditional route to parallel read-only evidence
   composition on an independently adjudicated synthetic cohort. Maintain
   human authority and deterministic holds. No route may authorize issue
   writes, execution, security intervention or override a hold.
7. Fine-tuning, optimization or broader rollout requires a measured residual
   gap and separate task/model/runtime/rights admission.

```mermaid
flowchart TD
 A[Frozen task and labels] --> B[Compile named prompt panels]
 B --> C[Matched model-specific input and token preflight]
 C --> D{Reviewed exact research condition}
 D -->|Not ready| E[Record hold and missing reason]
 D -->|Qualified for experiment| F[Bounded observations]
 F --> G[Development comparison]
 G --> H[Distinct family calibration]
 H --> I[Locked family evaluation]
 I --> J[Independent review and task-local decision]
 J --> K[Retain or defer; no automatic promotion]
```

The role contracts in the compiler are planning templates for decision,
embedding, reranking, NLI, coding, language, reasoning, graph, world, vision,
verification, CI diagnosis, privacy detection, security policy classification,
document parsing, visual embedding, speculative decoding, clinical and audio.
Roles with no meaningful shared task require their own reference corpus and
baseline. Clinical and audio are deferred to separate task owners; graph/world
retain explicit deterministic controls. Speculative drafters are tested as
target+drafter pairs with identical target prompts and decoding semantics, not
as independent decision models.

## Acceptance and handoff

- [ ] Receive independently reviewed source and applicable hosted checks.
- [ ] Reconcile exact candidate inventory and model-specific rendering in
  models_lang QS-03; do not reassign its runtime/asset qualification owners.
- [ ] Freeze label/split and task-specific statistical analysis protocol.
- [ ] Verify full token counts, actual resource fit and a separately reviewed
  bounded wave for each selected compatible model.
- [ ] Collect actual matched receipts, evaluate and report uncertainties;
  independently review before any task-local admission.
- [ ] Review model adaptation only against the measured remaining gap.

Research basis: Sclar et al., ICLR 2024 (prompt formatting sensitivity),
Pezeshkpour and Hruschka, NAACL 2024 (option order),
[Hamel Husain and Antaripa Saha, 2026](https://hamel.dev/blog/posts/decision-model-evals/)
(task-specific evaluation/calibration),
[Liquid decision-model documentation](https://docs.liquid.ai/lfm/fine-tuning/model-type/decision-sft)
and the pinned [Qwen3-Reranker card](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B).
These motivate experiments, not an assumption that any proposed wording is best.

### Next development cohort

The [multi-candidate development pilot and evaluation protocol](d03-multicandidate-development-20261229.md) is a separate authored source increment with sixteen query families and sixty-four candidate pairs. Reference labels are proposed only; independent adjudication and locked evaluation remain open. The zero-eligible native D03 replay is preserved.
