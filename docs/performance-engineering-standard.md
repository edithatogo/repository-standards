# Performance engineering and native-library qualification

Decision: 19 December 2026. Owner: existing F04 verification track, with F07
evidence observation and the consumer's numerical/scientific owner. Status:
**implementation contract; execution, consumer inheritance and maturity remain
unqualified**. The executable work sequence is the
[F04 performance plan](../conductor/tracks/frontier_04_verification_harness_20261113/performance-engineering-20261219.md).

## Reuse and authority

Extend [language-aware assurance](language-maintenance-assurance.md), the
[research experiment envelope](research-experiment-evidence-standard.md),
`scripts/paired_performance_budget.py`, existing native benchmark tools and
consumer manifests. These already provide profiling policy, independent
matched-pair evaluation and immutable experiment/attempt references. Do not
create a second benchmark engine, scheduler, receipt store or acceptance ledger.

Central standards owns common measurement semantics, failure controls, qualified
adapter examples and inheritance. Each consumer owns workloads, method oracles,
scientific tolerances, architecture support and product budgets. Performance
results never grant data admission, numerical equivalence, deployment, release
or automatic merge authority. F04 metadata remains the track readiness record;
this document supplies requirements, not a competing acceptance record.

The first receiving consumer is Rare Venomics. Reconcile its existing T07,
SeSAMe.rs workspace, limma owner and producer pins before adoption. Its numerical
and masking holds remain open independently of the central harness. Qualify
only methods actually used or explicitly committed to an admitted work package.

## Requirements

| Priority | Requirement and receiving evidence |
| --- | --- |
| Must | Freeze workload, source, lock, parameters, oracle, units, resource limits and protocol before measurement. Preserve all attempts and raw outputs. |
| Must | Separate diagnostic profiles from uninstrumented performance measurements and from numerical/scientific acceptance. |
| Must | Measure whole workload and meaningful stages, including parsing, copies, computation and serialization. Record explicit coverage gaps. |
| Must | Attribute CPU, memory, allocations and I/O using stated process scope and units. Unknown capability remains unknown. |
| Must | Compare matched baseline/candidate executions with predeclared order, warm-up, repetitions, stopping rule, stability tests and practical budgets. |
| Must | Verify exact artifacts, execution identity and consumer receiving revision independently of self-reported hashes. |
| Must | Preserve required checks, numerical tolerances, mask decisions and independent reference implementations. |
| Must | Use free standard public hosted runners for eligible work, with bounded duration, concurrency and artifact retention; no new paid service or private-input publication. |
| Must | Inherit common code/contracts at immutable verified pins through existing managed-file ownership. Prove rollback and drift detection. |
| Should | Add native allocation/copy profiles, scaling and concurrency sweeps, cross-architecture replay, mutation and property tests where applicable. |
| Should | Report workload-level time/memory improvement with uncertainty, compile/startup cost and maintenance cost, not kernel speed alone. |
| Could | Admit instruction-counter, energy or accelerator measurements only when the device, tool and interpretation are qualified. |
| Will not | Add every profiler, force a Rust rewrite of an already native engine, lower tolerances to make a port pass, or treat benchmark success as scientific acceptance. |

## Measurement layers and tools

Choose the smallest set that explains the measured workload. Pin exact versions
only when qualifying the relevant adapter; this plan does not install them.

| Layer | Initial reuse | Qualification boundary |
| --- | --- | --- |
| End-to-end command | Existing process/time receipts; a qualified pyperf command or existing native runner | Account separately for setup/download/build/startup, computation, export and teardown; benchmark real child executables directly. |
| Python | Scalene for CPU/allocation/copy diagnosis; pyperf for repeated uninstrumented timing | Verify the consumer interpreter and allocator; no AI/provider options, credentials or profile upload. Python attribution does not establish native child coverage. |
| Rust | Criterion for native kernels; existing Cargo test/bench targets | Optimized production-equivalent build and inputs; fixture preparation and result consumption must have explicit inclusion rules. Do not benchmark debug code as a production comparison. |
| Rust/C/C++ native stacks | `perf`, samply or an existing platform profiler | Record sampling coverage, symbols and capability. Use release debug information; document any frame-pointer change. A denied counter remains unavailable, never a reason to weaken host controls. |
| Native allocation/copy paths | Existing heap profiler or a bounded DHAT/heaptrack experiment | Diagnostic build/allocator changes stay separate from uninstrumented timing. Allocation totals are not resident memory. |
| R | Native `Rprof`/`Rprofmem` and the consumer's existing timing harness | Profile R and native children separately; include interpreter/package/BLAS identities and thread settings. |
| Other admitted languages | Existing BenchmarkTools.jl, Go benchmark/pprof or platform equivalents | No forced language wrapper or duplicate framework. Qualify only an actual consumer. |

