# D03 saved prompt-wave evaluation — 29 December 2026

**Status: independently reviewed source candidate; protected receiving and
hosted validation pending. No native observations have been evaluated by this
increment.**

The [independent source/scientific-accounting review](evidence/d03-prompt-panel-evaluation-review-20261229.md)
records the exact reviewed evaluator and test identities, the R1 accounting
finding and its verified resolution, and 22 independently reproduced authored
fixture tests. Its earlier leaf and test digests remain historical evidence.
Receiving preparation adds this status/link update and replaces one test-helper
lambda assignment with an equivalent function for the pinned Ruff gate; the
reviewed evaluator was unchanged at that preparation step. A later authored
cross-repository intake check found a one-ULP inversion in complete-data bounds.
The [bounded arithmetic repair](evidence/d03-prompt-panel-evaluation-rounding-20261229.md)
preserves the earlier review identities and records the failing regression,
corrected evaluator identity and 23 passing authored tests. The root integrator
reviews the receiving deltas. Native analysis and task acceptance remain separate.

This leaf belongs to the existing [D03 prompt programme](d03-prompt-panels-20261229.md)
and [multi-candidate development pilot](d03-multicandidate-development-20261229.md).
It does not create a new roadmap or change the F06 owner, operational triage,
model conditions, qualification registry or downstream admission rules.

## Work package and ownership

The owner authorised implementation, offline tests, ordinary protected receiving
and permitted hosted evaluation. The root integrator owns publication and
receiving. The consumer implementation writer owns exactly these new files:

- `scripts/issue_prompt_panel_evaluation.py`
- `tests/test_issue_prompt_panel_evaluation.py`
- this leaf

The reconciled baseline is Repository Standards
`ccec09530b3f78870aba9143fcdfb6f74c6c6aef`, reobserved during receiving preparation.
Open candidates #778, #782 and #783 did not overlap these paths when inspected.
The isolated partial
checkout is a local source snapshot; its local commit is not a remote receiving
identity. Older dirty checkouts are unchanged. The root integrator will recheck
main, candidate ownership and exact source before publication.

The separate `models_lang` producer owns archive acquisition, inventory and
receipt verification, execution conditions, the saved-wave bridge and its
hosted replay workflow. It must pin this evaluator only after protected consumer
receiving. The native compiler remains pinned to consumer
`6df7e32428b66b90773524cce719e18b259fc566`; the later evaluator pin is a distinct
identity. Neither a candidate head nor a plan digest is a received model result.

## Interface and evidence preservation

The importable interface is `issue_prompt_panel_evaluation.evaluate_wave(envelope)`.
The CLI emits the complete collector wrapper to standard output:

```sh
python scripts/issue_prompt_panel_evaluation.py --wave saved-wave.json
```

The schema-version-1 input has evidence kind
`d03_prompt_wave_saved_observations`, scope `synthetic_development`, and exactly
`schema_version`, `evidence_kind`, `scope`, `source`, `plan_sha256`, `imports`
and `parts`. Source identifies the producer repository, exact revision, run,
first attempt and frozen native consumer revision. `imports` preserves original
archive/member inventories, verification diagnostics and receipt pointers.

Each of `base`, `rubric`, `pairs` and `rank` contains a part status, an upstream
`execution_verified` boolean, original receipt SHA-256 or null, unchanged
resource observations and all planned records. The exact inventory is
20/20/64/256. Records preserve original plan fields, row status, elapsed seconds
or null, and raw response or original logit/score strings or null. Accepted row
statuses are `validated`, `attempted`, `not_attempted`, `missing`, `invalid`,
`unavailable`, `refused` and `failed`. The producer verification flag is an
upstream assertion; this offline consumer cannot authenticate GitHub.

The four exact plan hashes are pinned in the evaluator. Request and option
insertion order is part of their identity. Never recursively sort the saved
wave or reconstruct its request maps before checking them. The output retains
the full original envelope in `saved_wave`, imports and resources separately,
the evaluator source-file SHA-256, and the order-preserving compact-JSON input
digest. Original file bytes and their archive digests remain the producer's
separately retained evidence; the object digest is not described as an original
file digest.

