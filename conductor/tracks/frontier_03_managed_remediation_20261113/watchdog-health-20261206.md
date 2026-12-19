# Independent watchdog health-state fixture — 6 December 2026

Refs #192, #24, #311, #325 and F03/F04/F07. Reuse the retained installation
verifier's exact synthetic health projection; no additional writer, scheduler,
host, provider collector or model role. Initial implementation deliberately
recognises only independently supplied, current-revision, zero-job startup
failure in a bounded synthetic observation sequence.

The caller supplies an exact repository/workflow/default-ref/revision,
workflow source digest, policy digest and workflow event. A real independent
host must authenticate these values and obtain a complete, current
latest-run observation, native workflow enablement, trust/permission state
and watchdog health. Fixture values are not authenticated provider data.

The provisional fixture grace is ten minutes for observed evidence and
run updates; confirmation requires two increasing observations of the same
completed startup_failure run and attempt, identical run metadata, zero jobs,
no contradictory heartbeat and at least 60 seconds between observations.
These are conservative test limits, not a proposed production monitoring
interval or SLA. A successful run is healthy only with a fresh verified
heartbeat bound to the same identity, run and attempt. Pending runs, stale
heartbeats, provider failure, generic workflow failure, missing or invalid
evidence, administrative disablement, revoked trust, denied permission and
watchdog failure do not produce a fallback selection. Generic failures and
old schedules need further independently qualified diagnosis/grace policy.
No assumption of a complete observation history or real latest run is made.

The only non-null projection is compatible with #325's synthetic
verify_fallback input. Fault-injection fixtures cover wrong run/attempt,
event/version/policy drift, duplicates and out-of-order observations, stale
or future evidence, queued and failed jobs, contradictory heartbeat and
administrative or trust refusal. The composed fixture passes the confirmed
failure projection to the existing installation verifier, whose execution
and write authority remain false. No actual fallback package is deployed.

Test-only #328 at 0a356a2282d2b489b512e5c0914916ae8d2b683f produced the
expected missing-module error in [policy RED](https://github.com/edithatogo/repository-standards/actions/runs/47599203839/job/145923271577):
1,676 tests, one error, 39 existing skips. The implementation receives #325
main 347c8bd6f213756e86d271347ac4a478065642e2 and requires fresh exact-head
hosted checks and independent review. Next qualify independently pinned
read-only provider acquisition, cadence-specific grace, real fault drills
and durable shared arbitration. External host, authenticated catalogue,
persistent package retention and #24 writer proof remain separate holds.
