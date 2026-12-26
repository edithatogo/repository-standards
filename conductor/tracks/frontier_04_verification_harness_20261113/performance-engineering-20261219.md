# F04 performance engineering and Rust migration assurance

Work package: `WP-F04-PERFORMANCE-01`. Created: 19 December 2026.
Owner: existing `frontier_04_verification_harness_20261113`; related issue #19.
Evidence/observation: F07/#69. Scientific consumer coordination: #65/#118.
This extends the existing F04 track; it does not create another track,
performance engine, scheduler or mutable readiness ledger.

## Objective and inspected baseline

Deliver a reusable, inherited performance engineering harness contract and
qualify its first actual scientific consumer through numerical, resource,
portability and maintenance maturity. Source inspected at central main
`51d0fb2f5931f3a8b2e637b5e85223b9266ad8cd`: F04 already owns language-aware
profiling, research experiment envelopes and
`scripts/paired_performance_budget.py`. Reuse all three. The evaluator already
rejects malformed/duplicate pairs and treats missing, unstable, mismatched or
incorrect-output cohorts as inconclusive. It does not authenticate provenance
or authorize acceptance.

No existing runtime qualification is inferred from this new plan. F04's
implementation, consumer-canary, rollout and frontier-completion flags remain
false. Open #582/#583 own F03/F06 observation/diagnosis work at this inspection;
this package does not edit their files or activate those lanes. Recheck current
main, open candidates and ownership before every later integration.

## Work-package boundaries and ownership

One central integrator owns this package and its review repairs. Central writers
own the new [standard](../../../docs/performance-engineering-standard.md), this
plan, and subsequently agreed small adapters/tests. Consumer integrators own
their existing workloads, pins, workflows and acceptance records. Rare Venomics
T07 is the first consumer; its existing SeSAMe/limma work keeps method ownership.
The central producer must be received before an accepted consumer pin advances.
That is a genuine integration boundary, not a separate PR per task.

Central acceptance: coherent source/contract, meaningful adversarial tests on
any added logic, pinned policy runtime/full hosted checks, independent review,
receiving-main evidence and exact known limitations. Consumer acceptance adds
its own numerical, provider, data, hook, workload and release requirements.
Documentation acceptance cannot complete execution or scientific gates.

## Dependency sequence

```mermaid
flowchart TD
    A["PE01 inventory and protocol"] --> B["PE02 evidence adapter"]
    B --> C["PE03 profiler qualification"]
    B --> D["PE04 paired baseline"]
    C --> E["PE05 measured optimization"]
    D --> E
    E --> F["PE06 independent robustness"]
    F --> G["PE07 central receiving"]
    G --> H["PE08 consumer inheritance"]
    H --> I["PE09 sustained maturity"]
```

Numerical/masking repairs in the consumer can run alongside PE01–PE04, but
PE05's scientific optimization cannot be accepted until the affected method's
frozen correctness contract passes. Independent unaffected work may continue.

## Executable tasks and acceptance

Each task is a work unit inside this package. Do not mark it complete from
source text alone. Preserve attempts and changes to the predeclared protocol.

### PE01 — Inventory and freeze the first consumer

- [ ] Reconcile current central and consumer main, open work packages, actual
  source/locks, existing timing and native benchmark code. Record measured
  coverage and unknowns; reuse available upstream examples only after review.
- [ ] Freeze a rights-cleared workload matrix: kernel/stage/end-to-end,
  small/typical/large, missingness/ties/boundaries, thread and memory ceilings.
- [ ] Bind exact correctness references, thresholds, source/fixture hashes,
  expected outputs, cache conditions and optimization questions before timing.
- [ ] Fix initial per-lane time/concurrency/artifact caps and a power/stability
  protocol. No numerical result, speed claim or rollout acceptance is required
  to complete the protocol itself.

Acceptance: reviewable complete workload/protocol files using the existing
envelope; missing items remain held, synthetic inputs labelled synthetic.

### PE02 — Qualify the smallest missing evidence adapter

- [ ] Map actual native/pyperf/process output into existing envelope references
  and the current paired evaluator. Add only missing parsing/validation logic;
  do not write another timing or statistics engine.
