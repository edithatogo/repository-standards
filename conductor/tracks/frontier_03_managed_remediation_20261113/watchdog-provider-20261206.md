# Pinned watchdog provider observation fixture — 6 December 2026

Refs #192, #24, #311, #325, #328. Reuse the existing watchdog health
projection, not a scheduler or alternate writer. The caller supplies a
read-only GET adapter and independently provisioned identity/policy/health
context. Only synthetic decoded fixtures are accepted. No client, secrets,
live workflow, host or evidence authentication is introduced.

Bind numeric repository/workflow IDs, exact repository name/default ref,
current commit, active workflow path and actual bounded workflow bytes
against independent SHA-256 and provider Git blob identity. Enumerate a
bounded 24-hour creation window for the exact branch and event, without a
head-SHA filter that could conceal newer work. Require complete single-page
inventory (1–100 runs), unique run IDs and an unambiguous latest creation
time. Validate native run detail, attempt-specific job inventory (0–100
jobs), then re-read jobs, run detail, complete listing, workflow and ref.
Any change or missing evidence holds. This is a repeated observation, not
atomic snapshot isolation or complete lifetime inventory. Long windows,
pagination, old pending runs and provider-specific consistency semantics
remain to be qualified before live acquisition.

No heartbeat is inferred from success; optional caller-supplied heartbeat
must match the exact run/attempt. All trust/permission/watchdog facts are
external fixture declarations, never inferred from successful GETs. All
authority/authentication flags false. The eventual independently provisioned
host may use the existing bounded no-redirect API GET transport after
rights and acquisition qualification. No live connector or credential
changes here.

Test-only head f10e9c16654f2a41351b7e0329c3ebbe3a625ae5 produced the intended
missing-module error in [policy RED](https://github.com/edithatogo/repository-standards/actions/runs/47600143604/job/145926236246):
1,700 tests, one error, 39 existing skips. Fresh policy, independent review
and actual provider/host qualification remain required. #24 is unchanged.
