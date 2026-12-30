# Scheduled and event-driven conflict reconciliation

The implementation is shared in `repository-standards`. A consumer adds a small
GitHub caller, or an explicitly selected split pair, that calls the central
reusable workflow at a reviewed 40-character commit. It does not install the
policy code or models in every directory. GitHub automation operates on hosted
repositories; the separate central local installer serves explicitly supplied
local object stores.

## Implemented boundaries

| Component | Behavior |
| --- | --- |
| `estate-merge-conflicts.yml` | Every six hours, paginate the owner's public repositories and every open PR; prioritise confirmed conflicts, other open PRs, then other repositories. |
| `merge-conflict-reconcile.yml` | The central caller declares all-branch pushes, completion of `Policy gate` and `Pull request integration plan`, daily catch-up and manual dispatch. It pins received central source; existing consumer branches need separate adoption. |
| `merge-conflict-pr-target.yml` | The separate central caller declares eight owner-only PR target/eligibility activities. It uses the same immutable source and read-only boundary; installed source does not establish provider-policy acceptance or actual event execution. |
| `reusable-merge-conflict-reconcile.yml` | Check out the exact central implementation, read the caller's repository and prepare at most two proposals. No consumer code is executed. |
| `merge_conflict_controller.py` | Classify conflict observations independently of repair eligibility, reconcile exact inputs, deduplicate completed work and bound attempts and recursive generations. |
| `merge_conflict_github.py` | Report detection before loading retry state, prepare eligible work within existing budgets and emit pending exact-input agent handoffs. |
| `merge_conflict_tree.py` | Assemble the complete native/structured candidate tree, preserve clean changes, bind replacement envelopes and report protected paths requiring consumer verification. |
| Central queue branch | Persist public metadata in `automation/merge-conflicts-state`, using child commits and non-forced fast-forward updates. This is separate from the older additive-remediation reservation ledger. |

This increment performs actual live discovery and proposal preparation. It does
not update PR branches, merge PRs, execute an LLM or qualify a model. A successful
candidate still requires independent consumer verification. Source publication,
successful metadata discovery and a local transaction canary are distinct from
qualification of an unattended App writer.

## Detection and next actions

Every conflict-controller run observes its declared repository and open-PR scope
before loading durable retry state. A current clear pair ends without source
acquisition or repair preparation. Conflicts and stale provider-base observations
enter the existing deterministic path only when eligibility, complete required
scope and state availability permit it. The
[F03/F06 requirements and intended workflow](../conductor/tracks/frontier_06_agent_assurance_20261113/conflict-detection-first-20261229.md)
record the MoSCoW acceptance conditions and Mermaid design.

`summary.json` separates the initial detection pass from the resulting work:

| Field | Meaning |
| --- | --- |
| `detections` | One row per available initial snapshot, with exact operation identity, conflict classification, separate repair disposition/reason and planned next action. |
| `detection_counts` | Counts of `conflict`, `clear`, `unknown` and `current_base_check_required`; held conflicts remain visible in their conflict class. |
| `detection_complete` | Required snapshots were available and the detection pass completed. A completed pass can contain explicit `unknown` answers. |
| `queue_status` | Durable-state stage or failure: `pending_detection`, `loading`, `loaded`, `saving`, `persisted`, `blocked`, `load_failed`, `save_failed` or `reconciliation_failed`. Invocation-local state is `ephemeral`; a read-only isolation plan is `not_requested`. |
| `preparations` | Actual preparation calls, including calls made before a later failure. A deferred budget slot is not an attempt. |
| `results[].next_action` | The final next stage: `none`, `hold`, `refresh_metadata`, `retry_reconciliation`, `independent_verification` or `agent_admission`. It grants no execution or publication authority. |
| `agent_handoffs` | The pending residual envelope, also written unchanged to `agent-handoffs.json`, including when its item list is empty. |

`clear` means no merge conflict was reported for the observed current inputs;
it does not establish passing checks or permission to merge. A stale live head,
unknown mergeability or inconsistent provider answer remains unresolved. An old
provider base requires a native check of the live base whether the old provider
answer was clear or conflicting. Draft, ownership and other repair holds do not
hide the observed conflict classification.

