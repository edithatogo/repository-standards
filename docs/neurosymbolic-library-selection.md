# Neuro-symbolic library selection: Rust-first assessment

Source review 14 December 2026; native follow-up 15 December 2026. Nine libraries received source inspection; Lemmalog also received the two bounded native conformance experiments recorded below. No security, clinical or performance qualification is claimed. Commit pins identify the inspected source; a recent commit or dependency declaration does not mean a package is qualified.

## Decision

Keep the existing qualified domain runtime as the default. Select a formalism before a package. None of these nine libraries should become a mandatory universal backend.

For a demonstrated RDF or stream-window reasoning requirement, **Kolibrie core without the ml feature** is the strongest inspected Rust candidate, subject to its MPL-2.0 licence and per-mode proof/retraction limits. For a small agent/evidence memory, **Lemmalog default incremental provenance is rejected as an authority** after four source-freshness failures in the bounded native experiment. Explicit full invalidation repaired only selected flat fixtures. A separate fresh-rebuild experiment then failed two of four recursive source-union tests, so the pinned full-recompute profile is also rejected for complete source attribution. For a learning task that needs gradients through Datalog, **Scallop** is the primary bounded experiment candidate, with nightly-build and approximation costs recorded. These are different choices for different contracts, not a recommendation to add all three.

StateSet NSR is deferred because its current published licence is BUSL-1.1 and its advertised upstream source was inaccessible. Python packages remain task-specific research/reference environments where their formalism is useful.

## Verified comparison

