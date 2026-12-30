# Independent statistical review — prompt qualification increment

## Decision

**Fix the logistic fitting defect and incomplete-label accounting before receiving the calibration engine as a working statistical implementation.** Also prevent development and holdout rows from being silently pooled into one evaluation report. These are functional/statistical defects; they do not invalidate the archived native observations, because the new calibration engine was not used to generate those observations.

The receiving note accurately limits the native results to authored development diagnostics. It does not establish task qualification, independent generalisation, an empirically fitted calibrator, a reranker admission threshold, or an operational improvement. I found no numerical disagreement between the note's selected metrics and the existing hosted report.

This was a read-only repository review. The only output file created is this requested report. I ran the existing calibration unit tests and small counterexamples using inert synthetic numbers. I did not run native inference, recompute task scores from native observations, fit a calibrator to native data, or alter archived evidence.

## Findings requiring correction

### S1 — High / P1: the constrained logistic optimiser can stop far from its optimum

**Location:** `repository-standards/scripts/issue_prompt_calibration.py:144–175`, especially the clipped Newton step at lines 166–173; `tests/test_issue_prompt_calibration.py:70–76`.

The Newton direction is computed as if slope and intercept were unconstrained. The proposed slope and intercept are then clipped to their bounds, and a line search accepts or rejects that clipped joint step. When the slope is on its zero boundary, the resulting direction need not remain a descent direction for the free intercept. The method can stop with a large nonzero intercept gradient, although a much better feasible constant calibration is available.

This occurs on the module's **existing** synthetic fixture, without constructing unusual input:

| Quantity | Observed inert result |
| --- | ---: |
| Family-weighted positive fraction | 0.75 |
| Returned slope | 0.0 |
| Returned intercept | 3.049576093352241 |
| Returned probability for every input | 0.9547642217284587 |
| Returned log loss | 0.808684880563838 |
| Feasible optimum with slope 0 and intercept `log(3)` | 0.75 probability; 0.5623351446188083 log loss |

The fixture's empirical positive rate is 1.0 at input probability 0.60 and 0.5 at input probability 0.90, so the nondecreasing fit has its optimum at the constant 0.75. The returned constant 0.9548 is materially overconfident. Merely asserting monotonicity and improvement over the uncalibrated input allows this defect through: all 14 current calibration tests pass.

**Precise fix:** use a constraint-aware convex optimiser or an active-set method that optimises the remaining free coordinate when slope/intercept hits a boundary. In particular, a zero-slope candidate must minimise the intercept objective, yielding the family-weighted event frequency when it lies inside the intercept bounds. Require a convergence/KKT criterion and record failure or a defensible fallback instead of treating an exhausted line search as a completed fit. Add a regression test using the current fixture that checks the fitted constant probability against 0.75 and the loss against 0.5623351446188083. Include a separate interior-solution case so a constant fallback cannot satisfy the complete test contract.

### S2 — Medium / P2: a missing reference label becomes an observed error

**Location:** `repository-standards/scripts/issue_prompt_calibration.py:72–78, 293–309, 310–317`; threshold selection inherits the problem through `_report` at lines 342–347.

The input validator explicitly permits `label: null` for an otherwise valid response. Fitting excludes such rows, and Brier/log loss exclude them. Risk accounting does neither: the expression `predicted_label != row['label']` counts every accepted unlabeled response as wrong, then counts its family as having an observed error.

A single inert disjoint holdout row with `status: ok`, valid probabilities and `label: null` yields:

- `probability_metric_denominator: 0`;
- `accepted_cases: 1`, `wrong_accepted_cases: 1`, `selective_risk: 1.0`;
- one family with an error and a numerical 95% interval, despite having no reference outcome.

This is an invented error outcome, not conservative missing-response accounting. It also distorts calibration threshold costs if incomplete labels are supplied.

**Precise fix:** either reject unlabeled rows for threshold selection and labelled-risk evaluation, or explicitly report accepted labelled/unlabelled denominators and unresolved outcomes. In the latter design, observed error counts must use labelled rows only, full-cohort bounds must retain unknown outcomes, and threshold selection must refuse to claim a supported risk constraint when labels needed for it are missing. Keep the row in the planned coverage/workload denominator. Add tests showing that a null label cannot silently become either success or failure.