A queue load/save failure preserves completed detection and its counts. The
existing `coverage_complete` and exit-code contract still reports the failed
run: exit 2 and `coverage_complete: false`. Exit 0 does not imply every conflict
was resolved; pending, held and budget-deferred work remains individually visible.
When a fully enumerated PR lacks a usable repair snapshot, `enumeration_complete`
can be true while `detection_complete` is false. Available detection rows remain
visible, but queue loading, preparation and publication stay blocked for the
whole scope. The existing read-only isolation plan grants no execution exception.

The detailed detection rows describe the initial observation. Final results and
handoffs bind the inputs returned by reconciliation after any bounded refresh or
changed-input pass. Aggregate stdout includes detection counts and queue stage,
while detailed identities remain in the report at the caller's visibility. Both
JSON files retain mode 0600 within the mode-0700 output directory.

## Events are wakeups; recursion follows state

The same operation key includes the numeric repository identity, PR number,
head-repository identity, exact head and current target-branch SHA, target branch
and controller source digest. Run IDs and delivery timestamps do not make new
work. The PR's `baseRefOid` is retained for evidence, but the live
`baseRef.target.oid` determines the current base; those values can differ.

The controller checks current metadata, prepares a proposal, then fetches fresh
metadata. A changed head/base supersedes the proposal and allows another bounded
pass. A repeated pair is a cycle, and unchanged terminal work is deduplicated.
There are at most three passes per wakeup and two preparation attempts per exact
pair. Unknown mergeability receives one refresh and remains deferred if unknown.
An exhausted sweep leaves unprocessed work deferred for the next reconciliation.
If a recursive pass encounters that limit after observing a changed head or
base, the summary retains the fresh identity, operation key and superseded-pass
history. The unexecuted preparation consumes no attempt.

Each central sweep prepares at most four proposals across distinct repositories,
with at most one actual preparation per repository. A large or otherwise
ineligible repository therefore cannot consume every slot through several of
its PRs. When fewer repositories are eligible, the sweep intentionally uses
fewer than four slots; it does not perform a second round within a repository.
Work deferred by either limit consumes no attempt. Unchanged completed results
and hard refusals remain deduplicated, while all discovered PRs still receive
metadata reconciliation. The per-repository callers retain their two-slot
rotation described below.

The central persistent sweep explicitly enables `--fair-preparation`. Schema-3
FIFO service tickets retain each eligible repository and PR's place through
head/base/policy changes; new arrivals join the tail. Only actual preparation
moves a subject to the tail. Both service tickets are budgeted before charging
an operation attempt. Scheduling shares the existing queue transaction and
preserves any schema-2 CI continuation. Receipt reader identities must support
schema 3; an older reader fails closed rather than clearing the ledger.
The guarantee assumes complete observation, bounded active inventory, available
capacity and successful queue publication. It is not a wall-clock deadline.

The central queue supplies cross-run public proposal deduplication. Each
per-repository caller currently has an invocation-local ledger; it does not claim
a durable private retry budget. No writer exists that could reset a mutation
budget between those invocations. Queue capacity/transport failures are explicit;
there is no cache-as-authority or silent overwrite fallback.

Only after complete discovery, the central sweep removes obsolete observations
that have no charged attempts, fingerprints or prepared result. These unused
metadata records can be regenerated from current provider observations. Records
of completed or attempted work remain in the current queue, including older
head/base pairs and controller versions. Returning to an earlier revision,
rolling back policy or reopening a PR therefore preserves its existing holds,
results and attempt counts. Every queue update also keeps the complete previous
queue commit as its parent. This audit history is not used as a substitute for
the current attempt ledger. The existing 10,000-item and 2-MiB limits remain:
exhausting retained-history capacity stops publication visibly instead of
discarding charged history or raising the limits.

Queue reads use the exact state-ref commit, its complete root tree and the sole
regular `queue.json` Git blob. The reader checks declared and decoded sizes,
strict base64/JSON, the returned object identities and recomputed native Git tree
and blob hashes before loading state. Only an absent state ref means an empty
queue; missing or malformed objects fail without resetting history. This avoids
the Contents API's omission of inline content above 1 MiB while retaining the
same 2-MiB decoded queue cap, 4-MiB response cap and 32-MiB total transfer budget.
No response-provided URL or moving branch name is followed during the immutable
object reads. The extra metadata reads share the existing request/time budgets.

