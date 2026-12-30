# CF-D execution completion and failed-attempt evidence — 31 December 2026

This bounded execution follow-through extends the received submission contract
from #824/#836. Its base is received #838 at
`df3b5b84294ae60b335ee0bc41d8e2fd9e0fe16d`, tree
`ca025d25182a505cf6d3d6840f4d78a64c8809cb`. The original CF-D implementation
session is the single writer for the two execution modules, their existing
tests and this note. The
[coordination record](https://github.com/edithatogo/repository-standards/pull/836#issuecomment-8228180122)
preserves separate caller/CI and privacy-registry ownership. The current
integration and native receiving record remains
[#806](https://github.com/edithatogo/repository-standards/pull/806).

## Observed defects and correction

The native collector already stopped its request loop on a timeout or exhausted
run budget and retained the original collection and final resource observation.
Its collect command nevertheless returned zero. A following executor step could
therefore start after an uncertain collection. The command now returns zero only
when the recorded `stop_reason` is `None`, and otherwise returns two, after
retaining the same evidence. Complete transport and semantic correctness remain
separate: the fixed evaluator still reports incorrect or invalid model answers.
No retry, denominator change, normalization, oracle or workflow change is added.

The semantic adapter previously copied executor counters only after successful
submission. A terminal `LimitsExceeded` receipt consequently lost its observed
step and submission-rejection counts in the adapter report. It now checks the
returned executor identity first and retains a valid pair of integer counters
with `0 <= rejections <= steps <= max_steps`. Observed zero remains zero;
missing, inconsistent or boolean values remain unknown. This telemetry does not
accept an incomplete proposal. The existing clean `Submitted`, positive-step,
guardrail, output-contract, input/configuration and independent receiving checks
remain mandatory. A failed attempt remains consumed and cannot be retried.

## Verification and retained negatives

The received-source regression run executed five tests in 1.751 seconds. It
preserved three failing assertions: timeout and exhausted-budget collection
returned zero instead of two, and the terminal adapter counter was null instead
of six. Its log SHA-256 is
`38ef2bb15d279d273bb989af34d8d5aad3311b7be437fac56b5db538b9e67849`.
The new identity, inconsistent-counter and boolean-counter refusal cases already
passed on the baseline and remain required.

With the corrections, the focused Python 3.15.1 run completed 82 tests in
15.375 seconds with three explicitly gated installed-package skips. The Python
3.12.16 run completed all 79 collector/adapter/qualification tests in
17.616 seconds with no skips or failures. These are authored fixtures, with no
native inference. The installed tests additionally compare the adapter counters
with the existing three-step recovery and six-step exhaustion cases. Those
installed assertions require the actual pinned package job; a skipped local test
does not qualify them. Current-source preflight, hosted results and independent
reviews belong to this increment's receiving record.

The original successful native run `52757120472`, premature-submission failure
`52757246295`, interpreter failure `52747322668`, negative evaluation and every
superseded/cancelled source run remain immutable historical observations. None
qualifies this correction. Source-policy, original installed-test and actual
model evidence keep their separate identities and denominators.

## Final integration acceptance

After normal receiving, run the existing owner/manual/main workflow on its
first attempt with both execution opt-ins true, `development-v1` and the
`legacy-v1` collector contract. Verify the original native and authentication
archives, exact source/runtime identities, consumed claim before the original
executor invocation, observed requests/responses, retained candidate and fixed
independent predicates, duplicate refusal and cleanup. A collection abort must
prevent the following executor step while preserving the failed evidence.

This is qualification of the authored JSON handoff-to-executor integration.
Durable live state, independent task holdout, commissioned hosted worker/runtime,
publication and estate rollout retain their existing acceptance gates. No
admission, permissions, model settings, step budgets or policy exceptions change.
