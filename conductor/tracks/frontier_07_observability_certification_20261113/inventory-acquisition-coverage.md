# Continuous inventory coverage acquisition — 29 November 2026

Refs #69, #192, F07, merged #203 and #204. This increment adds the
bounded provider metadata acquisition layer without changing the existing
snapshot ledger, inventory producer, model benchmark or #202 candidate.

## Implemented

- Native `gh api` GET acquisition, pinned GitHub hostname, fixed endpoints,
  a closed UTC query window, at most five 100-record run pages per accepted
  subwindow and 50 target runs; one bounded artifact page per successful
  latest attempt. The global limits below also cover partition probes. Provider
  errors and incomplete, changing, over-budget or duplicate listings cannot
  be interpreted as complete observations. Each target is matched against
  repository numeric ID/name, workflow numeric ID/path and main-branch
  provenance metadata.
- Distinct pending/failed/unknown run and available/missing/expired/invalid/
  unavailable artifact categories. A reported available artifact is only a
  metadata observation; the archive has not been fetched or verified by
  this collector. A successful collector job is not a successful repair.
- Observed scheduled-run creation gaps and age of the latest available
  run, with explicit null missed-schedule count. The provider list represents
  latest attempts, not exhaustive historical retries or intended cron slots.
- A read-only main-only coverage workflow, with independently staggered
  six-hour cadence, manual dispatch and path-limited main push canary.
  Contents/actions read only, no App tokens, model calls, live repairs,
  branch mutations, or private per-PR data. Coverage JSON artifacts have
  30-day retention; persistent operational storage is still open.

## Request-budget correction — 1 December 2026

