# F03 — fail-closed managed-remediation inspection planning

Refs #192, #24, #69 and the existing F03 additive contract and ledger. No
new control plane, dependency, model or writer. The previous CLI
reported automerge_eligible=true from a legacy audit violation alone,
even though the audit did not independently establish exact target
identity, complete effective path inventory, inherited defaults,
applicability or stable checks. This is a false eligibility signal.

The existing CLI now retains the plan-only route but always denies
automerge and writes and explicitly does not verify the snapshot. It
requires a matching inventory denominator, distinct case-insensitive
repository identities, bounded input and batch size (1–100), and
consistent false observations for the relevant controls. Unavailable
and inconsistent rows are counted as held, rather than eligible.
AGENTS aliases map to one inspection item. Deterministic order and
explicit held/no-managed-gap/candidate/deferred counts support
reconciliation. The alphabetic order is reproducibility, not a
risk-based priority or fair long-term scheduling claim. No-managed-gap
means no reported relevant gap in this input, not repository conformance.
The legacy audit is still not proof of complete or fresh observations.
Proposals are hints for further inspection; the existing exact additive
plan contract, inherited-community auditor, reservation ledger,
independent verification and App scope gates remain mandatory.

The existing manual workflow now refuses apply requests before token
acquisition, runs its planning job only on main, does not persist checkout
credentials, and uploads only aggregate summary counts. Detailed audit,
simulation and inspection plans remain in the ephemeral job workspace.
The aggregate file contains no repository identities or operations.
This is not full qualification of the legacy collector/logs, credential
scope, or production storage; do not dispatch it against private estate
data until those existing gates are satisfied. No permissions expanded,
no App credential minted in this increment, no live audit or dispatch.

Local Python 3.13.5/PyYAML 6.0.3: reproduced old CLI false automerge
eligibility and failed summary/hold tests; separate workflow-structure
RED reproduced missing main guard. All seven focused methods passed
after correction; compileall passed. Test source blob
b14e48677fe68c33873f06eb296f102cd4185660, planner blob
badea9f1d012b3a179673f2cd9e2f55189eb7287, workflow blob
b113f87dbc582308bf0b860057c850773474c3fe. Exact local/remote blob
parity required. Full hosted policy, independent exact-head code review
and receiving checks remain separate. This is an advisory improvement
to the existing community, documentation and dependency-configuration
planning route, not actual remediation or qualified remote rollback.
