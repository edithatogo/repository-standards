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

Scope: owned, non-archived public repositories. Private repositories remain
excluded. The central startup retry is unchanged. The new manual intake option
in the same workflow reads provider metadata from trusted main code. It does not
fetch consumer code, logs, artifacts or secrets; it does not rerun or write.
A failing step labelled as tests is a lead, not a reproduced root cause.

- Intake matches runs to branch name and current head, or to the native PR
  number, head, base and repository IDs. Forks and drafts are held. It keeps
  current run attempts separately by workflow and never treats absent or
  incomplete evidence as green. Pagination and diagnostic budgets are visible.
- Next use the existing public-estate discovery cursor to cover all owned public
  repositories and carry deferred pages across runs. Do not create another
  independent scheduler or writer. Live qualification of cross-repo read
  permissions and completeness precedes estate scheduling.
- The same existing F03 owner consumes a run/attempt receipt, rechecks current
  refs, reproduces the original test in an isolated credential-free environment
  and proposes the smallest ordinary correctness fix on a review branch.
  Do not change gate definitions, skip tests, execute a foreign fork, relax
  privacy/scientific gates or perform exploit development. An infrastructure
  failure, unreproducible result or unclear owner remains held.
- Verify the original failing check plus applicable required checks on the new
  exact head, then verify receiving checks before linking a completed repair.
  A scoped consumer pilot must prove this sequence before unattended rollout.
  The current intake does not itself generate a repair, make a CI pass or merge.