Callgrind-style instruction/cache models can provide a less noisy diagnostic
signal for suitable CPU kernels. They are not elapsed time, physical hardware
cache measurements or a universal cross-architecture score. Accelerator and
energy lanes remain optional; never create billing to obtain a measurement.

## Frozen protocol and evidence

Use the existing research envelope. Reference the following exact files through
its protocol, inputs, pipeline, environment, parameters, evidence and outputs
fields. Keep a consumer's stronger existing manifests; do not duplicate them.
An adapter/schema is added only after the first concrete consumer shows what is
missing from the current envelope and paired evaluator.

1. **Workload manifest:** stable workload ID, hypothesis, fixture origin and
   rights, byte digests, dimensions, missingness/shape distribution, algorithm
   options, seed, preprocessing state, expected output contract and resource
   ceiling. Public engineering fixtures and restricted scientific inputs have
   distinct dispositions. A synthetic receipt must say synthetic.
2. **Comparison definition:** exact baseline/candidate revisions and binary
   hashes, locks and toolchains, intentional treatment, target/CPU features,
   compiler flags, thread/BLAS/Rayon budget, OS/image identity, cache condition,
   warm-up, randomized or balanced order, measurement boundaries and fixed
   sample-size/stopping rule. Retain independently assigned block identities.
3. **Raw observations:** every iteration, stage, process scope, unit, result
   digest/check, exit/signal, timeout/OOM and profiler availability. Never drop
   a slow, failed, missing or incompatible attempt to improve a result.
4. **Analysis:** predeclared statistic, per-pair summary, stability decision,
   ratio/effect with uncertainty, multiplicity policy and exact analysis code.
   Keep raw observations and their analysis references, not just a chart.
5. **Qualification and retention:** independent oracle result, trusted job/run/
   attempt/source identity, artifact byte verification, durable location or
   explicit preservation hold, and receiving-main evidence. Never put a file's
   own hash or its containing commit SHA inside the file.

Reuse the existing canonical JSON/hash rules. Any changed workload, protocol,
source, environment or planned comparison gets a new definition identity;
rerunning it gets a new attempt identity. Record retrospective freezes honestly.
Raw profiles may expose source paths and data: use existing classification and
retention controls, publish only eligible reviewed summaries, and retain
withheld references without disclosing restricted locators or hashes.

### Resource semantics

| Observation | Required interpretation |
| --- | --- |
| Elapsed time | Monotonic duration of named boundary; nested inclusive stages may overlap and must not be summed as a partition. |
| CPU time | User/system and process/descendant scope stated separately; not interchangeable with wall time. |
| Process peak RSS | Native unit converted explicitly to bytes; one process's high-water mark cannot identify a stage allocation peak. |
| Process-tree memory | Use an actual tree/cgroup measurement if available, state inclusion of page cache/shared pages and sampling interval. Summing each child's independent maximum is not a simultaneous tree peak. |
| Sampled memory | Report observed peak and interval; short bursts may be missed. A sampled lower bound is not a certified hard memory ceiling. |
| Allocation/copy counts | State allocator and instrumentation; total allocated/copied bytes are distinct from live heap or RSS. |
| I/O and storage | Distinguish logical bytes, physical reads/writes, compression, cache state and network transfer; include output volume. |
| Missing metric | Explicit `unavailable`/`not_applicable` reason in the linked receipt; never substitute zero or a successful check. |

Validate metric names, scopes, finite values, units and allowed ranges before
comparison. A conversion mistake, interrupted child or unsampled descendant
invalidates the affected claim, even if the parent exits successfully.

## Comparisons and gates

Start advisory. Use the existing evaluator unchanged for its supported
hardware-conditioned latency input. It requires the complete predeclared cohort
of independent matched blocks; repeated iterations within a runner are not new
independent blocks. Its six-pair minimum is a mathematical lower bound, not a
general power calculation or permission to run six expensive jobs by default.

The evaluator's context restrictions still apply. Differing dependency locks,
toolchains, hardware, cache protocols or thread counts are not silently declared
identical. Treat an intentionally changed dependency/compiler as a separately
specified experiment; qualify its adapter and treatment/comparability rules
before deriving matched context inputs. Preserve both arm identities.

