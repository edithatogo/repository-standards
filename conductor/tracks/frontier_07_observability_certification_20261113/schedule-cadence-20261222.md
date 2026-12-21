# F07 #69 schedule-creation cadence advisory — 22 December 2026

## Scope

This is a bounded, offline assessment of **creation timestamps** from caller-supplied
GitHub `schedule` workflow-run metadata for the existing `Inventory telemetry
coverage` workflow. It reuses the canonical six-hour UTC interval definitions
from `inventory_interval_history.py` and does not fetch provider data, create a
new scheduler or queue, dispatch backfills, modify repositories, or grant writes.

- Exact repository numeric ID/name, workflow numeric ID/path, same-repository
  `main` source and `schedule` event are checked before aggregation.
- A maximum of **112 attempt records** can be assessed in **28 aligned six-hour
  windows**. Duplicate ID/attempt records and conflicting identity across
  attempts fail closed; the latest *observed* attempt defines each created run's
  status, without inventing earlier attempts.
- UTC creation windows are **not intended cron slots**. A window with no
  observed created run is labelled `no_observed_creation`, not a missed run.
  Failed, pending and mixed observations are held for review.
- Output contains only bounded aggregate counts, statuses and review windows;
  no run identifiers, source records, credentials or metadata are published.
- `missed_schedule_count` remains null, and provenance, complete historical
  attempts, intended delivery, backfill dispatch and write authority remain
  explicitly false.

## Receiving boundary

The previous 21 December read-only inventory evidence consists of 17
checksum-verified six-hour receipt archives, covering 17 of 28 intervals with
11 unobserved intervals, and one later empty-but-complete scheduled receipt
from run 50843981017. The earlier successful collector metadata does not prove
intended recurrence, production retention or all-target archive availability.

This increment adds **source capability** to report observed collector-run
creation cadence against bounded, caller-acquired provider metadata. It does
not reclassify historical missing receipts, retroactively authenticate them,
or authorize a backfill. Observed creation time may be delayed from the
intended cron time. The caller must separately verify completeness of the
provider listing and provenance before claiming historical coverage.

### Qualification

Eight offline synthetic tests passed against the exact existing
`inventory_interval_history.py` source blob and a minimal import-only coverage
shim; integration requires repository hosted full policy/CI and review on the
exact proposed commit. Do not claim full-suite receipt until hosted checks
are available. No existing operational permission or schedule is changed.

## Open F07/issue #69 gates

1. Actual approved private persistent destination, retention owner and
   bounded authenticated receipt ingestion (existing private SQLite code).
2. Independently held monotonic backup/identity anchor, off-host restore and
   demonstrated stale/rollback rejection using real approved storage.
3. Reconcile complete provider run/attempt/target-artifact history and
   signed recurrence/backfill decisions without dropping conflicts.
4. Independently measured maintenance and repair outcomes, CI/runtime costs
   and longitudinal cross-repository coverage; F07 implementation, hosted
   canary, estate rollout and certification flags remain **false**.

Keep #69 open. Existing F03/F02/F05 and #196 owners retain their lanes.
