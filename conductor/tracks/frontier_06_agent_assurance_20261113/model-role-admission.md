# Model-role admission and reassessment contract — 29 November 2026

Refs #192, F05/F06/F07, merged roadmap #209 and catalogue #210. Base
`3530d88afb2815822af054c8387be9888ba842b0`. This is the narrow offline admission identity and timing slice,
not the paired comparative evaluator; the latter remains with its existing
owner. No second catalogue, inference service, telemetry ledger or writer.
Preserve #196 separate security review, #202 submitted approval and F01/F02/F03
activation gates.

## Scope

The proposed `registry/model-roles.json` records fourteen explicit synthetic
role policies: the eleven existing discovery roles plus CI diagnosis,
privacy/NER and security review from the superseded #211 handoff. Each has a
deterministic baseline, task-specific metric names, and a 30-day initial
reassessment interval. No champion is qualified (all null). Metric names
are planning labels, not implemented metric definitions or acceptance thresholds.
#210 still discovers eleven roles; discovery coverage of the additional
three, curated exact incumbent/seed checks, declared rights/format/size hints
and actual provider compatibility remain separate catalogue-owner work.

The pure decoded-object contract `scripts/model_role_admission.py` requires
exact role, namespaced model ID, immutable revision, asset manifest and
rights/runtime/resource/policy/benchmark/context receipt digests. It compares
with separately supplied expected values; missing evidence or identity
mismatch holds. The caller controls both objects, so equality and digest
syntax establish consistency only, not authenticated evidence, rights approval,
runtime qualification or admission. No remote text, weights, credentials,
filesystem access, network or command execution is introduced.

The reassessment planner accepts one caller-supplied synthetic candidate per
role, independent expected binding, prior evaluation reference and explicit
UTC cutoff. It enumerates every role, holds missing evidence and future
evaluations, detects changed candidate or role-policy hashes, and identifies
expired or absent evaluations. A recent supplied record is explicitly
reported_recent_not_verified, never healthy or qualified. The 30-day interval
is a provisional maximum policy setting, not a measured optimal frequency.
All authority flags remain false, including when identities agree. No
scheduled inference, benchmark execution or model replacement is implemented.

## Tests and acceptance

Python 3.13.5: initial missing-module RED; then 11 focused tests passed and
compileall succeeded. Negative controls include absent/changed role, unknown
champion, invalid cadence, absent rights evidence, wrong role/revision/runtime
digest, unsupported live scope, invalid asset digest, missing/changed/expired
evaluation, future time, role policy drift and cross-role misrouting. Local
focused suite only; complete repository suite requires the qualified hosted
runtime and exact-head CI. Exact locally tested blobs:

- script: 67dc8b418d1384bf42d654c88b905a260223b48e
- tests: e7f4c21d21680351d8bbeba00e0154a92be5aea8
- registry: 6428e49ef53ed3d3709a5fa155d50a2b12bd3d06

## Next gates

1. Qualify the real receiving-main catalogue run and reconcile #211's useful
   suggestions into its canonical producer without duplicate workflows.
2. Verify source-bound rights, full asset/runtime dependency closure, native
   isolated execution and resource limits using the existing F04/F05/F06
   contracts. Authenticate independently sourced expected bindings and actual
   receipt bytes; bind the benchmark cohort, oracle, model revision and policy.
3. Coordinate with the independent paired candidate-review owner and reuse
   #203/#208 and #202 when admitted. Define per-role independent thresholds,
   sample sizes, immutable cohorts, measurement and follow-up contracts.
4. Only after the existing holds and independent runtime gates clear, run
   bounded synthetic champion/challenger evaluations. Schedule reassessment
   monthly and on changed bindings, with explicit failure/coverage accounting.
   Extend to multiple candidates and qualified incumbents only with evidence.
5. Use protected reviewed promotion PRs, independent shadow/canary evidence,
   versioned rollback and monitoring; no model self-approval. Do not claim
   deployment or best-model status from this slice.

## Receiving-main reconciliation with #212 and #214

#212 merged at 7d1bc663f62fc53b8da4232c9a1fb9df70ef703f. The paired evaluator
is canonical for fourteen role/primary quality metric identifiers. Two new
local regression methods reproduced taxonomy disagreement (privacy_ner versus
privacy_detection) and a missed evaluator metric change. The admission planner
now imports ROLE_METRICS from the paired evaluator, the registry uses
privacy_detection, and each role policy hash binds role, policy and canonical
quality metric. Plans expose the corresponding metric name; evaluator metric
drift requires a new review, even when other supplied digests are unchanged.
No second taxonomy or evaluator is introduced. Planning labels in the registry
remain supplemental; actual role oracles and thresholds are unqualified.

#214 merged at 3ff5b08145c9e43a2b9f764ca53eb1c7e95e9c62; only the catalogue compatibility files and #212's
review contract changed on receiving main since the original branch base.
The role admission scope remains four files; the source/test dependencies are
the actual merged paired-maintenance evaluator (blob
439044bfb1be025ecc52f6c8178a07388385ecfa) and paired candidate review (blob
dc2efee50d958fc2dc1ea76168bb9e6ac20fb114). Local Python 3.13.5: both added
regression methods failed before correction; all 13 focused methods and
compileall passed after correction. Exact tested corrected blobs:
- script: a30c787f221e25a74487ec4b0fdf16c38c951181
- tests: 4518a0108eee28be4c24702495223f79e3986604
- registry: 20440eba27f982d6620eb6414f1c435e4986e111

Original check/review receipts are historical. Require fresh exact-head
checks, independent review, and receiving-main verification. No live inference,
admission, benchmark or promotion authorization. #196/#202 holds unchanged.
