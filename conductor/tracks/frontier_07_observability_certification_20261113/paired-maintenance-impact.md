# Paired maintenance impact qualification — 29 November 2026

Refs #69, #192, F03, F04, F06 and F07. This increment is independent of
the outstanding #196 security review and #202 review. It does not replace
the candidate monthly aggregator in #202 or claim actual operational logging.

## Implemented increment

`scripts/paired_maintenance_evaluation.py` compares two decision arms over
one independently supplied frozen synthetic cohort. It reports overall and
task-stratified counts, paired improvements/regressions, decision coverage,
false acceptance/rejection and known paired resource differences. Missing
and abstained decisions remain visible; missing measurements are never zero.
The cohort hash identifies the supplied case set, not its provenance.
No private input, model execution, deployment or promotion is authorized.

Seven focused unittest methods passed locally on Python 3.13.5 following
a missing-module RED run. Tested Git blobs:
- module: 439044bfb1be025ecc52f6c8178a07388385ecfa
- tests: 57bf7a77a4a98b108c7d452a4d4e18f286ec6483

Full qualified Python 3.15.2 policy CI, independent review and receiving-main
checks remain required. The synthetic interface is a decoded-object contract,
not a trusted input parser, authenticated evidence collector or operational metric.

## Remaining execution sequence and gates

1. Resolve #196 distinct security-review receipt, #202 exact-head independent
   approval, applicable checks and current-base verification. Do not substitute
   a comment, self-review, or historical green checks for the required receipt.
2. Qualify the actual pinned runtime and dependency closure on isolated hosted
   canaries. Demonstrate filesystem/network boundaries, resource caps, timeout
   and process cleanup with negative controls. Preserve synthetic-only scope.
3. Run pre-registered, held-out synthetic cohorts for conflict repair, CI
   diagnosis, retrieval and adversarial cases against deterministic baselines.
   Bind cohort, label source, policy, model asset and runtime digests to receipts.
   Evaluate repairs using independent tests, not candidate-generated verdicts.
4. Qualify the least-privilege App in a disposable repository, using the
   existing F03 plan/reservation ledger and F04 evidence checks. Require
   stale-base refusal, scope denial, duplicate suppression, rollback and
   protected native integration; no main writes, rule weakening or automatic
   activation. F01/F02 remain prerequisites.
5. Add task-specific adapters only where deterministic tools are insufficient:
   dependency updates, documentation, review responses, bounded issues,
   community files, quality and tests. Each has its own risk/ownership policy,
   independent acceptance criteria, abstention, and rollback.
6. Extend the #202 monthly aggregation with authenticated observation receipts,
   access-controlled append-only retention, versioned task/model/policy cohorts,
   deduplicated attempts and explicit outcome/follow-up windows. Capture
   false accepts, escaped defects, reverts, time-to-resolution, human effort,
   runner consumption and measured cost. Missing observations never imply
   zero harm or zero cost. Keep private artifacts and repository identities
   out of public outputs.
7. Use matched synthetic evaluations and opt-in controlled pilots to compare
   champion/challenger performance. Freeze held-out datasets, separate tuning
   from evaluation, require uncertainty and adequate sample sizes, and measure
   regressions and safety before efficiency. Changes to model, runtime,
   policy or corpus invalidate the corresponding qualification. No automatic
   model substitution. Promotion remains an independent policy decision.
8. Group recurring validated failure classes across repositories using
   privacy-safe structured signatures; test candidate preventive controls
   against affected archetypes, measure recurrence before/after against a
   comparison cohort, and track unintended effects. Prefer reusable controls
   to repeated per-repository patches.
9. Progress from read-only observations to disposable canaries to a
   specifically approved opt-in pilot and risk-tiered rollout. Suspend on
   harmful acceptance, unexpected mutation, stale/unknown verification,
   degraded coverage or other predeclared safety limit; require independently
   verified recovery and rollback before resumption.

No workstream is closed by this note. Existing track owners, holds, deployment
and review requirements remain unchanged. Record live outcomes only once
collection and provenance have been qualified.