### S3 — Medium / P2: evaluation silently pools development and holdout partitions

**Location:** `repository-standards/scripts/issue_prompt_calibration.py:324–332` and the report fields at lines 313–321; `docs/issue-prompt-calibration.md:59–67`.

`evaluate` accepts any mixture of `development` and `holdout` rows as long as they do not overlap the fit identities. It returns one combined set of metrics and no partition field or partition-specific denominators. A two-row inert example with one development row and one holdout row is accepted and produces a single report with `planned_cases: 2`.

The fitting partition remains isolated, but the report no longer preserves the distinction needed for held-out confirmation. Development observations used for prompt/model selection can enter an aggregate that looks identical to a pure holdout evaluation.

**Precise fix:** require exactly one evaluation partition per call and record it in the output, or return explicitly separated per-partition reports and forbid the pooled report from being represented as holdout evidence. Add a regression test for mixed development/holdout input. A frozen external study manifest is still needed to establish that the named holdout was actually withheld; this change prevents an avoidable loss of that distinction in the numerical interface.

## Lower-priority wording correction

### S4 — Low / P3: “independent ranking diagnostic” is ambiguous

**Location:** `models_lang/conductor/tracks/qualification-system_20261229/prompt-receiving-20261230.md:133–134`.

The sentence refers to an “informative independent ranking diagnostic”, but the report records `independence_verified: false` and authored, non-adjudicated labels. The surrounding text correctly states these limitations, so this is not a substantive qualification claim. It is nevertheless an avoidable ambiguity.

**Precise fix:** replace the phrase with “the separate within-pool ranking diagnostic” or an equally explicit description of what is separate.

## Statistical contracts that are sound within their stated scope

- Fitting rejects development/holdout rows. Threshold selection requires exactly the calibration rows whose digest appears in the artifact. Evaluation rejects any overlap with recorded fit case IDs, family IDs or exact input digests, including identities of calibration rows that were not usable for fitting.
- Native binary/categorical score kinds are distinct from reranker margins and generated confidence. Logistic/isotonic methods require two-class vectors. Native ordinal semantics are kept separate in the registry documentation.
- Fitting gives each supplied family equal total weight. Repeating rows within a family cannot increase the family count, and exact input digests cannot be assigned to different families within one supplied batch. These are useful mechanical safeguards; they do not authenticate semantic independence.
- Temperature scaling preserves category order and declares endpoint flooring and bounded search. Isotonic fitting combines tied inputs and declares its step-function extrapolation convention.
- Failed/missing/refused/unavailable/abstained responses remain in the planned coverage and review-workload denominator. Zero acceptance produces null selective risk and interval. Deterministic holds and exact ties stay on review.
- The family-error interval is labelled as a Wilson interval for the fraction of accepted families with any error, not as a case-level risk interval. The documentation explicitly disclaims independent sampling, simultaneous validity over a searched grid and confirmatory interpretation.
- Minimum family/class counts are described as engineering screening holds, not demonstrated power or sample adequacy. All outputs retain experimental/no-policy-authority flags.
- The v2 registry preserves historical panel mappings as mappings, labels every new variant unqualified/not evaluated, keeps execution disabled, and leaves calibration P09 deferred. Logical rendering does not create native-token, inference or qualification evidence.

## Limits that must remain open before an empirical calibration/qualification run

The current API carries model/checkpoint/runtime/prompt/task identity inside the fitted artifact, but evaluation rows do not carry a matching identity that `evaluate` can compare. The caller or future Actions wrapper must therefore bind evaluation probabilities to the same scoring condition. A native-looking two-class vector alone cannot prove which model, prompt, readout or transformation generated it. Require this binding in the frozen dataset/import/evaluation receipt before using the report as empirical evidence.

The same external study contract must freeze prompt/method selection, label provenance, family lineage, partitions, threshold candidates, costs and the confirmatory endpoint. The engine can check supplied identifiers but cannot establish that a renamed paraphrase, reused template or prior model-output exposure is absent. Code review by independent agents is distinct from independent reference adjudication.