- [ ] Specify metric units/process scope, stage boundaries, all arm identities,
  intended treatment, raw-iteration retention and receipt authentication.
- [x] Add failure cases for nonfinite/malformed data, duplicate/missing blocks,
  wrong units/source/artifact, unknown child exits, profiling contamination,
  incomplete stage coverage and empty-success benchmarks (central source and
  synthetic unit tests only; actual consumer execution remains open).
- [x] Demonstrate that repeated iterations are not counted as independent
  blocks, failed runs are not silently dropped, and mismatched environments
  cannot pass as comparable. Preserve existing evaluator limitations (central
  source and synthetic unit tests only; hosted receiving remains open).

Acceptance: red-then-green meaningful tests, current supported runtime and exact
artifact evidence; no adapter output can grant numerical or operational authority.

### PE03 — Diagnose complete stage and process coverage

- [ ] Qualify one profiler per relevant language on the exact locked workload:
  Python Scalene, native Rust/C profiler, R native profiler as needed.
- [ ] Add named stage spans where absent and profile native child executables
  directly. Separate setup, parsing, copies, numeric kernels and export.
- [ ] Measure allocation/copy and memory scope on a bounded case; inject a
  known retained allocation to check visibility and units.
- [ ] Record unsupported counters, permissions, platforms and omitted processes
  explicitly. No host-control changes or paid services to obtain a profile.

Acceptance: readable source-bound diagnostic artifact with coverage limits;
instrumented timings are not used as uninstrumented performance measurements.

### PE04 — Establish uninstrumented baselines and sensitivity

- [ ] Run the frozen no-change comparison and independently assigned matched
  baseline/candidate blocks with balanced/randomized order and fixed stopping.
- [ ] Preserve every raw observation and demonstrate a known slowdown,
  wrong-output/skipped-work case and noise/incomplete-cohort controls.
- [ ] Predeclare per-workload practical time/memory budgets, uncertainty and
  multiplicity. Retain separate CPU/architecture strata; no cross-model pooling.
- [ ] Reuse the advisory evaluator only within its qualified input contract;
  distinguish directional threshold evidence from magnitude estimates.

Acceptance: calibrated evidence of sensitivity and noise behavior on the
bounded workloads. Insufficient independent blocks remain inconclusive; no
universal 5%/10% threshold or gate promotion follows automatically.

### PE05 — Optimize or migrate a measured bottleneck

- [ ] Select one demonstrated hotspot, state expected whole-workload benefit,
  and compare reuse/algorithm/copy/cache/thread improvements before a new port.
- [ ] Preserve independent old-language oracles and qualification harnesses.
  Review feature/precision/order/missingness behavior before changing a kernel.
- [ ] Re-run the frozen numerical suite, discrete masks/decisions, allocation
  and resource bounds, then uninstrumented kernel and end-to-end comparisons.
- [ ] Report setup/build/binding/export costs, large-case scaling and regression
  limits. Reject an optimization that skips work or changes unapproved semantics.

Acceptance: measured useful gain or an explicit negative/inconclusive result,
with correctness unchanged under its defined contract. Language choice alone
does not complete this task. A worthwhile portability port may proceed for its
declared product benefit, without a fabricated speed claim.

### PE06 — Robustness beyond the happy path

- [ ] Run differential/property/metamorphic tests with justified relations,
  malformed/truncated input and resource-bound cases; retain shrunk failures.
- [ ] Use targeted mutation controls for masking, units, missingness, tolerance
  and receipt rejection. Timeouts/errors remain separate from killed mutants.
- [ ] For Rust, qualify `fmt`, Clippy, documentation/API examples, declared MSRV,
  locked builds, feature combinations, dependency/license checks and package
  metadata; fuzz parsers only in a bounded approved harness.
- [ ] Review any unsafe/FFI and apply Miri/sanitizer/concurrency checks where
  relevant and supported. Do not add unsafe code solely to claim speed.
- [ ] Exercise supported x86_64/ARM64 environments and thread budgets, including
  alternate reduction order/CPU features where used. Explicitly bound support.

Acceptance: independent review of actual failures, repairs and residual limits;
passing one architecture or a small fixture does not qualify full scale.

### PE07 — Receive the common capability centrally

