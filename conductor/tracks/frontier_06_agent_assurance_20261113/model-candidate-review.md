# Paired model candidate review — synthetic contract

Issue #192 / F06, F07; complementary to #209 and the catalogue owner in #210. Do not introduce a second catalogue scheduler. The superseded #211 remains historical evidence only.

## Scope

The candidate-review contract reuses the paired maintenance evaluator. Fourteen roles: embedding, reranking, decision, NLI, coding, language, reasoning, graph, world, vision, verification, CI diagnosis, privacy detection, security review. Each has a named normalized per-case quality metric supplied by an external oracle, separate from binary decision labels. No native retrieval, ranking, NER or coding metric computation is provided here.

Compare a candidate against the deterministic baseline and, when preregistered, the incumbent; use the same frozen case cohort, policy, expected manifest digests and context. Require positive and negative cases, no missing/abstained binary decisions, complete paired quality and runner/cost data, no unsafe acceptances or binary regressions, current observations, and cohort-level runner/cost limits. For each comparator, require the caller-specified positive mean quality improvement or non-negative mean quality with minimum total cost saving. Report quality improvements and regressions separately. Abstention currently holds the synthetic review. Policies must be preregistered; small synthetic fixtures are not adequate real-world evidence.

Digests bind the supplied context and observations, not their authenticity. There is no independent label or manifest verification, trusted timestamp, statistical inference, model execution, recurring benchmark scheduler, deployment, credential use or write permission. Every result explicitly denies promotion and write authority. A favourable result is only eligibility for further synthetic review.

## Intended execution gates (not authorized by this change)

- Reconcile catalogue output into a single candidate registry; inspect actual licences, revisions, safe formats and resource fit. Watch weekly and on material upstream changes.
- Once existing security/review holds clear, qualify isolated pinned CPU/GPU runtimes, transitive dependencies, resource ceilings, network/filesystem isolation and cleanup. Run role-specific independent oracles against preregistered, versioned, adequately powered held-out and adversarial cohorts. Preserve provenance and uncertainty, per-run resource metrics and delayed outcomes.
- Schedule monthly champion/challenger evaluation plus triggered runs when a relevant model, runtime, dataset or policy changes. Review both accuracy and costs against deterministic and incumbent arms; keep all failed/held runs and missingness. Requalify on drift, dependency/licence changes, expired evidence, or regressions.
- Only after authenticated independent qualification, approved private retention and writer/rollback canaries, propose reviewed model-pin PRs; test downstream consumers, canary and roll back or suspend on adverse outcomes. Never silently replace an incumbent based on popularity or a model-card score.
- Preserve #196 distinct security review and #202 exact-head independent submitted approval. No inference experiment, privileged writer, live data replay, automated promotion or estate rollout is performed. F01 credential and persistent storage gates remain.

## Evidence

16 focused tests passed locally on Python 3.13.5 against the exact paired evaluator blob 439044bfb1be025ecc52f6c8178a07388385ecfa. Initial missing-module RED, followed by additional RED for manifest identity and positive-case minima. Compile checks passed. Full hosted suite and independent exact-head review are separate gates.
