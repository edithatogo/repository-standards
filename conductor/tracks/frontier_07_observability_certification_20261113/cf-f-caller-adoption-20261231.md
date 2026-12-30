# CF-F received observer adoption — 31 December 2026

This is the consumer receiving boundary for the
[native-context producer](cf-f-native-context-20261231.md). It is a versioned
handoff, not the mutable readiness register, and does not mark CF-F complete.

## Source and ownership

The producer was received through protected
[PR #832](https://github.com/edithatogo/repository-standards/pull/832) as
`97f1709129954c437e6cef88f910c3bdaafc3465`, parent
`fa616623d9a2eb556326e57357ffe44c7640568c`. The reviewed head
`b0e8da2a2d3358a3975942c59ee12f72a10cd282`, tested merge
`71aeaf015435fc7d2dc1b82d9df4c94925633696` and received squash share tree
`8c237f2963d4f49436995c70ab6c29183ea38f86`.

The original required policy job
[163379254447](https://github.com/edithatogo/repository-standards/actions/runs/52783811104/job/163379254447)
passed 5,168 tests with 154 skips and no failures or errors. Original required
CodeQL Actions and Python jobs
[163379242435](https://github.com/edithatogo/repository-standards/actions/runs/52783804647/job/163379242435)
and [163379241971](https://github.com/edithatogo/repository-standards/actions/runs/52783804647/job/163379241971)
also passed. The separate nonrequired Enrolled Python security failure remains
an observed outcome; protected receiving does not turn every check green.

The CF-F session is the sole implementation writer and integrator for this
candidate: the two central caller workflows, their existing exact-renderer
assertions in `test_merge_conflict_automation.py` and
`test_merge_conflict_split_callers.py`, and this handoff. Reviewers are read-only.
The controller, queue, security profiles and shared F03/F06/F07 plans retain
their current owners. The open throughput proposal #833 does not own these paths.

## Adoption

Both `uses` and `standards_revision` references in each central caller advance
from `47d11100b2be3174c9f00d2031e532e3171eb304` to the received producer above.
The two existing renderer assertions follow the same exact revision. Triggers,
the owner/same-repository guard, read-only permissions, cache denial, retained
pending queue and recursion guard are unchanged. The already approved provider
policy remains scoped to the owner and the PR-target caller path.

The called source retains native event/action/PR metadata beside its immutable
source identities. Those values are logged context, not shell input, checkout
selection, model input or write authority. The received source also includes the
previously accepted reusable concurrency isolation and Python preparation fix;
the four pin substitutions adopt the actual received source as a whole.

## Execution and service boundaries

Native event coverage still requires the original actual reconciliation step
and artifact. Source tests or a completed producer PR are not event witnesses.
An API PR feature head, actual caller source, event head and later scanned head
remain separate identities. Preserve original pending, failed and cancelled
attempts when later work succeeds.

The public backlog continuation has verified three successive persisted service
opportunities, preserving charges from 335 to 338 to 339 to 340. Two original
cohort subjects were prepared, two original episodes exited eligibility, and one
original waiter remained. Later operations for previously served or clear PRs are
new pending episodes, not permanent completion. A subsequent original public
pass is being observed; it earns no completion credit while queued. Whole
workflow publisher failures remain separate from successful service jobs.

Physiology's independently reviewed one-file caller is proposed in
[PR #3](https://github.com/edithatogo/physiology-medallion/pull/3), under the owner's
explicit path assignment. Its branch-push observer succeeded, but the required
Software contracts workflow belongs to research PR #1 and is absent from its
accepted base. That required gate is preserved. Consumer installation and
post-receiving execution remain separate from this central adoption.

Private execution remains unqualified under the owner's confirmed funding
constraint. No private dispatch or spending change is part of this work.
