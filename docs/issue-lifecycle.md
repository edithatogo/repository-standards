# Issue assessment, implementation and closure

The issue lifecycle is an F03 extension of the existing self-maintenance system.
It connects selected GitHub issues to the installed Conductor protocols, a
configured implementation worker, a separate reviewer, native checks and verified
closure. The [delivery record](../conductor/tracks/frontier_03_managed_remediation_20261113/issue-lifecycle-20261216.md)
owns source acceptance. [F03 issue #192](https://github.com/edithatogo/repository-standards/issues/192)
continues to own unattended operation.

## Current operating boundary

The committed [policy](../profiles/issue-lifecycle.json) permits read-only
observation. Execution and closure are disabled until a qualified runtime,
private durable coordinator and scoped existing writer are available. A
configured worker can execute the source implementation through the CLI after
those requirements are met. A green fixture test is not evidence of an admitted
model, a live writer or estate deployment.

This increment supports public repositories for observation and implementation
adapters. Native closure is restricted to repository-standards because the
existing completion oracle binds this repository's numeric identity, workflow
IDs and job names. Consumer rollout needs each repository's own receiving
contract and runtime qualification.

The existing estate workflow has an explicit `issue_observe` dispatch mode and
an `issue_number` input. Its result contains IDs, a digest and counts, excluding
the issue body and comments. It has read-only permissions, uses the existing
concurrency group and adds no schedule. This mode neither dispatches a worker
nor changes issues.

## Work states and outcomes

For whole Conductor phases or tracks, use the received
[Conductor cycle](conductor-cycle.md). It owns unit selection, plan markers,
local checkpoints and its own bounded repairs. The issue worker here handles
a bounded issue patch and leaves Conductor plan markers unchanged. The cycle
is not a drop-in `implementation_argv` program: it edits a persistent candidate
and returns a different receipt. Do not nest its repair loop inside the issue
patch loop or fabricate an issue-worker pass from `candidate_ready`.

The owning integrator selects one execution path for a package. A future
automatic phase handoff must bind the issue claim to the native cycle receipt
and its actual reviewed candidate; the cycle's local Git lock alone does not
participate in the issue ledger. Both paths retain the existing receiving owner.

| Stage | Evidence and resulting behavior |
| --- | --- |
| Observe | Numeric repository/issue identities; all bounded comment pages; two identical observations. |
| Assess | Actual configured semantic worker or an explicitly supplied, unverified proposal. Actionable, already addressed, duplicate candidate, needs information, blocked and continuing tracker remain distinct. |
| Claim | Exact issue content, source commit, policy digest, track, package, owned paths and acceptance criteria in the private remediation ledger. |
| Implement | Consume a durable attempt before dispatch; use the exact pinned Conductor implement prompt and a standalone detached clone. |
| Validate and review | Apply only an allowlisted regular-file patch; run native checks; independently invoke the review backend against the resulting candidate. |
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

Run from the trusted repository checkout using Python 3.15.2. Keep the ledger,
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
and qualified host paths. The default policy returns an execution-disabled hold
for semantic assessment. An enabled policy must come from the existing
commissioning process; changing a Boolean is not runtime qualification.

On an admitted host, supply the same policy to **every** assessment, claim,
run, bind, verification, close and reconciliation command. For example:

```sh
python3.15 scripts/issue_lifecycle.py assess-worker --issue 123 --policy /private/coordinator/admitted-policy.json --worker-config /private/coordinator/worker.json > /private/coordinator/assessment.json
python3.15 scripts/issue_lifecycle.py claim --policy /private/coordinator/admitted-policy.json --work-item /private/coordinator/work-item.json --database /private/coordinator/remediation.sqlite
```

Append `--policy /private/coordinator/admitted-policy.json` to the remaining
commands below as well. The policy digest is part of the immutable work item;
switching policies partway through a claim is rejected.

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
PYTHONPATH=scripts:tests .venv/bin/python tests/evidence_schema_acceptance.py -v
```

The lifecycle tests exercise real Git clones and subprocesses, native-shaped
provider calls, durable state across connections, overlapping claims, consumed
attempts, malformed responses, source mutation, stale issue/candidate evidence,
failed receiving checks and uncertain close outcomes. Operational commissioning
still requires a real selected issue through the admitted runtime and existing
writer, with receiving-main evidence retained in F03.
