# Lemmalog evidence conformance: native negative result

## Decision

**Do not adopt default incremental Lemmalog provenance as the source-receipt or
claim-invalidation authority in CiteWeft, Sourceright or rcagent.** The exact
inspected version compiled and ran, but four independent source-freshness
requirements failed. Boolean presence/retraction was correct on the tested
small fixtures while descendant source annotations were stale. The distinction
matters: a conclusion can remain true while its claimed supporting sources are
wrong.

This is a bounded synthetic native experiment, not a clinical, performance,
security or general semantic qualification. No neural model was used and no
repository runtime/dependency was changed by this experiment.

## Frozen source and environment

- Upstream: [Lemmalog](https://github.com/JordyZomer/lemmalog) version 0.2.0,
  exact revision `9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d`.
- Rust 1.100.1 (`20ddd01716a87c0fcf06ae4752d85a4abc15bcdf`),
  `x86_64-unknown-linux-gnu`; full output in `compiler.txt`.
- `default-features = false`; no `mcp` or `llm` feature. The observed feature
  tree contains only this harness and Lemmalog; no transitive compiled crate.
- The harness uses the existing `Engine<Ann>` API with every base confidence
  fixed at 1.0. It tests Boolean relation presence plus source annotations,
  **not** a newly implemented Boolean carrier, probability calibration,
  fuzzy truth or differentiable inference.
- The oracle is a small set of explicit synthetic assertions in
  `conformance.rs`. It does not reproduce the rule evaluator.
  Named support assertions allow sources to be withdrawn separately.

## Observed results

The final locked, offline run executed **12 tests: 8 passed, 4 failed** and
returned exit code **101**. Failures are retained as failing assertions, without
an expected-failure marker or patched engine. `conformance-output.txt` contains
the actual assertion values and `why()` trees. Compiler timings and test-suite
duration are build diagnostics, not application benchmarks.

| Requirement | Result | Observation |
| --- | --- | --- |
| Two independent supports; withdraw one, then both | Pass for Boolean presence | The conclusion survives the first withdrawal and disappears after the last |
| Missing observation versus explicit refutation | Pass with explicit predicates | Both can satisfy negation-as-absence; only the refuted case has the explicit negative relation |
| Positive and negative sources together | Pass with explicit conflict rule | Both observations and their conflict remain present; no unrelated claim is derived |
| Negated premise added after a conclusion, then withdrawn | Pass | The affected conclusion disappears and returns after withdrawal |
| Two-node recursive cycle and edge retraction | Pass | The finite closure terminates and no cyclic self-support survives the removed edge |
| Effective-time expiry with documented invalidation | Pass | `set_now` plus `invalidate_derived` removes the expired view; automatic clock tracking is not claimed |
| Withdraw one support; refresh descendant source receipt | **Fail** | Descendant retains withdrawn `source-a@1`, although its immediate premise lists only `source-b@1` |
| Retract and replace source revision | **Fail** | Descendant retains revision 1 alongside revision 2; current premise contains revision 2 only |
| Add a late independent support | **Fail** | Immediate premise acquires the added source; descendant receipt still contains only the first source |
| Add a source annotation to an existing fact | **Fail** | Base annotation changes, but downstream source sets remain unchanged |
| Explicit full invalidation after new annotation or late support | Pass on these fixtures | Rebuilding derived relations refreshes the descendant receipt |
| Explicit full invalidation after removal/revision change | Pass on this fixture | Withdrawn or replaced source identities no longer appear downstream |

The failure is also visible inside the human-readable proof output. For example,
after replacing source revision 1 with revision 2, `consumer(c)` lists both
revisions, while its child `claim(c)` and base support list only revision 2.
Using `why()` rather than the annotation alone does not remove that inconsistency.

## Interpretation and a possible narrower experiment

The result is consistent with the inspected evaluator: its incremental delta
tracks fact novelty, while scoped recomputation propagates changes to relation
key sets. Annotation-only changes can therefore leave a descendant unchanged.
Relevant pinned source is [src/eval.rs](https://github.com/JordyZomer/lemmalog/blob/9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d/src/eval.rs),
especially `declare`, `merge_ann`, `scoped_recompute` and `emit_head`. This is a
causal interpretation of the observed code and failures, not a universal proof
about every update sequence.

The upstream `invalidate_derived()` operation repaired the tested new-source,
withdrawal and revision cases. It could support a **separate full-recompute
profile** for a demonstrated bounded relational-memory requirement. That profile
would need an authoritative external source ledger, explicit assertion/source/
revision identity, deliberate invalidation after every relevant source/rule/time
change, and broader adversarial conformance plus actual workload cost evidence.
It is not qualified by these two mitigation tests alone. Do not silently apply
this workaround while claiming native incremental source maintenance works.

Retain the existing domain source/hash/view validators and independent oracles.
The engine does not establish source truth or automatically provide the caller's
unknown/negative/conflict judgment, complete proof trail or bitemporal
decision-time contract. Confidence, aggregation, witness completeness,
concurrent updates, large joins, general deletion sequences and performance
remain unqualified.

## Reproduction

Use Rust 1.100.1 and run from this directory:

```sh
cargo test --locked -- --test-threads=1
cargo tree --locked -e features
```

After the pinned Git source is cached, `cargo test --locked --offline --
--test-threads=1` reproduces the final command. It should expose four failing
source-freshness assertions for this exact revision. No optional feature or
model endpoint is needed. `receipt.json` records the exact source, file hashes,
compiler, outcome and actual local command. The initial 10-case and 12-case
outputs are retained; the final harness separates Boolean retraction from the
failing provenance assertion and names that assertion explicitly.

This experiment does not change a consumer runtime dependency or submit an
upstream issue or pull request. These files are intended for
`repository-standards/experiments/lemmalog-conformance` as a reproducible
experiment record. The local execution reused the shared verified toolchain;
`toolchain-source.json` records its source and checksum.
