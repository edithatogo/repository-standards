# Deterministic fleet rollouts with `multi-gitter`

`scripts/fleet_rollout.py` uses the existing `lindell/multi-gitter` CLI for one
bounded traversal of explicit public repositories. Native cloning, execution,
commits, branches and PR creation remain with multi-gitter. Renovate continues
to own routine dependency updates; this wrapper is for reviewed deterministic
recipes such as installing a pinned standards caller. It adds no framework
files to a consumer repository.

The wrapper adds per-target observations around native execution. Multi-gitter
can report repository failures while returning zero from the overall run, so
the wrapper combines native JSON log dispositions with independent GitHub PR,
ref and commit readback.

## Preview, publish and observe

Use a qualified multi-gitter installation and the existing `GITHUB_TOKEN` or
`GH_TOKEN` credential path. The credential must read selected public targets
and have the scoped permissions needed for an authorized apply. This command
does not provision credentials or enroll repositories.

Each invocation requires a **fresh private receipt path**. The file is created
with mode `0600` before provider or native execution. An interrupted command may
leave an `incomplete` receipt, which is not evidence of success. Keep receipts
outside a public checkout; a previous receipt is never overwritten.

Preview is the default:

```bash
python3 scripts/fleet_rollout.py \
  --repo edithatogo/example-a \
  --branch chore/pin-actions-canary \
  --commit-message "ci: pin GitHub Actions to 40-char SHAs" \
  --pr-title "ci: pin GitHub Actions to 40-char SHAs" \
  --script /path/to/run-pinact.sh \
  --receipt /private/fleet/pin-actions-preview.json
```

After reviewing the preview and the consumer's existing receiving contract,
repeat the explicit arguments with `--apply` and a fresh receipt path. Default
concurrency is 4 (permitted range 1–8); each invocation accepts 1–16 distinct
public repositories. Begin with one consumer and expand only after independent
acceptance. Observe a previous receipt without executing multi-gitter:

```bash
python3 scripts/fleet_rollout.py \
  --observe /private/fleet/pin-actions-applied.json \
  --receipt /private/fleet/pin-actions-observed.json
```

The read-only `refresh(get, receipt)` function also accepts the existing client
or connector GET seam. Receipts supply observation context, never write
authority. Candidate number and head remain bound across refreshes. A changed
head is held; an ambiguous publication is never automatically repeated.
`candidate_binding` and the native disposition survive unavailable or held
refreshes as historical context. `pull_request` is present only after fresh
readback, so a provider outage cannot discard the expected head or present an
older PR/tree observation as current.

## Hosted native wrapper qualification

The existing `estate-conformance.yml` workflow has an explicit
`native_rollout_preview` dispatch input, defaulting to false. After the workflow
change receives ordinary protected integration, select that input on `main`:

```bash
gh workflow run estate-conformance.yml \
  --repo edithatogo/repository-standards --ref main \
  -F native_rollout_preview=true
```

This mode runs the full existing wrapper against the fixed public
`edithatogo/physiology-medallion` target at concurrency 1. It verifies the pinned
multi-gitter v0.64.0 archive before execution, uses a run-specific branch name,
and supplies only the workflow token's `contents: read` and `pull-requests: read`
permissions. The fixture refuses execution unless native `DRY_RUN=true` is
present, then appends a marker to the disposable clone's regular README. No
`--apply`, PAT, App key or publication is available in this job.

The ordinary estate collector, inventory and aggregate publisher are skipped
only for this explicit qualification mode. Full policy validation still runs
first. Other dispatches, schedules and push behavior retain their existing
gates. The native process is bounded to 900 seconds inside a 20-minute job.

The artifact `fleet-native-preview-<run>-<attempt>` retains the normalized
wrapper receipt and native version output even when execution fails. A
successful changed-tree qualification requires an observed `previewed` target
and its independent readback; version/help output alone is insufficient. If the
workflow token cannot observe the fixed public consumer, the wrapper retains
that failure without substituting a native-only result. This qualifies the
preview path; protected receiving, publication and effectiveness remain
separate gates.

## Ownership and outcomes

Before traversal, the wrapper reads each target's numeric identity,
public/active/non-fork status, default branch, base commit/tree, requested ref
and matching PR inventory. Existing branches or open candidates are excluded
before multi-gitter starts. Held targets remain in the receipt while independent
eligible targets can proceed.

The native invocation retains `--skip-forks`, squash merge preference and
`--conflict-strategy skip`. Direct default-branch publication, push-only mode,
fork creation, automatic merge and script-managed commits are explicitly off.
There is no force-push fallback. Coordinate one writer for the chosen branch:
native `skip` can create a PR for a branch that appears after preflight. Such a
late collision remains `branch_conflict`; an observed PR is not claimed as this
invocation's candidate. Preflight does not replace the existing durable writer
reservation.

