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

## Bounded run-list continuation — 30 November 2026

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
