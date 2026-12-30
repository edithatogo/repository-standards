# Estate automation: one intake, existing delivery paths

31 December 2026 · F03 (#192) with F06/D03 verification. Extend the
[issue lifecycle](issue-lifecycle-20261216.md) and [cumulative service](../../../docs/cumulative-maintenance.md);
don't create another queue, credential, scheduler, updater or model registry.
This is the implementation checklist. #192 owns mutable commissioning state.

## Rollout order and acceptance

- [~] **Intake.** Reuse the public inventory rotation and existing GitHub client.
  Route open issues to native recipes, Conductor, explicit hold or residual
  assessment. Project only numeric IDs, source bindings, fixed vocabulary
  and counts. Account for skipped, changed and incomplete reads. Test against
  public observations; no issue body, comment or arbitrary label in logs.
- [~] **Decision and ranking.** Pair a single current-issue intent question
  against an isolated control; compare same-scope duplicate ranking on fixed
  candidates. Reuse [D03](../frontier_06_agent_assurance_20261113/d03-prompt-panels-20261229.md).
  Freeze development prompts, preserve abstentions and native zero-call controls.
  Require independent family splits, accuracy/coverage, calibration, rank quality,
  latency and cost before promotion. Never infer permission from a score.
- [ ] **Receive and fan out.** Run independent review, protected PR checks and
  a natural main observation. Compare enrolled and public previews, exercise
  one actual consumer, then expand healthy reversible batches under the existing
  rollout contract. Verify actual head, resulting tree, native checks and
  rollback. Preserve failed originals. A preview isn't an installation.
- [ ] **Progress autonomously.** Reobserve the selected issue and all comments,
  current base, overlapping PRs and exact acceptance. Reuse the private claim,
  one bounded worker, independent check, same-branch repair and verified closure.
  Link partial criteria as sub-issues/dependencies where available; don't close
  dashboards, parents or held items. Prove stale, duplicate and lost-response
  handling before commissioning a new writer. Keep #24 separate.
- [ ] **Improve the producer.** Group recurring defects by capability and
  failure signature. Turn each repeat into a minimal failing fixture, compare
  the shared fix against the unchanged baseline with maintenance_metrics and
  maintenance_followup, then propagate the received pin. Track eligible,
  attempted, verified, repeated and regressed changes, time and interventions
  per acceptance. Pause or roll back the failing capability, not unrelated work.

## Local implementation evidence (not commissioning)

On the first 31 December local rotation, inventory and intake ran in 66 and 58
seconds respectively on `3bca44e`. The 23 observed repositories included one
disabled tracker. Of 481 open issues, 113 routed to Conductor, 98 to package
review, 32 to quality, 20 to dashboards, five to holds, four to taxonomy,
one to test acceleration and 208 to residual assessment. None triggered a
model or write. These are routing counts, not accuracy or resolved issues.

A subsequent read-only comparison used the same issue observations for both
routers across all five local rotation slots. Of 87 targets, 84 had open
trackers and three had disabled trackers. One target changed during the replay
and was reobserved at its new tip. Across 1,021 open issues, residual leads
fell from 487 to 262: 151 routed to linked GitHub work and 74 to Conductor.
Existing open blockers moved 99 package or track leads to hold. A fresh
source-digest comparison of all 336 affected or unmatched local-path leads
agreed after tightening path matching. No inference, writes, or downstream
enrollment ran. These are observed dispositions, not adjudicated outcomes.

The [runbook](../../../docs/cumulative-maintenance.md#roll-out-centrally-first)
maps the artifact to existing verification and rollout commands. The
`ef77d78` observer preview rendered two PelicanBench files against `7c74c23`;
that preview did not deploy.

The existing PelicanBench caller at `7c74c23` also supplied a real scheduled
[observation](https://github.com/edithatogo/pelican-bench/actions/runs/52823072271)
(attempt 1, reusable pin `b95483b`). Both managed files matched the received
producer, all required observer steps passed, and the original artifact's
digest and queue-to-receipt binding matched. The open-PR inventory was complete
and empty, so there was no task. This proves receipt of read-only observation,
not native product checks, estate-intake deployment or repair. General repository
governance remains under review. Re-render only at a chosen received pin.

Run `python -B scripts/issue_prompt_pairs.py` offline. The v2 P12 comparison
holds the single intent question fixed with and without candidate context.
The P08/R03 scope instruction and an unregistered word-overlap control see
the same IDs and documents in the same order. The frozen development input
produces 16 intent and 64 ranking pairs without inference. These comparisons
are separate experiments, not permission to rank after abstention.

Compare the reranker against deterministic token overlap using **the same
evidence** (title and body) as well as the original title-only baseline.
Reuse the D03 tokenizer, exact Jaccard scores, stable tie order and evaluator
without modifying its frozen wave. Keep no-match families out of rank metrics
but count them explicitly. On the authored draft reference, title-only overlap
ranked the match first in 6 of 12 families; title plus body ranked it first in
11 of 12. Four no-match families were counted separately. These exposed cases
are not holdout evidence. Do not use the draft reference in a prompt, infer
duplicate truth from rank, or claim retrieval performance on a fixed pool.

Two separate source-only assistant reviews agreed on 63 of 64 development
relations and on all 12 same-scope matches. They both read 17 draft
broader/narrower relations as related but distinct. They disagreed on whether
one broad release-history audit commits to the narrower correction; retain
that as indeterminate for containment analysis. This is a development review,
not expert adjudication, accuracy evidence or an independent holdout.

For the next matched reranker comparison, keep R03 frozen and test one change:
“Prefer candidates whose completion would satisfy the requested deliverable at
the same scope. Shared topic, a broader review or a partial fix is not enough.”
Compare against the same title-and-body lexical control. Measure rank separately
from a no-match decision; any no-match threshold needs separate calibration.
Keep the intent question isolated to the current issue. Do not change the
registered prompts, runtime route or thresholds from this review.

## Routing contract

Use repository defaults, shared Renovate presets, pinned reusable workflows,
native check suites, CodeQL/dependency alerts, rulesets and protected merge
queues where supported. Check availability, provider scope and cost, rather
than installing duplicate bots. Use issue forms, labels and linked work for
triage; Projects or milestones may display state, never authorize it. Use
Actions summaries and retained artifacts for diagnosis. Don't coalesce
same-head observations unless their complete decision inputs still match.

Before residual assessment, look for GitHub dependency holds, parent and
sub-issue relationships and owner references to local Conductor tracks.
Use existing linked work first. Do not follow a supplied URL, infer completion
from counts or trust an issue to identify an executable path.

A lead is not a claim. Use existing CI recovery for failed runs, conformance
and adoption previews for checklist work, the conflict controller for PRs,
and the trusted issue coordinator only for enrolled packages. One residual
question or one bounded edit per model invocation; treat text as inert data,
never commands. Keep stable refusals and ambiguous remote writes out of the
model/retry path. Record the blocker, next check, owner, remaining budget and
independent evidence needed to resume. Derive retry budgets from the durable
controller, not the daily observation. No new private access, spend or self-approval.
