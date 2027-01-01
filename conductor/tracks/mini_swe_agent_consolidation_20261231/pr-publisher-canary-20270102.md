# LIB02 ordinary maintenance publisher canary — 2 January 2027

## Scope and authority

The owner's instruction is to proceed with a bounded
`peter-evans/create-pull-request` canary for ordinary maintenance publishers.
This is AM-WP3 in the existing mini-SWE track. It qualifies one maintained
action's mechanics before any migration of the eight ordinary publishers.
The root integrator owns the compiler, new canary adapter/tests, generated
Setup Validator workflow and these track/docs updates. Reviews are read-only.

Baseline: `edithatogo/repository-standards`, repository ID `1318044577`, owner ID
`15080672`, public/non-fork/active, main
`43703238b11770da4c82a49525fe6802ffa8aa40`, tree
`081953d1fb333c6a713a38ee844f83f861fa7bd4`. No overlapping open candidate was
observed at intake. `metadata.json.library_replacements.LIB02` owns mutable
readiness; this document records the contract and execution evidence.

## Component decision

- Action: `peter-evans/create-pull-request@9f65713476493cc4f5e5936bffc153e912e103d6`,
  [immutable v8.1.6 release](https://github.com/peter-evans/create-pull-request/releases/tag/v8.1.6).
- License/runtime: MIT, bundled JavaScript on Node 24, runner >= 2.327.1.
  The canary adds no pip/npm installation. Its policy adapter is stdlib and
  reuses `local_agent_maintenance.validate_candidate_diff` and `_github_api`.
- Trial: existing `agent-setup-validator.yml`, input `publisher_canary=v1|v2`;
  empty retains the normal agent. No new workflow, scheduler or model service.
- Target: branch `agent/maintenance-lib02-publisher-canary`; exact allowed file
  `docs/maintenance-publisher-canary.md`; one bot-owned marked draft PR.
- Auth: repository `GITHUB_TOKEN`, contents/PR write only. The broader estate
  `GH_PAT` is excluded by the existing scoped-writer credential contract.
- Writes: the maintained action alone owns GitHub branch/commit/PR operations.
  The adapter performs GET observations and constructs the local fixed fixture.
- Deletion/rollout: action branch deletion disabled; normal received-branch
  cleanup may occur after protected merge. No fleet or consumer activation.

The handwritten `_build_publish_script` remains for normal roles pending this
qualification and the credential/concurrency decisions below. Gross publisher
lines deleted at this stage: **0**. The new adapter/tests are canary assurance
support, not a claimed reduction in production custom code.

## Preserved contracts and limitations

Owner-only manual dispatch from the received default branch is checked against
live repository identity and base, including the actual rerun initiator. The
complete candidate must match the frozen single-file oracle, pass the existing
path/type/size/diff guard, and preserve the admitted source, base, patch and tree.
Each action is preceded by a fresh base/owned-head check and followed by independent
branch/PR/tree/signature readback. Replay binds the first verified head, discards
only the disposable unsigned local action ref and requires the same PR/head.
Receipt digests pass through step outputs; failures remain failures and are
uploaded with any earlier snapshots. No-change and dry-run do not call the action.
The no-change assertion qualifies this adapter's skip, not upstream branch cleanup.

Current [GitHub token documentation](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)
says repository-token PR opened/synchronize/reopened events create approval-required
runs; push still does not trigger workflows. Explicitly approving actual PR
checks can qualify normal protected receiving in this trial. It does not close
the dedicated App or unattended-triggering gate. Historical App check-config
run [52237201261](https://github.com/edithatogo/repository-standards/actions/runs/52237201261)
failed `pr_writer_identity_unconfigured`; no successful commissioning was found
in the dispatch inventory examined at intake. Current secret values are unknown.

The action's [signed ref update](https://github.com/peter-evans/create-pull-request/blob/9f65713476493cc4f5e5936bffc153e912e103d6/src/github-helper.ts)
uses `force: true` without an expected old head; its unsigned lease is relative
to its own fresh fetch. External pre/post checks cannot make either equivalent
to the earlier admitted-head compare-and-swap contract. This single-writer
experiment uses a stable concurrency key, no cancellation, a dedicated owned
branch and `maintainer-can-modify: false`. Wider publication remains gated on
an explicit concurrency decision. No conflict-path equivalence is asserted.

## Qualification sequence

1. Receive the compiler/adapter/workflow through current policy and security
   gates, with independent source reviews and exact source/tree evidence.
2. Dispatch `v1`, signing enabled, dry-run false. Observe first creation and
   same-run replay selecting the same PR and head; retain the run artifact.
3. Dispatch `v2` from the same current base. Observe the same PR with the new
   expected tree/head and unchanged head on replay.
4. Preserve negative admission tests: incorrect fixture, extra/protected paths,
   dirty or precommitted source, stale base/head, wrong repository/PR identity,
   duplicate targets, missing/changed receipt, wrong published tree/signature.
5. Mark the final candidate ready and explicitly approve/trigger applicable PR
   checks if required. Verify actual event/head/tested tree, required names,
   enrolled security, unresolved threads, strict base freshness and normal merge.
6. Read back receiving main, then repeat `v2`: no diff, no action call, no new PR.

Local tests and final hosted results are recorded under LIB02 in metadata.
The local sandbox's known Unix-socket failures must not be relabelled as passes;
the full hosted policy gate remains the authoritative full-suite result.

## Rollback and remaining gates

Empty `publisher_canary` immediately selects the existing ordinary workflow.
Revert this bounded source change if the experiment is withdrawn. Preserve
failed run artifacts, reconcile an orphan branch explicitly, and never overwrite
an unexplained branch/PR. A mismatched published tree is a failed canary and must
not be received; post-readback is detection, not an atomic prevention guarantee.

Ordinary publisher replacement, dedicated App identity/automatic required checks,
CAS-equivalent publication policy, independent agent repair correctness, one
public consumer and estate expansion remain open. Global hosted/fleet/frontier
readiness flags are not inferred from this component experiment.
