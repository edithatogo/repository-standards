# Advisory prompt calibration

The historical D03 evaluator remains authoritative for its frozen observations.
`scripts/issue_prompt_calibration.py` adds a separate statistical factor after
prompt selection. It does not authenticate provider responses, admit models or
change triage policy.

## Input and identity

Each row binds `case_id`, `family_id`, `partition`, exact `input_sha256`, reference
`label`, response `status` and `probabilities`. Prepare these rows from the
existing frozen dataset and validated native response importer. The statistical
interface does not authenticate those upstream facts. `policy_eligible: false`
preserves a deterministic or operational hold. Missing, invalid, unavailable,
refused and explicit abstentions have null probabilities and remain in the
planned denominator.

Model identity binds model, checkpoint, runtime, prompt digest, task and score
kind. Only native binary/categorical vectors are accepted. Jev distribution
confidence, generated verbal confidence and Qwen logit margins cannot enter as
category probabilities. A future transformation needs a separate task-specific
adapter and qualification. Ordinal levels are not interchangeable categories.

## Fitting and sample holds

`fit(rows, method, identity)` accepts calibration rows only. It rejects other
partitions, duplicate identities, mixed domains, invalid probabilities and exact
input bytes assigned to different families. Each family has equal total weight;
adding paraphrases cannot create independent sample support.

| Method | Supported score | Minimum valid calibration families | Additional hold |
| --- | --- | ---: | --- |
| Temperature | Native binary or categorical vector | 20 | Every reference class represented |
| Logistic | Native binary vector | 40 | At least 10 families for each class |
| Isotonic | Native binary vector | 100 | At least 20 families for each class |

These are **engineering screening limits**, not demonstrated sample adequacy.
Rare categories and strict error tolerances may require much larger samples.
The new pilot has no native calibration responses yet; implemented fitting
code is not an empirically fitted triage calibrator.

Temperature minimises family-weighted log loss over a retained 0.05–20 range.
Logistic fits a monotone sigmoid to binary log odds with a bounded convex
profile search. The free intercept is optimised at each slope, including the
zero-slope boundary; a projected-gradient convergence check must pass. Isotonic uses weighted
pool-adjacent-violators with tied inputs, a right-closed step function and
constant extrapolation. Artifacts retain parameters, class support, weighting,
exact fit population, model/prompt identity and an immutable digest. The recorded
probability floor for log loss is 1e-12.

## Selection and evaluation

`select_threshold` requires the exact calibration rows, explicit wrong-accept
and review costs, and a maximum family-error bound. It screens a fixed
0.50–1.00 grid plus a review-all sentinel. Existing holds and exact probability
ties always route to review. Infeasible constraints return review-all.

The report separates case error among accepted cases from the fraction of
accepted families with any error. The latter has a descriptive Wilson interval:
it is not a simultaneous bound across searched thresholds, proof of independent
sampling, or a confidence interval for case-level risk. Calibration-set selection
requires frozen, disjoint holdout confirmation. Zero coverage has null selective
risk and interval; all cases still count toward reviewer workload.

`evaluate(rows, artifact, thresholds=...)` rejects overlap with any fit case,
family or input digest and accepts exactly one development or holdout partition
per report. Risk evaluation and threshold selection require a reference label
for every valid response; missing labels cannot become successes or errors.
It reports the partition, planned/observed denominators, native
multiclass Brier on the historical 0–2 convention, log loss and risk–coverage.
Semantic leakage still requires the existing Models Lang dataset validator
and lineage review; hashes alone cannot detect wrongly grouped paraphrases.

The CLI writes JSON to standard output. Actual empirical evaluation belongs
in the reviewed GitHub Actions condition. Example after native inputs exist:

```sh
python scripts/issue_prompt_calibration.py fit --rows calibration-rows.json \
  --identity frozen-native-identity.json --method temperature > calibration-artifact.json
python scripts/issue_prompt_calibration.py evaluate --rows holdout-rows.json \
  --artifact calibration-artifact.json --threshold 0.90 > evaluation.json
```

## Evidence boundary

Tests exercise fitting behavior, monotonicity, determinism, label identity,
support holds, family weighting, leakage, invalid/missing responses, ties,
existing holds and artifact integrity with inert synthetic numbers. They are
software evidence. No code path grants task qualification, deployment or policy
change authority. Method motivation and limits are in the
[literature register](../conductor/tracks/frontier_06_agent_assurance_20261113/prompt-literature-20261230.md);
the owner remains the
[F03/F06/QS-03 increment](../conductor/tracks/frontier_06_agent_assurance_20261113/prompt-qualification-20261230.md).
