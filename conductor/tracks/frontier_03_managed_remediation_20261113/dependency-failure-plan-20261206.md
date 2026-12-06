# F03 dependency-aware failure planning — 6 December 2026

Refs #192, #24, #311 and #321. This is a non-overlapping, synthetic advisory
increment in the existing controller lane. No new scheduler, queue, writer,
provider collector, inference runtime, release, permissions or activation.

## Contract

The caller supplies bounded synthetic observations and explicit dependency
edges. Bind exact repository/PR/head/base identities through F03's
operation_key, and bind the event and check digest separately. Default-branch
observations use equal head/base and a null PR identity. Different push and
schedule events are not interchangeable. A caller-declared current pass clears
only an exact fixture dependency; a successful push is not evidence of
scheduled-path recovery. Contradictory current target revisions or duplicate
observations with conflicting evidence reject the batch.

Group eligible failed roots by exact producer, normalized failure signature,
environment, check, event and policy digests. These are fixture declarations,
not authenticated provenance, inferred causal edges or a proof of shared repair.
A missing fingerprint, stale/missing current identity, unknown outcome, fork,
held eligibility, missing upstream dependency or cycle cannot become an
eligible root. The graph is bounded to 256 rows and 16 explicit dependencies
per row; topological evaluation holds cycles and their downstream dependents.
Advisory ranking prioritises default-branch failure roots, then distinct
affected repositories and exact targets, then a deterministic digest tie break.
Transitive fan-out counts reachable eligible failed targets, not repair success;
clusters can overlap in their affected sets and must not be summed as an estate
total. Preserve the existing scheduler's fairness and budget controls.

All authority and repair-verification fields are false. No provider I/O,
candidate application, fallback model calls, branch changes or actual work
queue. Before live wiring, authenticate evidence and dependencies independently,
bind actual workflow/run/attempt and check identities and reobserve current
policy and permission; keep #321 replay-first and F06 admission gates. Never
replace a scheduled failure with a push success. No Innovate CI lane takeover.

## Qualification

Test-only #322 head cfab17c7ec61232a279c3d63f7252c2fa052ec4c. The locally
reconstructed test blob 056818e89f44727a388130f2fe68d7bd6445b12a matched the
repository exactly and reproduced the missing-module RED (Python 3.13.5).
[Hosted policy RED](https://github.com/edithatogo/repository-standards/actions/runs/47593962230/job/145906527289):
1,641 tests, one intended missing-module error, 39 existing skips. Corrected
exact-head policy and independent review must pass before integration.

Next: qualify producer-specific acquisition without assuming same job name is
the same failure; evaluate against independently adjudicated replay, measuring
verified repairs, actual default-branch recovery, regressions, harmful acceptance,
abstention and cost. Integrate into the existing F03/F04/F07 boundary only after
evidence; no live model or writer from this increment.

## Independent review refinement

Codex identified the A-failed -> B-passed-but-blocked -> C-failed fan-out
omission in #322. After receiving #321 at 56664d3426f1590c9f7d592f7127638b010cec5f,
the test-only head 281e4a5e39f1548ca3470c5dbdae5379f7a57b13 reproduced the
ranking failure in [hosted RED](https://github.com/edithatogo/repository-standards/actions/runs/47594830890/job/145909260774):
1,664 tests, one intended failure, 39 existing skips. Traverse blocked,
otherwise eligible passing intermediates without counting them as failed
targets; use distinct visited and affected sets. Retain stale, held, unknown
and cycle boundaries. A separate negative-control test protects those
boundaries. Fresh full policy and independent review remain required.
