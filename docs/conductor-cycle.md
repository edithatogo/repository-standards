# Conductor implementation, review and repair

The cycle implements one selected phase or whole track, runs declared checks,
obtains a fresh read-only review and returns findings to the same writer. It
produces a reviewed local candidate for the existing PR lane. The
[delivery track](../conductor/tracks/conductor_cycle_20261216/index.md) records
source, hosted reception and actual model/consumer qualification separately.

## Hosted issue adapter (not commissioned)

The central estate workflow's isolated agent job is separate from publication
and closure. Its `f03-hosted` command is a selector, not a binary or fallback
to Codex. It requires a bound issue, at most one repair and 3,000 seconds.
`scripts/conductor_hosted.py` runs a new pinned offline Linux container for
each implement, check and review invocation. Three distinct reviewed images
must already be present. No repository code or command runs on the host.
The CPU and review images' fixed `/opt/f03/worker` entry point reads bounded
JSON on stdin and returns one native result plus exact regular-file text
replacements (none for review). The check image consumes files and the
reviewed argv, signalling the native outcome by exit code. No worker receives
a token, host mount, Git database or state path. Unsupported sources hold.

Run `python scripts/maintenance_benchmark.py` for synthetic coding-role
preflight and the deterministic comparator. Missing rights, locks, artifact,
resource, independently verified containment or benchmark evidence holds
inference. Fixture workers test the controller, not the model. Promotion
requires an independent review of paired repairs and refusals; no candidate,
including a shadow reviewer, is admitted by a registry entry or this command.

The estate workflow's manual `maintenance_benchmark` mode is a separate
read-only job. With the shipped null `benchmark_sha256` it reports holds
and stops before pulling an image. A reviewed, expiring public synthetic
qualification packet (`F03_BENCHMARK`, canonical SHA-256 pinned in central
rollout policy) must independently permit staging and inference. It binds
the expected role, artifact and receipt hashes, resource measurements and
the exact public GHCR image. See the [simulated packet](../tests/test_maintenance_benchmark.py).
Each fresh sandbox gets only `role: benchmark` and one `input` (path, text,
task); it returns JSON with one `replacement` (text or null for refusal).
Neither prompts nor model responses are uploaded. Only an independently
reviewed score for that same coding image and packet can enter a commission.

## Scope and execution

Use phase execution by default, with related phases and repairs on the same
[work-package](work-package-standard.md) branch. One invocation handles one
unit. The caller supplies an isolated checkout on that package's candidate
branch; the controller never discards unrelated work. It reuses the existing
manifest, dependency graph, context and ownership resolver. Reconcile existing
remote PR ownership before dispatch: the local lock is not a distributed lease.