- [ ] Run existing central changed-only preflight and full policy suite with
  the pinned runtime; record any capability skip without converting it to pass.
- [ ] Independently review final changed blobs, source/measurement semantics,
  workflow permissions and budget enforcement on the actual current base.
- [ ] Receive through existing protected checks and verify the resulting main
  tree/run/artifacts. Retain failures and immutable source references.

Acceptance: central source and stated bounded tests accepted; no estate rollout,
consumer performance or scientific maturity claimed.

### PE08 — Inherit and qualify the consumer

- [ ] Advance the consumer's existing producer pin to the accepted immutable
  central revision and verified blobs, retaining local workload/oracle ownership.
- [ ] Test absent/wrong/stale pin, modified blob, incompatible schema and
  overridden consumer guard; ensure drift remains visible and fail closed.
- [ ] Run actual consumer hosted checks, hook/receiving requirements and
  benchmark/oracle canaries. Link exact receiving-main evidence.
- [ ] Exercise rollback to the last admitted pin and demonstrate that a common
  update cannot silently lower a consumer tolerance or change its method.

Acceptance: first consumer's bounded inheritance verified. Other repositories
require applicability checks and their own receiving evidence; no bulk rollout.

### PE09 — Mature and maintain

- [ ] Predeclare a sustained observation window and workload-specific recurrence
  with total runner budget; use an existing justified lane and avoid duplicate
  full suites. Record missing/expired artifacts and noise-related holds.
- [ ] Prove regression alerts against injected controls, source-bound baselines,
  dependency/CPU drift and rollback. Preserve failed and superseded histories.
- [ ] Qualify source/package reproducibility, compatibility/deprecation policy,
  method/feature/platform support matrix, operator documentation and release
  canary. Keep experimental features default-off until their own evidence passes.
- [ ] Review actual end-to-end time, memory and maintenance benefit over the
  declared workloads. Admit performance gates only after calibrated sensitivity
  and false-alarm evidence; retain numerical/scientific gates independently.
- [ ] Reconcile F04/F07 and consumer readiness from observed evidence; archive
  only the accepted bounded work. Do not mark frontier-certified from a checklist.

Acceptance: sustained observed robustness and reproducible receiving/release
evidence with documented limits. The standard defines the bar; it does not
claim that any current Rust port already meets it.

## Immediate delivery and honest limits

This increment delivers the scoped plan and common standard, based on existing
code and contracts. It installs no profiler, changes no mandatory workflow,
claims no measured speedup and marks none of PE01–PE09 executed. The next
implementation can start at PE01 without recreating planning or changing owners.

Validate document links and source references, then use ordinary central
hosted policy checks before receiving. Actual benchmark execution, external
artifact authentication, first consumer inheritance, numerical repair and
sustained maturity are subsequent evidenced gates, not implied by this plan.

## 19 December — bounded runtime adapter implementation

Implementation extends WP-F04-PERFORMANCE-01 with
[scripts/performance_measurement.py](../../../scripts/performance_measurement.py)
and its failure-oriented tests. The adapter reuses the existing bounded process
transport and paired evaluator unchanged. It retains raw observations and exact
stdout artifacts, binds command/source/workload/attempt/block identities, detects
known parent Python instrumentation and reduces one runner block to one pair.
CPU/RSS, descendant containment, external instrumentation and provenance
authentication are explicitly outside this bounded adapter.

The first native exercise runs eight fixed short Python commands. It tests
receipt integrity without asserting a speedup. Full hosted policy, independent
review and receiving-main remain required on the final combined candidate.
The [usage contract](../../../docs/performance-measurement-adapter.md) identifies
scope and limitations. No profiler, mandatory performance threshold, new runner,
scientific admission or consumer pin is activated by this increment. PE02/PE07
receive only this bounded capability after observed gates; remaining PE01–PE09
work stays open.

## 19 December — received collector and remaining execution closure

