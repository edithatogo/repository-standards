# Independent statistical repair recheck

## Decision and scope

**S1–S4 are resolved on the exact source snapshot recorded below. SW-2's original malformed-artifact failures are also resolved.** I found no new blocking issue within this bounded repair review. From the statistical review perspective, these repairs can proceed through ordinary source receiving; they do not close empirical qualification or policy-admission gates.

This report supplements, and does not replace, `review-statistics.md`. The original report was preserved byte for byte. I reviewed the repaired calibration implementation, its tests and documentation, the Models Lang receiving-note wording, and the original SW-2 description. Verification used only inert synthetic inputs. No native model execution, fitting on native observations, native task rescoring, or archived-evidence rewrite was performed.

## Findings disposition

| Finding | Disposition | Verified repair |
| --- | --- | --- |
| S1 — constrained logistic optimiser | **Resolved** | `issue_prompt_calibration.py:144–192` profiles the convex objective by optimising the bounded intercept at each slope, then solves the bounded slope problem. A projected-gradient KKT residual must be at most `1e-8`. The zero-slope, interior and upper-slope-bound cases checked below all satisfy the expected solution. |
| S2 — missing reference counted as error | **Resolved** | `_report` now rejects a valid response without a reference label with `risk_reference_required`, before risk calculations. Both evaluation and threshold selection use this guard. Missing-response rows still remain in planned coverage/workload denominators. |
| S3 — development/holdout pooling | **Resolved** | `evaluate` requires a single evaluation partition and returns `mixed_evaluation_partitions` for mixed development/holdout input. Successful reports explicitly record their partition. |
| S4 — ambiguous independence wording | **Resolved** | The receiving note now says “separate within-pool ranking diagnostic”. Its explicit limitations concerning authored labels, unverified independence and lack of task qualification remain intact. |
| SW-2 — malformed artifact exceptions | **Resolved for the reported defect and checked cases** | The shared validator checks required fields and dependent types before later indexing. The original missing-labels, list-identity and null-fit-case-ID examples receive bounded `ValueError` reasons; CLI evaluation exits with code 2 and no traceback. |

The documentation now accurately describes the bounded profile search, intercept optimisation at the zero-slope boundary, convergence check, mandatory reference labels for valid risk-evaluation responses, and one-partition-per-report rule.

## Independent numerical checks

The implemented objective is convex in slope and intercept. Minimising it over the bounded intercept gives a convex profile in the slope. Checking the profile derivative at the slope boundaries and bisecting an interior sign change addresses the original clipped-Newton failure. The final projected-gradient test covers the remaining free-coordinate and boundary stationarity conditions.

I independently exercised the original failing fixture and two additional analytical cases with known solutions:

| Inert fixture | Expected solution | Observed solution |
| --- | --- | --- |
| Original decreasing two-bin calibration fixture | Slope 0; intercept `log(3)`; constant probability 0.75 | Slope **0.0**; intercept **1.0986122886681096**; probability **0.7499999999999999**; log loss **0.5623351446188083**; KKT residual **1.17e-16** |
| Nonzero-intercept interior case: input probabilities 0.2/0.8, equal bin sizes, event fractions 0.25/0.8 | Slope `log(12)/(2 log(4))` = 0.8962406251802891; intercept `log(4/3)/2` = 0.14384103622589042 | Slope **0.8962406251802888**; intercept **0.14384103622589006**; KKT residual **1.04e-16** |
| Completely ordered outcomes at input probabilities 0.49/0.51 | Upper permitted slope 50; intercept 0 | Slope **50.0**; intercept **1.11e-15**; KKT residual **1.30e-17** |

The new repository regression test additionally recovers the interior solution with slope `log(3)/log(4)` and intercept zero. The presence of both interior and boundary checks prevents a constant-only implementation from satisfying the repair tests.

The original unlabelled valid row now fails with `risk_reference_required`. A mixed development/holdout pair fails with `mixed_evaluation_partitions`. A separate two-row holdout example containing one missing response remains valid for workload accounting: it reports two planned cases, one observed valid response, one missing response and coverage 0.5 at the permissive threshold. At the review-all sentinel it reports two review cases, zero coverage, and null selective risk/interval. The incomplete-label fix therefore does not erase response failures from the planned denominator.

## SW-2 artifact and CLI verification

Each malformed fixture was derived from an inert valid artifact and given a recomputed content digest, so these checks exercise the structural contract rather than only the checksum check.

| Malformed condition | Observed rejection |
| --- | --- |
| Missing `labels` | `ValueError: artifact_contract` |
| `identity` is a list | `ValueError: artifact_contract` |
| Null `fit_case_ids` | `ValueError: artifact_population` |
| Duplicate family identifiers | `ValueError: artifact_population` |
| Invalid fit-input digest | `ValueError: artifact_digest` |
| Duplicate labels | `ValueError: artifact_domain` |
| Null parameters | `ValueError: artifact_parameters` |
| Boolean effective-group count | `ValueError: artifact_population` |
| List instead of class-support mapping | `ValueError: artifact_class_support` |
| Claimed qualification, authenticated provenance, or operational policy authority | `ValueError: artifact_authority` for all three cases |

For the three original SW-2 cases, I also invoked the actual CLI evaluation entrypoint in a subprocess with temporary synthetic JSON files. All returned **exit code 2**, empty standard output, and a single bounded `calibration: ...` error on standard error. None produced a traceback or an unhandled `KeyError`/`AttributeError`.

This establishes closure of the reported structural-error handling problem. It does not authenticate imported artifacts or prove their reported provenance; the implementation correctly retains `provenance_authenticated: false`.

## Suite result and remaining scientific boundary

Executed from Repository Standards:

```sh
PYTHONPATH=scripts:tests python3 -B -m unittest test_issue_prompt_calibration -v
```

Result: **19 tests passed**. The independent checks above were additional in-memory numerical checks and temporary-file CLI checks, without repository source edits.

The original evidence limits remain unchanged. The received native results are authored development diagnostics, not an independently adjudicated held-out evaluation. No native calibration fit has been performed. Model/prompt/readout binding for evaluation rows, authentic label/family lineage, frozen selection/threshold decisions, and confirmatory evaluation remain obligations of the separately received Actions condition. The Wilson screening interval remains descriptive and is not a simultaneous or population-risk guarantee. No new operational or task-qualification authority follows from these repairs.

## Exact reviewed snapshot

Paths below are relative to `/workspace/scratch/68392748755f`.

| File | SHA-256 |
| --- | --- |
| `repository-standards/scripts/issue_prompt_calibration.py` | `d06fc925cdf5fd86a5c445eb3d0d2bb424e4fb9c277372e174db89353b71caa3` |
| `repository-standards/tests/test_issue_prompt_calibration.py` | `f31a1d1e554fea438e895c930c5bd5fdbd604d5068d50e896bf25161b6a4fe26` |
| `repository-standards/docs/issue-prompt-calibration.md` | `5be56a514f57cc10279c8b9907350db566de95cc4e0a78e8a60856ffdf1dfbf8` |
| `models_lang/conductor/tracks/qualification-system_20261229/prompt-receiving-20261230.md` | `2b586de70b79b4b0c1af17c7b193c187a87af9266118071ce2a489604bc9e7d9` |
| Preserved original `review-statistics.md` | `cc93badcd2ad90f761d6789fd2612a063d285cc8f4c82451541bf8e7f25165a9` |

Recheck conclusions apply to these bytes. The full repository and applicable hosted receiving gates remain the integrator's responsibility.