`evaluation` is a derived report. The native normalizer, probability projection,
triage thresholds, multiclass Brier and paired maintenance evaluator are reused
from the existing consumer and shared contract. Frozen component SHA-256 checks
fail closed if a scoring dependency changes. The existing historical D03
evaluator and its collector wrapper are untouched.

## Denominators and interpretation

| Endpoint | Planned unit | Calculation and limitation |
| --- | --- | --- |
| P00/P01/P02/P03 | 10 residual requests and 111 answers per arm | Exact category choice, class-specific counts, question Brier, unchanged advisory triage and paired policy outcomes |
| Deterministic controls | Four controls; 14 total authored D03 cases | The existing evaluator reports residual and full-case policy results separately |
| Liquid original/scope questions | 64 pairs in 16 families | Brier uses all 64 planned pair labels; paired differences resample family means, not individual related pairs |
| R00/R01/R02/R03 | Four candidates per family; 64 scores per arm | Stable original-index tie breaking; rank-one, MRR and binary nDCG within the 12 proposed positive families |
| No-match controls | All four families | Retained separately; ordering irrelevant candidates is not duplicate-detection success |
| Confirmation simulation | All 16 families, with explicit eligible subset | A unique Qwen winner may only confirm an existing Liquid proposal at the unchanged 0.95 threshold |

The Brier definition remains the consumer's sum of squared probability errors
across classes, range **0–2**. It is never divided by two or substituted with
the separate binary Brier interface. Valid native responses may still cause a
policy hold. A near-argmax response retains its native probabilities and the
existing exact-argmax hold; no winner is silently replaced.

A failed part admits no responses, even when every worker row says
`validated`. Original failed values and statuses remain diagnostic. Missing,
invalid, unavailable, refused, attempted and unattempted rows remain separately
counted in each part's `input_status_counts`. The derived `counts` describe
effective scoring eligibility: failure or invalidity of the enclosing execution
overrides all rows for scoring, while preserving their original status counts.
An unattempted slot is therefore not misdescribed as an observed native failure.
The existing paired-policy evaluator treats an explicit failure as an abstention;
an absent observation stays missing. These fallback dispositions do not turn
failed responses into valid model observations.

One missing or invalid candidate prevents the entire family's ranking. The
evaluator never ranks an available subset or borrows a score from another arm.
Each bounded rank metric reports its full planned denominator, observed count,
observed-only mean and conservative full-cohort bounds for unknown outcomes.
Missing values are not silently assigned a zero score. Exact ties are reported,
and a tied top rank cannot confirm a Liquid proposal. A four-candidate research
pool exceeds the three-candidate operational route; this is not a deployment
test or a change to that route.

The lexical comparator reuses the inventory's title tokenisation and applies
case/whitespace normalization and exact-fraction Jaccard to all four supplied
candidates. It measures ordering within a fixed pool, not live retrieval recall
or the inventory's thresholded, at-most-three-candidate retrieval procedure.

The original D03 replay remains a separate comparison. The wave interface does
not include its wrapper, so `historical_p00` reports `not_supplied` and does not
pool original and fresh P00 observations. Receiving a separately bound repeat
comparison remains an explicit follow-up.

## References, uncertainty and resources

Both pilot files are unchanged authored development sources:

- Inputs: 16,873 bytes; SHA-256
  `a19ea31ecf8e5569cefbe341c5fc819030db4e23f75cc6b26c0db24c8b0d4eb2`.
- Draft reference: SHA-256
  `3f5203fe7192b018d65df56a54a0ed3127f9fab707c17a112a356114215f1728`.

The draft reference remains `author_proposed_not_independently_adjudicated`.
Two earlier same-system reviews do not make these independent labels. Only
`same_outcome_same_scope` is a positive binary target. The original D03 case
labels and source-family grouping are reused without relabelling.

