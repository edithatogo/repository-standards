# Qualification record — 16 December 2026

This record preserves source qualification, receiving-main verification and
the outstanding operational gates for the Conductor execution cycle. The
historical pre-reception observations below retain their original candidate
identities. The final reception and fresh runtime attempt are reconciled in
the [receiving checkpoint](#receiving-reconciliation-and-fresh-runtime-attempt).

[Metadata](metadata.json) is the canonical current readiness record. The
[20 December commissioning checkpoint](#commissioning-reception-checkpoint-2026-12-20)
reconciles the later source deliveries and runtime contract. Earlier pending
statements retain the scope and date of their original observations.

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


## Candidate integrity follow-up

The owner's continuation on 16 December 2026 includes implementation, review
repairs, protected merges and pruning merged branches. Root is the integrator
and documentation writer; one contributor owns the controller and its tests;
independent reviewers remain read-only. The separately owned #446 Go dependency
qualification uses an isolated worktree. Work began at received main
`4ffa433445e516337dde35f7041d6352905baa36` and was reconciled with the
concurrent #507 documentation reception at
`1ece2293cc53ca1b649e20d2bfcc5a0c32b2f81f`, preserving its runtime hold.

### Findings and repairs

Disposable Git reproductions exposed four ways checks could pass without
qualifying the committed candidate: an ignored helper needed by a check, an
ignored-file write during read-only review, forged index stat-cache metadata
hiding changed bytes, and a permission-only change not representable by Git.

The controller now snapshots the complete candidate, including ignored and
untracked files, and inspects Git controls immediately after an operation,
even when that operation raises. Admission and checkpoint checks compare actual
file contents directly with committed Git blob identities; they do not trust
index stat caches. Newly introduced or changed regular file modes must be
0644 or 0755. Complete traversal failures and bounded-snapshot limits stop
execution. Git reads use optional-lock suppression. Ordinary status cache
refreshes, valid linked worktrees, pinned initialized submodules and new owned
parent directories remain supported. The example test command disables Python
bytecode so native verification stays read-only in the candidate.

The final controller SHA-256 is
`ea958078b8f10370467afaedd24894368c319f3d8fa2691330aaf6fe64293e48`;
its test module SHA-256 is
`d46f943773916895be1de7d12354d6792a369165898cf2413f89927293810dc8`.
Independent re-review reproduced the stat-cache and permission failures against
these source bytes, confirmed that they now hold, and exercised ordinary
checkouts, linked worktrees and initialized submodules with real Git status
reads. No material finding remained within this repair's scope.

### Local qualification

On Python 3.15.2 with hash-locked policy dependencies, all **54 controller
tests passed in 52.518 seconds**, including 19 new regression cases. The log
SHA-256 is `e486318ee8479621c5650268a2b234615d488312870613888a3897c9afb6b4cf`.

The documented complete unittest command exercised **2,754 tests in 383.015
seconds**, with 68 capability skips, two failures and two errors. One error
was an outdated assertion in the new incomplete-traversal regression: admission
now refuses the candidate before dispatch instead of recording a dispatched
attempt. The assertion was corrected without changing controller source; the
subsequent complete 54-test controller run above passed.

The remaining two failures and one error are all in the unchanged Unix-socket
module. An independent disposable checkout at the received base reproduced all
three: the executor refuses native socket creation before the injected bind or
chmod behavior can run. The full local log SHA-256 is
`740f68db438842eb3581d5e691a3cad1798e268a0c71a9125f3beb9b89f39901`;
the six-test baseline reproduction log SHA-256 is
`ee4a9f96a59caa2a586b649338b3486d5ac3dacb4c3dde2481cf782e3a9355b7`.
No production gate or test was weakened. Fresh hosted checks on the submitted
candidate must exercise these tests before merge; source reception remains
pending until native PR and receiving-main evidence exists.

This repair establishes candidate source consistency within a qualified
runner. It does not establish an operating-system sandbox, model admission,
consumer deployment, or automatic issue-to-phase claim and receipt binding.
The operational tasks in Phase 5 remain open.


### Candidate-integrity reception

[PR #509](https://github.com/edithatogo/repository-standards/pull/509) received
candidate `5430262600d5be3aa136b7486ec4585ca28c5233` at main
`6f9e1c4c858e3dda049955b778fbf10198134b77`. Both have tree
`d2708e90b0a12b1478a1136cbd7a185ab4966267`. All ten reported candidate
checks passed; Codex review completed against that exact head with no findings.
The [hosted policy gate](https://github.com/edithatogo/repository-standards/actions/runs/49734176726/job/153207148281)
passed all 236 modules and 2,754 tests, with zero failures/errors, 68 skips and
no crashes/timeouts. It includes the socket cases unavailable locally.

The final canonical local gate on the same source also exercised 2,754 tests;
only the three independently reproduced socket limitations remained. Its JSON
receipt SHA-256 is
`a778801f0ff5e846ab502b81edcde47ba89f6631935caf41930dfbdfe0924a8c`.
All seven receiving push workflows passed, including
[Conductor](https://github.com/edithatogo/repository-standards/actions/runs/49734625542),
[privacy](https://github.com/edithatogo/repository-standards/actions/runs/49734625511)
and [starter verification](https://github.com/edithatogo/repository-standards/actions/runs/49734625532).
[Receiving CodeQL](https://github.com/edithatogo/repository-standards/actions/runs/49734624058),
inventory and conflict reconciliation also passed. A fresh native branch
inventory confirmed automatic deletion of the merged candidate branch.

This checkpoint supersedes the preceding pre-reception observation and completes
the candidate-integrity source task. Phase 5 and automatic issue-to-phase
claim/receipt binding retain their actual operational acceptance requirements.

## Fresh status and handoff follow-up

The 16 December continuation starts from received main
`7a7eb98f4990025a811124fead870a51d6d165db`. Disposable Git reproductions
showed that `status` returned a saved `candidate_ready` result after an owned
file was changed, after a different HEAD was committed, and after the configured
repair limit changed. Inspection also found that the read path accepted an
existing state file without its common-Git-directory location binding.

Independent review then reproduced a further gap in the initial repair:
changing a checked file from mode `0644` to `0600` could invalidate the original
check while leaving Git HEAD and its clean-worktree report unchanged. Changes
to repository-local hooks or Git configuration also escaped a comparison
limited to the current inspection. A persisted acceptance binding lets `status`
compare source permissions and local execution controls with the conditions
under which the candidate was checked.

The per-unit `acceptance_binding` is derived from the successful review snapshot.
It binds complete source bytes, modes and directories, relevant repository-local
execution controls, and logical index entries and flags. Both status and resumed
execution compare it before reusing readiness. Ordinary Git fetch/ref bookkeeping,
object additions and index stat-cache refreshes are excluded. External host
configuration remains operator-owned.

This follow-up validates saved-state identity and the current candidate before
presenting local readiness for PR handoff. `candidate_verified` distinguishes
fresh local validation from `recorded_status` and `recorded_reason`, which
retain the historical execution result. Inspection checks the current branch,
HEAD, configuration, protected context, candidate source and recorded evidence;
it refuses readiness during an active local writer or an observed change.
Successful historical records lacking the acceptance binding hold with
`acceptance_binding_missing`. Inspection and resumption preserve their history
and budgets without synthesizing missing acceptance evidence or replaying work.

Inspection remains read-only: it does not dispatch a model, rerun native checks,
restore plan markers, change attempt budgets or rewrite the saved execution
record. Held and interrupted diagnostics remain available for reconciliation.
The regression controls, independent review, current-candidate hosted checks
and receiving-main verification are required before this source follow-up is
complete.

The actual configured-model startup failure and Phase 5 requirements remain
unchanged. Fresh local status does not verify a remote branch, authorize a merge,
complete a track or enroll a consumer.

### Local qualification of the status repair

The integrated controller source SHA-256 is
`d612bedb05ed0c7149fd398b2bb6141854bd21d4993d28d22b9ea60a00cc77ec`.
The focused suite passed 82 controller tests, including 28 new tests, in
48.972 seconds with no failures, errors or skips. The integrated canonical
`run_policy_gate.py --full --workers 4` invocation exercised 2,782 tests in
236 modules in 88.38 seconds. All 82 controller tests passed again; 233 modules
passed overall, with 68 skips and no crashes or timeouts.

The complete local invocation retains the same six failures and one error in
three unchanged modules documented above: socket creation and the executor's
relocated Python standard-library resolution. The seven test identities match
the preceding received-source run and its separate unchanged-source
reproduction exactly. These remain local failures, not successful qualification.
The full local log SHA-256 is
`92e9e36d50da2ba1bfcb6e4431e9952bdb9d6a980ef549598ebffcb455cd48d1`.
Conductor installation/context validation and `git diff --check` also passed.
Fresh hosted validation and actual reception remain required for this candidate.

Independent review approved the unchanged controller after ten separate
acceptance-boundary scenarios, including native failing checks for changed
permissions and Git configuration, initialized submodule controls, replacement
refs, linked worktrees and a real local fetch. Review also traced an initial
read-only test assertion failure to detached post-commit Git maintenance:
`maintenance.lock` cleanup raced the test's before-snapshot after the commit
returned. The disposable fixture now sets `maintenance.auto=false` before its
initial commits. Production behavior and the complete read-only assertion are
unchanged. Three fresh confirmation fixtures preserved all observed file bytes,
modes and modification times, with no maintenance dispatch in native Git
TRACE2. The confirmation log SHA-256 is
`04dd87a350b6ccaf1e10dc74a7740ca921d2d7276f7f84acb77ff56b7e8ff796`.

The final test source SHA-256 is
`2f2a3677a01b0702881d856b078fff08fde23fa6d909f63f541a6e59aedc4a9c`.
The integration was synchronized without path conflicts onto receiving main
`dd02619fe3b82c09d484e86b3dbf8d5f38c2e4e1` after the separate security PR #512.

After fixture isolation, the focused suite again passed all 82 tests in
106.977 seconds (log SHA-256
`f9cf664e180ef5eb325560acd8e19996d39d795900d785cf7c71b81cc995ff25`).
The complete gate was rerun on the synchronized candidate: 2,782 tests,
233/236 modules passed, the same six failures and one error, 68 skips, and no
crashes or timeouts in 85.25 seconds. All 82 controller tests passed in that
invocation. Its log SHA-256 is
`fb1996b58a073ce43767ce4c6f1694769e1f18e280110ff1fdd8640ee639af62`.

### Status and handoff reception

[PR #513](https://github.com/edithatogo/repository-standards/pull/513) received
candidate `b68453a71dffd3e091c710da65ec6d9884684b0f` at main
`f84d069a3b14e40185de6ca098737dbc982ad1b2` on 16 December 2026 at
17:46 AEST (07:46 UTC). Candidate and receiving commit have the identical tree
`62b92d044d06171ad1abcbc423543c6ffba673b4`; the controller and test hashes
recorded above are unchanged.

All ten candidate checks passed. The
[hosted full policy gate](https://github.com/edithatogo/repository-standards/actions/runs/49746130893/job/153246098353)
passed **236/236 modules and 2,782 tests**, with zero failures/errors, 68 skips
and no crashes/timeouts in 71.51 seconds. All 82 controller tests passed.
The [Codex review](https://github.com/edithatogo/repository-standards/pull/513#issuecomment-7763070103)
completed against the exact candidate head with no findings or unresolved
findings. These hosted results include the seven executor-sensitive tests
that failed locally; the local failures remain preserved above.

All 25 checks reported for the receiving commit completed: **22 succeeded and
three event-dependent maintenance observers were skipped**. The successful
checks include
[Conductor and skill updates](https://github.com/edithatogo/repository-standards/actions/runs/49746755313),
[CodeQL](https://github.com/edithatogo/repository-standards/actions/runs/49746753866),
[privacy](https://github.com/edithatogo/repository-standards/actions/runs/49746755345),
[starter verification](https://github.com/edithatogo/repository-standards/actions/runs/49746755272),
[workflow security lint](https://github.com/edithatogo/repository-standards/actions/runs/49746755248),
and [integration attestation](https://github.com/edithatogo/repository-standards/actions/runs/49746755349).
The skipped [maintenance observers](https://github.com/edithatogo/repository-standards/actions/runs/49746823472)
are not operational qualification. A fresh branch inventory confirmed deletion
of `fix/conductor-handoff-freshness-20261216`. The local candidate branch was
removed after verifying tree equality, receiving ancestry and a clean checkout.

This checkpoint supersedes the status repair's pre-reception observations and
completes its Phase 4 source tasks. The actual-model, persistent-consumer-runner
and estate-rollout fields remain false.

### Remaining runtime and external app gates

A configuration-only check of the installed Codex `0.172.0-alpha.2` used its
documented `app-server --print-startup-config` entry point with `--strict-config`
and fresh private log/database directories. It exited before starting an app
server or model because the existing user configuration contains the unknown
field `features.experimental_use_rmcp_client`. This strict diagnostic does not
establish the cause of the earlier runtime filesystem error or a working remedy.
No configuration, authentication, model provider or pilot attempt budget was
changed. The actual-model pilot was not retried; Phase 5 remains held.

The owner's instruction to remove Qodo was also investigated. No tracked Qodo,
Codium or pr-agent integration exists in the current repository, its templates
or the pinned Conductor installation. The Qodo Code Review GitHub App remains
installed, and its configuration page requires GitHub administrator
reauthentication before removal. Removal is therefore pending and is not
claimed by this source receipt. Qodana is a separate JetBrains integration.

### Commissioning diagnostics follow-up

The 16 December workflow-effectiveness audit found no active caller of the
reusable execution cycle. With no opt-in, its condition would skip the whole
job. The existing Conductor validation successes did not establish a configured
runner or an executed work package.
The owner's instruction to implement the audit recommendations authorizes this
follow-up in the existing cycle track. It does not close the actual-model,
persistent-runner or issue receiving gates.

The candidate based on `73b73f60736d8dc5966861c3bc1fe3ff29167d60` adds a manual
**Conductor execution cycle** caller, with `plan` as its default and the same
received commit for its workflow and tooling. A hosted settings check reports
missing opt-in or persistent paths before selecting a dedicated runner. The
runner wrapper reports fixed stage/reason codes without publishing private
configuration, paths or model output. It retains `os.execv` replacement for
cancellation and the existing controller's durable state and package budgets.
It adds no scheduler, writer credential, model override or enabled profile.

New behavioral regressions initially failed against the received source. The
17 workflow-boundary tests then passed under qualified Python 3.15.2, covering
disabled requests, absent settings, malformed private input, non-disclosure,
settings-only limitations and controller process replacement. The broader
Conductor suite passed all 172 tests in 87.650 seconds. The changed-file agent
preflight passed for all eight candidate files, including workflow hygiene,
pin integrity, Conductor coherence and source checks. Complete policy
qualification, independent review and hosted reception remain pending for this
candidate; this record does not pre-accept those gates.

A fresh configured Codex `0.172.0-alpha.2` probe at 13:02 UTC on 16 December used
the existing configuration and a read-only sandbox, requesting only `READY`
with no tools or file changes. It exited 1 after 7.343 seconds before inference:
`failed to initialize in-process app-server client: Read-only file system`.
The 1,000-byte diagnostic log has SHA-256
`37e3e25368eb03897ddfe61ed55d0d259df97eab408a1a0205b0520d382023f9`.
No configuration, authentication, provider, model selection or execution budget
was altered. This is a local runtime startup failure, not a GitHub runner test
or a completed agent task. Phase 5 and the issue execution/closure gates remain
open.

#### Independent review correction

Independent review of candidate `9f0db7f20298cf1073faab1ca6f84cd40be7427b`
identified that Actions prints declared step environment values before the
wrapper executes. Fixed Python diagnostics alone therefore did not prevent
absolute checkout/state paths appearing in the job log. The follow-up passes
only path-presence booleans to the hosted job and reads actual native paths
from the qualified runner service's inherited environment. Public repository
path variables now declare presence only; their values no longer select the
executed checkout. The service configuration is authoritative, the relative
dispatch selector is public, and the existing exact source, branch, contract
and private-state bindings remain in force. No secret or digest dependency was
introduced.

The hosted preflight also now explicitly rejects non-default-branch and
unsupported-event requests instead of skipping the whole job. Nineteen
workflow tests first reproduced seven failing regressions against the initial
candidate. After correction, those nineteen tests and four existing source,
branch, contract and state-location mismatch regressions passed: 23 tests in
3.303 seconds under qualified Python 3.15.2. Independent re-review and integrated
policy/hosted reception still determine acceptance of this follow-up.

#### Hosted code-scanning correction

At PR #548 head `0b91083ca8f3f32e10c3eb4622e290ab50c716bd`, the CodeQL
aggregate check identified
[alert 107](https://github.com/edithatogo/repository-standards/security/code-scanning/107)
and [alert 108](https://github.com/edithatogo/repository-standards/security/code-scanning/108)
for input-selected executable tooling in the reusable cycle. The preceding
40-character syntax check established immutability of the selector, not trust
in its selected source. Successful language analysis jobs did not constitute
security acceptance while the aggregate findings remained open.

The correction binds both checkouts and the runtime's expected tooling commit
to GitHub's authoritative `job.workflow_sha`. An inline guard, before either
checkout, requires the canonical repository and reusable file path from
`job.workflow_repository` and `job.workflow_file_path`, a full commit SHA and
exact equality of the caller's `standards-ref` assertion. It also rejects
unsupported events, non-default branches and forks before any repository code
executes. It uses isolated standard-library Python and fixed error reasons.
Private runner service paths, controller source/state bindings and read-only
permissions remain unchanged.

The [GitHub job-context contract](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#job-context)
identifies the reusable definition independently of the caller's `github.*`
context and explicitly documents this source-checkout pattern. These identity
fields are not available on GitHub Enterprise Server; missing identity fails
closed. Identity proves the selected workflow revision, not review or receipt
into main. Consumer pins and receiving acceptance retain their existing owners.

The new regressions first failed against the preceding guards. After the
correction all 25 workflow-boundary tests passed in 2.468 seconds under qualified
Python 3.15.2, including execution of both inline guards with benign source and
caller metadata. The tests verify mismatched or absent identity, wrong source
repository/path, invalid inputs and unsupported callers, alongside the existing
privacy, source/state and process-replacement controls. They do not execute a
model or establish live reusable-context availability. Independent read-only
review found no material issue and separately passed the same 25 tests in
2.561 seconds. The changed-file preflight passed all five categories in
13.5746 seconds, including workflow hygiene and Conductor coherence. A fresh
hosted CodeQL aggregate result and receiving acceptance remain pending.

#### Explicit reusable-ref contract

A follow-up review of the security comment on
[PR #548](https://github.com/edithatogo/repository-standards/pull/548) identified
a remaining contract gap at `0a44aa8f503d3d4a3bc8371cc9634ca80fa15927`.
Resolved source identity was bound correctly, but it did not require callers
to select the reusable workflow using the prescribed immutable ref.

The correction reads authoritative `job.workflow_ref` before either checkout.
It accepts only the canonical reusable path at the full `job.workflow_sha`,
with one explicit exception for the central local call. The canonical
`refs/heads/main` workflow ref is accepted only when the caller repository is
`edithatogo/repository-standards`, the caller ref is `refs/heads/main`, and
`github.sha` equals the reusable job's SHA. Missing refs, bare paths, incomplete
`@` selectors, other branches, tags and abbreviated or mismatched SHAs are
rejected. Checkouts and the runtime expected source still use
`job.workflow_sha`; no input chooses executable tooling.

Regression source covers pinned consumers with independent repository commits,
the accepted central local call, malformed and mutable workflow selectors,
and missing or mismatched caller identity for the central exception. The
executor was offline while this bounded correction was prepared through GitHub
Git-object tools. These new tests and a fresh local preflight have not been
executed; the earlier 25-test passes above apply to the preceding source only.
Independent source review, native test execution, the CodeQL aggregate,
live platform-context verification and receiving acceptance remain required.
No branch was updated by the source producer, and no operational qualification
flag or permission was changed.

## Runtime alignment and current commissioning — 17 December 2026

PR #550 moved the qualified policy interpreter to Python 3.15.3. The cycle
wrapper and reusable settings job still independently required 3.15.2. Running
the received wrapper on actual Python 3.15.3 with a valid synthetic settings-only
fixture reproduced `qualified_python_required` before runner or model access.
The repair reuses `prepare_ci_python.VERSION` and aligns the workflow and setup
guide. The same fixture then returns `settings_checked`; all 28 existing
workflow-boundary tests pass on 3.15.3, including rejection of 3.15.2 and
agreement between the workflow pin and the policy runtime. The focused suite
ran in 2.938 seconds. Full candidate CI and receiving verification remain with
the integrating work package.

The independent native [plan attempt 49901028333](https://github.com/edithatogo/repository-standards/actions/runs/49901028333/attempts/1)
at source `6464bcf72b2af6f1dd012899fea166ada92e4079` used 3.15.2 and reached
the settings boundary. It failed with `cycle_not_enabled`: the opt-in was
absent and both persistent-path declarations were false. Its execution job
was skipped. The interpreter repair does not resolve those commissioning
requirements or establish that a model executed.

A bounded read-only startup probe of the existing ChatGPT-authenticated Codex
0.172.0-alpha.2 also failed before any model event at 20:50:55 UTC on 16 December
(17 December Brisbane time), with read-only in-process app-server initialization
and zero stdout bytes. No authentication values or configuration were copied or
changed. The issue policy enables execution and closure, but its acceptance
manifest remains empty. Phase 5 retains its actual runtime, durable-state and
receiving gates.

## Commissioning reception checkpoint 2026-12-20

This checkpoint reconciles source already received through PRs #548 and #553
against main `cde1264b18dcac210b2325ede9e5531349e01285`. Current readiness
is recorded in [metadata](metadata.json); the preceding pre-reception statements
remain history for their identified candidates.

### Received commissioning source

[PR #548](https://github.com/edithatogo/repository-standards/pull/548) received
final candidate `be1de45db667335a77ebf2709a24e182f25bbb53` at
`ff63c0a7bf3df475db9d1b44baf63d7998852826`. The final candidate, tested merge
and receiving commit share tree `ba225b0b4ce5cf66220208f8b2e2cab2d5d4f0ca`.
All 27 final check records concluded: 18 succeeded and nine conditional checks
were skipped. The [native policy gate](https://github.com/edithatogo/repository-standards/actions/runs/49820704208)
passed all 255 modules and 3,181 tests, with zero failures/errors and 69 skips.
The [final Codex review](https://github.com/edithatogo/repository-standards/pull/548#issuecomment-7774502046)
reported no major issues at that candidate and no unresolved native review
threads remained. The [final CodeQL aggregate](https://github.com/edithatogo/repository-standards/runs/153505199350)
also succeeded after the reusable-source corrections. These receipts complete
the commissioning-diagnostics source task.

[PR #553](https://github.com/edithatogo/repository-standards/pull/553) received
combined candidate `e805903cd97d6fcdd89b0518e558a98f1a3539cb` at
`f5ddb9438ee5fcd2583fb256549cc3a477a1d3af`. Both share tree
`908f45ff04f02da5a6d028b9d9e7448c40ce5e2e`. All 21 final check records
concluded: 15 succeeded and six conditional checks were skipped. The
[native policy job](https://github.com/edithatogo/repository-standards/actions/runs/49908696715/job/153815568420)
passed all 260 modules and 3,284 tests, with zero failures/errors, 70 skips and
no crashes/timeouts. All ten receiving push workflows passed. The
[receiving Estate validation](https://github.com/edithatogo/repository-standards/actions/runs/49909428686/job/153818257027)
also passed 3,284 tests and five schema-acceptance cases.

Independent source and merge-resolution reviews preceded reception. The fresh
[Codex review of the receiving revision](https://github.com/edithatogo/repository-standards/pull/553#issuecomment-7786020385)
completed against `f5ddb943` at 07:31:29 AEST on 17 December, after the
07:29:08 AEST merge. It reported no findings. This records the actual sequence;
it does not establish a pre-merge final combined-head review.

### Preserved local qualification limitation

The [full local run recorded in PR #553](https://github.com/edithatogo/repository-standards/pull/553)
on earlier candidate
`7ea20149c99e2934bb45563428106233398285cc` used Python 3.15.3 and exercised
3,284 tests in 273.143 seconds: 70 skips, two failures and one error. The three
unsuccessful cases are the unchanged offline DLP Unix-socket tests; this
executor rejected socket creation with `PermissionError` before their intended
bind/chmod or round-trip behavior. That run did not pass, and its results do not
qualify different candidate bytes. The exact combined candidate's native hosted
gate and receiving validation above passed all six socket cases. No test or
production requirement was suppressed. The plan now distinguishes the recorded
local failure from independent review and successful native source acceptance.

### Native commissioning observation on 17 December

The [receiving public plan](https://github.com/edithatogo/repository-standards/actions/runs/49909825952/job/153819683428)
succeeded at `f5ddb9438ee5fcd2583fb256549cc3a477a1d3af` on Python 3.15.3.
It returned `commissioning_report_completed` with `settings_ready=false` and
all three declaration blockers: `cycle_not_enabled`,
`missing_checkout_declaration` and `missing_state_declaration`. The private job
was skipped. `controller_plan_executed`, `model_executed`,
`consumer_runner_verified` and `receiving_verified` were all false, while
`execution_readiness` remained `unverified`. Success verifies production of the
public commissioning report; it does not qualify execution on a consumer runner.

### Current runtime contract and operational gates

[PR #606](https://github.com/edithatogo/repository-standards/pull/606), received at
`3723466f0686592669a08f1d5f0df8f0b5e0cfa0`, changed the authoritative policy
interpreter to Python 3.15.1. At the current checkpoint, AGENTS.md,
`prepare_ci_python.VERSION` and the reusable workflow agree on that version.
The earlier 3.15.2 and 3.15.3 observations above retain their historical scope.
The track specification now links to the authoritative runtime contract to
avoid maintaining another patch-version declaration.

The fresh [public plan run 50593787503](https://github.com/edithatogo/repository-standards/actions/runs/50593787503)
completed successfully at the same `cde1264b18dcac210b2325ede9e5531349e01285`
main revision on 20 December. Its [configuration job](https://github.com/edithatogo/repository-standards/actions/runs/50593787503/job/156113230430)
ran on GitHub-hosted `ubuntu-24.04`, set up CPython 3.15.1, and emitted the
commissioning result at 16:59:25 AEST. All three declarations were false and
the same three blockers were reported. The result was
`commissioning_report_completed`, with `reason: execution_prerequisites_unverified`,
`settings_ready: false` and `execution_readiness: unverified`.

The private cycle job was skipped without a runner assignment.
`controller_plan_executed`, `model_executed`, `consumer_runner_verified` and
`receiving_verified` remained false. Consumer runner availability and Python,
persistent checkout, private durable state, configuration/work package, qualified
model runtime and receiving acceptance all remained unverified. This native
observation verifies the current public reporting path on the authoritative
runtime. No settings, providers, credentials or execution budgets were changed.

Actual model execution, persistent consumer resumption/PR handoff and estate
rollout remain unverified. The source receipts and public commissioning report
do not enable a caller or complete Phase 5. The separately owned GitHub-hosted
adapter remains in the F03 modular maintenance package.

### Qodo GitHub access removal 2026-12-20

Earlier on 20 December, opening Qodo's installation URL reached GitHub's Confirm
access screen before app details were available. That inspection left the
installed/removed state unknown pending administrator reauthentication. The
completed inspection below supersedes that checkpoint; the 16 December
installation observation above remains historical.

At 07:22:48 UTC (17:22:48 AEST) on 20 December, the signed-in GitHub account's
complete installed-app and authorized-GitHub-App inventories contained no Qodo,
Codium or pr-agent entry. The original installation URL returned 404. A fresh
inspection of the complete OAuth inventory also found no Qodo or Qodo.ai grant.

During this inspection, the operator explicitly confirmed revocation of Qodo's
OAuth grant and GitHub displayed: "Qodo has been revoked from your account."
For Qodo.ai, the revocation-confirmation dialog was opened, but the tab
disappeared before a successful confirmation click was observed. Reopening its
previous detail URL redirected to the OAuth inventory, and the subsequent
complete inventory inspection found neither authorization. Qodo.ai's absent
grant is therefore verified without attributing its successful revocation to
the operator. The GitHub App installation's uninstall actor and timing were
not observed.

The canonical [metadata](metadata.json) records `github_access_removed` with
`absence_verified`, scoped to this GitHub account at the observation time.
Qodana remains unchanged. The source, model-runtime, consumer and estate
qualification boundaries recorded above remain in force.

### Hosted qualification of the commissioning record

The commissioning and Qodo record candidate
`0bc19059d5119d785c453d2b729931d5b4efc65d`, tree
`b08c6200920242e91e929baebb1e88c43aa018a2`, passed the
[native policy job](https://github.com/edithatogo/repository-standards/actions/runs/50596575187/job/156121889674)
on CPython 3.15.1: **299/299 modules, 3,725 tests, zero failures/errors,
90 skips and zero crashes/timeouts**. Its separate
[policy-coverage job](https://github.com/edithatogo/repository-standards/actions/runs/50596575187/job/156127180007)
also passed. The native result qualifies that candidate's source. It does not
turn the recorded local executor failures into a passing local run.

The [managed CodeQL setup](https://github.com/edithatogo/repository-standards/actions/runs/50595381147)
completed after publication of this candidate. Required language analyses were
still absent for this head when checked on 20 December. One close/reopen cycle
preserved the reviewed commit and restarted ordinary PR checks without creating
a managed CodeQL run at that observation. This receipt-only follow-up continues
the existing PR, with fresh native checks and independent review required before
ordinary protected reception. Scanner settings and required checks remain
unchanged. Actual model execution, persistent consumer resumption/handoff and
estate acceptance remain unverified in the canonical metadata.
