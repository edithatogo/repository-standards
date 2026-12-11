# First native recovery worker and receiving-main reconciliation

Refs #192, #19, #24, #69 and the existing estate-autonomous-engineering A02 work package. Receiving main `fa5fe5ca69d4746cdd3d2d6577b07d4d7881f33b`: [#285](https://github.com/edithatogo/repository-standards/pull/285) is merged; exact-head 1,501 tests (1,462 passed, 39 existing capability skips), six successful workflows and both automated reviews without outstanding findings. Receiving [observer](https://github.com/edithatogo/repository-standards/actions/runs/47332082613) and [integration planner](https://github.com/edithatogo/repository-standards/actions/runs/47332082647) succeeded. [Conflict transaction qualification](https://github.com/edithatogo/repository-standards/actions/runs/47332082864) passed boundaries and read-token denial but the actual write canary failed: independently downloaded artifact 15838244825, SHA256 203082b89bb4bd45560837629ae0ade49dc6fc03d6bb7130a206def18c190e16. Its receipt records unexpected_remote_refs, owned_cleanup_incomplete, cleanup_verified=false, remote_ref_transaction_verified=false. Hold remote mutation; inspect actual fixture refs and provider behavior, not blind retries or forced cleanup. Existing F01 audit credential and F02 admission remain open.

## Operational direction

Stop consuming individual backlog tasks manually where a reusable adapter can handle their class. Reuse the existing public conflict queue, reservations, signed inventory, model-role catalogue and F04 verification, rather than create another database, scheduler, agent framework or writer. Move through observed failure -> typed eligibility -> single bounded action -> fresh readback -> subsequent verification -> issue/track disposition -> escalation. A successful run is not a proof that this worker caused the repair.

This first adapter implements the native GitHub rerun action (not a simulated model response). It only considers central current-main push/scheduled runs of the exact two reviewed workflow identities and pinned workflow files: Pull request integration plan and Model catalogue readiness. No source or PR writes, external inference, consumer content or triggering-run artifact access. Exclude workflow_run sources to avoid recursive trigger coupling. A first-attempt startup_failure is merely a candidate, not proof of a transient cause. Require recent provider metadata, exact repository/head/workflow identity, no jobs created, fresh main/ref and unchanged attempt immediately before requesting a full restart. Since zero jobs existed there is no already-passing job to repeat. Do not retry actual test failures, cancelled jobs, timeout or security/transaction failures. Reuse existing fixed-host/no-redirect API for metadata and the native rerun endpoint. A POST occurs at most once per worker invocation; read back on ambiguous response, never automatically resend within that invocation. Native attempt and serialized event group provide the ordinary budget. A second completed attempt is observed, not attributed or automatically closed. Provider-side attempt CAS is unavailable: duplicate delivery or manual races with delayed mutation visibility remain a qualification risk, so do not claim strict global exactly-once.

The workflow runs only on trusted central main on relevant completion events or manual observation; source is checked out at github.sha with no persisted credentials. It has only job-local actions:write and contents:read, no App or model secret. Automatic requests are held unless the repository Actions variable MAINTENANCE_CI_RETRY_ENABLED is exactly true. Manual dispatch never mutates, and reruns of the recovery worker never apply. Observe a current successful allowed run first; qualify a real eligible no-job startup failure and the returned receipt in a bounded approved pilot, then enable automatic retries. Setting the variable false is the stop switch. The fixed reviewed workflow hashes must be refreshed only with a reviewed policy change. Use the existing six-hourly inventory for further backlog coverage; no additional schedule.

## Validation and next acceptance

Local RED: missing worker, then missing workflow contract. GREEN: eight focused unittest methods on Python 3.13.5, including wrong repo/PR/event/revision/pin, actual failure, incomplete job list, stale metadata, changed attempt, ambiguous response, no repeat and success-not-attribution. Exact local source, tests and workflow blobs: 472b29bea700967dd96e1104441154d37292660d, 4074b49820cab374577a114e7695cfdbe377c3d1, 2e63fc0d3dbbf1344e19813b074a1bb9b012d984. Full pinned Python 3.15.2 policy, workflow security lint and independent review remain hosted gates. No actual rerun has been issued. Real delivery, token behavior, event follow-up and duplicate-response qualification are pending; default stays observation-only.

Next close the loop through existing F03/F04/F07 owners: (1) independently qualify observed repair outcomes and reservation/idempotency under delayed responses, (2) handle narrowly typed retryable failed-job signatures, (3) resolve dependency/security fixes with native package-manager candidate/receipt review and Renovate before new generative logic, (4) admit exact-source consumer verification and scoped App PR publication only after #24 canaries, (5) reconcile specific linked issue/checklist/Conductor acceptance from native receiving-main evidence, never free-text issue completion or age-based closure, (6) use F06 hosted/local models for unresolved tasks after their separate admission, and (7) measure repeat failure and repair latency under #69. Keep broad issues open while operational gates are incomplete.

