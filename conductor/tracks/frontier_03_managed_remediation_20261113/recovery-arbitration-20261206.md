# Local durable advisory recovery arbitration — 6 December 2026

Refs #192, #24, #311, #325, #328. Extend the existing remediation SQLite
ledger, not a second writer, distributed coordinator, lease service or
scheduler. Synthetic fixture scope only. All execution, inference and
write/merge authority false. The database directory is caller-owned and
private; no provider data, credentials or database content is published.

The conservative first increment reserves the whole numeric repository,
including all PR and default-branch targets. It shares BEGIN IMMEDIATE
with additive reservations: any existing additive reservation holds a
recovery claim and an active recovery claim holds additive plans. Existing
additive reservations remain immutable; no automatic cleanup. All clients
must run the new protocol before it can be qualified; old versions or
separate databases do not enforce this exclusion.

Bind the existing F03 operation_key to exact synthetic repository, head,
base, branch, PR (or null for default branch) and policy identities. Require
a separately supplied identical fresh snapshot and pinned evidence digest.
Only one active claim per repository; the SQLite AUTOINCREMENT fence is
monotonic within this database and survives restarts. Same owner/evidence/
operation replay returns the existing fence, not a new claim. A different
claimant, different evidence, another active operation, elapsed time, or
a retired operation cannot acquire a new claim. The fixture claimant names
identify roles, not authenticated process identities; actual deployment
needs independently unique and authenticated claimants. Explicit retirement
requires exact claim, fence, independently supplied fixture closure
verification and distinct receipt digest; retained history prevents replay
reset and bounds growth. No expiry-driven takeover. Missing database,
lock contention, conflicting/malformed records and time regression hold.
The read-only check is local snapshot evidence, not a lease spanning a
remote mutation or provider-side compare-and-swap.

Test-only head 33b07bd686a089b34f87e46e53ec348a8ffc9516 produced expected
missing-function failure in [policy RED](https://github.com/edithatogo/repository-standards/actions/runs/47600241120/job/145926541378):
1,700 tests, one error, 39 existing skips. Corrected qualification and
independent review are separate. Next qualify durable storage and identity
across independently hosted processes, actual non-overwrite and fencing
at the existing #24 provider boundary, and failure recovery/terminal
evidence. Do not enable production or treat local reservation as authority.
