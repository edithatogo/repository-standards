# Conductor implementation, review and repair cycle

- [Specification](spec.md)
- [Implementation plan](plan.md)
- [Metadata](metadata.json)
- [Qualification evidence and open gates](qualification.md)
- [Agentic development](../../../docs/agentic-development.md)
- [Existing work-package contract](../../../docs/work-package-standard.md)

This delivery increment connects the pinned Conductor protocols to bounded
execution. It extends the F03/F04/F06 work without replacing their existing
writer, verification, provider or consumer acceptance records. The owner's
16 December 2026 instruction authorizes incorporating the proposed cycle in
Conductor and implementing it. Consumer enrollment and actual model execution
must use an available, appropriately configured runtime and the consumer's
existing authorization.

Source delivery was received through PR #505 at
`18eea779f4bf0d7e300755ee9536c96faa7a14cf`, with hosted qualification and
receiving checks verified. Phase 4 is complete. Phase 5 remains held after the
fresh configured-runtime attempt failed before inference; see the
[qualification record](qualification.md#receiving-reconciliation-and-fresh-runtime-attempt).

The [fresh status and handoff follow-up](qualification.md#fresh-status-and-handoff-follow-up)
addresses stale local readiness after a candidate or its contract changes.
It was received through [PR #513](https://github.com/edithatogo/repository-standards/pull/513)
at `f84d069a3b14e40185de6ca098737dbc982ad1b2`, with all applicable candidate
and receiving checks passed. The source branch was pruned. Its
[reception evidence](qualification.md#status-and-handoff-reception) completes
this source follow-up; the operational gates in Phase 5 remain open.

The [native issue handoff](../frontier_03_managed_remediation_20261113/issue-lifecycle-20261216.md#il05-native-handoff-implementation-and-integration)
continues in its existing F03 package. It preserves the successful review's
acceptance binding while adding the durable issue claim, per-dispatch accounting
and native receiving evidence.

The [commissioning diagnostics follow-up](qualification.md#commissioning-diagnostics-follow-up)
adds an explicit manual caller and identifies missing settings before selecting
a dedicated runner. It preserves the Phase 5 holds and the separate issue
execution and closure qualification gates.