The Wilson calculation remains a descriptive screen on adaptively fitted/selected calibration data. Its upper endpoint must not be promoted into a guaranteed population error bound. Family-any-error risk also depends on how many cases each family contributes and differs from the case-weighted selective risk. Any future qualification threshold needs a prespecified estimand and disjoint confirmation consistent with that choice.

## Actual evidence reviewed

I read the original archived `raw-evaluation.json`, replay summary and the receiving note. The following are existing hosted observations, not new local scoring:

| Observation | What the archive supports | What it does not support |
| --- | --- | --- |
| Legacy category panels | P00/P02/P03: 10/10 correct category; P01: 9/10. All four have 111 observed answers and nine residual abstentions. | 111 independent category cases, broad taxonomy accuracy, or reduced operational abstention. The ten category references cover six classes; feature request, invalid and unknown have no reference support in this panel. |
| P02 vs P00 Brier | Existing difference −0.12134742384632122; stored exploratory interval [−0.1939599920478983, −0.06653987161540768]. | A confirmed generalisation gain or proof of calibrated probabilities. The interval uses seven declared families, unverified independence and an analysis specified after collection. |
| P01 vs P00 Brier | Existing difference +0.08580920696836765; interval crosses zero. | A universal benefit from explicit task wording. |
| Qwen fixed-pool ranking | 12/12 positive families ranked first by R00–R03 versus 6/12 for title-token Jaccard; four complete no-match controls are kept separate. | Retrieval recall, performance on an independent corpus, calibrated duplicate probability, or better R01–R03 endpoints than R00. |
| Duplicate wording | Stored pairwise Brier difference −0.007938686511202015 with interval spanning improvement and regression. | An established improvement in duplicate confirmation. |
| Conditional confirmation | All eight simulations have zero eligible proposal families at 0.95; historical replay also has zero eligible cases and zero reranker calls. | Either benefit or failure of an operational conditional reranker. |
| New calibration engine | Inert software tests only. | An empirical temperature/logistic/isotonic fit or held-out calibration benefit. |

The receiving note's listed Brier, rank-one, MRR and interval values agree with those stored fields. Its P02 first-blocking-gate inventory also matches the archived case records: two content-safety uncertainties, one tracker-classification uncertainty, five completeness uncertainties, one category uncertainty, and spam quarantine.

I additionally checked archive integrity without rescoring observations:

- All four ZIP byte sizes and SHA-256 values in the receiving table match the files supplied in the workspace.
- The original and fresh historical replay ZIPs each contain 17 files with identical names and identical member bytes, despite different ZIP archive hashes.
- All 66 receiving-manifest members and all 40 complete-wave analysis-manifest members match their recorded byte size and digest.

These checks establish internal consistency of the supplied evidence package. They are not a new independent native replication, label adjudication or separate live verification of GitHub provenance.

## Verification and reviewed snapshot

Executed only the following bounded functional suite:

```sh
PYTHONPATH=scripts:tests python3 -B -m unittest test_issue_prompt_calibration -v
```

Result: **14 tests passed**. The S1/S2/S3 counterexamples were separate in-memory calls using the test module's synthetic rows and identities. No native scoring or task-metric recomputation ran locally.

Review snapshot digests:

| File | SHA-256 |
| --- | --- |
| `scripts/issue_prompt_calibration.py` | `90184cc2233e6017dc19ad9129de6bd8af7dc575d136261c6a935077b1ce2911` |
| `tests/test_issue_prompt_calibration.py` | `41eb31d9ad154285be2b98ab3b753e9f66858ad14e83b6f13ee69c836b22a275` |
| `docs/issue-prompt-calibration.md` | `b202b0251f75332b1ad1338995244d780a6dd39726b5e68a38c993bc37f6f42d` |
| `scripts/issue_prompt_registry.py` | `550de2ad861bafcfbe90aeafd42c2cb742ecd236d037fe90c8c4ac2af4127523` |
| `profiles/issue-prompt-registry-v2.json` | `fdb1ddd27389a01197c59d232b9b1aaf5b4c19d799dfd7bbac8d2c794c81a143` |

The owner should rerun the applicable functional checks and obtain independent review of the repaired bytes. Actual empirical fit/evaluation remains a separately received GitHub Actions condition.
