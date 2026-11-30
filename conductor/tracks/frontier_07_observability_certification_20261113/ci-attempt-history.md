# F07/F03 — retrospective CI attempt accounting

Refs #192, #69, #24. Reuse existing inventory_coverage pagination, provider
identity primitives and bounded read-only gh_get. The new collector does not
change the signed PR inventory schema, retry classifier, aggregate monthly
metrics or existing schedules. No logs, source downloads, reruns or writes.

CLI: python scripts/ci_attempt_history.py --repository OWNER/REPO
--repository-id ID --start UTC --end UTC. Supply the independently observed
repository ID. One inclusive run-creation cohort, at most one day and five
100-record pages, observed retrospectively at the start of collection. This
is NOT the result as of the creation window end; reruns after that end can
be part of the current history. Provider listing is not an atomic snapshot.
Validate repository/run/workflow/head/event identities, timestamps and prior
attempt sequence. Retrieve exact prior attempt endpoints only, no more than
four prior attempts per run and 100 additional reads including latest-rereads.
A changed/unavailable reread invalidates that run's sequence. Missing and
over-budget attempts remain missing, never assumed successful. Distinguish
pending and unrecognized statuses; preserve cancellations, neutral and
skipped apart from failure/startup_failure/timed_out. Count failure groups
by (workflow ID, provider failure conclusion), distinct run IDs rather than
attempts. Failed-then-successful requires complete observed prior history
and a latest success. No inferred root cause, automatic retry decision,
independently authenticated provenance, operational recovery or attributable
savings. No raw IDs, SHA values, repo names, logs or job details emitted.
Aggregate reports from private inputs still require approved privacy policy.
Completeness is scoped to the returned cohort, not unlisted or deleted runs.
No recurring acquisition or persistent history claimed yet; use existing
signed evidence/private store and coverage contracts to qualify retention
and repeated-window deduplication before scheduling.

## Actual public observation (30 November AEST)

Read the public GitHub run listing for repository-standards (1318044577) with
created filter 2026-11-29T09:34:50Z..2026-11-29T09:35:00Z. Six returned runs,
one page, all latest successful; read exact prior attempt 1 for readiness
run 46248108305 and reread its latest attempt 2, unchanged. Provider endpoints:
https://api.github.com/repos/edithatogo/repository-standards/actions/runs/46248108305/attempts/1
and https://api.github.com/repos/edithatogo/repository-standards/actions/runs/46248108305.
Reconstructed only consumed metadata fields locally from actual connector
responses, replayed them through collect with explicit retrospective cutoff.
Actual local result: six listed runs, seven expected/observed attempts,
six successes and one generic failure, one distinct failed run and one
failed-then-successful run, no missing/unstable observations, zero recurring
groups, two history reads. Latest-only counts would omit the failed attempt.
This small selected public example is not representative estate reliability,
not a direct CLI transport run, not signed operational evidence, and cannot
identify a failure cause; the previous readiness qualification independently
recorded a producer-availability hold.

## Qualification

Python 3.13.5: initial missing-module RED; nine focused methods passed;
added history-read budget, unknown prior outcome and repository dot-component
tests. Four dot-component subcases failed before correction; all twelve
methods then passed. compileall passed. Local test dependency was the
unchanged extracted _id, _matches, _time and _pages implementation from
inventory_coverage.py at 37fe91a, not a full checkout or native gh transport.
Exact new source/test blobs c177ad8e4f583e02e348ba472f797ade19de62e5 and
b35ea88580d6164950bcca1cd8977fedaf0bd1e6. Existing module blob
2af28177c81e32a64be506c217b33037c26da4b1. Full hosted policy and
exact-head independent review required; no local full-suite claim.

Next: qualify native transport, bind actual observation receipts and retain
private history; add independently labelled job/step-level causes and
recurrence families with appropriate coverage. Reuse F03 bounded retry
disposition and F07 economic evaluation; never infer that rerun success
means transient infrastructure failure. No new workflow, estate access,
model inference, credential changes, writer or rollout. Preserve #196's
distinct hold and separate owners' active PRs.
