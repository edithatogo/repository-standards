# D03 evaluator complete-data bound repair

Date: 29 December 2026. Author: `/root/consumer_d03`; root integration review
and protected receiving remain pending. This is an implementation record,
not a self-issued independent approval or native evaluation result.

The original independent source review remains unchanged in
[d03-prompt-panel-evaluation-review-20261229.md](d03-prompt-panel-evaluation-review-20261229.md).
Its source SHA-256 `9e6018ee3355bf72b977874590338d30048af6ecefb8dd0fea3231d6c04bd87c`
is historical. A subsequent cross-repository check used only the existing
authored `test_issue_prompt_panel_evaluation.wave()` fixture, the actual consumer
evaluator and the prepared `models_lang` intake. The receiving profile's revision
and tree were test-only identities; production remained disabled.

## Finding and bounded repair

The complete authored lexical MRR summary returned full-cohort bounds
`[0.7013888888888888, 0.7013888888888887]`. The intake correctly rejected the
inverted interval. Complete lexical nDCG also differed by one floating-point
step between its lower and upper bounds. There were no missing observations in
either authored summary, so both bounds should equal the observed mean.

The old expression added the planned count to a floating-point sum and then
subtracted the observed count. The repair computes the integer missing count
first and adds that once. It preserves the existing bounded-outcome definition,
full denominator, observed-only mean and unknown-outcome interpretation.
There is no clamping, score rescaling, acceptance tolerance or intake relaxation.

The new regression checks complete ranking summaries from the authored fixture
across all panels and metrics. It failed before the repair for lexical MRR and
nDCG and passed after it. Existing missing-family, all-missing, failed-part,
Brier, confirmation and uncertainty tests remain unchanged and passing.

## Exact repaired source and verification

| Path | SHA-256 |
| --- | --- |
| `scripts/issue_prompt_panel_evaluation.py` | `7d3846430ab3050c64ce6bce7e937b8a94d6f5d4932714ef601eb5a44deca040` |
| `tests/test_issue_prompt_panel_evaluation.py` | `ec041995d13af2eb5ea08ab402021a2dff87d15b208c937ba80c1154c3612eb1` |

On the available Python 3.12.16 interpreter, the focused authored suite passed
**23 tests in 2.639 seconds**. Ruff **0.14.10**, using the current central
configuration, and `git diff --check` passed. This is not the required hosted
Python 3.15.1 full policy gate.

Read-only cross-repository checks then accepted complete, mixed-status failed
ranker, all-missing and invalid-response authored cases. The intake CLI retained
request/option order and the original input digest across serialization and
re-intake. Real plan/component pins were unchanged; only the reserved consumer
identity and new evaluator-file digest were injected in the test process.
No actual saved native observations were scored, and production admission
remained blocked while the receiving commit/tree were absent.

The producer bridge, intake schema and checker must use this repaired evaluator
digest when the root integrator accepts the delta. They must receive the actual
protected consumer commit and tree separately; this record supplies neither.

## Subsequent independent integration review

Reviewer `/root` compared the exact four-file delta with the published candidate. The change computes the integer missing count before floating-point addition, so a complete-data interval cannot be inverted by adding and subtracting the cohort count. The separate original review remains intact. The root independently reproduced all 23 tests on Python 3.12.16 in 2.371 seconds and found no unresolved substantive issue in this repair. Required hosted validation and protected receiving remain separate.
