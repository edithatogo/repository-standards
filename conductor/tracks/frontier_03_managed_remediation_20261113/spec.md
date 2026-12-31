# Specification — Bounded GitHub App remediation control plane

## Requirement and contract
Turn the existing plan-only managed remediation into a safe, auditable PR writer with single-writer ownership, short-lived least-privilege GitHub App tokens and explicit no-force semantics. Do not enable arbitrary writes or auto-merge until canary and rollback tests pass.

## Acceptance criteria
Apply mode initially fails closed; canary acceptance proves no direct-to-main writes, no loss of local changes, no duplicate PRs, no privilege escalation and safe idempotent retry. Live rollout proceeds only after passing independent checks.

## Boundaries and dependencies
- frontier_01_evidence_inventory_20261113
- frontier_02_enforcement_20261113

## Policy ownership
Central standards controls and evidence contracts only; consumer repositories retain their own product behavior, scientific correctness, and stronger controls. Write authority is separately gated. Never count scheduled/queued/unobserved checks as passed.

## Conflict detection and residual handoff

The 31 December increment must prove local journal persistence using the existing
`PrivateRef`/`Hosted` transitions and native Git, with separate producer and
receiving processes. A consumed attempt must survive process loss; ambiguous
acknowledgements must use readback; an unsealed checkpoint must refuse execution;
reopening missing or rolled-back state must never provision an empty ledger.
Retained candidates require independent behavior and freshness checks after the
producer exits. This component qualification depends on F06's exact-input
executor and F04's receiving contract. Authored provider metadata and local
filesystem persistence do not satisfy commissioned private transport, off-host
durability, the failed #24 predicate or writer activation.

The [29 December F03/F06 requirements](../frontier_06_agent_assurance_20261113/conflict-detection-first-20261229.md)
define MoSCoW acceptance and the intended workflow. Observe the declared scope
on every conflict-controller run before durable retry-state dependencies; keep
clear, unknown and held outcomes distinct. Reuse deterministic preparation and
bind residual handoffs to exact inputs. Executable consumption, independent
verification, commissioned publication and estate rollout retain separate gates.

Consumption must be confirmed by the existing private journal before any runtime
callback. Candidate export must survive producer cleanup with exact native
commit, tree, parents, source and digest identities. Independent receiving runs
frozen consumer checks between fresh head/base observations and preserves stale
candidates as superseded. It does not commission a writer. The owned-branch
repair-PR alternative has a separate snapshot contract and cannot qualify the
failed atomic dual-ref transaction in #24.

Ordinary owner-directed protected receiving of implementation or caller PRs is
evidence for those exact changes. It does not qualify an unattended repair-PR
writer or the failed dual-ref transaction. Adopt only the actual received
policy producer revision, then validate the complete combined consumer source.

Evaluate caller coverage within its actual policy epoch. Received #856 retires
the central direct PR-target caller; preserve that decision and record immediate
PR-event coverage as incomplete until an allowed replacement actually executes.
Historical PR-target witnesses cannot certify the new configuration. Preserve
all-branch push, named CI completion, schedule and dispatch behavior. Source
receiving, provider policy readback and actual execution remain separate; a
queued or cancelled zero-job observer supplies no detection evidence.

Use a genuine eligible consumer fixture for the repair-PR alternative. Preserve
its required gate and independently frozen behavioral command, exact source and
candidate identities, current input observations and received tree. Passing a
checker-prerequisite PR is not evidence that a retained repair candidate was
published or that a writer has been commissioned. Source and native evidence
prerequisites may be received independently while that lifecycle remains held.

The ordinary consumer must expose actual behavior from its declared input.
Freeze its complete trusted source closure independently from the candidate.
For an authored merge witness, bind the expected combined changes and unrelated
source preservation separately from generic consumer validity. A candidate can
have the correct passenger count while dropping an intended passenger edit;
that candidate must fail the independent merge-intent check. Local native
receiving, hosted consumer checks and hosted retained-bundle receiving remain
distinct evidence levels.

For the fixed isolated hosted lifecycle, independently authenticate the original
handoff before preparation, retain both accepted and refused authored candidates,
and bind preparation and stale receiving to the same central commit and tree.
An unrelated central update between those steps requires a fresh preparation;
it cannot be treated as the intended source-change experiment. Do not advance
the controlled source until the original preparation artifact is retained and
verified. A workflow skipped by its manual guard gives no lifecycle credit.

Provider issue state and workflow summaries are not qualification evidence.
An accidental issue closure must be reconciled without discarding the original
failed transaction or inferring writer admission. Missing dispatch capability
must remain an access prerequisite; do not weaken owner, event or main guards.

Report-only telemetry must not change durable queue bytes, attempt accounting,
work selection or callback error handling. When a controller source change
changes its policy identity, preserve prior charged records and superseded
handoffs. Require a current-policy handoff before preparing another candidate;
do not conceal a source-identity change to avoid bounded re-preparation.

Queue publication confirmation may perform at most three receiving observations,
with existing transport retry limits retained. Mutate the ref once only; permit
additional observations solely while the exact old parent is visible. Require
an actual commit ref with the exact proposed SHA. Retain parent, candidate
commit/tree and observed identities. A different or malformed ref and exhausted
confirmation remain held; invalidate uncertain cached state and require a fresh
successful load before another publication. Later queue advancement cannot
retroactively turn a failed producer artifact into a persisted handoff.
