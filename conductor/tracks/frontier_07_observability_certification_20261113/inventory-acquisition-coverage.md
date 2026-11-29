# Continuous inventory coverage acquisition — 29 November 2026

Refs #69, #192, F07, merged #203 and #204. This increment adds the
bounded provider metadata acquisition layer without changing the existing
snapshot ledger, inventory producer, model benchmark or #202 candidate.

## Implemented

- Native `gh api` GET acquisition, pinned GitHub hostname, fixed endpoints,
  a closed UTC query window, at most five 100-record run pages and 50 target
  runs; one bounded artifact page per successful latest attempt. Provider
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

## Qualification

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
