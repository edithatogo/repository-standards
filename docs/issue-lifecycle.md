# Issue assessment, implementation and closure

The issue lifecycle is an F03 extension of the existing self-maintenance system.
It connects selected GitHub issues to the installed Conductor protocols, a
configured implementation worker, a separate reviewer, native checks and verified
closure. The [delivery record](../conductor/tracks/frontier_03_managed_remediation_20261113/issue-lifecycle-20261216.md)
owns source acceptance. [F03 issue #192](https://github.com/edithatogo/repository-standards/issues/192)
continues to own unattended operation.

## Current operating boundary

The owner authorized unattended execution and automatic issue closure on
16 December 2026. The committed [policy](../profiles/issue-lifecycle.json) enables
both capabilities for the existing repository scope. The persistent coordinator
below resumes one explicitly enrolled issue and closes it automatically only
after the existing native whole-issue verifier succeeds.

Deployment still requires a qualified runtime, private durable coordinator and
the existing receiving writer. The repository runner settings were checked on
16 December and contained no self-hosted runners; no Desktop Commander device
was connected. Those are deployment prerequisites, not a further owner-approval
requirement. A green fixture test does not establish actual model execution,
writer operation or estate deployment. Current readiness is recorded in
[IL06](../conductor/tracks/frontier_03_managed_remediation_20261113/issue-lifecycle-20261216.md#il06-unattended-activation).

The original native oracle and acceptance manifest remain restricted to
repository-standards. The separate hosted path below accepts only a reviewed
public consumer contract. No consumer is commissioned by these source changes.

The existing estate workflow retains its read-only `issue_observe` dispatch
mode and adds `issue_execute` for the enrolled persistent coordinator. Scheduled
continuation reuses the existing six-hour cadence and concurrency group. The
execution job grants issue write access only to the trusted coordinator; the
agent runtime does not inherit its GitHub token. Public summaries exclude issue
text, patches, private paths and durable state.

## Work states and outcomes

The owning integrator selects one execution path for a package. The patch
worker handles an exact-file issue change and leaves Conductor plan markers
unchanged. The native handoff binds one existing
[Conductor phase or track](conductor-cycle.md) to the same durable issue claim.
That cycle owns plan markers, local checkpoints, checks and fresh review; the
issue ledger authorizes and charges every implementation or repair dispatch.
Both paths retain the existing receiving owner.

The cycle is not a drop-in `implementation_argv` program. Use the dedicated
handoff commands below; they consume native cycle evidence without converting a
summary `candidate_ready` status into a patch-worker pass. The immutable work
item fixes the executor, so an existing claim cannot switch execution paths.

| Stage | Evidence and resulting behavior |
| --- | --- |
| Observe | Numeric repository/issue identities; all bounded comment pages; two identical observations. |
| Assess | Actual configured semantic worker or an explicitly supplied, unverified proposal. Actionable, already addressed, duplicate candidate, needs information, blocked and continuing tracker remain distinct. |
| Claim | Exact issue content, source commit, policy digest, track, package, owned paths and acceptance criteria in the private remediation ledger. |
| Implement | Consume a durable attempt before dispatch; use the selected qualified execution path and its bound Conductor instructions. |
| Validate and review | Constrain edits to the issue's exact source paths; run native checks; independently invoke review against the resulting candidate. A native cycle also owns its selected plan markers. |
| Repair | Retain bounded failure feedback and retry within the same claim. At most two implementation rounds across process restarts. |
| Receive | The existing qualified writer creates or reuses the package PR. Bind its head to the reviewed candidate tree and use normal merge protections. |
| Verify closure | Check all declared criteria, reviewed files, exact PR head, merge ancestry and required PR/receiving workflow jobs against current main. |
| Close | Persist intent, read again, issue one narrow PATCH, independently read back state, close reason and unchanged substantive content. |
| Reconcile | An uncertain response remains unresolved until fresh native evidence verifies closure. Never blindly retry or reopen. |

Issues with existing or overlapping open PRs are held for that candidate's
integrator. The lifecycle does not create a competing PR. Already-addressed and
duplicate assessments are proposals for reconciliation; neither closes an
issue. Umbrella and dependency-dashboard issues, explicit holds, partial scope
and unresolved operational criteria remain open.

## Qualified worker contract

Initialize the pinned Conductor submodule and run its audit:

```sh
git submodule update --init .repo-tools/conductor
python3.15 scripts/conductor_runtime.py check --track frontier_03_managed_remediation_20261113
```

The worker configuration is a trusted local JSON file with exactly these keys:

```json
{
  "implementation_argv": ["/absolute/path/to/qualified-implement-adapter"],
  "review_argv": ["/absolute/path/to/qualified-review-adapter"],
  "validation_commands": [["/absolute/path/to/python3.15", "-B", "-m", "unittest", "discover", "-s", "tests"]],
  "timeout_seconds": 300,
  "max_output_bytes": 262144
}
```

These paths are placeholders for externally installed and qualified adapters,
not programs shipped or admitted by this change. Each backend reads one JSON
request on stdin and returns one JSON object on stdout. Requests contain exact
response contracts and bind the stage, unique request ID, source commit and
work-item or assessment digest. Raw upstream Conductor prompts and hashes are
included with trusted bridge instructions. Issue text is explicitly untrusted
task data. Backend errors and test output are private diagnostics.

Assessment uses the implementation adapter with a distinct `assess` stage and
the pinned newTrack protocol as planning context. It returns a validated
proposal, selecting an existing audited track for actionable work. It does not
edit Conductor files. Implementation returns a unified patch; review returns
pass, fix or held with bounded findings. A passing review must contain no
unresolved findings. The controller does not infer model provenance from a
well-formed response.

Backend execution uses fixed argument arrays, bounded output/deadlines and a
sanitized environment without inherited provider or GitHub credentials. The
backend runs outside the candidate working directory and receives its explicit
path. Native validation runs inside the candidate. It must leave all checkout
files unchanged, including ignored and untracked files; direct build outputs
to an external temporary directory and disable bytecode/cache writes as needed.
This prevents a passing test from depending on files absent from the patch.

A temporary clone and sanitized environment are not an operating-system
sandbox. The qualified host must isolate backend access to the coordinator,
private ledger, other repositories, credentials and network. External adapter
identity and model admission are host responsibilities. Source tests exercise
real subprocesses with deterministic fixture workers, not live model inference.

## Private coordinator commands

Run from the trusted repository checkout using Python 3.15.3. Keep the ledger,
worker configuration, full issue snapshots and execution output outside the
public checkout in an owner-only directory. The ledger creates new databases
with mode 0600 and rejects symlink paths. Set `GH_TOKEN` only for the trusted
GitHub adapter; it is not inherited by semantic workers.

```sh
umask 077
python3.15 scripts/issue_lifecycle.py observe --issue 123 --include-context > /private/coordinator/issue.json
python3.15 scripts/issue_lifecycle.py assess-worker --issue 123 --worker-config /private/coordinator/worker.json > /private/coordinator/assessment.json
```

Replace 123 and all `/private/coordinator/` paths with the actual selected issue
and qualified host paths. The committed policy now permits semantic assessment,
but an actual qualified assessment adapter must still be configured. Enabling
the policy does not install a model or replace runtime qualification.

On an admitted host, supply the same policy to **every** assessment, claim,
run, bind, verification, close and reconciliation command. For example:

```sh
python3.15 scripts/issue_lifecycle.py assess-worker --issue 123 --policy /private/coordinator/admitted-policy.json --worker-config /private/coordinator/worker.json > /private/coordinator/assessment.json
python3.15 scripts/issue_lifecycle.py claim --policy /private/coordinator/admitted-policy.json --work-item /private/coordinator/work-item.json --database /private/coordinator/remediation.sqlite
```

Append `--policy /private/coordinator/admitted-policy.json` to the remaining
commands below as well. The policy digest is part of the immutable work item;
switching policies partway through a claim is rejected.

The unattended coordinator always uses the policy from its reviewed tooling
checkout. Prepare its enrolled item against those same policy bytes. An old
item prepared under the disabled policy must be reconciled and prepared under
the newly enabled policy; do not edit a saved digest or reset attempt history.

Extract the `work_item` object from the assessment into a private JSON file.
An integrator may instead provide `assess --proposal PATH --snapshot PATH`;
that result is labelled supplied/unverified and does not claim model execution.

```sh
python3.15 scripts/issue_lifecycle.py claim --work-item /private/coordinator/work-item.json --database /private/coordinator/remediation.sqlite
python3.15 scripts/issue_lifecycle.py run --issue 123 --worker-config /private/coordinator/worker.json --database /private/coordinator/remediation.sqlite > /private/coordinator/candidate.json
python3.15 scripts/issue_lifecycle.py status --issue 123 --database /private/coordinator/remediation.sqlite
```

The `run` command performs a bounded repair round automatically when validation
or review returns actionable feedback. A restarted command uses the retained
attempt count; it cannot replenish the two-round budget. An interrupted
in-flight dispatch remains held for reconciliation.

One issue claim excludes additive-remediation and recovery claims for that
repository in the same ledger. All coordinator processes must share this
authoritative file and upgraded ledger implementation. Separate database files,
older binaries, Actions artifacts and job-local databases cannot provide this
coordination. There is no timeout-based takeover of in-flight work.

After the existing writer creates the exact reviewed candidate PR:

```sh
python3.15 scripts/issue_lifecycle.py bind-pr --issue 123 --pr 456 --database /private/coordinator/remediation.sqlite
```

The writer must use a non-closing link such as `Refs #123` until receiving
acceptance is verified. GitHub closing keywords act at default-branch merge,
before this lifecycle's receiving checks.

## Native Conductor handoff

Use this path when the assessed issue maps to one existing Conductor phase or
whole track. Prepare a clean isolated candidate on the package's declared
branch, with a reviewed cycle configuration and its work-package manifest.
The configuration's ordinary source paths must fit the issue's exact-file
allowlist. Directory prefixes are not accepted. The sole extra path is the
selected track plan, whose marker changes remain controller-owned.

Preparation is deterministic and invokes no model. Starting with the assessed
version-1 work item, it returns a version-2 work item that fixes the selected
unit, configuration, source commit, branch, context, plan, pending task lines
and acceptance criteria. A configuration using `phase: null` is resolved at
preparation; the resulting issue claim cannot later select the next phase.

```sh
python3.15 /path/to/repository-standards/scripts/issue_lifecycle.py prepare-cycle \
  --root /path/to/isolated-candidate \
  --policy /private/coordinator/admitted-policy.json \
  --work-item /private/coordinator/work-item.json \
  --cycle-config conductor/cycle.json > /private/coordinator/prepared-cycle.json
```

Extract the returned `work_item` into `/private/coordinator/cycle-work-item.json`
and claim that prepared item. Do not claim the original patch item first.

```sh
python3.15 /path/to/repository-standards/scripts/issue_lifecycle.py claim \
  --root /path/to/isolated-candidate \
  --policy /private/coordinator/admitted-policy.json \
  --work-item /private/coordinator/cycle-work-item.json \
  --database /private/coordinator/remediation.sqlite

python3.15 /path/to/repository-standards/scripts/issue_lifecycle.py run-cycle \
  --root /path/to/isolated-candidate \
  --policy /private/coordinator/admitted-policy.json --issue 123 \
  --database /private/coordinator/remediation.sqlite \
  --cycle-state /private/coordinator/cycle-123 > /private/coordinator/candidate.json
```

The native cycle uses one private state directory for this bound unit. This
increment does not import unrelated or previously unbound cycle history. Its
issue ledger and state directory must remain durable and inaccessible to the
model worker under the qualified host's isolation. An existing cycle bound to
an issue refuses standalone execution without that binding and its issue
dispatch guard.

Before each implementation or repair, the guard checks the current issue,
claim and open-PR inventory, including the selected plan. It then obtains a
fresh ledger transition charging that dispatch. The issue's lifetime allowance
still permits at most two implementation rounds; a larger cycle repair limit
does not expand it. A charge followed by a crash or failed invocation remains
consumed. Restarting, retiring or replacing a claim cannot replenish it.

Successful handoff verifies the actual native state, final checks, fresh review,
candidate commit and full Git tree. It compares the plan against the exact
permitted selected checkbox changes and derives the patch from this issue's
claimed source. It also compares source permissions, relevant local Git controls
and logical index entries with the acceptance snapshot saved from the successful
review. Ordinary fetch/ref bookkeeping and index cache refreshes remain valid.
Private receipts retain the issue and cycle binding, check and review digests.
The issue then waits for the existing writer. For this path,
`bind-pr` requires both the reviewed commit and its tree; a newly created commit
with the same tree cannot substitute for the reviewed native head.

If a completed cycle's return was lost before the issue receipt was persisted,
reconcile its retained evidence without dispatching another worker:

```sh
python3.15 /path/to/repository-standards/scripts/issue_lifecycle.py reconcile-cycle \
  --root /path/to/isolated-candidate \
  --policy /private/coordinator/admitted-policy.json --issue 123 \
  --database /private/coordinator/remediation.sqlite \
  --cycle-state /private/coordinator/cycle-123
```

Incomplete or mismatched evidence remains held. Reconciliation may record an
already verified candidate in the local ledger; it cannot run the next phase,
refund an attempt or publish a PR. Continue with the existing `bind-pr`, native
receiving verification and whole-issue closure commands. Local plan markers do
not establish receiving or operational acceptance. The current source closure
oracle verifies declared regular `100644` files; executable or deleted declared
paths retain their own unsupported-evidence holds.

## Hosted public consumers (commissioning required)

The existing estate schedule can call three separate GitHub-hosted jobs.
An empty rollout, absent commissioning proof or missing private journal
grants no authority. Do not configure the same repository in a persistent
runner. See [cumulative maintenance](cumulative-maintenance.md).

* The agent requires a received declaration and target policy, an exact
  source-only checklist and audited Conductor package, unit, paths and checks.
  The journal charges each implementation attempt before execution. An
  incomplete result stays charged. The original job exports only validated
  Git data and proof, not a checkout or a relocated cycle ledger.
* The F03 writer reconstructs the reviewed commit and opens a protected
  repair PR referencing the issue without closing it. The verifier finds it
  by fenced writer receipt. It checks the numeric target, workflow IDs and
  blobs, branch, reviewed files, PR and receiving jobs and run attempts.
* After integration, the verifier binds this proof. The writer can then
  propose only a separate, create-only declaration at
  `.github/maintenance-acceptance/<numeric issue ID>.json`. Both PRs must
  integrate and pass their own checks. The declaration must match the exact
  whole-issue proof at the current tip; stale, partial or operational work
  cannot close. Neither model recommendations nor PR inputs are evidence.
* The issues-only job records intent, repeats verification, then requests
  `closed` with reason `completed` once. GitHub has no conditional issue PATCH.
  Re-read the issue and both source proofs. Unknown outcomes require read-only
  reconciliation; never retry the mutation or release a claim without proof.

## Persistent unattended coordinator

`scripts/issue_lifecycle_coordinator.py` resumes one prepared native issue from
the existing private ledger. It claims new enrolled work, runs the selected
cycle, reconciles interrupted returns, binds an existing exact-head PR, and
automatically verifies and closes accepted work. An uncertain close is read back
without repeating the write. A reservation is retired only after completion is
independently verified. Held or incomplete work retains its ownership and budget.

There is no new publisher or merge loop. Keep the package with its existing
receiving writer, and use a non-closing issue reference until receiving checks
pass. The existing protected auto-merge lane can receive eligible owner-authored
PRs. A candidate without a published PR remains `awaiting_pr`; an issue without
its current-main acceptance declaration remains held for that declaration.

Provision a dedicated runner labelled `self-hosted`, `linux`, `conductor-cycle`
with Python 3.15.3, the pinned Conductor installation, a qualified native agent
runtime, a persistent isolated candidate and private coordinator storage. Keep
the worker isolated from the coordinator ledger, credentials and other checkouts.
The runner's disposable Actions workspace and temporary directory are not
persistent state. Do not recover the ledger from uploaded Actions artifacts.

For Actions execution, the native cycle's `limits.max_seconds` must be at most
`3000`, leaving a five-minute margin within the 55-minute job. A larger budget
is rejected before claiming or dispatching new work. Retained completion and
closure evidence can still be reconciled without another execution.

Prepare one version-2 work item with the commands above, then create a private
mode-0600 enrollment file under an owner-only persistent directory. For example:

```json
{
  "schema_version": 1,
  "repository": "edithatogo/repository-standards",
  "repository_id": 1318044577,
  "issue_number": 123,
  "claimant": "issue-coordinator",
  "candidate_root": "/srv/conductor/candidates/issue-123",
  "database": "/srv/conductor/private/remediation.sqlite",
  "cycle_state": "/srv/conductor/private/cycle-123",
  "work_item": "/srv/conductor/private/issue-123.work-item.json",
  "candidate_pr": null
}
```

The numbers and paths above are examples, not enrolled live work. All paths must
be absolute and free of symlinks; private files and state must be separate from
candidate and tooling source. The immutable work item supplies the cycle
configuration and selected unit. When the existing writer publishes the exact
reviewed native commit, set `candidate_pr` to that PR number. Do not alter the
prepared item, claimant, candidate or ledger to adopt another in-flight claim.
If the PR merges before the next wake-up, the coordinator can bind that exact
native v2 head and tree after fresh PR and issue readback. Closed unmerged PRs,
legacy patch-worker items and substituted heads remain held. Recognising a
merged candidate only advances to receiving verification; the reviewed
whole-issue declaration and successful native checks still control closure.

On the configured host, a bounded continuation can be invoked directly:

```sh
umask 077
python3.15 /path/to/reviewed/tooling/scripts/issue_lifecycle_coordinator.py \
  --root /path/to/reviewed/tooling \
  --config /srv/conductor/private/issue-123.json
```

For unattended Actions operation, configure these repository variables after
the runner and enrollment exist:

| Variable | Value |
| --- | --- |
| `ISSUE_LIFECYCLE_ENABLED` | `true` |
| `ISSUE_LIFECYCLE_CONFIG_PATH` | Absolute path to the persistent private enrollment file |

The existing **Estate merge conflict reconciliation** workflow then continues
the enrolled issue on its six-hour schedule. A default-branch manual dispatch
with `mode: issue_execute` runs the same continuation. An optional `issue_number`
must match the enrolled issue. Pushes, PRs, forks and unrelated dispatch modes
cannot start this job. A missing enrollment path keeps the job skipped instead
of queuing execution against an unconfigured runner.

The job reads contents, PRs and Actions evidence and can update issues in this
repository. It has no source-publishing permission. The existing native close
operation changes only the enrolled issue's state and completion reason after
fresh verification. The coordinator emits a bounded summary and never uploads
its private configuration, item, ledger, native cycle state or model diagnostics.

To stop future unattended dispatch, set `ISSUE_LIFECYCLE_ENABLED` to `false`.
Preserve the database and native state. If an active job is interrupted, its next
authorized continuation must reconcile the existing record; disabling and
reenabling the job cannot refund an attempt or replay an uncertain close.

## Acceptance declaration and close action

The committed [acceptance manifest](../profiles/issue-lifecycle-acceptance.json)
starts empty. An eligible issue needs one independently reviewed declaration
containing its numeric IDs, exact substantive issue digest, observation
timestamp, track, `coverage: "whole_issue"`, empty external gates and every
source criterion. Criteria use the existing completion manifest fields:
`id`, `issue`, `pr`, `head`, `line`, `paths`, `pr_checks` and
`receiving_checks`. Every checklist line must be covered exactly once.
Unstructured or continuing issues require scope reconciliation before admission.

The declaration is read from a regular file at committed current main, not from
the candidate's report. Its criteria must also match the claimed work item and
bound candidate. No local result, PR comment or model statement can substitute
for native source and CI evidence. Receiving workflow identities reuse
`maintenance_completion.py`; existing source-checklist behavior is preserved.

The declaration names the final reviewed candidate head. Publish it through
the trusted receiving integration after that head is known; appending it to the
already accepted native candidate would change its head and invalidate the
binding. The unattended coordinator does not manufacture an acceptance
declaration or treat its own result as independent approval.

```sh
python3.15 scripts/issue_lifecycle.py verify-close --issue 123 --database /private/coordinator/remediation.sqlite
python3.15 scripts/issue_lifecycle.py close --issue 123 --database /private/coordinator/remediation.sqlite --apply
python3.15 scripts/issue_lifecycle.py reconcile-close --issue 123 --database /private/coordinator/remediation.sqlite
```

The close action changes only `state` and `state_reason` on the selected issue.
GitHub's issue PATCH has no atomic compare-and-swap. A change between the final
read and write can only be detected afterwards. The report separately records
request attempted, acknowledged, closure observed and completion verified.
An unknown result remains durable and blocks retry. Readback reconciliation
can establish completion without claiming that the original response arrived.

After independently verified closure, release the local reservation explicitly
with `retire --issue 123 --reason "Verified issue completion" --database PATH`.
Held work can also be retired with a recorded reason when the integrator
reconciles its scope. Retirement preserves history and consumed attempts.
Implementing, reviewing and uncertain-close states cannot be retired.

GitHub references:

- [Issue update API](https://docs.github.com/en/rest/issues/issues#update-an-issue)
- [Issue and pull-request linking](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue)

## Verification

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
```

The lifecycle tests exercise real Git clones and subprocesses, native-shaped
provider calls, durable state across connections, overlapping claims, consumed
attempts, malformed responses, source mutation, stale issue/candidate evidence,
failed receiving checks and uncertain close outcomes. Operational commissioning
still requires a real selected issue through the admitted runtime and existing
writer, with receiving-main evidence retained in F03.