The [incumbent #69 continuation](https://github.com/edithatogo/repository-standards/issues/69#issuecomment-7306951144)
rechecked current ownership and the only open PR, unrelated Renovate #258,
against main `d4103c813707fc3346d18bf2206d44c593904a1b`. #238 and #250 are
already received. This change retains their checks and diagnostics; it does
not replay either change or take F02/F05/#196 work.

Scheduled [run 46498588199/1](https://github.com/edithatogo/repository-standards/actions/runs/46498588199),
job 142130076956, used `c79bec3a3a350e536a96f7dba869ec0fce573e3b` and
reported `run_request_budget`, `run_listing_complete=false` and
`write_authorized=false`. Artifact 15416455352 is a 474-byte ZIP with verified
SHA-256 `0c1c82f0c3b2dee224ef4f5aed6650ffffc381e994805e1bdaaedb0586f30f34`;
download, provider metadata and upload log agree, and ZIP CRC passed. No newer
scheduled coverage receipt was found at the continuation's initial observation.
This run predates #250's diagnostics; those diagnostics do not change costs.

Its aggregate counts independently determine the request consumption:

| Work actually issued | Requests | Returned rows |
| --- | ---: | ---: |
| Leaf pages: 55, 450, 156, 141 and the first 400 of 469 | 14 | 1,202 |
| Initial over-cap probes: 1,271, 661, 606 and 610 | 4 | 400 |
| Completed final parent checks: 606 and 661 | 2 | 200 |
| Total at refusal | 20 | 1,802 |

There were no retries or artifact reads. Request 21 would have fetched the
remaining 69 leaf rows; the 610-parent and root rechecks were still outstanding.
A successful unchanged binary traversal would require 23 requests and 2,071
rows, exceeding both current quotas. This budget stop does not establish a
provider mismatch.

The correction retains the two-way split for validated counts of 501–1,000.
A validated count above 1,000 needs more than two 500-row leaves, so it now
queries four disjoint time windows directly, without querying intermediate
halves. Whole-second cuts preserve the original two-way boundaries, cover both
endpoints exactly once, and produce no empty windows on short intervals.
Each queried child is independently validated and can subdivide only on its
own verified over-cap response. No counts are inferred for unqueried windows.

For the retained distribution, the quarters have counts 55, 606, 141 and 469;
only 606 splits further, into 450 and 156. Every queried overflowing parent
still receives its initial sample comparison and final count/sample recheck.
The final leaf bounds and counts are unchanged. Request, row and window quotas
remain 20 / 2,000 / 15. Duplicate rejection, count conservation, identity checks,
artifact pagination, transport and #250's aggregate diagnostics remain intact.

The benign fixture uses synthetic records and only these aggregate counts and
relative time bounds. Before the correction it reproduced the refusal at
20 requests / 1,802 rows / nine windows. Afterward it completes at
19 requests / 1,671 rows / seven windows, with 1,271 unique records and all
remaining parent rechecks. Seven added test methods cover this case, the
1,000/1,001 boundary, inclusive seconds, short intervals, conservation, final
diagnostics, nonadjacent duplicate IDs and unchanged global budget failures.
All 39 focused methods passed on Python 3.15.2; existing 650-record cases retain
their prior accounting. This is synthetic qualification, not a replay or
acceptance of the historical provider records.

The local full policy target discovered 1,039 tests: 997 passed, 39 existing
capability skips, two failures and one error. All three unsuccessful cases
are existing DLP socket tests whose `AF_UNIX` socket creation is denied by this
executor (`PermissionError: Operation not permitted`). The same three cases
fail on untouched base `d4103c8`; no test or runtime boundary was changed to
suppress them. Full hosted qualification remains required.

Exact-head independent review and applicable hosted checks are required before
integration. Successful acquisition remains dependent on a later observed
existing receiving run; no scheduler, dispatch, retry, quota increase, writer,
credential, inference or permission change is introduced.

## Original bounded run-list continuation — 30 November 2026

The [#69 diagnosis](https://github.com/edithatogo/repository-standards/issues/69#issuecomment-7263635295)
retrospectively observed 650 repository runs against the original 500-row
limit. The original provider response totals were not retained, so this
does not prove which branch caused that historical failure. The
[continuation claim](https://github.com/edithatogo/repository-standards/issues/69#issuecomment-7263983528)
reserves only this contract, `scripts/inventory_coverage.py` and its existing
test file. All 25 open PR file lists were checked; no competing writer was
found on these three paths. The separate #237 attempt-history helper and
#196 owner lane remain unchanged.

The run-specific acquisition helper validates a first response's integer
count, exact page length, unique IDs and existing run identity checks before
interpreting a count above 500 as overflow. Only that condition permits a
split. A changed count on a later page, malformed response or identity drift
is an incomplete observation, never an overflow retry. Counts at or below
500 use the original window without subdivision.

An overflowing inclusive interval `[start, end]` splits at its whole-second
midpoint into `[start, midpoint]` and `[midpoint + 1 second, end]`. Each row
must belong to its own queried interval. A single second containing more
than 500 runs cannot be split and remains explicitly incomplete.

| Global bound for one observation | Limit |
| --- | ---: |
| Run-list GET requests, including probes and final parent checks | 20 |
| Returned run rows in bounded pages, including repeated probes | 2,000 |
| Queried time windows, including parents | 15 |
| Accepted rows per leaf window | 500 |
| Target inventory runs / existing artifact-page GET requests | 50 / 50 |

Every run-list request reserves a full 100-row page against the remaining
row budget before issuance. An incomplete final page releases the unused
capacity, but the collector may stop conservatively if fewer than 100 rows
remain. Limits are shared throughout the traversal; none resets in a child.
The run and existing artifact limits together permit at most 70 metadata
GET requests. Transport byte/time limits and artifact pagination are unchanged.

Final leaf rows must have globally unique IDs; no duplicate is silently
discarded. Parent probe rows are comparison evidence, not additional output
rows. Child counts must sum to the parent's count, and every sampled parent
record must reappear unchanged in its descendants. A final parent first-page
check must retain the same count and contain only unchanged descendant
records. These comparisons detect observed membership, timestamp, attempt
and status drift; they cannot establish a provider transactional snapshot.
There is no retry of a changing provider response.

Successful reports add a public `run_listing` ledger containing only bounds,
request/row totals and window counts/statuses. Listing failures exit 2 with
`run_listing_complete=false`, `write_authorized=false`, a fixed reason and
the incomplete ledger. No partial run count is returned as successful
coverage, and no run IDs or provider record bodies enter the ledger. The
existing `_pages`, `_target`, `_artifact_observation`, `gh_read` and `gh_get`
functions are unchanged.

### Local qualification and remaining receiving gate

Python 3.15.2 with the README's hash-verified tooling: the original 11 tests
passed; the added behavior tests failed before implementation. All 29
focused methods then passed. The full policy target discovered 712 tests:
674 passed, 38 existing optional scanner capability skips, zero failures.
The skips are not scanner-execution evidence. Synthetic controls cover
650 rows, exact boundary seconds, malformed and changing counts, parent
conservation and sampled-record drift, duplicate IDs, unsplittable seconds,
and each global budget. The synthetic distribution `1,1,1,0,1,26,180,440`
uses 15 run requests and 1,250 returned rows, including parent rechecks.
This reproduces the diagnostic counts without copying provider records.

Exact-head hosted checks and independent automated review remain required
before integration. After integration, independently observe the next
existing read-only scheduled coverage run and its source/report; a passing
PR suite or push canary is not evidence of scheduled recurrence. No new
scheduler, workflow dispatch/retry, credentials, automation write authority,
model inference, release or permission changes are part of this increment.

## Initial qualification — 29 November 2026

Python 3.13.5: initial missing-module RED, then all 11 focused test methods
passed. Uploaded source and test blobs match the locally tested bytes:

- Source: `3ee5486775d00f257a7ec3e51ac47c0950af38b6`
- Tests: `62f508ca7d54b4a8fbbf98b5cf42fc8e1bca8331`

Independent read-only provider check: 26 November 00:00 UTC through
29 November 00:00 UTC, 118 repository runs returned across two pages
(100+18, consistent total and unique IDs), six matching inventory runs
(five scheduled, one push), six matching unexpired artifact metadata
records. Scheduled creation gaps: 39229, 46249, 37786, 44157 seconds;
all four exceed nominal 21600 seconds. Latest available run age at the
window end: 14564 seconds. These observations do not establish why
scheduled invocations were absent or delayed, or establish causality.
The six archive bytes were independently qualified with #204.
No new archive bytes verified by this metadata collector.

The local environment does not provide the GitHub CLI or linked
credentials; actual native acquisition is to be qualified on the
receiving-main hosted canary. Full hosted policy and independent
exact-head code review remain required before merge. Verify the
receiving source, native collection report, workflow permissions and
subsequent schedule receipts before claiming ongoing operational
coverage. Output persists for 30 days only.

## Remaining

1. Link each verified provider observation to archive acquisition and
   #204's ledger; qualify actual producer attestation and durable
   private storage, retention and backup/restore. Capture gaps over
   repeated windows and avoid treating reruns or overlapping windows
   as distinct outcomes.
2. Add delayed outcome events, independent correctness/safety labels,
   resource measurements, matched cohorts and impact evaluation;
   do not infer savings from inventory counts.
3. Preserve #196 distinct security-review and #202 independent approval
   holds. Refresh receiving-base evidence after reviews can be routed.
   No new model inference, live repair replay, writer or promotion
   activation until the respective F03/F04/F06/F07 gates are met.


## 6 December 2026 — narrow producer acquisition candidate (#69)

The scheduled [run 47626788134](https://github.com/edithatogo/repository-standards/actions/runs/47626788134)
failed closed with `run_row_budget`. Downloaded artifact 15977349797 (376 bytes)
matched SHA-256 `4e65c32114b660134233ed313b514448efad6e77fa641dd473e53a75d68a8c4a`.
The aggregate ledger records 2,500 repository runs in 48 hours; the validated
first 100-row page already exceeded the 2,000-row total ceiling. This does not
establish the number of producer runs or completeness of any other workflow.

The [GitHub workflow-specific runs endpoint](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-workflow)
allows a narrower observation. PR #352 adds an explicit opt-in mode to the
existing collector, not a fallback on errors. A separate read of the numeric
workflow ID and exact canonical path is mandatory even for zero runs and
counts against the existing 20-request budget. Every returned run must also
match the workflow ID/path and pass the existing repository, time-window,
branch, event and attempt checks. Invalid identity or other-workflow rows
fail closed. Partitioning, counts, row/window budgets, artifact identity and
byte/time limits are unchanged. The normal CLI mode and existing ingestion
callers retain the version 1 repository-wide contract.

The narrow report is version 2, with `run_listing_scope: target_workflow`
and `provider_runs: null` on success. Failures retain the narrow scope and
do not return a denominator. The scheduled coverage workflow explicitly opts
in; its prior schedule and permissions are unchanged. The output cannot be
used as a whole-repository run count, workload or estate-conformance measure.
Zero producer runs do not establish artifact availability. No archive-byte,
attestation or write authority follows from either scope.

Test-first hosted RED at `5a8f327cc83cbf19fc42d9ac82f1d07251245f70`:
[policy job 146046921035](https://github.com/edithatogo/repository-standards/actions/runs/47638422095/job/146046921035)
selected 1,928 tests, with seven expected errors from the six new test methods
(including two identity subcases) because the opt-in API/CLI did not yet exist;
39 existing capability skips and no other failures. The fixture uses only
synthetic rows and the observed aggregate ceiling failure. Candidate full
hosted checks, independent review and receiving-main native observation are
required before accepting this scope. Preserve the separate durable historical
checkpoint/storage, retention, whole-repository denominators and F07 impact
evaluation gates. No production writer, retry, new schedule, credentials,
model inference or budget increase.


## 6 December 2026 — completed interval collection after #352

[#352](https://github.com/edithatogo/repository-standards/pull/352) received
`30126368cb27aa3ff249399440baf1857ed22e6c`. Exact-head policy selected 1,928:
1,889 passed, 39 existing skips, no failures; six new test methods passed.
The [independent review](https://github.com/edithatogo/repository-standards/pull/352#issuecomment-7455928264)
reported no findings. The actual receiving [coverage run 47639100655](https://github.com/edithatogo/repository-standards/actions/runs/47639100655)
failed closed with `target_run_budget`, not `run_row_budget`. Downloaded
artifact 15983556064 (266 bytes) matched SHA-256
`c4d6db659e33b9d82e31a7e5c920a3a8afb4547d0bb737dea65df032b9b4ac38`.
The exact target count was not retained. Do not claim actual successful
coverage from the changed failure reason.

PR #354 selects the last completed UTC six-hour interval on the existing
schedule or main push; the next boundary selects a different disjoint
inclusive interval. Repeated runs within a block select the same interval,
so future ingestion must key interval identity and revision rather than
double-count observations. An explicit manual backfill pair is passed
as data via environment and an argv array, never interpolated into shell
source. Malformed, incomplete, future or mutually conflicting windows
fail closed. Direct CLI and existing ingestion defaults remain unchanged.
Successful schema-2 reports already include both window endpoints;
incomplete schema-2 reports now retain independently validated endpoints
and, for target overflow, aggregate observed count and the unchanged 50
target cap. No run IDs or partial successful coverage are emitted.
No global bound, scheduler frequency, permission, archive or write
authority is expanded. No durable checkpoint or complete rolling 48-hour
history is asserted; approved retention, signed gap/replay reconciliation,
backfill outcome, and longitudinal measurement remain open.

Hosted test-first RED at `c32f8ca4a5f1e04227a23fa2e472b230a9872cd1`:
[policy job 146050263310](https://github.com/edithatogo/repository-standards/actions/runs/47639465013/job/146050263310)
selected 1,932 tests; the four added methods reproduced missing completed
interval/diagnostic behavior, with 39 existing skips and no unrelated
failures. Fresh candidate policy, independent review, actual receiving
metadata and later scheduled recurrence remain required.


## 6 December 2026 — artifact-listing failure classification (#69)

The actual [#354 receiving report](https://github.com/edithatogo/repository-standards/actions/runs/47640456536)
completed the scoped run listing: 15 producer rows, two requests, five
available artifacts, ten unavailable listings, no other states. Artifact
15982894887 (642 bytes) matched SHA-256
`28296043013540b94dbddea0803253b0f3b2b136e0b96d8f2766dbc0f4fc1c25`.
The old aggregate could not distinguish why the ten listing observations
were unavailable. No retry or cause is inferred from this receipt.

PR #359 retains a sparse fixed-vocabulary reason histogram in scoped
schema-2 reports. Counts cover only `artifact_unavailable` states and must
reconcile to that count. Unknown exception codes collapse to `other`.
No run IDs, raw provider errors or bodies enter public reports. The
schema-1 contract, private ingestion interface, per-run GET cap,
fail-closed exit and existing metadata/attestation boundaries are
unchanged. No partial result is recast as success. The synthetic regression
reproduces the aggregate 15/5/10 shape without assuming the actual cause;
additional controls exercise real malformed pagination and identity
responses. Fresh source qualification and an actual receiving report
are required before diagnosing the original artifact acquisition failure.
