# Conductor implementation, review and repair

The cycle implements one selected phase or whole track, runs declared checks,
obtains a fresh read-only review and returns findings to the same writer. It
produces a reviewed local candidate for the existing PR lane. The
[delivery track](../conductor/tracks/conductor_cycle_20261216/index.md) records
source, hosted reception and actual model/consumer qualification separately.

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

Use a reviewed tooling revision with qualified Python 3.15.2. Initialize its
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
Each review is a fresh Codex session. The adapter adds no model override, CLI
installation, paid service or credentials; use an already qualified runtime.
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
trusted default-branch manual or scheduled callers. It requires a dedicated
runner labelled `self-hosted`, `linux`, `conductor-cycle`. The
[caller example](../examples/conductor-cycle/caller.yml) is manual only. Replace
both tooling references with the same reviewed received commit before adoption.

| Repository variable | Meaning |
| --- | --- |
| `CONDUCTOR_CYCLE_ENABLED` | Set `true` after configuring the selected runner and consumer. |
| `CONDUCTOR_CHECKOUT_ROOT` | Absolute path of the persistent isolated consumer candidate checkout. |
| `CONDUCTOR_STATE_ROOT` | Absolute existing private directory, separate from consumer and tooling. |

The wrapper validates repository, event, default branch, tooling commit and
cleanliness. Its state namespace follows repository/package identity, so config
renames and job restarts preserve the budget. It supports a maximum 3,000-second
unit within the 55-minute job limit. Permissions remain read-only; no checkout
credentials, model secrets or PR writer token are passed to the controller.

The consumer checkout is separately provisioned and persistent. It is not
replaced with a fresh default-branch checkout on each run. The receiving process
owns remote synchronization. An absent opt-in skips execution. This source
change enrolls no consumer and adds no estate schedule. Configuration, fixture
success and an actual model/runner execution are separate evidence.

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