With `unit: "phase"`, a null `phase` selects the first incomplete phase; an
explicit phase uses its exact heading. Whole-track mode selects outstanding
tasks together. Blocked dependencies and ambiguous headings do not authorize
different work. Standalone invocations may advance through the same authorized
package, retaining previous unit history and repair limits. The
[native issue handoff](issue-lifecycle.md#native-conductor-handoff) instead fixes
one selected unit to an immutable issue claim and its shared dispatch budget.
Repeating that handoff cannot advance to another phase.

1. Bind actual Git state, configuration, context, scope and ownership; acquire
   the repository's local execution lock and persist the attempt before dispatch.
2. Invoke the configured implementation skill. Inspect actual edits against the
   declared paths and protected context, then execute the native checks.
3. The controller provisionally updates selected task markers and commits the
   local candidate. Checks on that candidate must pass before final review.
4. Start a fresh read-only review of the exact base and candidate. Validate the
   response and source binding, and verify source remains unchanged.
5. Return failed checks or material findings to the writer. Verify and review
   repairs again. Exhausted limits, stale output, scope violations, interruptions
   and repeated nonprogress retain a held checkpoint.

Agents cannot commit, push, merge, archive tracks or edit their acceptance
contract. The controller owns plan markers. Specification, workflow, config,
metadata, graph, skills and declared protected context stay fixed for an attempt.
Rejected or interrupted provisional completion is restored to a visible held
marker when the plan still matches the controller's recorded content. A changed
plan is preserved for reconciliation. Held work cannot silently advance a phase.
The runtime's `RESULT_SCHEMA` defines role, source identity, disposition, findings
and evidence. A valid response shape is not proof of its claims. Observed checks
and source comparisons remain independent. Medium and higher findings require
resolution; low-severity observations remain in the review evidence.

### Candidate files and verification

Prepare the isolated candidate without ignored or untracked input files. Keep
virtual environments, dependency caches and generated build output outside that
checkout. A clean `git status` alone is insufficient: a native test can depend on
an ignored helper that will never reach the PR. Newly implemented files must be
visible to Git and inside the selected package's owned paths.

Implementation may change its declared source files, while Git controls and
existing submodule contents remain fixed. Native checks and review are read-only
over the complete candidate, including ignored files. Direct their temporary
outputs elsewhere and disable in-tree bytecode or cache writes. Candidate
integrity is inspected immediately after each invocation, before subsequent
controller Git operations. Detected mutation retains a held attempt and prevents
`candidate_ready`; it does not silently clean or discard the unexpected files.

Admission and each controller checkpoint compare actual file contents with the
committed Git blobs independently of the index's cached file metadata. Existing
provisioned file modes are retained; introduced file modes must be `0644` or
`0755`, which the regular/executable Git modes can represent. The verifier bounds
each snapshot to 100,000 entries and 128 MiB of source and mutable-control bytes.
Immutable Git object files are checked through their filesystem identities;
ordinary index cache refreshes are allowed when logical entries remain unchanged.
Unreadable, incomplete or oversized snapshots hold execution.

These checks establish source consistency within the qualified runner. Host
isolation remains required. The [issue lifecycle](issue-lifecycle.md) uses a
dedicated native handoff to bind its claim, exact source scope, attempt budget
and acceptance criteria before dispatch. A cycle with that binding requires its
issue guard on every implementation or repair; standalone execution cannot
discard the binding. Native candidate evidence is verified before returning to
the existing receiving path.

## Configuration and commands

Use a reviewed tooling revision with qualified Python 3.15.1. Initialize its
pinned Conductor submodule for official-protocol mode:

```sh
git -C /path/to/repository-standards submodule update --init .repo-tools/conductor
```

Adapt the [disabled example](../examples/conductor-cycle/config.json) to the
consumer's actual track, work package, branch and native commands. The
[schema](../schemas/conductor-cycle-config-v1.schema.json) documents its fields.
Commands are explicit argument arrays; no shell interpolation is performed.
Commands and executable paths are trusted operator choices, not sandboxed data.

```sh
python3.15 /path/to/repository-standards/scripts/conductor_cycle.py plan \
  --root /path/to/isolated-consumer --config conductor/cycle.json

python3.15 /path/to/repository-standards/scripts/conductor_cycle.py run \
  --root /path/to/isolated-consumer --config conductor/cycle.json \
  --state-dir /private/conductor-state/package --execute

python3.15 /path/to/repository-standards/scripts/conductor_cycle.py status \
  --root /path/to/isolated-consumer --config conductor/cycle.json \
  --state-dir /private/conductor-state/package
```

Preview does not invoke a model. Actual execution requires `enabled: true` and
`--execute`, an available configured runtime and the consumer's existing scope
authorization. No repeated confirmation is needed for ordinary authorized steps.
These selectors do not establish provider admission or remote writer authority.

| Skill mode | Source |
| --- | --- |
| `pinned_conductor` | Tooling checkout's validated immutable official implement/review protocols, with commit and digest recorded. |
| `repository` | Explicit consumer-relative `conductor-implement` and `conductor-review` SKILL.md paths, with identity and digest checked. |

The adapter supplies selected scope, controller ownership and read-only review
around the upstream instructions, preserving the vendor submodule. Missing,
modified or wrongly named sources fail. Repair uses the implementation skill.
Each review is a fresh, read-only Codex session. Implementation and repair
use the workspace-write sandbox. All three select the CLI's built-in
`ollama` provider directly. The adapter excludes endpoint overrides from the
parent environment and avoids the [automatic model download](https://github.com/openai/codex/blob/main/codex-rs/ollama/src/lib.rs)
in the `--oss` bootstrapper. There is no retry against the account provider.
Use an isolated runner with outbound traffic denied, an already qualified
local model and a local-only service on loopback. Keep cloud-backed model
aliases, remote tools and account credentials out of that environment.
The provider is part of the saved runtime identity. Reconcile older attempts
before starting fresh. The independent `f03-hosted` path remains offline.

Use an already qualified Codex runtime.
Its executable must resolve outside the candidate checkout. The adapter records
and verifies its resolved identity across implementation, repair and review, so
the implementation cannot replace the program that reviews its changes.

## Persistent runner boundary

Use a dedicated trusted POSIX runner. Agents and checks receive a limited
environment without caller GitHub/cloud write tokens or API-key variables.
Saved CLI authentication, hooks and external tool configuration remain
operator-owned. The CLI filesystem sandbox does not restrict arbitrary MCP
servers or credentials in a shared home directory. Qualify that configuration;
do not attach an account-wide writer to agents. Consumer tests execute on this
same isolated host. This is not a hostile multi-tenant execution sandbox.

The adapter bounds output and elapsed time and cleans its owned process group
on timeout, cancellation and completion. Prompts, results and check/process logs
stay in private durable state outside source. Do not publish this directory in
the public standards repository or through generic artifact-upload steps.

Reuse the same state, package and branch on restart. Attempt counts and interrupted
dispatches survive; held work is not silently replayed. Inspect the recorded
reason and candidate, reconcile actual process/branch state and use a reconciled
scope for any changed contract. Deleting state or moving it to reset limits is
not supported.

## Reusable GitHub entry point

The [shared workflow](../.github/workflows/reusable-conductor-cycle.yml) accepts
trusted default-branch manual or scheduled callers. Its hosted job can report
commissioning readiness without a private runner. Actual controller planning,
execution and status inspection require a dedicated runner labelled
`self-hosted`, `linux`, `conductor-cycle`. The
[central manual caller](../.github/workflows/conductor-cycle.yml) is available as
**Conductor execution cycle** and defaults to `plan`. Its local workflow call
and `standards-ref` assertion use the same event commit. Only the default branch
is accepted. It does not enroll a consumer or add a schedule. The
[caller example](../examples/conductor-cycle/caller.yml) is manual only. Replace
its workflow pin and `standards-ref` assertion with the same reviewed received
commit before adoption.

Before either checkout, an inline guard checks the caller event, default branch
and non-fork status, then verifies the canonical reusable workflow repository,
file path, ref and immutable commit using GitHub's
[`job.workflow_*` identity](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#job-context).
Both checkouts and the runtime's expected tooling commit use `job.workflow_sha`.
The supplied `standards-ref` must equal that commit; it cannot select different
executable source. These fields identify the reusable definition even when
`github.*` identifies another calling repository. They are available on
GitHub.com, not GitHub Enterprise Server. Missing identity fails closed without
a fallback to the input or a moving branch.

The authoritative `job.workflow_ref` must name the canonical reusable path at
the full `job.workflow_sha`. Branch and tag selectors, abbreviated commits,
bare paths and missing refs are rejected even when the resolved commit matches
`standards-ref`. The central local call has one exception: the canonical
reusable path at `refs/heads/main` is accepted only when `github.repository` is
`edithatogo/repository-standards`, `github.ref` is `refs/heads/main`, and
`github.sha` equals `job.workflow_sha`. This exception cannot authorize a
calling consumer's mutable selector.

This binding establishes which workflow revision defines the job. It does not
prove that the revision was reviewed or received into main: consumer adoption
still requires the reviewed received pin and the existing receiving gates.
The inline guard emits a fixed failure reason before any repository script
runs; it does not claim runner, model or receiving qualification.

| Repository variable | Public commissioning declaration |
| --- | --- |
| `CONDUCTOR_CYCLE_ENABLED` | Set `true` after configuring the selected runner and consumer. |
| `CONDUCTOR_CHECKOUT_ROOT` | Nonempty declaration that the persistent consumer checkout is configured; `configured` is sufficient. |
| `CONDUCTOR_STATE_ROOT` | Nonempty declaration that private durable state is configured; `configured` is sufficient. |

The hosted job receives only presence booleans for the two path declarations.
Their repository-variable values are not execution selectors and are not
transmitted to the native job. This replaces the earlier direct path-variable
binding. Set the actual `CONDUCTOR_CHECKOUT_ROOT` and `CONDUCTOR_STATE_ROOT` in
the dedicated runner service's inherited environment: an absolute persistent
consumer checkout and an absolute existing private state directory, respectively.
Do not bind those values in workflow/job/step `env`, action inputs or run scripts;
the [Actions script handler](https://github.com/actions/runner/blob/main/src/Runner.Worker/Handlers/ScriptHandler.cs)
prints declared values before the wrapper can run. The
[workflow `env` context](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#env-context)
excludes variables inherited by the runner process. No new GitHub secret is
required. The service configuration is authoritative for selecting the actual
checkout and state directory and must be qualified for the intended consumer.

Repository/package identity alone cannot distinguish two candidate checkouts of
the same repository. The controller therefore retains its existing branch,
source, contract, state-location and execution-binding verification. Changing a
service path does not authorize a different candidate or reset existing limits.
The `config-path` dispatch input is a public relative selector inside that
service-selected checkout; put no private information in this input.

An explicit dispatch first validates the caller and public inputs on a hosted
runner using Python 3.15.1. A non-default-branch or unsupported event has already
been rejected by the inline guard before checkout. Invalid modes, tooling
assertions, configuration selectors and malformed declaration booleans still
fail; selecting `plan` does not bypass those checks.

For `plan`, the hosted job produces a **commissioning report**, including every
missing declaration and the private prerequisites it cannot verify. The status
`commissioning_report_completed` means that this report was produced. It does
not mean that the controller selected a work unit or that a model ran. Its JSON
and job summary explicitly report `controller_plan_executed: false`,
`model_executed: false` and `execution_readiness: unverified`. A missing opt-in
or path declaration makes `settings_ready` false and leaves the private job
skipped. This makes the default manual request useful before commissioning.

| Request | Public declarations | Hosted result | Private job |
| --- | --- | --- | --- |
| `plan` | One or more missing | Commissioning report completed; all declaration blockers listed | Skipped |
| `plan` | All three present and enabled | Commissioning report completed; operational requirements remain unverified | Existing controller `plan` requested |
| `run` or `status` | One or more missing | Failed with a fixed preflight reason | Skipped |
| `run` or `status` | All three present and enabled | `settings_checked` | Existing controller `run` or `status` requested |

`settings_ready` means only that opt-in and the two path declarations passed.
The workflow requires that output, a successful hosted job and the existing
opt-in/caller conditions before selecting a private runner. Neither this output
nor `settings_checked` establishes that the runner exists, is online, uses the
qualified Python, can access its private paths, has an enrolled candidate and
configuration, or can execute the model. Receiving acceptance is also
unverified by this report. A configured but unavailable runner can still leave
the subsequent job queued. Inspect runner availability before commissioning it.

The hosted report does not read or synthesize a consumer configuration,
work-package manifest, candidate branch or private state. `config-path` retains
its meaning inside the service-selected consumer checkout; it does not select
a file in the public tooling checkout. Real controller planning still requires
the enrolled isolated candidate and matching work-package identity. Configure
and qualify those existing prerequisites before setting the public declarations
and opt-in; report completion does not perform that commissioning.

The wrapper then validates repository, event, default branch, tooling commit,
cleanliness and the actual persistent paths on the dedicated runner. Its state
namespace follows repository/package identity, so config
renames and job restarts preserve the budget. It supports a maximum 3,000-second
unit within the 55-minute job limit. Permissions remain read-only; no checkout
credentials, model secrets or PR writer token are passed to the controller.

Both preflight stages retain a fixed status and reason in the job summary and
step outputs (`preflight_status`, `preflight_reason`). The hosted job also emits
`settings_ready` for private job admission. The settings-only CLI prints a JSON
record. Public preflight records contain no configuration values,
private paths or model output. `runner_checked` records the wrapper boundary;
the controller's separate result and private durable state establish whether a
unit actually ran, was held or produced a candidate. Preflight success does not
assert model execution, consumer runner qualification or receiving acceptance.

| Preflight reason | Required correction |
| --- | --- |
| `untrusted_caller` | Use a manual or scheduled default-branch call from a non-fork repository. |
| `unqualified_workflow_identity` | Use the canonical reusable workflow on GitHub.com with its complete authoritative job identity. |
| `standards_ref_mismatch` | Make the caller's assertion match its reviewed immutable reusable-workflow pin. |
| `unqualified_workflow_ref` | Use the canonical reusable path at its full commit SHA; only the bound central local main call may use the documented branch ref. |
| `cycle_not_enabled` | Finish runner and consumer commissioning before setting `CONDUCTOR_CYCLE_ENABLED=true`. |
| `missing_checkout_declaration` / `missing_state_declaration` | Set the corresponding nonempty public repository declaration after provisioning its service path. |
| `missing_checkout_root` / `missing_state_root` | Set the actual persistent path in the dedicated runner service's inherited environment. |
| `persistent_directory_unavailable` | Provision the declared existing path on that runner. |
| `qualified_python_required` | Install the qualified Python 3.15.1 on the dedicated runner. |
| `unqualified_tooling_source` | Use the reviewed immutable tooling commit and an unchanged checkout. |

The consumer checkout is separately provisioned and persistent. It is not
replaced with a fresh default-branch checkout on each run. The receiving process
owns remote synchronization. An absent opt-in blocks private controller planning,
execution and status inspection while allowing the hosted commissioning report.
Configuration, fixture success and an actual model/runner execution
are separate evidence.

## PR handoff and completion

Run `status` against the same consumer checkout, configuration and private state
immediately before handing the candidate to the PR lane. A saved successful
receipt is execution history. Current readiness also requires a valid state
binding, unchanged contract and protected context, the recorded branch and HEAD,
committed candidate files, and checks/review evidence bound to that candidate.
The `acceptance_binding` saved from successful review also records source
permissions, repository-local Git execution controls and logical index entries.
`status`, resumed standalone `run` and the native issue evidence reader verify
this binding before reusing an accepted candidate. A mode change such as
`0644` to `0600`, or a changed local hook or Git
setting, can invalidate the checked conditions while leaving Git HEAD unchanged.
Ordinary fetch/ref bookkeeping and index stat-cache refreshes are excluded from
the binding; the qualified-runner boundary still applies.
The inspection refuses readiness while a local controller holds the writer lock
or the observed candidate or state changes during verification.

`candidate_verified: true` identifies this fresh local inspection. The separate
`recorded_status` and `recorded_reason` fields preserve the execution result.
A stale candidate or mismatched valid ledger returns `held` with its reason and
original attempt and repair counts; malformed or unbound state fails preflight.
The CLI returns exit code 2 for a hold. Inspection is read-only: it does not
rerun checks or a model, restore plan markers, replay an interrupted attempt or
rewrite the saved state. Held and running histories remain available for
reconciliation without being promoted to ready.

Older successful records without an acceptance binding remain historical
evidence. They return `held` with `acceptance_binding_missing` when readiness is
requested. Inspection or resumption does not backfill a binding from the current
checkout, replay the work or reset the execution budget. Preserve those records
and their budgets for reconciliation before using the candidate for handoff.

`candidate_ready` means the local candidate passed its declared checks and
independent review. Its record identifies the reviewed commit and retains false
receiving-verification and merge-authority flags. The existing PR lane publishes
the branch, observes required hosted checks, receives the authorized head and
verifies the resulting main branch.

Track metadata, dependency completion and remote issue closure retain their
receiving owners. When no pending tasks remain, `awaiting_receiving` preserves
that distinction. Complete a track only after all its actual acceptance and
receiving conditions pass. Archival remains separate. Disable the caller to stop
new runs and preserve held state and candidate branches for inspection.
