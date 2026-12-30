# CF-F service qualification — 30 December 2026

Status: **Audit completed; operational qualification incomplete.**

This versioned handoff goes to the existing F03/F06/F07 receiving integrator.
It does not replace mutable Conductor plans or mark CF-F complete. The audited
source is `720d04ed5258714d9c1e2dbcf206f346a33157ab`. All observations are
bounded by their recorded times and connection visibility.

## Independently receivable change

A genuine manual dispatch of the central observer,
[52747898483](https://github.com/edithatogo/repository-standards/actions/runs/52747898483),
was cancelled before any job started. The annotation identified a higher
priority waiting request in `merge-conflict-reconciliation`.
`cancel-in-progress: false` protects the running invocation but does not
preserve older pending invocations. GitHub documents bounded pending retention
through [`queue: max`](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency).

The candidate adds that setting to both central split callers and an explicit
`--retain-pending` enrollment option. Legacy renderer output stays identical
without the option. The verifier recognizes both variants and requires the
split callers to use the same concurrency policy for direct-route recognition.

The existing shared group admits one running invocation and spans the called
workflow. Permissions, owner guards, immutable pins, schedules, budgets and
durable queue schema are unchanged. Consumers remain opt-in. Old branch
copies retain their previous pending behavior until updated. The provider
limit is 100 pending entries, ordered by entry into pending status rather
than dispatch time. Overflow, actual retention and latency need native evidence.

Owned paths are the two central callers, enrollment and wakeup-verification
scripts, and focused tests. The separate queue-receiving candidate at
`70be769f034964a8ae28462981269af37ca874cb` owns persistence repair and shared
plan updates. This package does not duplicate that work or the reusable
concurrency change in [PR #809](https://github.com/edithatogo/repository-standards/pull/809).
Rollback removes the queue opt-in from both central callers together.

## Trigger coverage

The [original trigger receipt](evidence/cf-f-20261230/trigger-assessment.json)
binds native jobs and downloaded artifact bytes to caller blob
`f683e1b5146f6d797e926f487083679880be9b6b` and immutable reusable revision
`47d11100b2be3174c9f00d2031e532e3171eb304`.

| Event | Native run | Result established |
| --- | --- | --- |
| Schedule | [52735743963](https://github.com/edithatogo/repository-standards/actions/runs/52735743963) | Successful detection of two PRs; no preparation |
| Push to a nondefault source branch | [52745550406](https://github.com/edithatogo/repository-standards/actions/runs/52745550406) | Successful detection of eight PRs; one preparation |
| CI completion | [52743902159](https://github.com/edithatogo/repository-standards/actions/runs/52743902159) | Successful detection of five PRs; two preparations |
| Direct owner PR event | Latest sampled [52745833029](https://github.com/edithatogo/repository-standards/actions/runs/52745833029) | Startup failure; no job or artifact |
| Manual central observer | [52747898483](https://github.com/edithatogo/repository-standards/actions/runs/52747898483) | Cancelled while pending; no job or artifact |

Successful per-repository reports used ephemeral state and PR targets of
`main`. A nondefault source-branch push does not prove a nondefault PR target
or durable estate service. No model execution or publication is inferred.
The bounded PR-event sample contained 81 separated PR-target observer runs,
all startup failures; it is not the whole historical denominator. Earlier
inspected annotations identify GitHub's default public PR-event restriction.
Active caller registration did not permit execution.

At the initial audit an exact policy was prepared but not activated. Following
explicit owner approval, [policy 44209](https://github.com/edithatogo/repository-standards/settings/actions/rules/44209)
was created and read back as active: workflow path
`.github/workflows/merge-conflict-pr-target.yml`, actor `edithatogo` (User only),
event `pull_request_target`. The [activation receipt](evidence/cf-f-20261230/policy-activation.json)
records its exact scope. See GitHub's
[execution policy documentation](https://docs.github.com/en/actions/how-tos/administer/control-workflow-execution).
The original trigger receipt remains unchanged. Configuration activation is
separate from native execution; direct PR activity subtypes and nondefault
targets still require successful native witnesses.

## Consumer installations and private coverage

The [original public-safe census](evidence/cf-f-20261230/consumer-assessment.json)
enumerated 237 unique repositories visible to the connection through pages
of 100, 100, 37 and zero results. This excludes repositories outside the
connection. Archived repositories were counted but not inspected.

| Observation | Public | Private |
| --- | ---: | ---: |
| Total repositories | 110 | 127 |
| Nonarchived inspected | 101 | 84 |
| Caller present and canonical workflow active | 93 | 84 |
| Subscription recognized by current verifier | 91 | 1 |
| Present, outside current subscription contract | 2 | 83 |
| Canonical caller absent or unavailable | 8 | 0 |
| Exact current renderer variant | 74 | 1 |
| All-branch push subscription declared | 9 | 0 |

All 177 caller Git blob identities were recomputed. Private source heads
remained stable during readback. Two public heads moved; fresh immutable
reads confirmed unchanged caller blobs. This was not an atomic snapshot.
Recognition, exact rendering, registration and execution are separate measures.

Public exceptions require individual disposition:

- `Budget_2026_MMH` disables PRs and is outside the PR-controller scope.
- `limma-rust`, `glkvm` and `mermaid` are forks, outside the nonfork contract.
- Mergeability and branch-protection pilots belong to their receiving owners.
- `physiology-medallion` is an eligible new installation candidate.
- `physiology-medallion-sha256-initial` has 64-character Git object IDs,
  outside the current 40-character source contract.
- `rareburden-commons` intentionally disallows `workflow_run`; preserve its
  local policy.
- `careops` lacks `cache-mode: none` from the exact owner caller contract;
  that source difference does not establish execution failure.

Of 83 private subscriptions outside the contract, 76 omit required event
classes, six declare requested and completed upstream events, and one has an
unsupported upstream workflow name. None was silently enrolled or counted as
failed execution solely because of its source shape.

A bounded private execution read selected up to ten recent scheduled runs
per nonarchived repository and retained canonical observer runs. It found
706 distinct runs in 82 repositories: 701 failures, five startup failures and
zero successful witnesses. Two repositories had no observer run in that
window. Creation times span 21–30 December; this is not a full interval census.

All 82 latest selected attempts had complete job collections and matched the
census source head. Eighty-one had a failed reconciliation job with no step
records; one had no job. A subsequent restricted browser inspection found a
provider prerequisite hold for two selected attempts. This does not explain
the other failures. Private identities and provider account diagnostics stay
in restricted evidence. The original connector-only census retains its
earlier unverified-cause observation.

## Sustained backlog processing

The [independent service assessment](evidence/cf-f-20261230/service-assessment.json)
and original artifacts preserve first attempts separately from reruns.
Eleven scheduled first attempts from 26–30 December had eight successful
whole workflows and ten successful public-estate observer jobs. There were
ten complete reports, one partial report and no missing reports in this
sample. Complete reports contain 1,067 repository observations, 161 PR
observations, 11 preparations, 327 controller API requests and seven reported
deduplications. These are repeated observations, not unique estate coverage.
The largest scheduling gap was 56,079 seconds (15h 34m 39s).

Original attempt 1 of
[52701651528](https://github.com/edithatogo/repository-standards/actions/runs/52701651528/attempts/1)
failed with `queue_receiving_identity_mismatch`. Its partial report is excluded
from complete-report aggregates. Attempt 2 succeeded but does not replace the
original failure or count as another original scheduled opportunity. The
separately owned transaction correction requires its own exact-source review
and receiving evidence.

The four timing-era first-attempt observations include two scheduled runs
already counted above; do not add their totals. Three complete observations contain four preparation
measurements between 0.276 and 4.425 seconds. Two repeated pending keys span
59,427 seconds, but these are already prepared pilot candidates waiting for
verification or admission. That span is not proven preparation starvation or
true queue age. The latest sampled manual public-estate job succeeded while
its completion job failed `stale_main`; retain both results.

Six immutable durable-queue trees and five parent links were verified. All
325 charged records at the anchor retained their exact bytes; charged counts
advanced through 325, 326, 327, 327, 327 and 329. Four additional charges match
four measured preparations. A contemporaneous queue commit does not prove
that the failed attempt read back its intended commit: its report did not
retain enough mutation identity.

Both existing `conflict_service_metrics.py` CLI modes were replayed unchanged
with Python 3.15.1: exit zero, empty stderr and results identical to the
independent earlier replay. These metrics explicitly leave estate service,
private coverage and true pending age unqualified. No new collector,
scheduler or queue schema is introduced.

## Prospective receiving gates

This protocol is prospective and cannot turn the historical sample into a
pass. Use existing scheduled service and immutable artifact retention; the
receiving integrator owns aggregation and readiness updates.

1. Receive the reviewed pending-retention candidate through existing protected
   checks. Preserve the cancelled manual run and obtain a fresh native manual
   observer witness at received source. Verify actual queued invocations;
   parser acceptance alone cannot establish provider retention.
2. Retain the approved execution policy readback and verify genuine
   PR events using native job, step, source and artifact identities. Record
   activity subtypes separately. Verify an applicable nondefault PR target.
3. Reconcile eligible installation gaps under each repository's policies.
   Require exact source, active registration and native execution for every
   claimed consumer. Keep excluded, unsupported and blocked repositories in
   the denominator with their disposition.
4. Resolve private provider prerequisites and receive successful private
   execution evidence in restricted storage. Public observations cannot
   satisfy that requirement.
5. Once the persistence correction and applicable installations are received,
   freeze a seven-day, 28-slot interval aligned to the existing six-hour
   cadence. This is a proposed receiving protocol, not a contractual SLA.
   Account for every opportunity and original attempt, including missing,
   cancelled, failed and partial runs. Count an opportunity as successfully
   served only with a complete immutable report and verified persistence.
   A rerun cannot substitute for a missing or failed original attempt.
6. Observe actual eligible backlog over at least three successive successful
   service opportunities. Assess the finite FIFO bound using actual
   predecessor counts and per-repository budgets, in service opportunities.
   Hold for missing observations, nonconserved charges, unsupported queue
   identity or a runnable operation exceeding its resulting bound. Separate
   prepared candidates, policy/verification holds and preparation waits. If
   no actual backlog exists, report sustained backlog behavior as unexercised.
7. Report creation-to-start delay, measured preparation duration, actual
   callback times and pending spans with clock limitations. Do not invent
   queue-entry times or a wall-clock latency pass. A wall-clock service target
   requires a separately recorded operational requirement.

Source receipt, hosted tests, policy activation, consumer execution and the
prospective interval are distinct gates. CF-F remains open until applicable
evidence is received.

## Evidence identities

These copies retain original audit bytes. Restricted inventories and full
native artifacts remain in the accompanying audit bundle. Public evidence
contains aggregate private counts only.

| Receipt | SHA-256 |
| --- | --- |
| Trigger assessment | `ab695a567ca2584b6a141ac0b31ef1b600fb85d52d1696f9bc89c15f45d690b9` |
| Consumer assessment | `9dfe6bcee4bdbf861af8017d38896ea3b353e70eebaa978c094ece547b7a4309` |
| Service assessment | `7965ea70ef7b0c78c3c144023dec6deaf6f5ac5a27314fcc1d9ecd0b86d0c502` |
| [Manual cancellation observation](evidence/cf-f-20261230/manual-cancellation.json) | `907fee736b9678e5ffe63756b8fc6d4b5b33a403ddcff284210e4ffd29e09294` |

Native parser checks, focused/full validation, independent review and receiving
URLs belong to the candidate's PR evidence. Revalidate changed source; a
historical successful run does not qualify different bytes.