The bounded PE02 collector was received by PR #590 at
`a08203278f0dc82dd7d1c4ccab71dff56b45c97b`, tree
`7ed2836f03e8e8cce4b307c8c9320a295382fcc9`. The
[receiving policy run](https://github.com/edithatogo/repository-standards/actions/runs/50442159729)
completed the recorded 288-module/3,559-test policy suite with 79 explicit
capability skips. These skips remain limitations. Rare Venomics PR #424 then
received its first T07 A/A canary at
`ff44489bd3746b5c1d309917ae843317ded02a13`. This records the actual bounded
PE02/PE07 delivery and initial PE08 inheritance; the broader checklists above
are not retrospectively marked complete.

The first consumer exposed two concrete gaps: the authoritative central schema
verifier was not executed in its isolated runtime, and local evidence-reference
digests were declared without checking all retained bytes. This continuation
extends the existing `scripts/research_evidence.py` verifier, preserving its
closed schema and schema-only interface, with bounded no-follow artifact
verification. It reuses the existing hash-locked `fastjsonschema` tooling
closure, keeps external/publisher references explicitly unverified, and adds
meaningful negative cases to the existing verifier tests. It neither adds a
second collector nor changes the paired evaluator.

Central receiving is still required for this verifier extension on its exact
combined candidate. The consumer integrator then advances the accepted pin,
executes the bundled verifier, checks expected source/workload/attempt roles
and admits the complete bundle through the existing trusted publisher.
Short-lived Actions artifacts alone do not close durable retention. Root
ownership of publisher integration avoids another credential or upload path.

PE04/PE08 additionally require an actual independently owned second consumer.
The `limma-core` LM02 continuation uses its existing named-contrast interface
and independent synthetic R reference corpus. A fixed cohort of hosted matrix
jobs, actual hardware strata, balanced arm order, complete retained
observations and slowdown/output/skipped-work controls exercise the shared
runtime. A job's repeated iterations remain one block; missing, noisy,
incompatible or incomplete cohorts remain inconclusive. Consumer source,
native-hook replay, strict gates and receiving evidence are separate acceptance
requirements after this central producer is received.

The full-width SeSAMe/limma numerical and masking holds, fresh canonical
runtime requirements, actual-device qualification, profiling coverage gaps,
release/production admission and sustained PE09 maturity remain independently
owned and unaccepted. An A/A canary or profile cannot change those decisions.

Independent receiving review additionally required attempt-specific report
identity and pathname replacement detection. The verifier now binds the
canonical complete envelope digest and attempt ID, re-opens the referenced
path and root without following links, and rejects deterministic ancestor/root
replacement. It explicitly does not claim an atomic bundle snapshot; the
trusted publisher must retain and upload the exact immutable bytes it verified.
Reference-count and unsupported-host tests preserve fail-closed behavior.

## 26 December — PE02 central parser, stage-coverage, and environment-comparability helpers

Additive pure-stdlib helpers were added to
[scripts/performance_measurement.py](../../../scripts/performance_measurement.py)
with existing collector/evaluator APIs untouched:

- `parse_pyperf_benchmark(payload, *, expected_workload_sha256, expected_source_revision)`:
  strict JSON/mapping parser rejecting malformed/duplicate-key/non-finite/bool/negative/zero-duration/zero-iteration
  inputs, unknown units, profiling contamination markers (`profiler`, `tracing`,
  `coverage`, `scalene`, `cprofile`), and missing or mismatched bindings, while
  grouping repeated runs and iterations into ONE block (`block_count: 1`,
  `independent_pairs_emitted: 0`).
- `validate_stage_coverage(declared_stages, observed_stages)`: fail-closed check
  requiring every declared stage (default `('setup', 'parse', 'compute', 'export')`)
  with non-negative finite durations and rejecting missing, unknown, skipped,
  empty-success, or zero-work indicators.
- `assert_comparable_environment(baseline_env, candidate_env)`: fail-closed
  comparability check over `cpu_model`, `architecture`, `os`, `python_version`,
  `thread_count`, `allocator`, and any extra declared keys to block
  cross-model/cross-architecture pooling.

Synthetic and unit verification in
[tests/test_performance_measurement.py](../../../tests/test_performance_measurement.py)
passed 24/24 tests locally on Python 3.15.1. PE01, PE03–PE06, PE07 hosted
receiving, PE08 consumer execution, PE09 sustained maturity, actual consumer
pyperf/native output mapping, and external receipt authentication remain open.
All four readiness flags in `metadata.json` remain `false`.