Implicit multi-gitter configuration is refused because it can add repository
selectors or change publication settings. Separately manage `config*` files
under `$XDG_CONFIG_HOME/multi-gitter` (or `$HOME/.config/multi-gitter`) and
`$HOME/.multi-gitter` before using this wrapper.

| Outcome | Meaning |
| --- | --- |
| `previewed` | Native dry run reported a change; readback found no unexpected remote mutation. |
| `no_change` | Native execution reported no changes against the same observed base. |
| `published` | Native publication was observed and readback bound one PR/head to the captured base. |
| `publication_unconfirmed` | A candidate is visible but native publication evidence is missing or incomplete; no repeat write is attempted. |
| `branch_conflict` / `held` | Collision or identity checks blocked traversal or credit. |
| `not_observed` / `incomplete_observation` / `unconfirmed` | Native output is absent, malformed/truncated, or does not establish a known disposition. |
| `timed_out` / `execution_failed` / `observation_unavailable` | Execution or independent readback did not complete successfully. |
| `base_changed` / `unexpected_remote_state` / `script_changed` | Inputs or remote state changed during execution. |
| `receiving_tree_mismatch` / `closed_unmerged` | Readback found an unequal merge tree or a candidate closed without merge. |

The wrapper exits zero only when **every requested target** is `previewed`,
`no_change` or `published`. Receipts retain per-target dispositions, script
digest, base/tree identities and, when observed, PR URL, number, head/tree,
merge/tree and rollback baseline. Raw script output, PR bodies and provider
error messages are excluded. Native logs are read with a 4 MiB bound and deleted
with the private temporary directory. The receipt's digest identifies captured
native observation bytes; truncated or malformed output cannot establish
success. The process timeout defaults to 900 seconds (`--timeout`, 1–3600) and
uses the existing process-group cleanup helper. Use independent readback and
the existing coordinator after interruptions or ambiguous results.

## Receiving and promotion

All receipts have `authority: observation_only`. A PR or equal merge tree does
not establish protected receiving checks, correct caller installation or
effective maintenance. The PR projection retains `acceptance: not_evaluated`
and `rollback: not_requested`. Its `rollback_base` and merge identity are
observations for the existing rollback owner, not reset/force-push instructions.

Reuse [F03's public maintenance receiving contract](../conductor/tracks/frontier_03_managed_remediation_20261113/public-maintenance-receiving-20261229.md)
and `maintenance_delivery.py`, `maintenance_completion.py` and
`maintenance_rollout.py` for protected receiving, durable ownership, rollback
and promotion. Preserve exact-head PR checks, integration-push evidence and
stage ceilings. Running this wrapper enables no rollout profile. The
[estate maintenance streams](estate-maintenance-streams.md#consumer-rollout)
and [public scope](public-maintenance-scope.md) remain the scope authorities.

## Pinned agent caller canary

Prepare `managed-files/templates/agent-fleet-caller.yml` with a reviewed
40-character producer commit SHA in every `uses:` reference. Review consumer
instructions, labels, permissions, credential path and receiving workflow
identities before proposing installation. The current template passes `GH_PAT`
for PR-creating jobs; missing credentials or an unqualified local runtime
remain explicit acceptance gaps.

```bash
python3 scripts/fleet_rollout.py \
  --repo edithatogo/example-a \
  --branch chore/add-agent-fleet-caller-canary \
  --commit-message "ci: add pinned agent-fleet-caller workflow" \
  --pr-title "ci: add pinned agent-fleet-caller workflow" \
  --script /path/to/install-agent-fleet-caller.sh \
  --receipt /private/fleet/agent-caller-preview.json
```

Use one accepted public consumer before a larger wave. Retain separate evidence
for declaration, installation, attempted execution, proposed change,
verification, protected receipt and effectiveness, including an idempotent
rerun. Fixtures and dry-run receipts cannot advance those stages. Private or
unfunded consumers remain outside this command's target scope.

## Native contract reference

The CLI surface was checked with the official Linux x86-64
[`v0.64.0` release](https://github.com/lindell/multi-gitter/releases/tag/v0.64.0),
commit `c5c887113a2cad71c099dbe9a3e9cc0ab84f959f`. The release archive SHA-256 is
`462c6bd7dc87596d5814ef6a933fd23eb7c7d0faa2ca002872ef8014cb941e1f`.
`multi-gitter version` and `multi-gitter run --help` succeeded and exposed every
flag used here; this release uses the `version` subcommand, not `--version`.

The release's runner, script logger and command/logging source match the inspected
upstream source at
[`ea5619a47c96fba46dade9193a647cbf6f033b87`](https://github.com/lindell/multi-gitter/tree/ea5619a47c96fba46dade9193a647cbf6f033b87).
The config guard covers both the release's legacy config directory and the
newer XDG locations. Unknown native messages remain unconfirmed. Version/help
qualification and mocked contract tests do not establish a live traversal or
consumer acceptance; those require separate receiving evidence.