Repository callers rotate the preparation order using their workflow run number,
so repeated stateless wakeups do not always spend both slots on the first two
PRs. A PR-target event gives its validated, freshly discovered open PR first
consideration; the number only affects ordering and cannot bypass a hold. The
daily catch-up uses a separate UTC-day rotation, preventing skipped self-trigger
runs from locking the ordinary run-number sequence onto one subset. With an
unchanged eligible set and identities, successful consecutive daily runs and no
extra recursive preparation, a batch of two covers N eligible observations in
ceil(N/2) daily runs. Missed runs, changed identities or resource exhaustion can
delay that coverage; no wall-clock completion guarantee is claimed. Every PR
still receives metadata reconciliation, including those outside this run's
preparation budget. No prior-run artifact, cache or new credential is needed.

Draft, archived, cross-repository, explicitly held and changes-requested PRs are
observed but not prepared. A hold added during preparation supersedes the result.
The adoption order still includes held conflicts: deploying an observer does not
grant permission to repair their scientific or ownership-sensitive changes.

For an unchanged head/base/policy identity, a temporary metadata hold preserves
the completed advisory result. Removing that hold restores the candidate,
semantic request or hard refusal without another preparation attempt. Repeated
label or draft toggles cannot erase a protected-path refusal, reset a retry
budget or turn a repeated candidate into a permanent no-progress hold. A changed
revision or source-policy identity still requires new preparation.

## Fast path and escalation

Preparation fetches complete exact Git objects into a new disposable bare store.
It never checks out or executes PR code, runs repository hooks or changes refs.
The acquisition pass has a 90-second deadline, bounded output and monitored
256-MiB object-store budget; the existing stricter content/tree/ancestry limits
still apply. Exceeding a limit is a hold, not permission to remove metadata or
fetch a shallow substitute.

Native Git runs first. The deterministic fallback accepts identical/one-sided
content and independent JSON-object edits, retaining number tokens and treating
arrays atomically. Complete tree assembly preserves clean additions, deletions,
modes and empty subtrees. It emits exact replacement envelopes and differences
against both inputs so another isolated receiver can reconstruct and verify the
same tree after temporary objects are removed.

The integration retains the separately qualified complete-candidate verifier and
its installed-form canary. It also inherits the exact unchanged-large-blob rule:
an oversized regular blob may pass only when its path, mode and object identity
are unchanged across the ancestor, both inputs and the result. Changed content
retains the existing 128-KiB limit. This does not qualify general consumer-test
execution or an unattended publisher.

Safe semantic text/JSON conflicts can produce `agent_required`. Production and
replay use the same eligibility predicate: a semantic hold with the canonical
reason `semantic_conflict`, `json_value_conflict` or `json_array_conflict`, no
candidate tree and no protected-path review flags. Protected paths, malformed
results, ambiguous ancestry, unsupported modes/attributes, resource violations
and other hard refusals do not take that route.

Each final current `agent_required` result can produce one handoff when its
operation key, policy and status match the current queue item. The envelope's
`items` retain the full normalized snapshot and policy digest, and use the
existing operation key as their stable identity. Duplicate wakeups reuse that
identity without another preparation; changed head, current base or policy
produces new work. A superseded result, new metadata hold or unexecuted budget
slot does not produce an agent handoff.

The envelope and each item remain `pending_admission`.
`execution_claimed`, `inference_authorized`, `write_authorized` and
`merge_authorized` are false. Admission holds name the unqualified conflict
consumer, model admission, isolated runtime and durable execution claim. The
existing maintenance executor does not yet consume this envelope; emitting it
records the next required stage and does not run an agent.

`queue_persistence_observed`, `queue_commit` and `state_sha256` are populated
only after the existing public queue save succeeds. A failed or uncertain save
leaves persistence false and both identities null, while retaining pending
handoffs in the local report. Per-repository invocation-local state always keeps
those fields false/null. Successful public persistence describes the durable
operation record; it is not a durable execution claim, independently verified
residual evidence or proof that every current metadata field replaced the
stored snapshot. Terminal deduplication can retain an older metadata observation
for the same exact operation.

