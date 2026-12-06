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