| Library | Formalism and neural integration | Rust/build/licence facts | Proposed status |
|---|---|---|---|
| [Scallop](https://github.com/scallop-lang/scallop) | Datalog with recursion, stratified negation and configurable provenance semirings; discrete, probabilistic and differentiable modes. Differentiable provenance computes weighted-model-count derivatives; scallopy integrates with PyTorch. Top-k proof selection bounds retained explanations and can approximate full probabilities/gradients. | Rust core rlib exists. Reviewed core enables nightly min_specialization; Python neural bridge is a separate cdylib, not proof that every neural workflow is Python-free. Licence: MIT. | Use only for a bounded differentiable-Datalog experiment when gradients through reasoning are required. Do not replace exact judgment gates with approximate top-k probabilities. |
| [Kolibrie](https://github.com/StreamIntelligenceLab/Kolibrie) | Rust RDF/SPARQL/N3/Datalog and stream-window reasoning. Current source includes proof materialisation, probabilistic SDD provenance and DRed variants. Actual wmc_gradient and MlpNeuralPredicate::surrogate_backward APIs exist. The MLP currently implements explicit gradient/optimizer steps; this is not a general differentiable-logic guarantee. | Stable Rust, declared MSRV 1.85. kolibrie default features are empty; ml feature enables its ml crate plus PyO3. The ml crate also imports Candle, so a native tensor component does not make the packaged ml feature Python-free. Licence: MPL-2.0. | Strongest inspected candidate for a demonstrated Rust RDF/streaming requirement. Prefer core without ml for the first experiment; do not adopt as a portfolio-wide engine. |
| [Lemmalog](https://github.com/JordyZomer/lemmalog) | Stratified semi-naive Datalog with customizable annotation carrier; default confidence product/max and source-id sets; temporal columns and scoped recomputation. Extractor/embedding integration is separate from inference. Cargo mcp is JSON transport; llm adds real model calls. Default confidence arithmetic is not autodiff or calibrated probability. | Rust library, MIT; pinned native build with default features disabled compiled no transitive crate. llm and mcp remained off. Cargo version 0.2.0; size/latency not measured. | Reject default incremental provenance as source-receipt or claim-invalidation authority: 8 passes, 4 source-freshness failures. Full invalidation repaired selected flat fixtures only; separate fresh-rebuild tests returned 2 passes / 2 source-union failures. No consumer engine admitted. |
| [StateSet NSR](https://github.com/stateset/stateset-nsr) | Published 0.7.1 documentation describes a broad recursive neural-symbolic framework plus a grounded authorization/rule engine; this is not a single interchangeable Datalog formalism. Documentation says default perception is deterministic/demo-oriented and real neural backends/checkpoints must be configured. No general end-to-end gradient contract was independently verified. | Rust library/modules verified in published lib.rs. Advertised upstream GitHub URL returned 404; full pinned source/build footprint could not be verified. Docs list server as a default feature. Licence: BUSL-1.1; published change date 2028-12-08 to Apache-2.0. | Defer as a standard dependency. Resolve canonical source access and licence fit first; do not call current BUSL software Apache-2.0 or equate demo backends with trained neural inference. |
| [DeepProbLog](https://github.com/ML-KULeuven/deepproblog) | ProbLog distribution semantics with neural predicates and weighted model counting. GraphSemiring uses Torch values and backward propagation through proof probabilities. Exact and approximate engines are distinct. | Python/Torch/ProbLog/PySDD stack, not a native Rust library. PySwip/SWI is needed by the approximate engine; it is an optional approximate extra, not required for all inference. Licence: Apache-2.0. | Keep as an isolated probabilistic reference when that semantics is needed; do not port existing Rust runtime around it merely to standardize a framework. |
| [NeurASP](https://github.com/azreasoners/NeurASP) | Neural probabilities over ASP atoms with stable-model semantics and hard answer-set constraints. Actual exact/sampling gradient paths compute gradients using stable models and feed them to Torch backward; Clingo remains the discrete solver. | Python, Torch and Clingo; no native Rust library. Current source is active, but installation examples name older Python/Clingo/Torch versions. No GitHub releases observed. Licence: Unresolved: no licence file in reviewed recursive tree or headers. | Do not add until the licence is resolved. Consider later only for a demonstrated ASP-constrained learning problem. |
| [LTNtorch](https://github.com/tommasocarraro/LTNtorch) | Logic Tensor Networks: fuzzy first-order logic grounded in tensors, with selected fuzzy connectives and quantifier aggregation. Torch differentiable satisfaction objectives. A high satisfaction score is not an exact proof or hard safety constraint; truth degree is not automatically probability. | Python/Torch/NumPy, not a Rust reasoning runtime. Latest observed default-branch commit and release 1.0.2 are 2024-10-02. Licence: MIT. | Optional experiment for training regularization only; retain an exact downstream decision validator. |
| [PyReason](https://github.com/lab-v2/pyreason) | Temporal annotated graph logic with interval truth bounds and configurable open/closed-world handling. Neural outputs can supply annotations; inspected core is interval/fixpoint reasoning, not evidence of general autograd through rules. | Python/Numba/NumPy plus graph/data packages. setup supports Python >=3.8,<3.14; Torch is listed in requirements but not mandatory setup install_requires. JIT startup must be measured separately. Licence: BSD-2-Clause in LICENSE.md; setup.py says BSD-3-Clause inconsistently. | Useful isolated comparison for interval uncertainty and temporal semantics; no reason to make this the default Rust service dependency. |
| [DomiKnowS](https://github.com/HLR/DomiKnowS) | Conceptual domain graphs with declarative constraints and several learning/inference strategies: fuzzy losses, exact semantic-loss circuits and ILP. Torch learning can use t-norm or WMC-based semantic losses. Discrete ILP inference coexists with these routes; it does not universally avoid solvers. | Python >=3.12 in pyproject, broad Torch/NLP stack and nonoptional gurobipy>=12.0.3. Optional PySDD semantic-loss extra. No native Rust library. Licence: MIT declared in the reviewed setup.py; MIT text, copyright 2019 HLR, is in root LICENSE.md on the separate Doc branch, pinned below. Gurobi is separately licensed. | Use only for a justified structured-learning research experiment; resolve Gurobi runtime/licence requirements and keep inference mode/exactness explicit. |

## Missingness, provenance and changes

These columns describe inspected behavior, not certification. Every application must preserve its own source identity, assertion time, observation status and domain judgment.

| Library | Missingness and negation | Provenance | Retraction/update behavior |
|---|---|---|---|
| Scallop | Stratified negation is evaluated over the modeled relation; unobserved clinical information must be represented explicitly rather than inferred false. | Proof/probability tags are configurable. Top-k retention is not an exhaustive evidence trail; source span binding remains application work. | Incremental modules exist, but general deletion/retraction semantics were not qualified in this review. |
| Kolibrie | Stratified negative patterns require a complete scoped graph. Rule dialect and reasoning mode matter. | Named rule steps and matched triples/negative patterns exist. Source identity must still be supplied. Proof mode is restricted in some stream configurations. | DredReasoner supports insertions/deletions; simple materialize_n3 does not automatically rerun on later mutations. SRL cross-window DRed with proof logging is rejected; expiration alone cannot handle negation/aggregation. |
| Lemmalog | Default Annotation::negate is negation-as-absence; explicit missing/negative predicates remain application-owned. | Native fixtures found stale or incomplete descendant source sets and why() trees after withdrawal, revision replacement, late support and annotation addition. Witness completeness, confidence and aggregation remain unqualified. | Boolean retraction passed selected fixtures. Invalidation repaired selected flat receipts only; fresh complete snapshots and repeated invalidation failed broader recursive source union. |
| StateSet NSR | Published authorization contract says exact grounded goal, deny precedence, no-proof refusal and bounded negative-match behavior; implementation qualification remains outstanding. | Documentation advertises proof steps, policy hashes and decision receipts; only public exports and source header were directly verified. | General deletion, contradictory-fact handling and time-window retraction not verified. |
| DeepProbLog | Probabilistic negation/complement is not a clinical missingness state. Evidence assumptions must be encoded explicitly. | Symbolic proof circuits support inference; they do not automatically provide source-document citation receipts. | General streaming deletion/retraction contract not verified. Treat inputs/model caches as versioned experiment state. |
| NeurASP | ASP default negation and answer-set multiplicity must be modeled deliberately; they are not equivalent to open-world Undetermined judgments. | Stable models are evidence about program solutions, not a complete source-bound derivation/citation ledger. | Source caches stable models by observations; general retraction and cache invalidation qualification not established. |
| LTNtorch | Fuzzy negation such as 1-x does not encode missingness automatically. Define an explicit observation/unknown representation if required. | Differentiable formulas provide a loss computation graph, not rule-source provenance or retraction receipts. | No general fact retraction/streaming reasoner contract verified. |
| PyReason | [0,1] represents unknown in documented settings. add_closed_world_predicate explicitly turns unknown bounds into false for opted-in predicates. | Rule/atom traces exist if storage settings are enabled; duplicate names can make traces ambiguous. | reason(again=True) and temporal persistence/reset exist; arbitrary deletion/rederivation was not qualified. |
| DomiKnowS | Constraint truth depends on grounded graph and selected inference route; missing observations need explicit application semantics. | Inference/loss traces are not a source-document evidence ledger. Circuit budget fallback can be marked in outputs and must not be treated as exact. | No general streaming retraction/provenance-maintenance contract verified. |

## Corrections to broad claims

- **Scallop is not a demonstrated universal speed leader.** Its published evaluations cover specified tasks; its top-k variants retain a subset of proofs and expose an accuracy/cost tradeoff. The PLDI paper itself identifies weighted model counting as #P-complete. A bounded retained-proof set does not remove every grounding, join or inference bottleneck. [Paper](https://www.cis.upenn.edu/~jianih/res/papers/pldi23_scallop.pdf), [official tutorial](https://www.scallop-lang.org/tutorial.html).
- **DomiKnowS does use discrete solvers.** The reviewed manifest requires gurobipy, and the actual Gurobi ILP implementation is present. Differentiable losses and ILP inference are separate supported paths.
- **DeepProbLog does not need SWI-Prolog for every inference route.** Its exact engine imports ProbLog's DefaultEngine; PySwip is an optional approximate-engine extra. The approximate engine imports PySwip and SWIProgram.
- **MCP integration is not neural integration.** Lemmalog's mcp feature adds JSON protocol handling; its llm feature adds model calls. Neither implies differentiable learning through rules.
- **Submillisecond, smallest-footprint, or production-ready assertions remain unqualified.** Measure the pinned build and actual input distribution, including cold start, parsing, model inference, proof construction and deletion. A README microbenchmark, test count, or recent release does not establish this.
- **Current licences differ.** Kolibrie is MPL-2.0, StateSet is BUSL-1.1 until its published change date, and no NeurASP licence was found in the reviewed tree. PyReason's actual deed is BSD-2-Clause despite its setup metadata saying BSD-3-Clause.

## Rust-first selection policy

1. Preserve the existing exact judgment representation and canonical domain rules. Do not translate Holds/NotHolds/Undetermined, explicit contradiction, solver unknown or timeout into one Boolean.
2. Prefer a current repository dependency or a small Rust/standard-library operation when it already solves the problem. A short transitive closure, scalar reference interpreter, dimensional conversion or domain predicate does not justify a framework by itself.
3. Require a written semantics contract for the candidate: truth domain; default negation; unknown/missing/conflicting facts; probabilities versus fuzzy scores versus intervals; recursion/termination; exactness and approximation knobs; updates; proof completeness.
4. Keep neural extraction or ranking outputs as proposals with source receipts. Promote them only through the domain validator. Logic derivations establish consequences of supplied facts and rules; they do not establish that extracted premises are true.
5. Scope the dependency to a repository and a demonstrated capability. Prefer a native crate without model/server features for deterministic reasoning. Isolate Python research comparators rather than introducing a universal cross-language abstraction.
6. Record the exact source/version, licence, enabled features, toolchain, runtime services, model artifacts and transitive footprint. No package in this assessment is automatically approved or qualified.
7. Prefer a decisive conformance result over feature-list breadth. Reject a candidate that collapses missingness, silently changes arithmetic, drops required provenance, retains retracted conclusions or hides approximation. Only then compare realistic cost.

## Bounded native result and remaining qualification

The [portable Lemmalog experiment](../experiments/lemmalog-conformance/README.md)
compiled and executed revision `9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d` on
Rust 1.100.1 with default/model/MCP features disabled. Its existing `Engine<Ann>`
API, with base confidence fixed at 1.0, ran **12 synthetic tests: 8 passed,
4 failed**, exit 101. This tests Boolean relation presence and source annotations;
it does not qualify confidence arithmetic or introduce a custom Boolean carrier.
The [receipt](../experiments/lemmalog-conformance/receipt.json) and
[unaltered failure output](../experiments/lemmalog-conformance/conformance-output.txt)
bind source, toolchain, file hashes and observed results.

Boolean withdrawal, explicit conflict/missingness, a bounded cycle and delayed
negative evidence passed their selected fixtures. Four descendant source-receipt
requirements failed after support withdrawal, source revision replacement, late
independent support and annotation addition to an existing fact. The `why()` trees
also exposed stale source identities. **Default incremental provenance is rejected
as the source-receipt or claim-invalidation authority.**

Explicit `invalidate_derived()` followed by `run()` refreshed the selected
new-source, withdrawal and replacement fixtures. These mitigation tests qualify
only those fixtures. The separate [fresh-rebuild experiment](../experiments/lemmalog-recompute-conformance/README.md)
uses the same exact upstream pin and an independent stdlib graph oracle. It ran
four normal tests: **2 passed, 2 failed**, exit 101. Both failures retained correct
reachable-pair keys but omitted contributing source identities, including a
five-edge acyclic graph with two unequal-length paths. Repeating full invalidation
returned the same incomplete source union; a topology-preserving relabeling changed
the result. The [new receipt](../experiments/lemmalog-recompute-conformance/receipt.json)
binds the complete source and unaltered failure output. The original experiment
is byte-identical to its receiving revision.

The inspected full-recompute profile is therefore also rejected as authority for
complete recursive source attribution. No further latency benchmark or broad
ledger implementation was justified after this necessary correctness condition
failed. This does not establish a universal defect in all Boolean/nonrecursive
uses or that upstream promises this application contract. Both isolated experiments
retain normal failing assertions and remain outside the ordinary policy CI gate;
a passing policy job is not a passing engine-conformance result.

Any further experiment must be justified by a real relational requirement and
retain the existing domain oracle. Remaining cases include confidence-only
updates and aggregation, complete rule/source witnesses, invalid types and empty
inputs, general deletion sequences, budgets, concurrency and known-at/effective-time
semantics. Measure realistic cold/warm cost only after semantic correctness.
Kolibrie core remains an alternative source-inspected challenger only for an actual
RDF/stream-window requirement.

For differentiable Datalog, run a **separate Scallop experiment** only when a real training objective needs it. Sweep k, report proof/probability/gradient error against a small exact oracle, and keep the resulting approximation outside hard decision gates.

The locked Lemmalog dependency belongs only to the two isolated experiments. No consumer runtime or production engine dependency changes.

## Inspected pins and evidence

### Scallop

- Source: `668bfb6d45ce302fd4ffa7f29916baf3c7ce36ef` (2026-06-26T14:41:07Z).
- Recent release evidence: `0.2.4` 2024-08-30T05:38:39Z (prerelease); `0.2.1` 2023-10-25T15:32:42Z (prerelease); `0.2.0` 2023-09-12T01:51:38Z (prerelease)
- Evidence status: pinned-source-inspection-only; no build or benchmark run.
- https://github.com/scallop-lang/scallop/blob/668bfb6d45ce302fd4ffa7f29916baf3c7ce36ef/core/src/lib.rs
- https://github.com/scallop-lang/scallop/blob/668bfb6d45ce302fd4ffa7f29916baf3c7ce36ef/core/Cargo.toml
- https://github.com/scallop-lang/scallop/blob/668bfb6d45ce302fd4ffa7f29916baf3c7ce36ef/etc/scallopy/Cargo.toml
- https://github.com/scallop-lang/scallop/blob/668bfb6d45ce302fd4ffa7f29916baf3c7ce36ef/core/src/runtime/provenance/differentiable/diff_top_k_proofs.rs
- https://github.com/scallop-lang/scallop/blob/668bfb6d45ce302fd4ffa7f29916baf3c7ce36ef/doc/src/language/negation.md
- https://www.cis.upenn.edu/~jianih/res/papers/pldi23_scallop.pdf
- https://www.scallop-lang.org/tutorial.html

### Kolibrie

- Source: `3b3c0aff51ca0f8dd93b732d3e5d250f4f39c902` (2026-12-07T12:26:56Z).
- Recent release evidence: `v.0.3.4` 2026-12-03T10:49:30Z; `v.0.3.3` 2026-12-01T09:15:31Z; `v0.3.2` 2026-11-30T07:41:53Z
- Evidence status: pinned-source-inspection-only; no build or benchmark run.
- https://github.com/StreamIntelligenceLab/Kolibrie/blob/3b3c0aff51ca0f8dd93b732d3e5d250f4f39c902/Cargo.toml
- https://github.com/StreamIntelligenceLab/Kolibrie/blob/3b3c0aff51ca0f8dd93b732d3e5d250f4f39c902/rust-toolchain.toml
- https://github.com/StreamIntelligenceLab/Kolibrie/blob/3b3c0aff51ca0f8dd93b732d3e5d250f4f39c902/LICENSE
- https://github.com/StreamIntelligenceLab/Kolibrie/blob/3b3c0aff51ca0f8dd93b732d3e5d250f4f39c902/kolibrie/Cargo.toml
- https://github.com/StreamIntelligenceLab/Kolibrie/blob/3b3c0aff51ca0f8dd93b732d3e5d250f4f39c902/ml/Cargo.toml
- https://github.com/StreamIntelligenceLab/Kolibrie/blob/3b3c0aff51ca0f8dd93b732d3e5d250f4f39c902/shared/src/diff_sdd.rs
- https://github.com/StreamIntelligenceLab/Kolibrie/blob/3b3c0aff51ca0f8dd93b732d3e5d250f4f39c902/ml/src/candle_model.rs
- https://github.com/StreamIntelligenceLab/Kolibrie/blob/3b3c0aff51ca0f8dd93b732d3e5d250f4f39c902/datalog/src/reasoning/materialisation/dred.rs
- https://github.com/StreamIntelligenceLab/Kolibrie/blob/3b3c0aff51ca0f8dd93b732d3e5d250f4f39c902/kolibrie/src/database/entailment.rs
- https://github.com/StreamIntelligenceLab/Kolibrie/blob/3b3c0aff51ca0f8dd93b732d3e5d250f4f39c902/README.md

### Lemmalog

- Source: `9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d` (2026-10-01T07:52:34Z).
- Recent release evidence: No GitHub release record observed in the successful lookup, or upstream unavailable.
- Evidence status: original incremental conformance 8 passed / 4 failed; separate fresh-rebuild conformance 2 passed / 2 failed. Both inspected profiles are rejected as complete source-attribution authority. No performance or deployment qualification. See the [original receipt](../experiments/lemmalog-conformance/receipt.json) and [fresh-rebuild receipt](../experiments/lemmalog-recompute-conformance/receipt.json).
- https://github.com/JordyZomer/lemmalog/blob/9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d/Cargo.toml
- https://github.com/JordyZomer/lemmalog/blob/9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d/LICENSE
- https://github.com/JordyZomer/lemmalog/blob/9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d/src/eval.rs
- https://github.com/JordyZomer/lemmalog/blob/9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d/src/semantics.rs
- https://github.com/JordyZomer/lemmalog/blob/9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d/README.md

### StateSet NSR

- Source: published version `0.7.1`; canonical GitHub head unavailable.
- Recent release evidence: No GitHub release record observed in the successful lookup, or upstream unavailable.
- Evidence status: published-docs-and-lib-source-only; no build or benchmark run.
- https://docs.rs/stateset-nsr/0.7.1/stateset_nsr/
- https://docs.rs/stateset-nsr/0.7.1/src/stateset_nsr/lib.rs.html

### DeepProbLog

- Source: `f64181f66a3a789a96a47d7c2d3fae4d56178990` (2026-09-29T14:48:32Z).
- Recent release evidence: `v2.1.0` 2026-09-07T16:52:24Z; `v2.0.7` 2026-09-07T13:30:00Z; `v2.0.6` 2024-08-09T07:40:25Z
- Evidence status: pinned-source-inspection-only; no build or benchmark run.
- https://github.com/ML-KULeuven/deepproblog/blob/f64181f66a3a789a96a47d7c2d3fae4d56178990/setup.py
- https://github.com/ML-KULeuven/deepproblog/blob/f64181f66a3a789a96a47d7c2d3fae4d56178990/src/deepproblog/engines/exact_engine.py
- https://github.com/ML-KULeuven/deepproblog/blob/f64181f66a3a789a96a47d7c2d3fae4d56178990/src/deepproblog/engines/approximate_engine.py
- https://github.com/ML-KULeuven/deepproblog/blob/f64181f66a3a789a96a47d7c2d3fae4d56178990/src/deepproblog/semiring/graph_semiring.py
- https://github.com/ML-KULeuven/deepproblog/blob/f64181f66a3a789a96a47d7c2d3fae4d56178990/README.md

### NeurASP

- Source: `35a23299ec60f6ed9dbfc43d6c06e78a2e52a6a9` (2026-11-08T20:40:03Z).
- Recent release evidence: No GitHub release record observed in the successful lookup, or upstream unavailable.
- Evidence status: pinned-source-inspection-only; no build or benchmark run.
- https://github.com/azreasoners/NeurASP/blob/35a23299ec60f6ed9dbfc43d6c06e78a2e52a6a9/README.md
- https://github.com/azreasoners/NeurASP/blob/35a23299ec60f6ed9dbfc43d6c06e78a2e52a6a9/neurasp.py
- https://github.com/azreasoners/NeurASP/blob/35a23299ec60f6ed9dbfc43d6c06e78a2e52a6a9/mvpp.py

### LTNtorch

- Source: `d1bd98169cc2121f8cdd25ff99901e4589923c95` (2024-10-02T12:35:25Z).
- Recent release evidence: `v1.0.2` 2024-10-02T12:32:51Z; `v1.0.1` 2023-03-28T12:45:15Z; `v1.0.0` 2022-03-29T13:53:25Z
- Evidence status: pinned-source-inspection-only; no build or benchmark run.
- https://github.com/tommasocarraro/LTNtorch/blob/d1bd98169cc2121f8cdd25ff99901e4589923c95/setup.py
- https://github.com/tommasocarraro/LTNtorch/blob/d1bd98169cc2121f8cdd25ff99901e4589923c95/requirements.txt
- https://github.com/tommasocarraro/LTNtorch/blob/d1bd98169cc2121f8cdd25ff99901e4589923c95/ltn/fuzzy_ops.py
- https://github.com/tommasocarraro/LTNtorch/blob/d1bd98169cc2121f8cdd25ff99901e4589923c95/ltn/core.py
- https://github.com/tommasocarraro/LTNtorch/blob/d1bd98169cc2121f8cdd25ff99901e4589923c95/README.md

### PyReason

- Source: `633e4074c2cd99c6cf06b835b12aa0f4d8f5cc08` (2026-10-26T15:23:33Z).
- Recent release evidence: `v3.8.0` 2026-10-26T15:37:22Z; `v4.0.0b4` 2026-10-19T13:41:46Z (prerelease); `v4.0.0b3` 2026-10-17T15:43:30Z (prerelease)
- Evidence status: pinned-source-inspection-only; no build or benchmark run.
- https://github.com/lab-v2/pyreason/blob/633e4074c2cd99c6cf06b835b12aa0f4d8f5cc08/LICENSE.md
- https://github.com/lab-v2/pyreason/blob/633e4074c2cd99c6cf06b835b12aa0f4d8f5cc08/setup.py
- https://github.com/lab-v2/pyreason/blob/633e4074c2cd99c6cf06b835b12aa0f4d8f5cc08/requirements.txt
- https://github.com/lab-v2/pyreason/blob/633e4074c2cd99c6cf06b835b12aa0f4d8f5cc08/pyreason/pyreason.py
- https://github.com/lab-v2/pyreason/blob/633e4074c2cd99c6cf06b835b12aa0f4d8f5cc08/pyreason/scripts/interval/interval.py
- https://github.com/lab-v2/pyreason/blob/633e4074c2cd99c6cf06b835b12aa0f4d8f5cc08/docs/source/user_guide/4_pyreason_settings.rst
- https://github.com/lab-v2/pyreason/blob/633e4074c2cd99c6cf06b835b12aa0f4d8f5cc08/README.md

### DomiKnowS

- Source: `9177440a01e190b259d881b2425c2582cb0b7dbb` (2026-09-04T18:55:29Z).
- Licence evidence: setup.py at the code revision declares MIT. The README links to root LICENSE.md on the separate Doc branch, verified at `d750161365b54b9b4cb14bb25646b85b119adf15`: standard MIT text, copyright 2019 HLR. Doc is not a directory under the reviewed code revision.
- Recent release evidence: `v1.003` 2025-10-09T19:15:31Z; `v1.002` 2025-10-09T18:47:40Z; `v1.001` 2025-10-09T18:38:39Z
- Evidence status: pinned-source-inspection-only; no build or benchmark run.
- https://github.com/HLR/DomiKnowS/blob/9177440a01e190b259d881b2425c2582cb0b7dbb/pyproject.toml
- https://github.com/HLR/DomiKnowS/blob/9177440a01e190b259d881b2425c2582cb0b7dbb/setup.py
- https://github.com/HLR/DomiKnowS/blob/9177440a01e190b259d881b2425c2582cb0b7dbb/domiknows/solver/gurobiILPOntSolver.py
- https://github.com/HLR/DomiKnowS/blob/9177440a01e190b259d881b2425c2582cb0b7dbb/domiknows/solver/executableInference.py
- https://github.com/HLR/DomiKnowS/blob/9177440a01e190b259d881b2425c2582cb0b7dbb/domiknows/solver/README_SEMANTIC_LOSS.md
- https://github.com/HLR/DomiKnowS/blob/9177440a01e190b259d881b2425c2582cb0b7dbb/README.md
- https://github.com/HLR/DomiKnowS/blob/d750161365b54b9b4cb14bb25646b85b119adf15/LICENSE.md