### Review correction

Original head f9f198814b5e667bc6b0da981299ad56ab453f96 policy, privacy and Actions security workflows passed. Amazon Q found inconsistent core fields in invalid-context receipts. The new regression reproduced the missing scope/acknowledgement shape; nine focused tests then passed, exact script/test blobs 3ca4017b56015db1e11d86ed9d5ab5bdd9a83bb3 and c8fe083294360e5c6cebae23f21f9caf3377fefb. Explicitly retain completion observation for attempts greater than one: no mutation on those attempts; a successful retry is not attributed to this worker. A network error can occur before or after remote acceptance; readback is deliberately conservative, never another POST. Remove the redundant URLError subclass catch. Fresh hosted checks and independent review required.


## 9 December — bounded consumer observation continuation

Refs #192/#19/#24/#69, existing F03/F04/F06 lane and
[rcagent #240](https://github.com/edithatogo/rcagent/pull/240).
Ponytail: reuse the existing recovery checks, not a copied privileged worker,
new scheduler, database or model runtime. Central #395 remains a disjoint
read-only cron pilot and #393 retains documentation/alignment ownership.
rcagent #240's corrected head `efa9e0cb65071a21ed54b74024b78edb460fac99`
passed [all nine Quality jobs](https://github.com/edithatogo/rcagent/actions/runs/48108325275)
and four other ordinary workflows; its offline-security job remains queued.

Extend the existing Python recovery API with an explicit reviewed consumer
binding (repository name and ID, default branch, workflow ID, exact workflow
path and blob). Accept only public repositories under the existing owner,
main/master, bounded identifiers and safe workflow paths. The caller must
source the binding from trusted reviewed configuration, not event payloads.
Check provider repository identity/public visibility/default branch, exact
current ref and run, reviewed workflow bytes, recent metadata, push/schedule
event, first attempt, startup_failure and complete zero-job observation.
Re-read the ref, run, repository and jobs before emitting eligibility.
The consumer path refuses apply mode and any POST callback before provider
access; it always reports retry_authorized=false. Eligibility is a bounded
observation, not retry authority, repair proof or a provider-side CAS.
Leave the existing central CLI, workflow, reviewed central workflow IDs,
permissions, opt-in and retry budget intact. No new consumer workflow ID
is invented or admitted. This is a synthetic-tested reusable API only,
not live consumer integration.

## Execution evidence for this continuation

Base `32e2544bd6097713662168dd97ba19c784e5bde0`; original script, original test and existing workflow
Git blobs respectively `3ca4017b56015db1e11d86ed9d5ab5bdd9a83bb3`,
`9c6286bb3cf826f2b2a87394e95cc5538f2bff92`,
`dd9ce6af4aa021ed8afb17befff109a6ecc66fbc` recovered and byte-verified
locally. Runtime Python 3.13.5, PyYAML 6.0.3. Actual isolated command:
`PYTHONPATH=scripts python -m unittest discover -s tests -p test_maintenance_ci_recovery.py -v`.
Original nine tests passed; test-first RED: 16 methods selected, seven new
methods error on missing consumer argument (32 errors including subtests),
exit 1, log SHA-256
`6809826b47318b6e612d869ea3324a41486df677737fa38bf5fb080e4e5ae5a0`.
GREEN: all 16 methods passed, zero skips, exit 0, log SHA-256
`e1acb031c727cabce1b8b5aeb9955b7265d5b7f8a583b59aab42a3e620691a12`.
Candidate script/test Git blobs
`dbfa427bd1d9b160e6107fe7ad88957a652e8717` and
`4ecf85aad733cecbde62bdd32064dcffd652cefe` reproduced remotely exactly.
The seven new methods cover synthetic scope, write refusal, malformed
binding, wrong or private repository, stale revision, workflow and run
mismatches, missing/changed jobs, changed attempt and suppressed provider
diagnostics. No live API calls, credentials, actual retries, or provider
admission. All four other current central PR path inventories are disjoint.
Full pinned Python 3.15.2 policy suite, security checks and independent
review remain hosted gates; local full checkout is unavailable. Keep the
original completed-source evidence historical. Before consumer activation,
receive this source, verify exact receiving workflow ID/blob and public repo
metadata, qualify read-only provider execution using existing scheduler
and completion receipts. Actual mutation remains under #24/F03 writer gates,
F04 verification and independently qualified authority. No new permission,
model admission, spending or merge.

## Public branch and PR test recovery expansion — 12 December

This is the current rollout extension of **F03/F04/F06/F07 and #192**. The owner
instruction authorizes staged ordinary correctness work on owned, nonarchived
public repositories, including Repository Standards. Private repositories/code,
additional credentials or permissions, spend, deployment and release are out of
scope. Earlier App-credential and new-model commissioning recommendations are
paused under this scope. No blanket merge authority follows from this plan.

**Integrator and sole writer:** the existing Repository Standards ChatGPT owner
(`/root`), on `ci/public-test-failure-intake-20261212`,
[PR #416](https://github.com/edithatogo/repository-standards/pull/416).
Velma's follow-up and independent reviewers only read checks/source. Preserve
other active owners' paths, including #393's F03/F06 `plan.md` changes. This
existing track record is the plan; no parallel coordinator, scheduler or queue.

### 1. Receive the manual intake source

The initial head `2791a5f91ba93b0554e90fd028e1b677207e5600`, base
`15bb692d503c6f35e67fd360cf90491653dc6f9c`, passed all ten observed native checks.
[Policy run 48886041532, attempt 1, job 150339991297](https://github.com/edithatogo/repository-standards/actions/runs/48886041532/job/150339991297)
tested merge `ce4d70d582905093ed60a3554a37b484e5c39150`, with those exact parents:
2,200 tests, 2,155 passed, 45 capability skips, no failures/errors, 124.295 seconds.
This is historical source qualification; changed bytes require fresh checks.

Independent review reproduced foreign run/attempt/head job attribution and
undifferentiated fork/disabled repository states. Correct them on this branch,
retain original job/check IDs, and prove adverse cases. The manual mode keeps
trusted central-main source and read-only permissions. It does not fetch
consumer source, logs, artifacts or secrets, retry jobs, edit refs or merge.
The existing two-workflow startup retry lane stays unchanged.

Collection follows branches, PRs, runs and failed-job pages within explicit
quotas (100 records/page, four pages/collection, eight failed-run details,
32 provider requests; six-second per-request timeout). Duplicate identities,
changing totals, unavailable pages and capped continuations remain incomplete.
Pending status and event identities remain distinct. The intake reports
workflow-revision verification, applicable-check completeness, stable-snapshot
acceptance and all repair/write/merge authority as **false**. A test-named step
is a lead, not a reproduced root cause. An absent run is not evidence of no CI.

### 2. Qualify inventory and intake before scheduling it

Use the existing `estate-merge-conflicts.yml` schedule, discovery adapter and
`automation/merge-conflicts-state` proposal store. Current discovery paginates
within a call; **a durable discovery continuation is not yet implemented** in
the stored `{schema_version, items}` state. The new manual page continuation is
not a restart-safe cursor. Extend that existing store after manual acceptance;
do not present the existing public sweep or observer installations as coverage.

Fully reconcile owned repository IDs, default branches, open PRs and other live
branches. Bind repository/head/current-base/ref/workflow revision/event/run/
attempt/native check identity. Recheck refs and policy; old passes, changed
events and PR historical-base metadata cannot clear a current failure. Inventory
applicable workflow/check definitions separately from executions, preserving
enabled, archived, disabled, fork, draft, stale, pending, no-CI and unobservable
states. Missing workflow inventory remains unobservable, never no-CI or green.

Persist bounded continuations, stable observation checkpoints, per-repository
quotas, age and fair resume order in existing state. Detect pagination drift and
restart affected observations without losing deferred work. Use existing
completed-CI wakeups where admitted plus periodic gap reconciliation; deduplicate
the same repository/ref/run/attempt and retain coverage caps explicitly. Hosted
cross-repository read permissions and actual persistence must be observed before
enabling this stage. Keep scheduling of the new intake off until then.

### 3. Extend the existing F03 repair ledger

Reuse `maintenance_failure_plan`, `merge_conflict_controller` and
`remediation_ledger`, with F04 verification. Their current synthetic/advisory
contracts are not live authorization; qualify a compatible live adapter without
removing scope guards. Cluster normalized diagnostic, workflow revision and
toolchain fingerprints while retaining every original check. Separate startup/
provider, flaky, deterministic test, configuration, dependency, infrastructure
and intentional-hold classes. Retain owner, proposed fix, evidence digests,
unchanged-failure retry budget and next decision for every entry.

Treat diagnostic logs as untrusted data, never instructions. Do not execute
embedded commands or publish raw excerpts, secrets or artifacts. Transient
retries require existing authority and a retained bounded budget; they cannot
stand in for repair. The manual intake has **zero** rerun or repair budget.

### 4. Prove an ordinary correctness repair

Select one current owned public failure outside active-owned paths, then one
per applicable language/archetype. Reproduce the original check at the exact old
head in an isolated credential-free environment; derive the smallest
deterministic fix and a meaningful regression test where applicable. Publish
only through a review branch with independent review and ordinary required CI.
If a safe deterministic fix is unavailable, only an already admitted F06 model
may propose a patch under its existing validation/cost gates. No new model
enablement or spending. No test deletion, weakened checks, synthetic-only green
claim, offensive-security or vulnerability reproduction, dual-use science,
restricted data or fork writes. Unclear ownership or unreproducible failure holds.

### 5. Qualify writer and receiving acceptance separately

Use one owner per repository, a persistent exact-head/base claim in the existing
ledger and idempotent receipts. Its current local advisory fence is not proof
of a remote executable lease. Recheck current policy, refs, side effects and
independent review before every write. Never run consumer code through a
privileged trigger; never force-push, delete branches, use administrator bypass or
add credentials/permissions. Unavailable existing writer authority holds.

The new exact SHA must pass the original failing check and all applicable
ordinary CI. An authorized merge also requires the receiving commit and same
applicable checks. A queued rerun, draft, source merge or green observer is not a
verified fix. Stop on drift, repeated failure, ownership conflict or unavailable
provider, retaining the precise hold rather than replenishing its attempt budget.

### 6. Widen through measured waves

Order: existing public observer consumers; public repositories with current PR
failures; remaining public repositories and live branches. Qualify reusable
caller versions per language/archetype. Start with read-only coverage, then
reviewed repairs for supported classes, widening only on measured receipts.
Rollback stops dispatch and pins the last independently accepted workflow.

F07 reports the coverage denominator and unknown/capped scope, failures
diagnosed/reproduced, verified green repairs, age/convergence, false fixes,
recurrence, elapsed time and actual Actions/API consumption. Unknown cost or
coverage remains unknown. Publish one evidence-backed update per wave, including
held or unsuccessful waves, through #192 and this track; do not create an extra
receipt-only PR per attempt.

**Next non-overlapping action:** finish #416 review/source acceptance, then one
bounded hosted manual public readback on receiving main. Live discovery/ledger
wiring, writer qualification and the first real repair remain open until their
own evidence is recorded. This source increment does not certify full autonomy.

The review correction reproduced one foreign-job assertion failure and three
missing-scope-state errors before the fix. All 12 focused intake methods then
passed on Python 3.15.2, including independent review at script blob
`85fb44019555d965d31c9c528c261912fa8e864c` and test blob
`2641983b371f142cf8ad604b7da28fdd61b47910`. The one-command local suite ran
2,206 tests in 77.245 seconds: 2,158 passed, 45 capability skips, and three
previously observed local AF_UNIX sandbox failures (two failures, one error).
No test was removed or skipped to hide them. Fresh hosted full-suite/security
acceptance and the receiving manual execution remain distinct gates. The startup
workflow blob `36fcb0c2aae848cf7a67d4b869342182225768a1` is unchanged from #416's
initial head; no retry-lane permission or allowlist was broadened.

### Current diagnosis and ownership hold

The bounded read-only search examined 16 repository metadata records, admitted
15 current owned/public/nonarchived/nonfork repositories, and excluded one before
code/check reads. It inspected 280 current open PR metadata records and 630 recent
run records. Other live branches, older histories, applicable checks and the full
estate denominator remain unknown. No eligible unowned ordinary source-test
repair was established; this is not a green-coverage or absence-of-failures claim.

The first exact test-execution lead is
[fyi-cli #541](https://github.com/edithatogo/fyi-cli/pull/541), repository ID
`1176910266`, owner `edithatogo`, branch owner `renovate[bot]`, head
`e78e99b1a59edded01d09f6944e21d3bec63b144`, base `master` at
`d5f881255886d9f4a49b25e1f3fe7256feb620e7`. Tested merge
`db90123591bbe44cec9823841782a0686960d28b` has those exact parents; workflow
`.github/workflows/ci.yml` ID `243632860`, blob
`c2f95e265a0efbe9ebe56ba38edd1db4100ece4f`, event `pull_request`, run
`48380443657`, attempt 1, check suite `130788231107`, failed Python Tests
[check/job 148576696520](https://github.com/edithatogo/fyi-cli/actions/runs/48380443657/job/148576696520).
Observed result: two failed, 2,075 passed, eight skipped. Normalized class:
configuration drift (canonical Rust toolchain and pinned-action contract).

F03 disposition: **diagnosed, reproduction pending, ownership/release hold**.
The bot owns the current workflow changes and the PR also changes a release
workflow, which this rollout excludes. No executable recovery lease or proposed
source fix has been admitted; unchanged-failure retry budget is zero. Next
decision is selection of a public failure whose scope and path ownership permit
isolated reproduction. Do not merge this mixed-scope PR or change its assertions
to manufacture a passing pilot. This track entry is diagnostic evidence; it has
not been inserted into the still-synthetic executable ledger.
