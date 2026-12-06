# Stack-aware PR lifecycle inspection — 6 December 2026

Refs #192, #311, #333 and #335. The previous full scoped census identified
CallTrack #213's unavailable parent ref after #210 was merged. Its owner
lane has now retargeted and merged #213 (892ebf724573833d4bf6af6edb04a0185c35b614).
At the 6 December follow-up, #214 remained an open draft targeting the
still-present #213 head branch. Preserve that branch and the existing
dependency/review gates; this F03 increment has not mutated CallTrack.

Supplement the existing pinned PR integration-plan producer rather than
change its reviewed bytes, receipt contract or workflow. Reuse its input
limits, the existing bounded native Git inspection, and F03's operation
identity. No provider collector, scheduler, branch deletion, retargeting,
writer, release, model or permission change.

The explicit synthetic decoded inventory must be complete, bounded and
identical to the second supplied observation; exact numeric repository/PR,
head repository and branch/ref identities are validated. Native refs must
match the private disposable store. Construct exact branch dependency edges
and transitive descendants, hold duplicate/ambiguous/reused head branches
and cycles. Every dependent open PR, including drafts, held or fork PRs,
blocks retirement. Do not infer eligibility from a green parent alone.

After receiving, require caller-supplied fixture qualification bound to
the exact tested head and base; verify the native two-parent receiving
commit, exact tested tree and ancestry in the current default. A parent
branch may be absent but its historical SHA must not masquerade as a live
reference. Initially reject squash/rebase receipts and moved/recreated
parent refs. Only a direct eligible child with an exact old historical
base, live unchanged source head and one identical old/new comparison
merge base may be proposed for retarget inspection. Preserve descendants
as held until their own parent receives. The unchanged comparison base
and head imply the same comparison diff, not a proof of conflict-free
integration. Require a new native merge preview, fresh current-base
mandatory checks and independent acceptance before any actual retarget.
No automatic deletion even when no dependents remain; the strongest
disposition is inspect_retirement. All authority/authentication flags false.

Test-only #344 at 69b75bec4562319cc89ca7ea8107842f73471b56 reproduced the
expected missing module in [hosted RED](https://github.com/edithatogo/repository-standards/actions/runs/47625836635/job/146006964254):
1766 tests, one intended error, 39 existing skips. The corrected tests
reuse actual disposable native Git histories, not simulated ancestry
answers, and verify ref immutability. Exact-head policy and independent
review remain required. No real provider branch inventory or authenticated
receiving receipt is claimed. #333/#335 receiving and #24 remote writer
gates remain separate; native stack prevention must later be wired through
the existing owner and verification boundaries, not a second executor.

## Native-shaped branch-retention observation

The first #344 implementation passed policy 47626160595 (1793 tests,
1754 pass/39 existing skips; 13 native fixture methods), privacy and lint,
and independent review. Do not treat that earlier review as review of this
extension.

Read-only connector audit: two bounded open-PR REST snapshots and explicit
empty continuation pages matched for both public repositories. CallTrack
had four open PRs, automatic deletion disabled, and no observed current
open-stack edge. Repository Standards had eight open PRs, automatic
deletion enabled, and #327 targeting #326's head. The #326 owner lane was
notified (issuecomment-7454517341); no settings or branch changes. This
manual audit was not execution of the new adapter and is a point-in-time
provider observation, not a branch-deletion guarantee.

Extend this existing lifecycle planner with observe_stack_retention.
It receives a bounded caller-owned GET adapter, validates exact public
repository identity/default branch/administrative state and native
delete_branch_on_merge, reads one at-most-100-open-PR page and empty page
two, then repeats the complete projection. Refuse changed inventories,
unknown fields, fork repository identity absence, duplicate PR or local
head identities and cyclic stacks. Reuse the same dependency graph as
native receiving inspection. All open dependent PRs count regardless of
draft or fork. Only a same-repository head branch is a local producer.
Return counts, numeric dependent identities and a projection digest;
no provider prose, branch names or raw errors. Missing or truncated input
cannot become a complete empty inventory. A zero-dependency result
never authorizes branch retirement.

This is synthetic-only preflight; it does not instantiate a client, dispatch
a workflow, mutate refs/settings or infer actual freshness/authenticity.
Preserve the F07-reviewed pr_integration_plan.py, its tests, workflow and
ingestion pins. Future workflow integration must explicitly qualify a
separate advisory receipt and its provenance with F07 rather than silently
change the approved producer or existing archive format.

Test-only head 3c243ba5d82885c96296c74f5dff15f778f58ca2 reproduced
17 expected missing-function/subtest errors in hosted policy
47628936755 (1814 tests, 39 skips). Exact-head GREEN and fresh independent
review remain necessary. No production activation or #24 gate change.

## Manual public advisory qualification candidate

Receiving #335 at 3f5f48c49ec7f9d5e6fd62135dd8ce8dd8e02b10 restored
the discovery/isolated repository planner to main. Add a separate
manual-only job to the existing conflict-controller-qualification
workflow, guarded by explicit qualify_advisories=true, exact repository
and trusted main. Do not change ordinary discovery or the pinned
F07 PR integration producer/receipt. No push, schedule or PR event
runs this extra job. No permission escalation or new writer. Existing
read-only API budgets and retry rules apply, with an explicit narrow
GET/query facade over that trusted transport. The facade is not a
sandbox for arbitrary Python. The public stack-retention adapter is
restricted to the central public repository's fixed ID/default branch;
its synthetic scope remains separate. Count retention holds, not
authorizations. Qualify at least one actual successful scoped recheck,
with no failed rechecks, and stable complete bounded stack projection;
unavailable repair snapshots remain accounted and are never repair
candidates. No queue load/save, candidate preparation, execution,
retargeting, deletion, model call or remote mutation. Emit only
aggregate counts and source/run/digest bindings in a separate
qualification artifact, not the pinned inventory archive. No actual
provider evidence authentication or production authority is asserted.

The fresh #333 and receiving-main workflows were queued without runner
execution when this increment began. The local environment cannot
resolve GitHub and no remote device is connected. The exact new
qualification wrapper and focused dependency-fixture test files were
tested in a disposable local Python 3.13.5 directory: missing-module RED
then 7/7 GREEN. Git blobs 3b4c2bc4345e6d775019992bad4e9e75b9cecca3
(wrapper) and 74956267f2d60af965a6c981e553704e1997cb16 (tests) match
those locally tested bytes. This is not full-repository Python 3.15.2
qualification or a live provider test. The additional fixed-scope adapter
regression and workflow boundary require hosted full validation and
fresh independent review. No manual dispatch until protected receipt
and readiness. Keep #333 serial receiving, #24 and all live writer gates.
