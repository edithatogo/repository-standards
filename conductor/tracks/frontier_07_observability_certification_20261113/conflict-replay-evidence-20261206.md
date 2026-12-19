# F07 fixed-candidate conflict replay evidence — 6 December 2026

Refs #192, #311, #321, #322 and F04/F06/F07. Reuse the existing
paired_maintenance_evaluation module and its decision/resource measures,
not a new evaluator or a competing scheduler. This is a bounded synthetic
decoded-object adapter, not historical data acquisition, adjudication,
actual model execution, repair, authority or promotion.

Each frozen case binds repository/PR (or default branch) identity,
ancestor/head/base, fixed candidate and oracle SHA-256, exact event, replay
route and reference label. The same candidate is judged by both arms.
Changing any field invalidates old observations. Reject duplicate exact
candidate/event identities, including relabelled or re-oracled duplicates.
A default-branch case binds equal head/base and its specific push, schedule
or dispatch event. An observed push success is never a schedule recovery.

The existing paired evaluator supplies safety, abstention, coverage, paired
correctness and known-only runner, maintenance and cost measures. This
adapter separately accounts for synthetic accepted repairs, known unsafe
acceptances, failed/missing verification, missing follow-up, post-replay
regressions and verified fixture recoveries by event. A verified fixture
repair requires safe reference, accepted decision, simulated verification
and follow-up success, and a known conforming call count. It is never
evidence of actual integration. Baseline permits zero calls. Challenger
permits at most one on an eligible semantic residual; deterministic success
and hard holds require zero. Violations are retained, not dropped. No
absent call/resource/verification evidence is inferred to be zero.

Case labels, digests and outcome observations remain caller-supplied; this
adapter cannot prove independence, authenticity, real recovery, or model
admission. The cohort is fixed-candidate screening, not generative repair
benchmarking. A future historical/public replay cohort needs separately
verified rights, frozen repository-disjoint splits, independently adjudicated
semantic oracles, exact replay provenance, and actual deterministic baseline
and recovery observations. F06 #313/#316 remain separate research; do not use
the same fixtures as a purported independent holdout. The F07 existing
maintenance_followup contract governs longitudinal observations.

Test-only #324 at b44c087dab1f4ff3b15fadf60627140b0d836283 produced the intended
missing-function import error in [hosted policy RED](https://github.com/edithatogo/repository-standards/actions/runs/47595035901/job/145909919634):
1,650 tests, one error, 39 existing skips. Exact-head hosted GREEN and
independent review remain required. No change to the existing writer,
scheduler, production permissions, #323 owner paths, live routing, model
execution, release or consumer deployment.

## Reviewed producer-pin preservation

The first implemented head 3754cabd32dd635103b059496a7c780e1bc9e488 ran
1,660 tests in [policy CI](https://github.com/edithatogo/repository-standards/actions/runs/47595316361):
one failure, 39 existing skips. The catalogue evidence test correctly refused
the changed pinned producer blob. The estate-conformance validation run
47595316336 failed the same check. Preserve the reviewed core evaluator
blob 439044bfb1be025ecc52f6c8178a07388385ecfa byte-for-byte and relocate the
replay-specific adapter to scripts/conflict_replay_evidence.py, which imports
and calls the existing evaluator. No pin refresh, changed producer semantics,
or policy exemption. Receive #322 main 1f8b6c2d4dc51a5e6c9a3d8966565b81af4e2ae0
and require fresh exact-head qualification and review.