No existing family uncertainty routine was found in the consumer evaluation
closure. The additional helper resamples whole source families, keeps paired
baseline/challenger deltas together, uses 2,000 deterministic percentile
replicates at seed 20261229, and reports a 95% interval over complete pairs.
The point estimate weights observed cases equally; whole-family resampling
retains their within-family dependence. Fewer than two complete families yields
no interval. Full-cohort bounds retain missing pairs separately. Pair and rank
comparisons use the 16 and 12 family units respectively, not 64 or 256
independent observations.

This interval implementation was specified after native collection. Intervals
are exploratory development summaries, not prespecified holdout inference,
independence verification, a multiplicity-adjusted model-selection result or a
qualification tolerance. Constant observed deltas may produce a degenerate
bootstrap interval; small samples and exposed authored labels remain limiting.

The wrapper preserves original runtime, hardware, model, supervision, install,
runtime-condition and cleanup objects when supplied. Reported per-call elapsed
seconds are retained and their observed sum is labelled as such. Sampled RSS,
cgroup peak, aggregate inference intervals, loading time and elapsed call sums
retain their distinct meanings. There are no invented per-case memory peaks,
human review times, energy figures, costs, throughput gains or resource
improvements.

## Acceptance and exact next actions

- [x] Implement the consumer extension with failing authored behavioral tests
  before source. Initial RED was the missing evaluator; later regressions caught
  missing evaluator identity and oversized-integer timing handling.
- [x] Verify exact source fixture bytes and frozen plan reproduction offline.
- [x] Preserve failed execution, request order, full denominators, Brier scale,
  fixed tie/confirmation rules, original resources and non-admission fields.
- [x] Complete the independent source/scientific-accounting, reliability and
  documentation review, resolve R1, and preserve its exact evidence in the
  linked review record. The root integrator retains final receiving review.
- [ ] Run the repository's full Python 3.15.1 policy suite and hosted gates,
  receive through ordinary protected PR checks, and record exact candidate,
  receiving commit and post-merge results.
- [ ] Pin that received evaluator in the producer's reviewed saved-wave replay
  workflow; run substantive saved-native-result analysis in GitHub Actions.
- [ ] Preserve wrapper, raw evaluation, imports, original receipts and manifests;
  receive through a distinct versioned `consumer-evaluation-intake` profile.
- [ ] Add the separately bound original-versus-fresh P00 repeat comparison.
- [ ] Obtain independent labels and frozen family-disjoint qualification data
  with task-owner criteria before any task qualification or deployment.

Focused verification uses authored offline test vectors only:

```sh
PYTHONPATH=scripts python -m unittest discover -s tests \
  -p test_issue_prompt_panel_evaluation.py -v
```

The local preparation environment is Python 3.12.16. The repository-mandated
Python 3.15.1 complete suite is a separate receiving gate. The existing
`.github/workflows/policy-gate.yml` selects that exact patch, verifies the copied
interpreter and invokes `scripts/run_policy_gate.py --full --workers 4`, which
discovers every `test_*.py` module. Its `policy-gate` context is required by the
active default-branch ruleset alongside `Analyze (actions)` and `Analyze (python)`.
Source-quality and Conductor workflows remain applicable ordinary checks; the
reusable `python-test.yml` and `python-ci.yml` are not the repository's required
full policy gate. No hosted native result is claimed here, and this source leaf
cannot complete F06 D03 or models_lang QS-03 scientific acceptance.

## Publication integration check

The integrator rechecked current main `7ae751e0cd3aee6c4cffb98e089e8485be518129`, tree `d662cd052753e4ec7f3a4db12eb363abcad3da45`. The intervening #782 change affects three separate conflict-policy paths; none overlaps this candidate or its pinned evaluation components. The integrator independently reviewed the lint-only lambda-to-local-function test change and reran all 22 authored tests: passed on Python 3.12.16 in 1.756 seconds. Source evaluation bytes remain unchanged. Full Python 3.15.1 hosted policy validation and protected receiving remain pending.

The integrator then reviewed the bounded-outcome arithmetic correction and its authored regression. All 23 focused tests passed independently on Python 3.12.16 in 2.371 seconds. The repaired evaluator digest is `7d3846430ab3050c64ce6bce7e937b8a94d6f5d4932714ef601eb5a44deca040`; previous test/source identities remain historical. No native observations were scored in this review.