The durable queue schema remains unchanged. It retains the completed request
status but not the entire semantic receipt or source evidence, so each handoff
sets `evidence_reacquisition_required: true`. An admitted consumer must reacquire
and independently check the exact inputs, establish its durable claim, obtain
an isolated model proposal, and pass repository-owned verification and current
input checks before the commissioned writer can act. Temporary report artifacts
alone do not guarantee later replay after expiry. An agent's output is not an
acceptance oracle. See [model and workflow reuse](merge-conflict-model-reuse.md).

## Coverage, credentials and event limitations

The central schedule deliberately discovers **public owned repositories**.
Its repository-scoped `GITHUB_TOKEN` cannot establish complete private-estate
coverage. Private repositories can run the same caller with their own read-only
token; their artifacts retain the caller repository's visibility. No private
repository names or source are put into the public central queue. A public scan's
`coverage_complete` describes its declared public discovery scope, while
`private_estate_coverage` remains false. Deferred PRs are reported individually;
complete enumeration does not mean every conflict was processed or resolved.

Discovery keeps normal pages small: five repositories with up to 25 PRs each,
then 25 PRs per continuation. If the bounded read retries exhaust HTTP
502/503/504 responses, the same unconsumed cursor is retried with smaller pages
(repository/initial-PR pairs of 5/25, 2/5 and 1/1, or continuation pages of
25/five/one PRs). This also covers a timeout in a repository's first PR page.
A successful page advances the
cursor normally; no repository or PR is skipped. All attempts share the existing
160-request, ten-minute and transfer budgets. Authentication, rate-limit,
malformed-response and GraphQL partial-result errors still stop the scan.
Diagnostics report only the phase, page size, response count and reduction
count. A failed smallest page or exhausted budget never becomes complete
coverage. GitHub documents smaller queries as a response to
[GraphQL timeouts and resource limits](https://docs.github.com/en/graphql/overview/rate-limits-and-query-limits-for-the-graphql-api).

The central job's contents-write permission is used only for its dedicated
metadata branch. The implementation has no PR-ref update, merge, dispatch or
model-execution operation. Per-repository jobs have only contents/PR reads.
Tokens are not persisted in Git configuration or exposed to proposal code from
consumer repositories.

GitHub does not reliably deliver every wakeup as an independent queued run.
Concurrency can coalesce pending runs; scheduled reconciliation recovers missed
work. Each caller subscribes to an explicit, bounded list of its upstream CI
workflow names, and excludes the reconciliation workflows. The central caller
watches `Policy gate` and `Pull request integration plan`; consumer names must
match their own workflow `name` fields. Broad wildcard subscriptions repeatedly
woke the observer after unrelated workflows, increasing pending-run cancellations
without corresponding repair outcomes. Completion events are metadata-only
wakeups: their artifacts and conclusions grant no proposal authority.
Scheduled catch-up and manual reconciliation remain available. The default
renderer retains default-branch pushes; the central caller explicitly opts into
all-branch pushes. Renaming an upstream workflow requires a caller update;
the renderer does not infer or continuously rewrite these subscriptions.

The generated caller disables cache access with `cache-mode: none`. Replace
wildcard subscriptions with named CI. Check the direct trigger separately.
Ordinary PR checks can stall on a merge conflict. Where a workflow-specific
owner-only policy has been verified, preserve direct detection by including
`--owner-only-pr-target` each time the caller is rendered. The default
remains named CI, default-branch pushes, scheduled and manual runs.

The `workflow_run` trigger carries a narrow `dangerous-triggers` exception following a
source-to-sink review. This is a deliberately retained event type, not a
general declaration that the triggers are safe. Each caller has exactly one
reusable job, read-only contents/PR permissions and no forwarded secrets. Only
the immutable central source can execute; consumer objects are data in a fresh
bare Git store. The reusable workflow does not download triggering-run artifacts,
restore caches or run consumer code. Workflow regression tests cover the actual
central caller and generated callers, and reject additional jobs, write
permissions, inherited secrets, PR-head source selection and artifact downloads.
Any future writer, executor, cache or input change requires a new boundary review.
Review both trigger findings when auditing the optional caller. The same
source and permission limits apply to the direct event. Keep all unrelated
findings subject to the existing security gates.

The opt-in adds only `opened`, `reopened` and `synchronize` under
`pull_request_target`. For this event the repository owner must be the PR
author, original actor and rerun actor. The PR head must belong to the same
repository by numeric ID. The observer receives the PR number as data.
It never checks out the proposal. Forks and other authors still depend on
the remaining routes, including scheduled recovery. No caller adds a
`pull_request` trigger or changes GitHub settings.

The separate `--complete-wakeups` option requires `--owner-only-pr-target`.
It adds `edited`, `ready_for_review`, `converted_to_draft`, `labeled` and
`unlabeled`, plus pushes to all branches. Both workflow and checkout remain
pinned to the same received central revision. With these options,
`--pr-target-output` selects the existing split mode: `--output` receives the
ordinary push/CI/schedule/dispatch caller, and `--pr-target-output` receives
the owner-only PR-target caller. Without it, the renderer retains the combined
form. Existing nondefault branches must contain the reviewed ordinary caller
before their push subscriptions can be claimed as installed. The audit reports
these declarations separately from general PR CI coverage and actual execution.
Bot/fork and missed-event coverage still rely on the other declared routes and
the complete catch-up inventory.

The central installation uses the split pair. Received
[#776](https://github.com/edithatogo/repository-standards/pull/776) introduced the
combined event configuration; received
[#778](https://github.com/edithatogo/repository-standards/pull/778) moved all eight
PR-target activities and their owner/same-repository guards into
`merge-conflict-pr-target.yml`. Both callers pin received #776 implementation
`47d11100b2be3174c9f00d2031e532e3171eb304`. The
[split-caller receiving record](../conductor/tracks/frontier_06_agent_assurance_20261113/conflict-detection-first-20261229.md#separately-scoped-pr-target-caller)
explains why an owner-only provider policy needs its own workflow path: applying
it to the combined caller would also restrict bot-origin push and CI wakeups.
The absence of `pull_request_target` from the ordinary caller therefore reflects
the received split. Restoring it there would duplicate the separate subscription,
which the existing audit rejects.

The [PR-target policy observations](../conductor/tracks/frontier_06_agent_assurance_20261113/conflict-detection-first-20261229.md#additional-pr-target-policy-observations--30-december-2026)
retain the original startup refusals and `actions_policy_verified: false`.
Provider-policy readback and an actual permitted PR-event execution remain
separate acceptance requirements; neither source receiving nor active workflow
registration satisfies them. The F03/F06 record remains the readiness authority.

Current token semantics also matter for a future writer: ordinary token-authored
pushes do not trigger normal CI, while some token-authored PR events require run
approval. A scoped short-lived App token and observed exact-head CI behavior are
the intended unattended publication path. The read-only detector needs no new
secret; cross-repository private discovery and PR publication remain separate
credential capabilities.

## Enrollment and rollout

Check a proposed subscription against the public default branch before
rendering. Use the repository's numeric GitHub ID and the exact default
commit from the inventory. This example checks a historical receiving commit.
Substitute a fresh head if the default branch has moved.

```sh
.venv/bin/python scripts/merge_conflict_wakeups.py \
  --repository edithatogo/glkvm-8021x --repository-id 1509334985 \
  --head 7582cb71ac7df6df378f21f040d7ed89c59db3d6 \
  --workflow-name 'Lint & Smoke Test'
```

Omit **all** `--workflow-name` flags to check the installed observer after
receipt. The two modes have separate labels in the JSON result. Both use
public GET requests and compare the repository identity, default commit and
workflow registrations twice. Source files must match regular Git tree entries
and their recorded blob IDs. No token or consumer checkout is required.

* Exit 0 (`covered`) requires at least one unique active workflow with the
  default `pull_request` events, unfiltered or explicitly including the
  default branch without exclusions. The other subscriptions keep their
  individual results.
* Exit 1 (`gap`) means none of the named workflows established that route.
  Check for disabled, missing, duplicate, scheduled-only or filtered entries.
  Preserve intentional filters and keep disabled workflows disabled.
* Exit 2 (`unknown`) holds the decision when the source or identity cannot
  be verified, the inventory changes, or the caller uses an unsupported
  configuration such as a wildcard or an unguarded direct PR trigger.

In installed mode, `direct_pr_target` records `absent` or `owner_only` after
checking the optional caller against the generated contract. This describes
the YAML only. A direct owner event cannot establish general CI coverage
or turn a `gap` into `covered`.

The check evaluates event declarations. It cannot establish that a job will
run, that access is permitted, or that a conflicted PR will start normal CI.
Verify each receiving revision, including a real workflow completion and a
scheduled catch-up. Keep any permission, protection or runtime hold in force.

Render the caller using the reviewed receiving revision:

```sh
.venv/bin/python scripts/merge_conflict_enroll.py \
  --revision FULL_REVIEWED_40_CHARACTER_COMMIT \
  --default-branch main \
  --workflow-name 'Quality' \
  --workflow-name 'Pull request integration plan' \
  --output /private/staging/merge-conflict-reconcile.yml
```

Add it at `.github/workflows/merge-conflict-reconcile.yml` through a scoped PR,
after checking the consumer's instructions, active path ownership and CI. Both
the `uses` reference and `standards_revision` must be the same exact revision.
No `secrets: inherit`, model downloads or consumer dependency changes are needed.
Existing files are not silently overwritten by the renderer.

Before adding `--owner-only-pr-target`, read back the active Actions policy
for exactly this workflow path. Verify that it allows only the numeric user
ID of the repository owner and preserves all five events. If policy or owner
identity is uncertain, hold the replacement for review. The offline renderer
cannot verify policy. After integration, check a same-repository owner event
and an independent named completion. Confirm that a job actually ran on
each route. A startup failure may have zero jobs.

For a consumer that permits the reviewed `astral-sh/setup-uv` pin but
rejects `actions/setup-python`, add `--uv-runtime`. This selects
[`reusable-merge-conflict-reconcile-uv.yml`](../.github/workflows/reusable-merge-conflict-reconcile-uv.yml).
GitHub checks action permissions before the first step runs, so a conditional
step in the standard job would still include the rejected action. Select
the workflow at enrollment and verify all three action pins against the
consumer policy. Keep the standard workflow for other consumers.

The alternate workflow checks its own identity before checking out the
pinned central source into `standards`. Its [runtime action](../.github/actions/observer-uv-runtime/action.yml)
uses `astral-sh/setup-uv@68559e99cc807c1eb7e9238fd43a15bba460eec2` to
prepare CPython 3.15.1 with uv 0.13.6 before the metadata step receives
its read token. This [compatibility pin](release-supply-chain-standard.md#workflow-and-composite-action-pins)
is independent of general workflow upgrades. Verify the consumer's approval,
Linux x64 archive checksum, action revision and interpreter together on any
update. The action installs no project dependencies and uses no Actions cache.

The uv variant also sets [`cache-mode: none`](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idcache-mode)
on the execution job. Keep the explicit caller limit in newly rendered
workflows. An existing caller pinned to actionlint 1.7.12 cannot parse
that key at either level. For that installation, preserve the existing
job options and update only the workflow path and the two revision pins.
Verify the called job's denial at that exact revision. Add the caller
limit once the native linter supports it. Do not suppress the newer
linter's finding or replace an existing limit.

Both workflows run the same metadata command and produce the same report.
A successful manual observation does not replace a named completion and
a scheduled observation on the receiving default branch.
Supply one to eight exact upstream workflow names observed in the consumer.
Empty lists, duplicate names, glob patterns, expression syntax and reconciliation
workflow names are rejected. The example names are not universal defaults.

Rollout order is confirmed-conflict repositories, then other repositories with
open PRs, then the rest. Archived/inaccessible repositories are accounted for
separately. A first detector PR is not proof that an event ran; record the
receiving run and its scope. Keep drafts and scientific/ownership holds visible.

The initial authenticated catalogue found 314 accessible owned repositories,
including 108 private and 29 archived. Paginated PR listing completed for 312;
two unavailable endpoints remained coverage gaps. These are discovery receipts,
not a claim of estate-wide installation. Public central discovery is refreshed
on every sweep rather than relying on the older 169-repository registry snapshot.

## Remaining publication qualification

The next writer increment needs repository-specific immutable verification,
current protection/ownership checks, narrowly scoped App credentials and observed
remote happy/stale/denial/repeat/rollback behavior. The whole-tree proposal must
pass independent consumer tests without giving their process a writer token.
Publish only a verified child commit preserving the current PR head and selected
base; never force-push, bypass protection or reinterpret a `202 Accepted` update
request as completion. Reobserve the actual receiving tree, parents and checks.

The existing `managed-remediation.yml` apply refusal, signed inventory producer
and separate F01/F02/#69 ownership are preserved. The newer user instruction
expands live conflict discovery and rollout scope; it does not manufacture writer
or model qualification evidence.

### Central synthetic transaction

Only the [existing qualification workflow](../.github/workflows/conflict-transaction-qualification.yml)
can exercise this prerequisite. PRs and matching main pushes test disposable
local Git repositories without write access. Both remote jobs must **skip**
on those events. A green boundary run cannot qualify a transaction.

Keep `F03_TRANSACTION_PIN` absent while [#24](https://github.com/edithatogo/repository-standards/issues/24)
awaits provider reconciliation of the mixed stale-base report. Do not replay.
Only after reconciliation and separate authorization may an operator pin
`<full-main-SHA>:<workflow-run-number>` for a single manual dispatch of this
workflow (run number, **not** run ID or attempt). Both jobs and the CLI check
the same pin on attempt one. Each probe rechecks the main tip before starting.
A competing run can consume the number; never advance the pin automatically.
Remove the pin after use or cancellation. Removal does not revoke a job
already started; reconcile any outstanding refs before another decision.

On reviewed central main, the read job requires both
the GraphQL ref-creation refusal and an explicit authenticated Git push-service
denial on discovery (GET only). Only then may the write job address two fresh
`automation/conflict-canary/` branches in this repository with its workflow
token. The Git objects contain fixed synthetic data. This is not a PR writer.

The [Git smart HTTP](https://git-scm.com/docs/gitprotocol-http) adapter sends
both full old/new OID pairs in one [atomic receive-pack](https://git-scm.com/docs/gitprotocol-pack)
command list. A high-level push can drop the unchanged base guard or reject a
stale lease locally. Here discovery must match independent provider reads;
it never substitutes a new lease. New commits are verified children. Only the
owned, unchanged pair can be deleted. A lost response permits bounded readback,
never another POST. A changed ref seen before transmission is not ours,
even if its OID matches the proposed result. The controlled response-loss
test discards a verified acknowledgement. After an actual missing or rejected
report, matching OIDs alone cannot grant ownership or cleanup. A partial
write cannot qualify; cleanup additionally needs explicit acceptance
of every changed ref and independent exact reads. A stale probe that is
accepted or loses its report cannot confer ownership: a competing writer
could restore the requested old OID after discovery. Retain both refs for
inspection in that case, even if the final OIDs look familiar.

The client selects one report format from the service advertisement **before**
sending the commands. Stock Git requires two negative statuses and an exact
lock error, which can arrive on its diagnostic channel. On GitHub's Spokes
service require [`report-status-v2` and `side-band-64k`](https://git-scm.com/docs/gitprotocol-capabilities).
As in Git's send-pack client, reassemble the command report from channel 1
only. Channel 2 carries progress, never proof. Reject fatal or unknown
channels, incomplete frames, extra statuses and rewrite options. Require
a native request ID and an exact negative status on the stale ref naming
it, the current OID and the submitted old OID. Require both statuses:

- On repeat application and stale compensation the base command requests no
  change. Only if its old and new OIDs both equal the independently observed
  base can that companion report `ok`. It is not a successful write.
- For a stale **base** the separate head command is a valid forward move.
  Both commands must report rejection. A failed companion never supplies
  the stale proof, and a successful head cannot qualify or permit cleanup.

Verify both unchanged refs by REST. A generic error, missing report, partial
result or client-side refusal does not pass. No retries or renegotiation.
The historical GraphQL and sideband receipts are not reinterpreted.
Verify the main run, attempts, original denial and write artifacts, source
digests, forward restoration and cleanup before recording synthetic success.
An unknown outcome or foreign ref requires inspection, not a replay or forced
cleanup. Do not roll back the dispatch gate with a protocol change: the
earlier workflow would attempt a live write on a matching main push.

### Primary references

- [GitHub event semantics](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
- [GITHUB_TOKEN scope and recursive events](https://docs.github.com/en/actions/concepts/security/github_token)
- [Secure pull_request_target use](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target)
- [Git merge-tree](https://git-scm.com/docs/git-merge-tree)
- [GitHub Git-reference updates](https://docs.github.com/en/rest/git/refs#update-a-reference)
- [Zizmor dangerous-trigger audit](https://docs.zizmor.sh/audits/#dangerous-triggers)
- [Zizmor scoped ignore comments](https://docs.zizmor.sh/usage/#with-comments)
