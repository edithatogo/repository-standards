# Qualification record — 16 December 2026

This is the pre-reception source record for the Conductor execution cycle.
Hosted checks and receiving-main evidence belong to the delivery PR. Actual
model execution and deployment on a consumer runner remain separate gates.

Delivery PR: [#505](https://github.com/edithatogo/repository-standards/pull/505).
The source qualification below is bound to candidate
`a13ea1f5d4a0e11bc8d875fe4f93cda897e3d111`; subsequent evidence-only edits retain
the same implementation and tests. The PR's live checks govern final reception.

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
