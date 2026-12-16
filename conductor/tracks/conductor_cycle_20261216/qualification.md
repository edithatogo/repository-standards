# Qualification record — 16 December 2026

This record preserves source qualification, receiving-main verification and
the outstanding operational gates for the Conductor execution cycle. The
historical pre-reception observations below retain their original candidate
identities. The final reception and fresh runtime attempt are reconciled in
the [receiving checkpoint](#receiving-reconciliation-and-fresh-runtime-attempt).

Delivery PR: [#505](https://github.com/edithatogo/repository-standards/pull/505).
The source qualification below is bound to candidate
`a13ea1f5d4a0e11bc8d875fe4f93cda897e3d111`; subsequent evidence-only edits retain
the same implementation and tests. Final candidate and receiving identities
are recorded below.

## Implemented and reviewed

The delivered source includes deterministic phase/track selection, existing
work-package context and ownership resolution, native checks, fresh review,
same-branch repair, private durable limits, process cleanup, candidate handoff,
a reusable persistent-runner workflow, strict configuration and adoption docs.

An independent read-only agent reproduced two defects before correction:

1. A candidate-owned executable could replace the program used for review.
   Runtime entrypoints and symlink targets now resolve outside the candidate;
   file identities and streamed hashes are bound before and after invocation
   and retained across controller restarts. The original reproduction now stops
   before dispatch with `invalid_runtime_binding`.
2. A rejected provisional review could leave selected task markers complete.
   Recorded marker-write digests now permit safe restoration to `[!]`, including
   interrupted-review reconciliation. A changed plan is preserved. The original
   exhausted-budget reproduction now leaves Phase 1 blocked and Phase 2 pending.

The reviewer reran both original reproductions and 16 targeted regressions on
Python 3.15.2: all passed, with no remaining material finding in that re-review.

## Native verification

- Python: **3.15.2**, with the repository's hash-locked policy dependencies.
- Current focused components: **35 controller**, **27 runtime** and **8 workflow**
  tests passed. These use disposable Git repositories and harmless subprocesses;
  they are not model-inference evidence.
- The pinned Conductor installation and this track passed
  `scripts/conductor_runtime.py check --track conductor_cycle_20261216`.
- Static policy checks and compilation passed through `run_policy_gate.py`.
- The documented full unittest run exercised **2,592 tests**, with **67 skips**,
  **6 failures** and **1 error** in this executor. All seven unsuccessful tests
  were reproduced against unchanged main
  `a3c1b1e4dda6a6072a157729b3207c861e4be52a` in a separate checkout.

The failures are confined to `test_offline_dlp_socket_contract` (socket creation
is denied here), `test_offline_trusted_python`, and
`test_receipt_fuzz_environment` (the relocatable Python installation cannot find
its standard library when reached through those fixtures' temporary links).
No tests or protections were weakened. Hosted qualification must exercise those
paths on its supported runner. The full local log SHA-256 is
`bacd350298c7e9260ffcc8e5906d45b7876010df4cb80fe0f9064aa53fb42a40`;
the baseline comparison log SHA-256 is
`15892206869ab9962800efdcb824ccfda4523096a295ac2d0f21e213d7f9b1b9`.

The final canonical local gate exercised **2,618 tests** across **230 modules**.
All **70 new cycle tests** passed; the same seven baseline environment failures
remained, with 67 skips and no crashes or timeouts. Its JSON receipt SHA-256 is
`fba3ced09774e02e833beac2a27ca5591fbe7494891b077291b5fed8e7ca344a`.

## Hosted source qualification

On candidate `a13ea1f5d4a0e11bc8d875fe4f93cda897e3d111`, the
[full policy gate](https://github.com/edithatogo/repository-standards/actions/runs/49676349796/job/153013656876)
passed on Python 3.15.2: **230/230 modules, 2,618 tests, zero failures/errors,
67 skips, zero crashes/timeouts**. This includes the seven tests unavailable in
the local executor. The hosted run took 37.27 seconds including static checks.

The same source passed
[privacy and secrets](https://github.com/edithatogo/repository-standards/actions/runs/49676350181),
[Conductor installation/context](https://github.com/edithatogo/repository-standards/actions/runs/49676349761),
and [workflow security lint](https://github.com/edithatogo/repository-standards/actions/runs/49676349763).
These establish source qualification. Final PR checks and actual receiving-main
verification remain the receiving lane's authority, and do not establish model
or consumer-runner operation.

## Actual runtime attempt and open deployment gate

A real configured Codex invocation was attempted against a new synthetic
greeting repository with a protected four-case check and a later phase that
must remain pending. The configured runtime failed before inference:

```text
Error: failed to initialize in-process app-server client: Read-only file system (os error 30)
```

The controller returned `held`, retained the first attempt and private process
diagnostics, and did not produce a candidate. No model result, repair, accepted
review or consumer deployment is claimed. The actual-model pilot and persistent
consumer-runner/PR handoff tasks therefore remain open. Configuration and
authentication were not modified to bypass the environment restriction.

A later read-only binding check successfully hashed the installed 320,253,624-byte
Codex executable as
`b8c20a7af7f4608bd02dea61981fa42de10e49101ae19bfa9bff1ed6bc400ec0`.
That verifies the binding implementation, not inference availability.

No consumer is enrolled by this source change. The adoption workflow requires
an opted-in persistent runner, an isolated consumer branch, private state and
an appropriately configured agent runtime. Existing receiving and provider
requirements remain in force.

## Receiving reconciliation and fresh runtime attempt

On 16 December 2026 (Australia/Brisbane), the receiving lane was rechecked
against main `4ffa433445e516337dde35f7041d6352905baa36`. PR #505 was merged
at `18eea779f4bf0d7e300755ee9536c96faa7a14cf` on 16 December at 09:47 AEST
(15 December at 23:47 UTC). Its final candidate was
`e7bc941bedf61430457d8f0f139b829568f2bd52`.

The final candidate's
[policy gate](https://github.com/edithatogo/repository-standards/actions/runs/49676707944/job/153014915187)
passed **2,618 tests with zero failures/errors and 67 skips**. All applicable
final-candidate checks passed. All applicable checks attached to the receiving
commit also passed, including
[Conductor runtime/context](https://github.com/edithatogo/repository-standards/actions/runs/49677205870),
CodeQL, privacy and starter-profile checks. Event-dependent estate publication
jobs were skipped; they are not deployment evidence. The six cycle implementation
and test files were unchanged between that receiving commit and the observed
main. Phase 4 and its metadata now reflect this verified source reception.

A fresh synthetic pilot then used the current-main controller, the pinned
Conductor implement/review protocols and the installed Codex
`0.172.0-alpha.2` executable. Its isolated candidate began at
`90cb5579f72e2c07cdbd90edc32cbde8ae80ccc4`, with a protected four-case check
and a second phase that must remain pending. The actual subprocess again
failed before inference with the read-only filesystem initialization error
quoted above. The process exited with code 1; its 94-byte log has SHA-256
`8b1cfa9d9bc69140f7cdb1f12333e44c1fcd137533bab35bef86c476ab55cc9c`.

The controller returned `held` with `reason: execution_failed`, retained one
attempt and zero repair rounds, left Git HEAD unchanged, marked the selected
phase tasks `[!]`, and preserved the next phase as pending. This is actual
failure-retention evidence. It does not qualify implementation, review,
repair or consumer handoff through a model. Private invocation state and logs
remain outside committed source. No credentials or runtime configuration were
changed to bypass the restriction. No Desktop Commander device was connected
when an existing alternative execution surface was checked.

The track therefore remains `in_progress`. Phase 5 requires an available,
appropriately configured runtime on an opted-in persistent consumer runner,
followed by actual restart and consumer-PR handoff verification. Source
reception does not complete those tasks or enroll any additional repository.
