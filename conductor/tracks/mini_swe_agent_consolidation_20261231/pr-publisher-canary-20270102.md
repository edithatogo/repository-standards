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

## Observed execution

Implementation [PR #903](https://github.com/edithatogo/repository-standards/pull/903)
was received by normal protected squash at
`6d9664f42130e5a86fd80bf2deef98a0c3ebe670`. Final candidate
`6ef88e9ece967fa6864ea698fba4cfa56b508cf2`, tested merge ref
`f060f7ae017ea92cb8fd50d3376602dce4d90524` and received main all have tree
`bcd219764cc6f4d8e17dd3e21fcd0fa279fbc4fb`. No bypass was used.

- [Full policy run 53216006547](https://github.com/edithatogo/repository-standards/actions/runs/53216006547):
  Python 3.15.1, 5,454 tests across 414 passing modules, 179 skips, zero failures,
  errors, crashes or timeouts. Artifact `18432076441` has SHA256
  `b7905f78e4e0045e61ae5797fb22eed38d155ecc7620d03589162071d0aae21b`.
- [Enrolled security run 53216006559](https://github.com/edithatogo/repository-standards/actions/runs/53216006559):
  774 selected/scanned sources, zero skips or unresolved blocking findings;
  94 reviewed admissions. The catalogue remains
  `921625e3d2d591ba4ffff529c0d357f5857b9ad802572f7788e1ebf36c14c0ae`.
- [CodeQL run 53216001985](https://github.com/edithatogo/repository-standards/actions/runs/53216001985):
  both required actions/Python checks passed at the final candidate.

Both publication runs used owner dispatch from that received main, signing
enabled and dry-run false. All model and legacy publication steps were skipped;
each run passed the 15 independent admission/readback tests. A separate reviewer
checked the downloaded archive digest, fixture bytes, action outputs and fresh
GitHub PR/commit/tree/signature observations for each revision.

| Revision | Hosted run | First operation | Replay | PR | Published head | Candidate/published tree |
| --- | --- | --- | --- | --- | --- | --- |
| v1 | [53216916047](https://github.com/edithatogo/repository-standards/actions/runs/53216916047) | `created` | `none`, same head | [904](https://github.com/edithatogo/repository-standards/pull/904) | `e95a3a7f567739d4cd5fdf3f18282d9035655b69` | `b2f5a38870f8f3c08367c72e5f5f5a1c1e8f5c53` |
| v2 | [53217067168](https://github.com/edithatogo/repository-standards/actions/runs/53217067168) | `updated` | `none`, same head | [904](https://github.com/edithatogo/repository-standards/pull/904) | `05671ec68017866422f6ee4210c796440ff307ba` | `88d7d0418c30dc94e688effefc6531ae8f33c76a` |

Archive `18432775797` (v1) has verified SHA256
`019e1f16564cadc1243bc458d72f4a409b7c38f56798a2fb5188ed97578c3b79`;
archive `18430824980` (v2) has verified SHA256
`8dec9c9566a1ec1f0acc1271ce538ff97144a188f3acad3519e94412a251fd9c`.
Each contains `prepared.json`, `first.json`, `replay.json` and the marked PR body.
Both published commits have valid verified signatures and bot authorship. Each
changes only the ten-line fixture; v2 identifies the exact previous v1 head/PR.
In both observed replays, the published head and PR number were unchanged.
The action may still update PR
metadata, so operation `none` does not mean zero remote API writes.

The observed repository-token PR workflows entered `action_required`. After the
reviewed final candidate was marked ready, the signed-in owner explicitly
selected **Approve workflows to run**. Eight workflows then entered attempt 2
with `triggering_actor=edithatogo`. This is explicit workflow approval, and
`automatic_checks_verified` remains false. The originally blocked attempts are
retained as evidence; no close/reopen workaround or access-policy change was used.

### Protected receiving and received no-change

Fixture [PR #904](https://github.com/edithatogo/repository-standards/pull/904)
was received by normal protected squash at
`44f846f489d77cc899aa9412c50812a7988591dc`. The admitted/published candidate,
tested merge ref `645c5e0a658b96a38742eefd02ed3ac9c6587d47` and received main
have the same tree `88d7d0418c30dc94e688effefc6531ae8f33c76a`.
The base was unchanged, all applicable checks passed or were intentionally
skipped, and there were no unresolved review threads. Required checks remained
strict and bound to the GitHub Actions integration; the active ruleset had no
bypass actors. The merge used the exact expected head, without a bypass.

- [Policy run 53217119910, attempt 2](https://github.com/edithatogo/repository-standards/actions/runs/53217119910):
  Python 3.15.1, 5,454 tests, 414 passing modules, 179 skips, zero failures/errors.
  Artifact `18431518662`, verified SHA256
  `20516d2abde9030638de0c1271093d8730b8ec0d0be3a26c820e18e1cf50f76f`.
- [Enrolled security run 53217119977, attempt 2](https://github.com/edithatogo/repository-standards/actions/runs/53217119977):
  774 selected/scanned sources, zero skips, 94 reviewed admissions and no
  unresolved blocking findings. Enforced artifact `18432861874`, verified SHA256
  `36a9f71b5416076b4fdbf523f08d2d93d9fe9d59d4ef78495578336f1652d765`.
  Its source is the tested merge reference above. The unfiltered 147 observations
  remain in artifact `18431603285`, SHA256
  `5b9daec1d34c53a75f8cba1e94d21a43e3df162cebeed4611aba952045f753bb`.
- [CodeQL run 53217115079](https://github.com/edithatogo/repository-standards/actions/runs/53217115079):
  required actions/Python checks passed on the final candidate.

The repository's normal post-merge cleanup removed the canary branch. A fresh
owner dispatch of `v2`, signing enabled and dry-run false, completed successfully
in [run 53217918055](https://github.com/edithatogo/repository-standards/actions/runs/53217918055).
Its `prepared.json` reports `status=no_change`, `publish=false`, an empty patch,
the received source/tree above, no prior branch and no open owned PR. Both action
invocations and their publication readbacks were skipped. The 15 adapter tests
still ran successfully. Fresh GitHub readback found zero open canary PRs and main
unchanged. Artifact `18433240186` has verified SHA256
`cd2481036246981772fdeec7839d4bf2d2bbee8229facb8185dc3722c9887d36`.

The scoped LIB02 canary is therefore qualified. The raw publication receipts
retain their original false receiving/automatic-check flags: they cannot attest
to later events. Conductor's receiving flag is established by the separate
protected-merge and receiving readbacks above. The global track flags remain
false. This result closes the canary item only; it does not replace ordinary
publishers, commission an App or establish unattended triggering, CAS equivalence,
agent repair correctness, conflict publication, consumer rollout or frontier
performance.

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
