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

**Integrator and sole implementation writer:** the existing Repository Standards ChatGPT owner
(`/root`), who received [PR #416](https://github.com/edithatogo/repository-standards/pull/416)
and #417 and now extends the existing
[#421 continuation candidate](https://github.com/edithatogo/repository-standards/pull/421).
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
within a call; **live durable discovery continuation is not yet commissioned**.
The #420 readers now preserve a strict populated schema-2 continuation in the
same store, while default creation remains schema 1 and publication changes are
refused. The #421 local proposal qualification below is separate from live
checkpoint publication. Extend that existing store after manual acceptance;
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

**Next non-overlapping action:** complete the existing #421 review branch and
fresh native CI for its exact implementation head. The 12 December follow-up
below supersedes the earlier current-head work item. Live discovery/ledger
wiring, writer qualification and the first real repair retain their own gates;
merges and activation are excluded from this follow-up.

The review correction reproduced one foreign-job assertion failure and three
missing-scope-state errors before the fix. All 12 focused intake methods then
passed on Python 3.15.2, including independent review at script blob
`85fb44019555d965d31c9c528c261912fa8e864c` and test blob
`2641983b371f142cf8ad604b7da28fdd61b47910`. The one-command local suite ran
2,206 tests in 77.245 seconds: 2,158 passed, 45 capability skips, and three
previously observed local AF_UNIX sandbox failures (two failures, one error).
No test was removed or skipped to hide them. At that point, fresh hosted
full-suite/security acceptance and receiving manual execution remained open. The startup
workflow blob `36fcb0c2aae848cf7a67d4b869342182225768a1` is unchanged from #416's
initial head; no retry-lane permission or allowlist was broadened.

### Source reception and hosted public metadata qualification

#416 final head `ec701af93b2df190a406add0140f6a6a2ee957e3` passed all ten
observed checks, including [policy 48888293039/job 150347851346](https://github.com/edithatogo/repository-standards/actions/runs/48888293039/job/150347851346):
2,206 tests, 2,161 passed, 45 optional skips, no failures/errors, 92.666 seconds.
Tested merge `45f3c0c941e77e56be5d6bd0541e94ac955f62b1` and protected receiving
main `76a3de9787545777b58a790fb43412ede6504725` share tree
`a8ff3d1b6e75c6ff8fe9f7fd1c085d7369639c30`. Receiving planner/attestation,
reconciliation, snapshot, privacy, Actions lint, Scorecard and CodeQL passed;
the final observed receiving inventory was 17 successes and five intended skips.

The first [hosted public consumer pilot](https://github.com/edithatogo/repository-standards/actions/runs/48888892301/job/150349935299)
used workflow `440919386`, event `workflow_dispatch`, run `48888892301`, attempt
1, exact receiving source `76a3de9787545777b58a790fb43412ede6504725`, input
`public_repository=fyi-cli` and blank `run_id`. It completed at 08:26:19 AEST on
12 December after 26 seconds elapsed. Actual token permissions were Actions,
Contents and Metadata read; both original startup jobs skipped.

Artifact `16575547850` (2,915 bytes) was downloaded and independently matched
native SHA-256 `194ce02901b73c7c56fd319146c6716011522076f40ecb1426f290e01af8a2ae`
and exact producer/source identity. Receipt scope was repository `1176910266`:
22 branches, seven open PRs, 44 exact run/attempt observations and four original
failed checks, with three drafts held. Eleven API calls were observed. Branch/PR
pages completed, but run history was capped at 400 of 11,319, next page 5.
Workflow revision, applicable-check completeness and stable snapshot remained
unverified; all green/repair/write/merge authority remained false. Billed Actions
cost is unobserved; elapsed time is not a billing receipt. This is actual
cross-repository metadata execution, not estate coverage or a repair outcome.

F07 pilot denominator is one observed public repository, 22 branches and seven
PRs; the estate denominator and capped history remain unknown. Real failures
reproduced and verified green repairs are both zero. False-fix and recurrence
rates are not estimable from zero repairs. The next source increment queries
current heads rather than extending an unrelated historical window.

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

Three additional exact receipt leads were independently rechecked, without
changing source, executing consumer code or retrying their unchanged failures:

| Original check | Normalized diagnosis | Retained disposition |
| --- | --- | --- |
| [PR #533 Python Tests, run 46352778394 / attempt 1 / job 141629846494](https://github.com/edithatogo/fyi-cli/actions/runs/46352778394/job/141629846494) | Proposed second scheduled dependency updater violates the existing Renovate-only invariant; head `e140ef6068c60976f28360d2567b6916ebbd4577`, tested base `9dd711c5ee3f14d9b98ff665583c9aad5785d969` is behind live `master` | Intentional configuration-policy, stale-base and StepSecurity-owner hold; keep the test |
| [Project sync, run 47999511349 / attempt 1 / job 147250926621](https://github.com/edithatogo/fyi-cli/actions/runs/47999511349/job/147250926621) | Existing sync-token presence guard refuses before sync or tests; current master `d5f881255886d9f4a49b25e1f3fe7256feb620e7` | Credential/capability unavailable; new credentials excluded |
| [Privacy/secrets, run 48638787761 / attempt 1 / job 149482329587](https://github.com/edithatogo/fyi-cli/actions/runs/48638787761/job/149482329587) | Blocking scanner findings and incomplete coverage on the same current master | Existing security/privacy review hold; no finding adjudication or raw excerpts |

All three unchanged-failure retry budgets remain zero. A successful push at the
same head does not clear a distinct scheduled check. None is an admitted
ordinary source-correctness repair or a model/credential request. In particular,
#533 is a live example of why matching the PR API's historical base is not
independent current-base verification.

### Current-head intake and checkpoint compatibility boundary

The next source increment retains this workflow, its permissions and the
32-request ceiling. Inspect current default/PR heads first, deduplicate identical
head queries, retain other live branches explicitly, and use exact-head run
filtering. Independently observe the live target-base and head refs and recheck
them after collection; drift is stale evidence. Deferred subjects and incomplete
page windows remain visible. Native observed checks cannot establish applicable
required-check configuration on their own. No current-head result grants repair
or merge authority.

The [native run endpoint](https://docs.github.com/en/rest/actions/workflow-runs#list-workflow-runs-for-a-repository)
supports `head_sha` filtering, with a provider filtered-result ceiling of 1,000.
This intake retains its stricter four-page collection cap; missing/partial
current-head history is held, not treated as a green check inventory.

Current-head implementation qualification: eight new regressions first produced
six failures and three errors, including subtests. All 20 intake methods then
passed on Python 3.15.2, independently repeated in 0.003 seconds. Reviewed script
blob `736f2499dbd24ab5bc7d14759332e72cd14b0397`, tests
`dc0702d496c722ebd9eb661ffb2add2a094c0c36`; unchanged workflow
`36fcb0c2aae848cf7a67d4b869342182225768a1`. An additional independent same-SHA
branch/PR/mirror control preserved event/ref attribution with one head query.
The required full local suite ran 2,214 tests in 76.363 seconds: 2,166 passed,
45 optional skips, and the same three AF_UNIX sandbox restrictions. No test was
removed or skipped to conceal those failures. Fresh hosted CI, protected source
receipt and a new receiving-main public observation remain separate gates.

At #417 reception, the shared state accepted only schema 1, which motivated
the #420 compatible-reader increment below. That reader source is now present
on main; live checkpoint publication remains off. The same `queue.json` leaf,
charged history, child-commit/fast-forward/readback boundary and caps remain.
Existing pinned repository observers do not persist this shared queue and
need no bulk caller changes for reader compatibility. A denied live operation
remains held.


## 12 December — populated continuation reader compatibility (#420)

Refs #192 and #417. Main advanced through disjoint scanner pin #419 to `88e8a900f1f3fa65e8b4ad0e25892eb95e31c4a3`; queue branch metadata readback `2e60b14171e2e44309730e57f18f243ccd11ce52` contains one 1,092,030-byte regular queue.json. No live queue write. The first [test-only policy run](https://github.com/edithatogo/repository-standards/actions/runs/48911091832/job/150426351360) at `7a7a9154538f237fed75fb86019a5f636f23b06e` ran 2,222 tests, 45 existing skips, three failures and four errors confined to the eight new compatibility tests, including boolean/floating schema confusion. Preserve this RED evidence. Reader increment validates a populated schema-2 continuation within the existing queue leaf, with explicit collector/policy digest, bounded unique owner repository identities, complete-inventory digest/time, and last-served exact branch/PR ref and SHA. This is format validation only; it does not prove that repository visibility, inventory or freshness is authentic. Creation and legacy writes remain schema 1. QueueStore refuses any new schema promotion, downgrade or replacement of loaded continuation; ordinary conflict updates preserve the existing checkpoint and charged history; a successful receiving-ref readback refreshes the cached state digest. Local advisory view refuses unbound populated state and remains read-only. Existing policy-specific retry semantics, byte limits, Git object identity and fast-forward fencing remain. Full new-head hosted validation and independent review required; no schema migration, checkpoint publication, resume/fairness implementation, scheduler, model, consumer repair or authority activation. A subsequent separately qualified writer may propose durable checkpoint changes only after compatible readers and rollback floor are received.

## 12 December follow-up — independent continuation executions (#421)

The latest owner instruction excludes merges, activation, credentials, spend,
releases and broad rollout. Root extends the existing draft #421, branch
`ci/f03-resumable-public-intake-20261212`, from its test-only head
`2da6fbed8982321787e1b36f52f5e3515cd2797e` and base
`480ae17e735a124526befa7d1d50f72a0258e354`. No duplicate branch or candidate.
#393 and #397 retain their disjoint owned paths. #420's compatible readers were
received at `d57861252f8256be16912dc27f4cf7c63f13203c`; their publication guard
is unchanged in this increment.

The [test-only hosted gate](https://github.com/edithatogo/repository-standards/actions/runs/48924105689/job/150470247252)
ran 2,239 tests with ten errors and 45 skips. The new continuation arguments were
not implemented; one malformed-PR fixture also raised before reaching the
collector. Fix that fixture to preserve its malformed input through production
validation, and implement the read-only proposal on the same candidate.

The proposal binds the collector and trusted identity/decoder/reader bytes,
exact repository and complete branch/PR inventory, timestamp and typed cursor.
Changed inventory, policy, repository identity, future time and unverified refs
remain explicit. Malformed/capped inventory cannot propose progress. The
unchanged 32-request/eight-detail limits still reserve post-observation refs.

The cursor represents **subject attempts only**, not accepted checks. A long
unobservable prefix originally prevented healthy later heads from being reached.
The cursor now advances only after an actual selected-subject ref attempt,
including held attempts, never budget-deferred subjects or the cursor's own
preflight read. On an unchanged inventory, ref failure invalidates evidence but
does not reset the scheduling position. `cursor_refs_verified` and
`cursor_ref_hold` retain the distinction; every selected subject still receives
its own live-ref checks. The new policy scope binds these semantics.

### Independent local process receipts

Fresh Python 3.15.2 processes reload serialized state through the existing strict
QueueStore loader using local immutable Git-object fixtures. Their environments
exclude inherited credentials and block network calls. This exercises an actual
process restart and state reload; it is not a hosted checkpoint publication.

| Case | Independent executions | Requests per execution | Measured progress |
| --- | --- | --- | --- |
| Stable 13-subject inventory | 2 | 30, 31 | First cursor `branch-07`; next service `branch-08`; all 13 subjects observed; charged conflict items unchanged |
| 30 unobservable subjects before healthy heads | 3 | 30, 31, 30 | Healthy heads reached 1, then 8, then all 11; all 30 unobservable subjects remained held when attempted |
| Saved PR head or base changes | Separate restart for each | Each at or below 32 | Explicit cursor invalidation; stale PR held with no accepted run |

Every attempted queue publication remained `queue_schema_migration_refused`.
All repair, retry, merge and continuation-write flags remained false. The
independent reviewer passed all 33 focused tests in 0.563 seconds, with no
blocking findings, at script blob `40ca6d7244afdd40a0ae2ffed3051a6f2ead6679`
and test blob `865a4590fd14198393c5691410a5e50d48894e8d`.
The full credential-free local suite ran 2,244 tests in 77.411 seconds:
2,196 passed, 45 optional skips and the same three AF_UNIX environment
restrictions (two failures and one error). No tests were removed or hidden.
Fresh native CI at the implementation head remains required. At this first local
checkpoint the environment had no authenticated Git/gh push path, and the dry-run
refused before any branch write. The later publication-method authorization below
supersedes that transport hold without changing the acceptance or activation gates.

This proves bounded local per-repository continuation, including the held-prefix
counterexample. It does not prove live checkpoint persistence, estate-wide
repository scheduling, within-head run-page continuation, fairness under
unbounded inventory churn, full applicable-check coverage or consumer repair.

### Reconciled native receipts and owner routing

- [Maintenance recovery 48918487510](https://github.com/edithatogo/repository-standards/actions/runs/48918487510)
  is `workflow_run`, attempt 1, source `480ae17e735a124526befa7d1d50f72a0258e354`.
  All three jobs skipped with zero steps/artifacts. Public intake requires manual
  dispatch; the original jobs require a startup failure or qualifying upstream
  rerun. Same-source planner 48917812302 succeeded at attempt 1 two seconds
  earlier. The causal parent-ID link is inferred from timing/identity; REST did
  not return the triggering event payload. No setting or retry changed.
- [Public intake 48892588642](https://github.com/edithatogo/repository-standards/actions/runs/48892588642)
  contains **68 subjects**, 65 branches and three PRs, with 32 requests and
  56 deferred. The earlier 97-subject figure combines this with the separate
  29-subject fyi pilot. Its snapshot/history/applicable-check/repair flags are
  false and no continuation was stored. Native artifact 16578406866 and its
  digest were reverified; observer success remains distinct from repair.
- [Conflict qualification 48912594098](https://github.com/edithatogo/repository-standards/actions/runs/48912594098/job/150432927789)
  first failed `repeat_apply_rejected=false`, step 4, exit 2. Generic
  `transport_or_provider_refusal` did not establish the expected-OID assertion;
  cleanup passed and subsequent compensation/stale-base controls were not reached.
  The exact receipt was routed to its [existing #24 owner](https://github.com/edithatogo/repository-standards/issues/24#issuecomment-7644228597).
  No transaction code, workflow, permissions or retry was changed here.
- The current benign consumer test lead is [fyi-cli #541](https://github.com/edithatogo/fyi-cli/pull/541),
  head `bf862332e5ff1b5d681935374c6659e56c7575ba`, base
  `d5f881255886d9f4a49b25e1f3fe7256feb620e7`,
  [CI 48906902878 / Python Tests 150412057727](https://github.com/edithatogo/fyi-cli/actions/runs/48906902878/job/150412057727).
  The canonical-toolchain harness test catches Rust 1.100.1 versus canonical
  1.100.0. [Coordination was requested on the existing candidate](https://github.com/edithatogo/fyi-cli/pull/541#issuecomment-7644189177).
  Renovate ownership, the separate audit-pin failure and release-workflow scope
  remain held. No consumer code write, local reproduction or verified repair.
  Later native readback also confirms Renovate has enabled squash auto-merge:
  a successful correction could receive the whole PR, including its excluded
  release change. That receiving-side-effect hold was added to the same owner
  handoff; no setting was changed and no owner agreement has appeared.

### Follow-up publication and diagnostic-cache correction

The owner explicitly authorized the existing authenticated GitHub connection
for publishing #421 after the CLI authentication hold. Use the same branch,
an expected-current-head check and a non-force update. No additional credential,
merge, workflow activation or live checkpoint publication is authorized.

Additional independent review reproduced a cached-diagnostic attribution defect:
two head-specific provider observations claimed the same run/attempt at different
heads, and the second inherited a failed check validated only for the first head.
The new regression failed before the correction. Bind cached job detail to
run ID, attempt **and exact head SHA**; contradictory-head jobs now remain
`job_identity_mismatch` with no attributed failed checks. Request/detail quotas
and all authority flags remain unchanged. All 34 focused tests pass on the
corrected source, including the independent-process continuation controls.
Fresh native acceptance of the published implementation remains the next gate;
historical local or test-only hosted results do not qualify a changed SHA.

### Inventory churn and current base

The prior source at `68f2dadab98f0697fe503058a59128f8083d0d8b` completed
[native policy run 48933911963 / check 150502513473](https://github.com/edithatogo/repository-standards/actions/runs/48933911963/job/150502513473):
2,245 tests, 2,200 passes, 45 optional skips, zero failures/errors, Python 3.15.2.
All ten check rows passed. Its exact tested merge was
`7c3d09d9e6f2fa9de2eec3da708da3eca4e4f52c`, with base
`480ae17e735a124526befa7d1d50f72a0258e354` and tree
`e745446c3cdf6cae884cfe8d1eb32b691ae3a336`.

Main then advanced through independently owned #422 to
`5acf0b5363d5b2fab33b17ceb45272da1804f339`. Native branch/ref reads exposed
that drift even while the PR metadata still reported the historical base.
The only upstream changes are the two Rust workflow action pins, disjoint from
this candidate's four owned paths. Reconcile those already-received bytes into
the same review candidate; the old check receipt does not qualify the new base.
No protected-main update, PR receipt or workflow activation is authorized here.

Independent review reproduced another starvation case: changing only an
unrelated main head before each of six complete-inventory executions repeatedly
served the same prefix, reaching only 9 of 41 branches. With a changing PR base,
the analogous new regression reached only 8 of 41. Both regressions failed
before the correction.

A changed inventory generation now retains a scheduling position only when the
prior **exact typed subject** still exists in the complete current inventory.
The collector rechecks that cursor's live refs, rotates after its attempt
position, and retains `restart_inventory_changed`. The next proposal binds the
current inventory digest and current last actual attempt. A changed or absent
cursor still restarts; no old CI evidence is carried forward. Existing source,
policy, repository, timestamp, pagination, ref and writer guards remain intact.

All 36 focused tests passed locally. Independent process metrics:

| Fixture | Processes | Requests | Cumulative branch coverage |
| --- | ---: | --- | --- |
| Unrelated main-head changes | 5 | 30, 31, 31, 31, 31 | 9, 18, 27, 36, 41 of 41 |
| PR base changes with an unchanged branch cursor | 5 | 31, 31, 31, 31, 32 | 8, 17, 26, 35, 41 of 41 |

The old-base PR success was initially observed at its exact base; after drift,
fresh current refs yielded `no_exact_run_seen` with no accepted old-base runs.
Each credential-free process retained charged conflict items and refused
checkpoint publication with `queue_schema_migration_refused`. These are local
metadata/Git-object fixture calls, not public-estate coverage or live persistence.

Fresh ordinary native CI on the resulting exact head/current base remains a
separate source gate. Arbitrary churn of the cursor's own identity, live state
publication, estate scheduling, run-page continuation, full applicable-check
coverage and verified consumer repair remain unqualified. The existing #24
transaction owner and fyi-cli owner holds remain in place; no duplicate lane.


## 12 December — explicit continuation-publication qualification

Owner: the existing F03/#192 Repository Standards ChatGPT integrator. This is
one follow-up capability after received #421, based on current main
`ea335c0cead1a710bd6696f468538c7509ad277c`. The current ownership inspection
found no open or overlapping PR. Preserve the received F01, document-alignment
and Colab work. The existing #192 readiness block carries mutable source,
review, native-check and receiving receipts; older statements above are history.

### Operation and boundaries

`QueueStore.publish_continuation(observation, expected_head=...,
reader_revision=..., enabled=False)` is an explicit metadata operation on the
existing `automation/merge-conflicts-state` branch and sole `queue.json` leaf.
It has no workflow or CLI caller. Its explicit trusted-call opt-in and required
reader revision are preconditions, not live activation or operational authority.
The required compatible-reader rollback floor is received #420:
`d57861252f8256be16912dc27f4cf7c63f13203c`. Recording that revision in the commit
and receipt does not prove every deployed reader meets the floor.

The operation requires a successfully loaded existing queue and retains its
canonical state privately. It builds the candidate from that snapshot, preserving
all conflict items, charged attempts, fingerprints, prepared results and history.
The collector emits the exact input-continuation digest and last attempted typed
subject. Its pure validator binds the proposal to current collector/helper bytes,
complete inventory, the selected repository and actual attempt evidence. Other
repository rows are preserved, timestamps cannot regress, and changed progress
must match the continuation consumed by the collection. Old-policy rows cannot
be silently relabelled. Held attempts may advance scheduling; deferred or
unattempted subjects may not. No checkpoint carries CI acceptance.

Before object creation, the operation rechecks public/owned/enabled repository
metadata and the expected queue ref, including for an idempotent no-op. A changed
state creates a child of the loaded head, verifies its exact tree, parent and
reader-floor message, then uses the existing non-force ref publication. This is
the existing fast-forward fence plus preflight/readback, not a claim of a new
provider expected-old-OID transaction. The strict immutable reader verifies the
receiving state, followed by another exact ref read. Ambiguous publication or
readback clears cached state and requires a fresh load; mutations are not retried.

Ordinary `save()` keeps its promotion/replacement/downgrade refusal and schema-1
default creation. Its existing mutation path is shared without enabling the new
operation. No permissions, workflows, triggers, runtime flags, consumer writes,
models, releases or merge gates change. The #24 consumer transaction remains
separately owned and held.

### Local qualification and remaining gates

The new tests use a temporary bare Git repository with immutable Git objects,
real parent relationships and non-force ref behavior behind fixed queue API
endpoints. Separate credential-free Python 3.15.2 processes block networking,
load the queue, invoke the actual publication method and reload the published
ref. The driver does not hand-install candidate JSON between executions.

The stable-inventory case must reach all thirteen subjects across two independent
executions. Additional cases cover a fresh-process idempotent replay, stale PR
head/base invalidation, another child winning after preflight, provider refusal,
corrupt receiving bytes, malformed object identities, altered caller items,
unrelated repository preservation, stale input and time rejection, deferred
versus held cursor eligibility, private/oversized state and ordinary-writer
compatibility. These are offline metadata-publication proofs. They do not claim
hosted permissions, live queue persistence, estate-wide fairness, complete
within-head run pagination or autonomous consumer repair.

Independent review reproduced a receipt defect on the no-change path: malformed
or unexpected parent metadata could be returned without a mutation. A new
regression failed for invalid parent SHA, zero parents and multiple parents.
Receiving validation now requires one well-formed parent and a string commit
message on both changed and idempotent paths before returning a parent receipt.
Unknown receiving metadata still clears the cache and requires a fresh load.

Fresh native CI and independent implementation review must bind the published
candidate and current base. Live commissioning still requires active-reader and
rollback-floor admission plus its own hosted publication/resume receipt through
the existing schedule. Keep dispatch, merges and broader rollout off. Exact
source/test results and the next non-overlapping decision remain in
[#192](https://github.com/edithatogo/repository-standards/issues/192).

## 12 December — central hosted continuation commissioning

The owner subsequently instructed this existing chat to commission a fully
autonomous repair-and-receive system using Ponytail. Root remains the F03/#192
integrator and sole continuation writer; F04/F06/F07 and #24 retain their own
gates and owners. This commissioning instruction supersedes the earlier
operational no-activation/no-merge hold, while preserving public/enabled/owned/
nonarchived/nonfork scope, normal protections, benign correctness, and the
exclusions for new credentials/permissions/spend, private inputs, deployment and
release. No additional scheduler, coordinator or queue is introduced.

### Received source and actual remaining gap

#424's final head `8785586f2a8998a37a678267c49a2e422baf4e22` was received at
`fff559d1fcf68c81d6561954190c880077268b2e`; #425's final head
`0dadff47eac94d363e8071609cdc919ddb02809e` was received at
`c69192654a517bec998b00ef4c2b18753e1570c1`. Final policy runs
[48955285142](https://github.com/edithatogo/repository-standards/actions/runs/48955285142)
and [48956416109](https://github.com/edithatogo/repository-standards/actions/runs/48956416109)
each ran 2,319 tests with 2,267 passes, 52 explicit skips and no failures/errors
on Python 3.15.2. Main at this increment's start is
`1b455b4ec8ba66554a1269ae495a1efd17e7dd00`.

Source inspection found that the accepted continuation operation still had no
production caller. The existing estate workflow owns the queue and concurrency
group, so the coherent next increment is an explicit mode in that workflow.
The normal scheduled conflict operation and two-workflow startup retry lane are
unchanged. The new mode cannot run conflict preparation or completion-comment
publication, and cannot select a consumer repository, alternate queue or reader
floor. It accepts only a freshly observed expected queue head.

### Reader and rollback admission

The live queue at the 22:25 AEST read was schema 1, without a continuation:
head `bbf9aea34923eb3aff7b2376aa44b91b06296696`, tree
`2c6f1b6e5d295933f1a3314d16601db98b59b3a3`, regular `queue.json` blob
`b41cd173023c791e4583cab8a4afa79d760cfecf`, 1,065,085 bytes. It contained
1,406 public items, including 108 charged records and 103 prepared results.
These are history counts, not a current repair/coverage denominator.

The managed shared-state readers are the estate controller, the immutable
queue-load step in `conflict-controller-qualification.yml`, and the read-only
`local_reconcile.py` operator view. The deployed estate schedule
[48960314457](https://github.com/edithatogo/repository-standards/actions/runs/48960314457)
used `c69192654a517bec998b00ef4c2b18753e1570c1` and succeeded; qualification
[48955285127](https://github.com/edithatogo/repository-standards/actions/runs/48955285127)
used final #424 source and succeeded. Both contain the accepted schema-2 reader.
No active old managed queue caller was observed in the fresh active-run census;
the one old queued CodeQL job does not read this queue. Reusable consumer
observers never load the persistent central queue and need no bulk update.

The required floor remains `d57861252f8256be16912dc27f4cf7c63f13203c`.
The hosted wrapper verifies actual checkout SHA, clean trusted helper paths and
floor ancestry; it rechecks the live main ref before collection and publication.
Local installations cannot be remotely inventoried: operators must use the
accepted dual-schema revision or newer. Rollback means stopping this explicit
dispatch and pinning the last accepted compatible source. Never rewrite state
to schema 1, erase charged history or roll a state writer below the reader floor.

### Bounded execution and receipt

The mode requires central repository ID 1318044577, `workflow_dispatch`, main,
attempt 1 and the existing workflow identity. It loads the existing queue,
passes its continuation directly to the existing collector, and publishes only
a valid in-process attempted-subject proposal. The #434 version used anonymous
public CI reads and reserved the existing token for QueueStore operations.
The corrective increment below uses the existing authenticated transport for
allowlisted central public metadata reads as well. The job keeps exactly the
existing `contents: write` and `pull-requests: read` permission block. An
unavailable Actions read holds qualification before publication, without an
anonymous fallback or additional permission grant.

The publisher retains immutable conflict items, source/policy identity,
same-parent/non-force fencing and strict receiving readback. After a verified
successful publication it checks one idempotent replay, without recollecting or
blindly retrying an ambiguous write. A separate read-only Python process then
reloads the immutable receiving state, checks its parent, current ref and all
reported digests. Receipts bind source/run/attempt, exact starting/resulting
queue commits, item/continuation/state digests, collector and metadata request
counts, and explicit false repair/consumer-write/merge claims.

The controller's own queue branch remains in the branch inventory as
`held_metadata_ref` / `controller_state_branch`; it is not eligible for the
consumer-CI cursor because publication necessarily changes its head. Its
inventory change still invalidates inventory evidence. Stable surviving
consumer cursors rotate, while changed/absent exact head/base evidence remains
held. This prevents self-publication from repeatedly occupying the consumer
cursor; it does not prove estate-wide fairness under continuous unrelated churn.

Acceptance requires two different hosted workflow run IDs, each attempt 1 and
the same collector/helper bytes: the first publishes a child; the second loads
that exact state (or identifies an intervening accepted ordinary writer) and
advances from the previous attempted subject. Both require separate strict
readback and preserved history. Current local tests use temporary bare Git and
public fixtures; they are not live GitHub receipts. Exact validation, independent
review, native check and hosted execution results belong in the mutable #192
record rather than a parallel plan or receipt-only PR.

### Full-service commissioning remains separately gated

The current #24 owned-ref canary
[48955904509 / 150573916803](https://github.com/edithatogo/repository-standards/actions/runs/48955904509/job/150573916803)
still fails repeat-refusal classification; expected-OID rejection/compensation
must be qualified by its existing owner. The inspected Actions settings contain
no unattended cross-repository GitHub credential; the interactive connection
does not supply one to Actions. The current global branch updater also lacks
the complete public/nonarchived/nonfork eligibility filter, and managed apply
deliberately refuses execution. Model candidates remain unadmitted.

These are actual remaining implementation/access gates for consumer repair and
protected receiving. Metadata persistence, source reception, a draft candidate,
or a green observer must never be reported as an autonomous repair or a received
consumer fix. Preserve the existing fyi-cli #541 candidate and its independent
release/publishing and offline-runner holds; do not create a replacement merely
to manufacture receiving evidence.

## 12 December — hosted read diagnostics and existing transport

The existing F03/#192 owner received
[#434](https://github.com/edithatogo/repository-standards/pull/434), head
`46d38efaf6a79a365392cf9ee381a65d43255234`, through ordinary protections at
`5cf0c89215179981943733253319ba6287884b21`. Both share tree
`c61cd7684f3065fdcb743d70f7e89c5403d4ebd6`. The native
[policy job 150632694019](https://github.com/edithatogo/repository-standards/actions/runs/48974516747/job/150632694019)
ran 2,331 tests: 2,279 passes, 52 skips and no failures/errors on Python 3.15.2.
The actual PR checkout `0602f4b204ab20b56d4843f119e532501fc3d818` has the
expected base/head parents and identical tree. Receiving CodeQL
[48974912769](https://github.com/edithatogo/repository-standards/actions/runs/48974912769)
and ordinary estate writer
[48974913307](https://github.com/edithatogo/repository-standards/actions/runs/48974913307)
succeeded. Policy has no receiving-push trigger; do not invent a second policy
run. The separately owned #24 receiving qualification
[48974913289 / 150634183001](https://github.com/edithatogo/repository-standards/actions/runs/48974913289/job/150634183001)
failed its atomic-update/stale-refusal/compensation/cleanup step. Its observed
stage is retained without assuming that the older provider classification
explains this newer failure.

The first explicit central checkpoint execution was
[48975433396 / 150635700459](https://github.com/edithatogo/repository-standards/actions/runs/48975433396/job/150635700459),
`workflow_dispatch`, attempt 1, source `5cf0c89215179981943733253319ba6287884b21`,
22:41:23–22:41:41 AEST. The persistence step returned exit 2 with
`continuation_unavailable`, six recorded metadata requests, no publication and
`repair_verified=false`; separate readback was skipped. The collector counter
was assigned only after collection returned, so its missing value does not
establish zero public calls or identify the failed endpoint. The existing queue
remained schema 1 at `f3931ad8685c4a44d4a6d70e5a3c5fb5db67d577`, tree
`2db4c1e3fd729a9392a7b0f919f57b7190323baa`, blob
`6eca700dbfc974bdc2cfe1e95aa908f3cb8559b6`, 1,056,235 bytes, 1,394 retained
items and 112 charged records. This was a failed qualification, not a successful
checkpoint, a repair or evidence of a specific provider cause.

Independent reproduction showed that HTTP 403, a transport exception and a
local invalid-value exception produced indistinguishable old reports. The
corrective implementation routes only fixed central repository/branch/PR/ref/
run/job GET endpoints through the already bounded API transport and existing
token. It records the stage before each read, increments counters before
failure, retains only the first normalized category and numeric HTTP status,
and separates logical collection calls from actual transport attempts and queue
metadata calls. It never copies response text or exception payloads. HTTP 403
is `provider_refused`, because status alone cannot distinguish permission and
quota causes. Existing bounded transient GET retry behavior remains unchanged;
mutations are still attempted once and reconciled against provider state.

This manual commissioning mode now requires at least one successful native
Actions metadata read and no public-read failures before publishing. A collector
proposal containing a held read is insufficient for this read-capability gate.
Source drift, stale queue head, scope violation, unavailable access and malformed
input all retain a hold. The source/queue lease, immutable conflict history,
idempotent replay and fresh-process readback requirements are unchanged.
Independent review caught a malformed Actions response that the collector held
but the first adapter version counted as readable. The adapter now validates
the page envelope, total and unique positive item IDs before counting a native
Actions read. Synthetic regression checks cover that observed false-positive,
failure before the first successful read, later Actions refusal, no anonymous
fallback, sanitized diagnostics and actual attempt accounting. Valid capped
pages remain eligible for metadata persistence without claiming coverage.
These tests do not establish the original hosted cause or qualify
live access. A new first attempt must publish and pass independent readback
before a second execution can prove hosted continuation; no permission change
or blind rerun is authorized by an improved error report.