Noisy, incomplete, wrong-output or mismatched evidence is inconclusive. A
`within_budget_signal` is advisory and is not proof of equivalence or a claimed
mean speedup. Predeclare confidence procedures and multiplicity for a larger
suite; do not rerun until a desired result appears. Choose practical time and
memory budgets from a calibrated consumer baseline and actual use, not a
universal percentage. Performance thresholds cannot waive an existing memory,
termination or numerical requirement.

Qualification controls must catch a seeded known slowdown, extra retained
allocation/copy, wrong output, skipped work, insufficient sampling, stale
artifact, mismatched runner, duplicate observation, unobserved exit and an
empty-success benchmark. The no-change baseline must also demonstrate its
false-alarm/noise behavior. The controls test measurement sensitivity without
asserting that synthetic behavior proves a real workload gain.

## Workload and optimization ladder

Keep kernel, stage and whole-workload cases, including small overhead-dominated,
typical, large and resource-limit cases. Include actual shape, missingness,
ties, degeneracy and concurrency patterns; do not tune only one convenient
synthetic distribution. Separate algorithmic scaling from constant factors.

Measure first; remove repeated work and materialization before adding threads,
SIMD, foreign-function layers, accelerators or a new crate. Reuse native engines
already inside existing dependencies. Test thread budgets across the whole
process tree to avoid nested oversubscription. A cache must bind all semantic
inputs and have bounded memory, invalidation and cold/warm comparisons.

For scientific Rust ports retain exact discrete IDs, ordering rules, masks,
missingness and threshold decisions. Continuous tolerances, numerical bounds
and evaluation order come from the frozen method contract. SIMD, FMA,
parallel reductions, mixed precision, alternate QR/BLAS and approximate
algorithms each need their own scientific qualification; no blanket fast-math
switch. Kernel acceleration is reported separately from the end-to-end gain.

## CI tiers, inheritance and lifecycle

| Tier | Work and budget policy | Acceptance |
| --- | --- | --- |
| Every relevant candidate | Small deterministic contract/oracle fixtures and benchmark compilation/smoke through existing checks; a per-consumer declared job timeout | Ordinary correctness gates only; no noisy wall-time gate by default. |
| Bounded diagnostic | One relevant representative profile after a hotspot question or regression; record elapsed time, bytes and tool coverage | A diagnosis, with uninstrumented confirmation required. |
| Paired qualification | Fixed independent blocks on free standard public runners; predeclared total minutes, concurrency and cancellation/timeout behavior | Advisory effect and uncertainty until calibrated promotion. |
| Periodic/release | Selected scale/concurrency/architecture cases, dependency drift replay and retained baselines on an existing justified lane | Consumer release gates only after their own qualification; no new schedule merely because this plan exists. |

The first implementation must put exact per-lane caps in the consumer's frozen
configuration and validate them before dispatch. Smaller smoke cases cannot be
represented as full-scale acceptance. Use standard public runners only where
inputs are eligible; preserve each repository's stronger execution policy.

Inheritance is two-phase: receive the common contract/adapter centrally, then
adopt its immutable commit and verified blobs through the consumer's existing
pin/managed-file mechanism. Consumer workload and method files stay local to
that repository's ownership. Test missing pin, altered blob, wrong producer,
changed schema, incompatible feature and stale receipt. Reconcile upstream
updates through existing dependency maintenance; no automatic pin movement or
bulk rollout. Verify actual receiving runs and a rollback to the last admitted
pin before claiming adoption.

Maturity requires repeatable numerical and performance results across the
declared supported environments, independent review of failure controls,
longitudinal regression evidence, reproducible release artifacts, documented
limits and an exercised rollback. Keep a supported-method/feature matrix, not
one universal "Rust qualified" flag. A consumer may mature one bounded method
while another method or architecture remains held.

## Upstream references

- [Rust Performance Book: profiling](https://nnethercote.github.io/perf-book/profiling.html)
- [Criterion documentation](https://bheisler.github.io/criterion.rs/book/)
- [pyperf documentation](https://pyperf.readthedocs.io/en/latest/)
- [Scalene source and documentation](https://github.com/plasma-umass/scalene)
- R's installed `?Rprof` and `?Rprofmem` documentation at the consumer's pinned R version.

These describe tool capabilities; they do not qualify a particular version,
consumer workload, operating system or metric interpretation.
