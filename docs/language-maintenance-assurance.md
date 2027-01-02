# Language-aware maintenance, metamorphic assurance and profiling

Decision date: 2026-12-09. Owner: F04 (#19), with F03 (#192), Python quality
(#63), F07 (#69) and scientific/native consumer owners. This is the proposed
adoption standard, not runtime qualification or permission to change protected
checks. The owner prefers pytest-gremlins over mutmut.

## Principles

Reuse native Git, GitHub CLI, Renovate, existing policy and existing test
frameworks. No competing writer, scheduler, evidence store or mandatory
paid service. Add a dependency only for a demonstrated capability gap;
qualify exact versions, license, transitive closure, supported interpreter/
compiler, negative controls, cost and reproducible results. Prefer a small
static/advisory tool before a repair engine. External proposals are untrusted
and cannot authorize changes. Apply the existing private-data and isolation
gates, preserve all required checks and qualify each consumer independently.

## Python mutation testing

Preferred candidate: [pytest-gremlins](https://pytest-gremlins.readthedocs.io/en/latest/).
It integrates with pytest and documents incremental analysis, coverage-guided
selection, parallel execution and machine-readable reports. [PyPI](https://pypi.org/project/pytest-gremlins/)
lists MIT licensing, alpha maturity and Python classifiers through 3.14 at
this review; support for the central 3.15.2 runtime is not demonstrated.
Do not downgrade a consumer or assume a wheel/interpreter works from
Requires-Python alone. Qualify the exact selected release and pytest/xdist/
Hypothesis combination in an isolated environment. Mutmut is not the preferred
default; retain historical reports and use another engine only for a documented
operator gap or incompatible qualified runtime. The upstream
[operator comparison](https://pytest-gremlins.readthedocs.io/en/latest/guide/comparison/)
describes gaps including statement deletion, exception handling and string
literal mutation. Different engines/operator sets are not directly comparable.

Once admitted, a focused command (illustrative, verify flags against the
pinned release) is:

```sh
pytest --gremlins --gremlin-targets=src --gremlin-parallel --gremlin-workers=2 --gremlin-report=json
```

Adapt targets to actual packages, not generated or vendored files. Bound wall
time, mutant timeout, workers, targets and total mutant count; do not run
mutation under production credentials or concurrently with a profiler. Test a
known-killed and intentionally surviving mutation, baseline clean tests and
timeout/error classifications. Capture exact operators, generated, killed,
surviving, uncovered, excluded/equivalent/pardoned, timeout/error counts,
source hashes and raw report digest. Define denominator explicitly; no
timeout, skipped or unknown result is a killed mutant. Require justification
and review for pardons; examine survivors instead of optimising a score.
Start with high-risk logic, then a scheduled or changed-module lane once cost
and repeatability are qualified. Do not require a universal mutation score
or replace coverage, independent tests or ordinary full-suite gates.

## Metamorphic testing

Metamorphic testing checks a specified relation between results on related
inputs, particularly where an exact oracle is incomplete or expensive.
It complements example, property-based, differential, mutation and contract
tests. A relation is itself a domain claim; an invalid relation can produce
false confidence or false failures. Record domain, preconditions, transformation,
output relation, tolerance/error bound, seed, configuration and provenance
for every relation. Positive and negative controls must show the relation is
sensitive to a relevant fault. Preserve counterexamples and report rejected
or inapplicable cases separately.

Prefer native unittest/pytest for a small deterministic relation corpus and
[Hypothesis](https://github.com/HypothesisWorks/hypothesis) for generated,
shrunk counterexamples. Use native Proptest (Rust), fast-check (Node), and
existing Julia/R test frameworks for equivalent language-native cases.
[GeMTest](https://github.com/tum-i4/gemtest) is a possible dedicated pytest
relation framework for complex multi-input/output experiments. Its
[package metadata](https://pypi.org/project/gemtest/) currently excludes
Python >=3.14, so do not add it to the central 3.15.2 runtime or force a
downgrade. Benchmark a separate compatible canary only where ordinary
tests become unwieldy. See [scientific software metamorphic testing](https://pmc.ncbi.nlm.nih.gov/articles/PMC7252536/).

Initial relation families (candidate consumers; verify each contract locally):

| Domain | Transformation | Required relation and caveat |
| --- | --- | --- |
| PR planning | Permute a complete unique observation list | Same canonical dispositions and no write authority. Duplicate records are rejected, not silently deduplicated. |
| JSON merge proposals | Exchange branches with independent key edits; reorder keys | Identical semantic candidate while exact input digests reflect the original bytes; conflicting leaves remain held. Only order-insensitive JSON objects, never ordering-sensitive arrays. |
| Data/ETL | Permute records, partition and reassemble | Same canonical output only for operations with documented order independence and associative aggregation; account for rounding and grouping. |
| Clinical timeline | Permute independently timestamped input records | Same canonical ordering under the declared tie-breaking and uncertainty rules; preserve contradictions, omissions and provenance. |
| Genomics/statistical analysis | Reorder independent observations; transform equivalent units | Same matched estimates within justified tolerance only under invariant design/contrast, missingness and RNG conditions. |
| Numerical libraries | Scale a well-conditioned linear system by nonzero factor; permute coordinates consistently | Equivalent transformed solution/residual within a predeclared norm/tolerance; reject singular or out-of-domain inputs. |
| Simulation/economics | Replay identical inputs and seed; change irrelevant labels | Same declared deterministic trace or equivalent outcomes; do not assume monotonicity with capacity or costs unless model premises prove it. |
| Bindings | Compare native, Python and Julia calls on the same accepted fixture | Equivalent values, errors, units and presence semantics; differential agreement alone does not prove scientific truth. |

Initial executable central slice: `tests/test_maintenance_metamorphic.py`.
It adds no dependency and does not alter existing pinned producer or test
files. Test relations on invented PR/JSON records only. Later Hypothesis
and domain-specific consumer suites are separately qualified. No execution
of third-party engines or private histories follows from these tests.

## Profiling and performance regression

Preferred diagnostic Python profiler: [Scalene](https://github.com/plasma-umass/scalene).
It distinguishes Python, native and system CPU time, attributes allocations
and copying, and can profile compatible GPU workloads. Useful for native
binding/Arrow/Polars boundaries, PDF/NLP pipelines and computational models.
Its native allocator, platform/GPU support and pytest integration require
exact-runtime qualification. Start with trusted synthetic workloads and
CPU-only profiling; separately qualify memory/GPU and subprocess attribution.
Use only the offline profiler, without AI optimisation options, provider
credentials or cloud upload. Profiles may contain paths, source and sensitive
context: retain private raw reports; publish only approved aggregates.

Use [pyperf](https://pyperf.readthedocs.io/en/stable/) or an existing
pytest-benchmark harness for **unprofiled** repeatable performance comparison.
Scalene is a diagnostic instrument, not a performance gate; sampling and
instrumentation perturb timing. Use native Criterion/cargo tooling for Rust,
BenchmarkTools.jl for Julia, bench for R, native Go benchmarks/pprof and
appropriate platform profilers for JVM/.NET/Swift. Do not stack profilers
with mutation/coverage instrumentation when measuring baseline throughput.

Freeze input/fixture digests, output correctness oracle, warmup/repetitions,
runtime, tool versions, OS/CPU/GPU, affinity/thread counts, dependency
lock, cache state and runner type. Capture elapsed time, peak RSS and resource
limits, and applicable GPU/memory/copy measures. Compare baseline and
candidate on comparable runners with repeated unprofiled runs, a prespecified
practical regression threshold and an uncertainty rule. A noisy or missing
measurement is inconclusive, not a pass. Start advisory; promote a gate only
after repeatability, sensitivity, costs and per-consumer budget are approved.
No profiling in every PR by default.

### Advisory hardware-conditioned latency budgets

`scripts/paired_performance_budget.py` is a small standard-library policy
evaluator. It consumes summaries from pyperf or an already qualified native
benchmark, not raw timing streams. No benchmark runner, scheduler, automatic
gate or replacement for the F04 receipt/F07 assessment is introduced.

Before observing results, declare a relative practical slowdown budget
in basis points (100 basis points = one percent), exact workload and correctness
oracle, benchmark procedure and independent matched-runner pair count
(maximum 256). A single comparison stratum binds the CPU/GPU model,
hardware allocation, OS/runtime, dependency lock, thread/affinity settings,
fixture, cache/warm-up protocol, measurement version and units by canonical
SHA-256. Within each independently assigned runner block, measure baseline
and candidate on the same host with balanced/randomized order and matched
conditions. Summarize each arm using a predeclared stable per-operation
latency statistic in positive integer nanoseconds. Multiple samples in one
runner are not independent runner blocks. Keep opaque unique pair IDs and
the complete predeclared pair inventory in the existing source-bound
receipt; a digest or ID supplied to the evaluator does not authenticate
hardware, independence or provenance.

The evaluator uses exact integer ratio comparisons against the declared
budget and an exact binomial sign test, one-sided 0.025 per direction for a
single predeclared comparison (ties count as non-evidence). At least six
independent pairs are required, and the declared pair count must be present.
Missing, mismatched, unstable or incorrect-output pairs make the result
inconclusive rather than being silently dropped. Malformed inputs and
duplicate IDs raise fixed errors. The reported classification is only
`regression_signal`, `within_budget_signal` or `inconclusive`; no output
grants acceptance or authenticates evidence. This tests directional
consistency relative to a practical threshold, not a mean speedup or a
universal cross-runner threshold. Independence and frozen cohort membership
are externally verified prerequisites, not inferred from unique strings.
For multiple benchmarks/strata predeclare multiplicity handling and
separate consumer decisions. Power depends on the true effect and
dispersion; six is a lower bound, not a general sample-size recommendation.
The illustrative 5% budget in the tests is not a universal policy.

The prior rcagent repeated observations on two different CPU models cannot
populate this paired cohort: the workload was unchanged, benchmark warnings
remain and there are insufficient independent pairs. Treat them as
inconclusive, not a measured regression or a calibrated acceptance threshold.
Nine new synthetic unit tests pass locally on Python 3.13.5 following the
expected initial missing-module failure. Pinned Python 3.15.2/full hosted
qualification is separate. The pure evaluator is opt-in and advisory until
a consumer's exact receipt adapter, repeated benchmark execution and
threshold have been qualified.

## Parsimonious Python test execution

Use the existing [advisory validation scope contract](advisory-validation-scope.md)
and [rcagent shadow pilot](https://github.com/edithatogo/rcagent/blob/38444f42d6d28e971fbd0b8af5c7f09d3c61c61f/quality/validation-pilot.md).
Do not introduce a second selector/orchestrator or migrate the central
unittest policy suite merely to install pytest plugins.

Distinguish selection (fewer tests), prioritisation (earlier failure),
scheduling (less elapsed time), and minimisation (fewer genuinely redundant
tests). Native pytest node IDs, markers, cacheprovider, `--lf`, `--ff`,
`--stepwise`, `-x` and `--durations` come first.

| Candidate | Role | Disposition |
| --- | --- | --- |
| [pytest-testmon](https://www.testmon.org/local/) | Dynamic coverage-based affected-test selection with prior-failure replay | Preferred local selector; qualify the existing pinned pilot first. |
| [pytest-impacted](https://pypi.org/project/pytest-impacted/) | Git diff, transitive AST/import graph, fixture and config invalidation; no historic coverage database required | Primary static challenger for cold CI. Beta; qualify indirect imports and resource fallbacks. |
| [pytest-impacted-rs](https://pypi.org/project/pytest-impacted-rs/) | Optional Rust import parser acceleration | Only after a measured parsing bottleneck and exact wheel/parser parity. |
| [pytest-impact](https://pypi.org/project/pytest-impact/) | Fixture-aware static impact selection | Alpha comparator; defer unless it beats the primary static candidate. |
| [pytest-picked](https://pypi.org/project/pytest-picked/) | Run or prioritise changed test files from Git | Useful while editing tests; not a source dependency selector. |
| [pytest-imply](https://pypi.org/project/pytest-imply/) | Explicit test implication; omit a weaker test after a declared stronger test passes | Research-only minimisation candidate. Implication requires independent proof; documented xdist limitation and protocol-hook interactions. Never use to skip required safety/numerical checks. |
| [pytest-regsmart](https://pypi.org/project/pytest-regsmart/) | Regression test prioritisation and selection | Exploratory; verify source, algorithm, runtime and safety before use. |
| [pytest-coverage-impact](https://pypi.org/project/pytest-coverage-impact/) | Coverage impact analysis | Alpha exploratory comparator, not an acceptance selector. |
| [pytest-xdist](https://pytest-xdist.readthedocs.io/en/latest/distribution.html) | Bounded parallel workers and fixture grouping | Retain where qualified; use loadscope/loadfile/loadgroup for costly shared fixtures. |
| [pytest-split](https://github.com/jerry-git/pytest-split) | Duration-balanced shards | Optional for large suites only; sharding does not reduce test obligations. |

Compare static and dynamic selection as independent challengers, not
intersected filters. The union can be evaluated conservatively if it adds
measurable fault recall, but prefer one admitted selector over layered
complexity. Testmon tracks executed Python code, selected environment
identities and installed versions; static assets and external services
are explicitly outside its tracked dependency scope. Static graphs
also cannot prove every dynamic dispatch, native extension, subprocess
or data dependency. A no-selection baseline must run and pass before
reusing its dependency evidence. Keep local caches private, environment-
and baseline-bound; no testmon.net, shared untrusted caches, or upload.
Do not persist results from untrusted PR code as authoritative evidence.

Illustrative commands in a qualified pytest-based consumer:

```sh
# Fast debugging; never an acceptance result.
python -m pytest --lf
python -m pytest --ff -x

# After admitting the pinned testmon overlay; advisory only.
python -m pytest --testmon-noselect
python -m pytest --testmon

# Native unfiltered oracle in the normal locked consumer environment.
python -m pytest --cache-clear
```

The final command is unfiltered only when the acceptance environment has
no selectors in addopts, environment variables, wrappers or autoloaded
plugins; independently compare the full collected test identities and
outcomes. If testmon is installed in that environment, explicitly disable
it with --no-testmon. Never set last-failed-no-failures=none for acceptance.
An empty or all-deselected run is not an acceptance pass. Use a no-selection
oracle and existing required checks on the exact candidate/receiving
revision. Do not alter global addopts or silently combine selection with
coverage, mutation, profiling or test-order plugins.

Always choose full validation for a missing/invalid/stale cache or inventory,
unreviewed paths, added/deleted/renamed files, shared fixtures, conftest,
dynamic plugin registration, dependency/lock/interpreter/CI changes,
native/FFI/subprocesses, schemas, datasets, configuration, resources,
security, scientific acceptance or other ambiguous effects. A reviewed
static selector may eventually handle more cases only after demonstrated
negative controls; protected acceptance remains unchanged.

### Qualification and genuine test minimisation

Reuse F04/F07 paired evidence. Freeze an independent full test inventory,
candidate/base revision, interpreter, lock, fixture digests and test
environment. For each seeded change, run each candidate independently
against the same-revision full oracle; preserve collected/selected/
deselected/executed identities, actual per-node outcomes, exits, missed
failures, timing, runner time, cache seeding/restore cost and resource use.
Include direct and transitive imports, new tests, dynamic imports, altered
fixtures, static files, native bindings, subprocesses, schema/lock edits,
multiple simultaneous edits, stale/corrupt/empty cache, skips/xfails and
flaky results. Do not infer an empty failure cache or skipped check is green.
Zero observed missed failures on the bounded cohort is necessary, not
proof of completeness. Estimate recall only with a nonzero denominator;
missing evidence is inconclusive. Retain full-suite milestone gates.
Compare repeated timing including setup and selection overhead; no speed
claim without measured net savings.

For permanent suite minimisation, use per-test branch coverage and
pytest-gremlins kill signatures as advisory evidence to identify duplicate
tests. Equal coverage is not logical equivalence. Require preserved
assertions/oracles, fault detection, boundary cases and domain requirements
before deleting or subsuming tests. A small candidate covering equivalent
code but weaker invariants is not equivalent. Never delete tests based
only on a set-cover score, model recommendation or pytest-imply marker.

### Native negative-control observation (9 December 2026)

A disposable three-test fixture was exercised with installed Python 3.13.5,
pytest 9.0.2 and plugin autoload disabled. Initial full execution failed
test_known and passed two tests. After fixing it and introducing a failure
in test_other, --lf ran only test_known and returned zero; the full oracle
ran all three and failed. --ff ran test_other first, detected the failure
and still ran all three. After fixing both, an empty-cache --lf with
--lfnf=all ran all three successfully. Five expected observations passed.
Two initial harness attempts had assertion/variable errors, corrected
before the final observation; they were not test-selection defects.
This is native CLI evidence only, not Testmon, static-selector or 3.15.2
qualification. The executor cannot resolve PyPI or GitHub for installation;
reuse the existing isolated consumer pilot when package access is available.

### Observed rcagent qualification (9 December 2026 UTC)

The receiving [PR #400](https://github.com/edithatogo/repository-standards/pull/400)
is merged at `a396ba8926889e76471e4938ce382d394c28a20e`. These consumer
observations refine the proposed adoption sequence, not the existing mandatory
validation or scientific acceptance.

- [Original Testmon full-suite pilot](https://github.com/edithatogo/rcagent/actions/runs/46403328515):
  8 of 3,320 tests selected on one diagnostic regression, 0.647s selected
  versus 89.111s full; dependency seeding took 299.747s. Exact failing node
  was detected by both arms. One selected-only case is not generalisation.
- [Synthetic selector comparison](https://github.com/edithatogo/rcagent/actions/runs/48319113895/job/148356458622),
  revision `5ccb507729cbabba1f5f9de6a7630c3bd2034083`: Python 3.15.2,
  pytest 9.2.0, Testmon 2.4.1 and pytest-impacted 0.47.2 installed from
  isolated hash-verified wheel overlays. Six seeded failing nodes across
  six independent change cases; each selector detected 4/6. Testmon missed
  static JSON and subprocess changes; pytest-impacted missed computed
  imports and subprocess changes. Both emitted exit zero for certain
  empty selections. The independent full oracle detected all six.
  The union would detect 5/6, not 6/6. Post-change aggregate elapsed times
  on the tiny cohort were 5.045s full, 6.316s dynamic, 10.548s static;
  dynamic seeding additionally cost 7.144s. Do not infer speed from test
  count alone. Preserve the earlier failed dependency and invalid-receipt
  attempts.
- [Receiving rcagent PR #260](https://github.com/edithatogo/rcagent/pull/260)
  adds six permanent regressions for empty-success receipt and independent
  full-oracle omission; local exact-source tests passed and the
  [hosted focused follow-up](https://github.com/edithatogo/rcagent/actions/runs/48323666340/job/148372755810)
  passed all 19 cases, including expanded Docling tests. The native receipt
  parser is unchanged. The PR has its own full protected checks.
- [Pyperf and mutation baseline](https://github.com/edithatogo/rcagent/actions/runs/48322573888/job/148368830947)
  used exact-wheel pyperf 2.11.0 on the existing synthetic schema-validation
  and provenance workload, two same-runner independent 24-value batches:
  30.7 +/- 0.2ms and 30.7 +/- 0.3ms per round-trip; the second batch carried
  an instability warning. No performance gate or demonstrated improvement.
  Artifact [16293664940](https://github.com/edithatogo/rcagent/actions/runs/48322573888/artifacts/16293664940)
  has reported archive SHA-256 `4360209bf59246772826edd3f7c6f12a7a9a580770684e4350bc1402c7abdfee`
  and 14-day retention; log-derived aggregates persist here, raw artifact
  durable retention is not established.
- Same Docling validator and pytest-gremlins 1.13.2: 25 mutants, initial
  21 killed, 3 survived, 1 error (8 tests); follow-up 24 killed, zero
  survivors, 1 error (13 tests). Added precise invalid-object, missing
  class, deterministic serialization and case-permutation/hash-binding
  assertions. The error is the module entrypoint comparison mutant
  `docling_synthetic_evaluation_de0c_g025` at line 102: the changed guard
  invokes CLI argument parsing during bootstrap and raises SystemExit.
  Keep the error distinct, not a kill or pardon. Do not change the separate
  existing 24/24 release-admission mutation gate.
- [Actual-suite expansion](https://github.com/edithatogo/rcagent/actions/runs/48322573888/job/148368830706)
  retained a negative result at `9d7a32622f4a3d192734859ba53e15a76810fc82`:
  unfiltered baseline exit zero (173.858s); Testmon instrumented baseline
  exit one (586.001s; 4,605 passed, one failed, one skipped).
  Hypothesis reported a 239.09ms execution against its 200ms deadline in
  `test_label_changes_preserve_topology_and_inputs`. No selection attempt
  occurred, so no full-suite selection coverage or missed-fault rate can
  be inferred. This is an instrumented timing failure, not evidence of
  an invalid AcciMap scientific assertion. Preserve the ordinary deadline.
- [Fixed real-test cohort comparison](https://github.com/edithatogo/rcagent/actions/runs/48327905663/job/148387963543)
  succeeded at `ffe0c52859744396b35321d20483fe40b16c4f7e`.
  The same pinned Python/pytest/selector versions and the new receiving
  metamorphic test bytes ran a fixed five-file cohort (104 node identities):
  Docling synthetic evaluation, evidence core, release admission, release
  source and absolute process deadline tests. Clean baseline passed in
  6.415s; Testmon seeding passed in 17.997s with exact phase parity.
  No Hypothesis deadline change. Three disposable edits produced two
  failing nodes each; the unfiltered oracle ran all 104 each time.

  | Edit | Unfiltered time (s) | Testmon nodes/time (s) | Static nodes/time (s) |
  | --- | ---: | --- | --- |
  | Docling diagnostic | 5.357 | 13 / 1.809 | 13 / 3.851 |
  | Static JSON receipt | 5.464 | invalid empty-success / 1.740 | 104 / 7.722 |
  | Release inventory diagnostic | 5.417 | 16 / 1.833 | 16 / 3.990 |

  For the two source edits both selectors recorded zero omitted failures
  and no outcome or inventory mismatches. The static JSON edit was routed
  to full validation; Testmon emitted exit zero with an invalid native
  receipt again, so no selected-only acceptance. Preserve the independent
  oracle; compare amortised costs rather than counting nodes. This is a
  bounded representative cohort, not the complete rcagent test suite.
- [Per-test signature canary](https://github.com/edithatogo/rcagent/actions/runs/48324805162/job/148376855239)
  succeeded on `e27866b97046b6d019f7770e8671efb1cb59af4a` after preserving
  the [first missing-context failure](https://github.com/edithatogo/rcagent/actions/runs/48324231949/job/148374816861).
  Locked coverage.py 7.15.2 with the default sysmon core silently loses
  dynamic contexts; [upstream 7.15.3 changelog](https://coverage.readthedocs.io/en/7.15.4/changes.html)
  documents that limitation. Explicit diagnostic-only pytrace restored
  exact per-node arc evidence, without changing normal coverage or locks.
  All 13 Docling nodes had nonempty signatures. One equal-arc group of
  three invalid-object cases (null, array, non-string-keyed dictionary)
  was investigated independently against the same 25 mutants. Every node
  killed g001/g004/g005, with the same g025 error and identical observed
  verdicts. Preserve the three separate input-shape assertions despite
  matching measured signatures; these are inexpensive boundary tests.
  No test deletion, broad equivalence or protected acceptance authorised.

- [Independent runner pyperf repetitions](https://github.com/edithatogo/rcagent/actions/runs/48327905663):
  exact pyperf 2.11.0, same synthetic workload/fixture, eight workers
  with six values each (48 measurements per batch), three warmups and
  minimum-time 0.25s. On AMD EPYC 9V74 (four logical CPUs), 30.4 +/- 0.6ms
  and 30.4 +/- 0.4ms; on AMD EPYC 9V45 (four logical CPUs), 25.5 +/- 0.6ms
  and 25.3 +/- 0.7ms. All batches retained warnings that 95% certainty
  of less than 1% variation was not established. Within-runner differences
  were not significant. Different hardware models explain why these
  cannot be a single cross-runner latency budget; prefer paired same-host
  comparisons with recorded CPU/OS/runtime metadata and practical
  thresholds. No code-speed improvement claimed. Raw archives
  [16295729225](https://github.com/edithatogo/rcagent/actions/runs/48327905663/artifacts/16295729225)
  and [16295959234](https://github.com/edithatogo/rcagent/actions/runs/48327905663/artifacts/16295959234)
  have reported SHA-256 values
  `a8501184665c12cc3d921a041dc3ab19d66fdaa0f0b4709e0b0f9ff1e10ca9c8`
  and `3b378cad789d25dd0a3fc5e9ef172f069a29d85d14cfe538b3b835272f221983`,
  with 14-day retention.
- [Evidence-core mutation expansion](https://github.com/edithatogo/rcagent/actions/runs/48327905663/job/148387963144)
  at the same qualification head: 54 focused tests passed, 72 mutants,
  65 killed, seven survived, zero errors. [rcagent PR #261](https://github.com/edithatogo/rcagent/pull/261)
  adds typed-reference permutation, metadata-only public projection,
  audit-chain prefix/order, release inventory completeness/order and
  translated deadline relations. The updated receiving test commit
  `986783db8c430f34640ca52a7493e815b5fe2a30` strengthens all seven
  survivor locations without changing production source. The follow-up
  [run 48328662567](https://github.com/edithatogo/rcagent/actions/runs/48328662567/job/148390704790)
  succeeded at `f8843f65ab84791ab3deaee39b4895e4b20767f2` using the
  exact receiving test blob `fe6c36fbe58deabd40f59877fcf50d60dba5591b`:
  58 focused tests passed, 72/72 mutants killed, zero survivors, errors,
  timeouts or pardons. All seven previously surviving mutants were killed.
  Same evidence-core source, operator inventory and no coverage filtering;
  no changed production source or global mutation threshold. Follow-up
  archive [16296039727](https://github.com/edithatogo/rcagent/actions/runs/48328662567/artifacts/16296039727),
  reported SHA-256
  `80eb3b9e2490e0ed40231e8b80d63f062649b308a091992631009b9a202892ba`,
  14-day retention. The consumer PR's full protected validation and
  review remain separately required.
  Baseline archive [16298045718](https://github.com/edithatogo/rcagent/actions/runs/48327905663/artifacts/16298045718),
  reported SHA-256
  `bab52255828b92f7698a6c99d83c0a909d1fcdd482b9b12f1bd4479c8ea74719`,
  14-day retention.
- Independently reproduced the Docling entrypoint mutant on Python
  3.13.5 in a disposable directory with source bytes matching Git blob
  `0ffdc6c054c41868f85a5f22559d83183840c297`. With a stub for the
  unused imported helper, original import exits zero; changing the
  module guard from equality to inequality invokes argparse during import
  and exits two. This distinguishes the mutant independently but does
  not change pytest-gremlins' instrumentation-error verdict.

Operational decision: Testmon remains the preferred **advisory** dynamic
candidate for larger suites with reviewed dependencies; the static
challenger has no demonstrated net benefit on this cohort. For unknown
resource, fixture, dynamic dispatch, subprocess/native, lock or environment
changes, use the full route. Missing or empty-success evidence is invalid
for acceptance, not a successful no-op. No baseline tests, required checks,
normal lockfiles, scheduling or consumer-wide selection policy changed.
Reconcile under F04 #19 and rcagent Track 13 #125.

### Cross-consumer receiving evidence (10 December AEST)

- [Voiage #1450](https://github.com/edithatogo/voiage/pull/1450) corrects
  the advisory Testmon wrapper by separating source/database no-op identity
  from cache invalidation. Ten synthetic cases: eight fail on old source,
  ten pass on corrected source. Exact current head
  `c6e4cf9c4d9141241baf9501d8a8e7b425333e9b` has 37 successful checks and
  two conditional skips. GitHub reports blocked and the head is unsigned;
  do not override repository protection or assert a specific inaccessible
  ruleset requirement.
- [Voiage paired mutation comparison](https://github.com/edithatogo/voiage/actions/runs/48333926815)
  on Python 3.15.2/pytest 9.2.0/Mutmut 3.8.1/Gremlins 1.15.0:
  critical 40/40 versus 11/11 killed, 2.333s versus 5.231s;
  broad 51/65 versus 6/9, 16.851s versus 49.351s. Different generated
  inventories are not interchangeable.
- [Follow-up run](https://github.com/edithatogo/voiage/actions/runs/48426232416)
  at `4ddd38281ed1d31af2a6d44539aa0630a390ba8a` and
  [PR #1451](https://github.com/edithatogo/voiage/pull/1451) five added
  behavioral assertions: broad Mutmut 58/65 and Gremlins 8/9. Critical
  remained 40/40 and 11/11. Across both cohorts native Mutmut differences
  cover 105 IDs; extra assignment, argument, membership and string
  mutations prevent substitution based on percentages. Gremlins guided
  versus unfiltered verdicts match all 20 identities; reported selection
  obligations 59/286 critical and 49/423 broad (not observed execution
  counts), times 5.968/6.005s and 37.569/38.117s respectively. One paired
  observation per cohort, no established net performance benefit.
  Broad strict-zip, fallback-text and byte-order survivors are retained,
  not declared equivalent or excluded. Raw archive IDs
  [16345147541](https://github.com/edithatogo/voiage/actions/runs/48426232416/artifacts/16345147541)
  and [16343948984](https://github.com/edithatogo/voiage/actions/runs/48426232416/artifacts/16343948984),
  SHA-256 c7dc3289c077e433d76e0d7790fabb401728e5c116fcb7323b925944ab57a4b4
  and be5ec80819951fe16e75492e3bad470c760249c254eb1f133eb9bd7dd2046132.
  Current receiving #1451 head `13a090b76f6b408cf49fc828efbee2290268dad5`
  differs by assertion wrapping and has 37 successful checks/two conditional
  skips; protected integration remains blocked. Keep mandatory Mutmut
  gates and their independent reviewed baselines. Prefer Gremlins for new
  diagnostic testing only where the generated fault classes are suitable.
- [MCHS #435](https://github.com/edithatogo/mchs/pull/435), head
  `c7fe7ed10ca1b65a9f7b81e8b18a321d2d859a6a`, passed installed Julia
  Linux 1.11.9, macOS 1.13.4 and Windows 1.13.4 configurations for
  synthetic native ED batch permutation, partition/reassembly, duplicate
  preservation, scalar parity and input nonmutation. Overall checks
  failed dependency audit: old stack filelock 4.2.4 and serde_json 1.0.150.
  [Parent #428](https://github.com/edithatogo/mchs/pull/428) was reconciled
  to current master at d718224a3d3a1257b35bf8cc4a6f64c5baef7a1f,
  preserving master's filelock 4.3.0, registry evidence and remaining
  migration criteria, and the Windows-capable qualification.
  [#436](https://github.com/edithatogo/mchs/pull/436) proposes the
  patched serde_json 1.0.157 lock entry with native locked validation
  required. These are proposed changes, not completed security fixes.
  Refresh #428, #430, #431 and #435 serially against receiving revisions;
  do not repin or release the legacy/registered wrapper.
- rcagent #260 and #261 each have 20/22 successful checks; the two
  remaining offline-security jobs per PR are queued. Restore the
  authorized dedicated runner and retain full security checks.

Remaining gates: exact-head protected integration of the consumer PRs;
same-hardware paired performance observations and receipt binding;
additional larger-cohort mutation guidance, surviving fault-class review
and measured replacement decision; staged Python and native profile
propagation. Keep optional tools optional. Do not automatically install all
catalogue entries or claim universal adoption from a few qualified slices.

## Additional pytest plugins by capability

These are proposed opt-in profile capabilities, not universal dependencies.
Check the actual consumer lock and existing installations first.

| Capability | Preferred or conditional candidates |
| --- | --- |
| Execution and isolation | pytest-xdist, pytest-cov, pytest-randomly, pytest-timeout, pytest-socket; pytest-repeat for targeted flake reproduction, pytest-rerunfailures only for explicitly classified quarantined failures. |
| Scientific regression | pytest-regressions first for numerical/array/dataframe comparisons; Syrupy only where a separate snapshot format is needed; pytest-cases/datadir if native parametrisation and tmp_path are insufficient; nbval or nbmake for applicable notebook contracts. |
| Resources | pytest-memray for allocation budgets, pytest-benchmark for microbenchmarks when already appropriate; CodSpeed optional only after free entitlement and privacy qualification; pytest-crap as a prioritisation heuristic, not defect risk or acceptance. Retain Scalene for diagnosis and pyperf for unprofiled measurement. |
| API contracts | Schemathesis for OpenAPI/GraphQL property-based tests, one of pytest-httpx/RESPX/responses matching the HTTP client, pytest-asyncio or AnyIO per actual backend. |
| Integration | pytest-subprocess/pytest-console-scripts for appropriate CLI boundaries, time-machine for clock tests, Testcontainers for scoped real services, pytest-playwright for browser consumers. Preserve native disposable Git and actual service acceptance. |
| Evidence | Built-in JUnit XML where adequate; pytest-reportlog for event-level records, pytest-metadata for redacted environment, optional JSON-report/harvest/html only for a distinct reporting need; pytest-bdd/checkdocs when behaviour specifications or package docs warrant them. |

Record random seeds, limit xdist workers, verify fixture and RNG isolation,
keep retries zero by default, and do not mistake pytest-socket for OS
network containment. Golden updates require independent reference evidence.
Profile, benchmark, mutation and coverage lanes remain separately qualified.
Never install all listed plugins automatically. Pin exact compatible releases,
hash closure, check license and runtime; no hidden network service, secrets
or private report publication.

Priority: qualify the existing testmon pilot and pytest-impacted challenger;
then pytest-regressions, pytest-randomly, pytest-memray, pytest-reportlog,
pytest-subprocess and Schemathesis where applicable. Use existing F04/F07
receipts and profile-specific canaries for observed adoption and rollout.

## Candidate catalogue and existing-tool reuse

The order is deterministic transformation, compatibility, resource efficiency,
then residual agentic proposals. Check actual installations and supported
versions before adopting; no global lockfile or workflow change is implied.

| Profile | Preferred candidates by capability |
| --- | --- |
| Cross-language | ast-grep for structural patterns, Difftastic for review, Tree-sitter only where a maintained parser/tool does not suffice; Weave/Mergiraf/GitWand for isolated merge comparison; gitresolve shadow-only pending fail-closed qualification. |
| Python | **[Astral Python Stack](astral-python-stack.md)** (`uv` + `uv.lock`, `ruff` check/format, **`ty` `1.5.0`** via `reusable-python-astral-ci.yml` / `reusable-ty-check.yml` / `python-quality.yml`, `astral-sh/attest-action` for PEP 740 attestations; replaces `pip`/`poetry`/`pipenv`/`pyenv`/`black`/`isort`/`flake8`/`mypy`/`Pyright`), LibCST for codemods, Griffe for API compatibility, deptry/import-linter/Vulture for hygiene, Hypothesis, pytest-gremlins, Scalene, pyperf; pytest-testmon advisory against full-suite oracle. |
| Rust | rustfmt/Clippy/LLVM coverage (retain), cargo-semver-checks, cargo-public-api, cargo-machete, cargo-hack, cargo-nextest, cargo-mutants, cargo-msrv, Proptest, Criterion; cargo-binstall only with qualified binary provenance. |
| Node | TypeScript compiler, ts-morph or jscodeshift (one per supported migration), Knip, publint, Are the Types Wrong?, fast-check, StrykerJS. |
| Julia | Aqua.jl, ExplicitImports.jl, JET.jl, JuliaFormatter.jl, BenchmarkTools.jl. |
| R | lintr, styler, revdepcheck, renv, testthat, bench. |
| Other | Go native vet/test/bench/pprof and selected Staticcheck/govulncheck; JVM/Android licensed OpenRewrite recipes, Detekt/ktlint; SwiftLint/SwiftFormat/API digester; Roslyn/.NET format/API checks; PowerShell PSScriptAnalyzer/Pester; SQLGlot or SQLFluff; ruamel.yaml/TOMLKit/Taplo; latexmk/ChkTeX/latexdiff; Markdownlint/Vale/Lychee; oasdiff/Buf where API schema contracts exist. |
| GitHub transport | Retain gh; compare PyGithub/ghapi only where replacing transport complexity is demonstrated; native Git first, Dulwich/pygit2, Octocrab/gitoxide/git2, Octokit/isomorphic-git, go-github/go-git, Julia LibGit2, Octokit.NET/LibGit2Sharp only for an actual binding need. Probot/Octokit if a dedicated webhook app is justified. |

Google repo-automation-bots and Kodiak/Mergify queue optimisation are design
comparators, not additional authorities. Renovate stays the dependency
provider. GitHub Agentic Workflows/Rizzler are research candidates only for
residual reasoning in the existing isolated lane. No cloud inference or
provider installation is authorized by this plan.

Source links for priority candidates: [ast-grep](https://ast-grep.github.io/),
[Difftastic](https://github.com/Wilfred/difftastic),
[LibCST](https://github.com/Instagram/LibCST),
[Griffe](https://github.com/mkdocstrings/griffe),
[deptry](https://github.com/fpgmaas/deptry),
[cargo-semver-checks](https://github.com/obi1kenobi/cargo-semver-checks),
[ts-morph](https://github.com/dsherret/ts-morph),
[Knip](https://github.com/webpro-nl/knip),
[Aqua.jl](https://github.com/JuliaTesting/Aqua.jl),
[OpenRewrite](https://github.com/openrewrite/rewrite).
Reconcile with the existing [tooling exclusions](tooling-exclusions.md)
and [scientific/native policy](scientific-native.md).

### Deterministic maintenance: what to run here

- Keep [Ruff](../.github/workflows/python-quality.yml) and
  [zizmor](../.github/workflows/zizmor.yml) as checks. Review a safe-fix diff
  locally before proposing it. Neither [unsafe Ruff fixes](https://docs.astral.sh/ruff/linter/#fix-safety)
  nor [unsafe workflow fixes](https://docs.zizmor.sh/usage/) preserve behavior
  by contract. A repeatable edit is not a proof of equivalence.
- Use ast-grep for a recurring structural edit with positive and negative
  examples; reserve OpenRewrite for a migration that needs type resolution.
  Trial [Biome](https://biomejs.dev/linter/) only against a specific JS/TS
  project's existing checks. Require a clean second run, a bounded diff and
  the receiving project's tests. Do not add a standing rewrite job.
- Keep [Renovate](../renovate.json) and the [pin checks](release-supply-chain-standard.md#workflow-and-composite-action-pins).
  The [shared preset](https://github.com/edithatogo/renovate-config/blob/c16e72dbc29f0df4a06b2ea7094ebb5e3b539970/default.json)
  rebases behind-base branches; conflict-only rebasing would miss clean but
  stale branches under strict checks. Use `pinDigests` for supported unpinned
  inputs, not as proof of coverage: the local rule is scoped to APM. Actions
  already carry full SHAs; the TeX image has a separate digest matcher.
  Prefer the native manager over shell hooks. [Hosted postUpgradeTasks](https://docs.renovatebot.com/mend-hosted/faq/)
  are restricted by plan and allowlist, not enabled by repository JSON alone.
- Keep [native branch updates](automatic-pr-branch-updates.md) and the
  [merge guard](../scripts/pr_automerge_guard.py). Don't add Kodiak or
  [comment-driven rebases](https://github.com/cirrus-actions/rebase).
  Evaluate [Mergify](https://docs.mergify.com/merge-queue/) **instead** of
  overlapping automation only if measured queue contention justifies batching.
  [autofix.ci](https://autofix.ci/) separates its token from fork code but
  still grants a branch update. Neither it nor
  [create-pull-request](https://github.com/peter-evans/create-pull-request)
  is needed as another writer.
- [Release Please](https://github.com/googleapis/release-please) needs reliable
  Conventional Commit input. A release PR does not authorize a tag or prove
  artifact provenance. No central OpenAPI client needs generation here:
  choose [Orval](https://github.com/orval-labs/orval) for a TS client or
  [OpenAPI Generator](https://openapi-generator.tech/docs/usage/) for other
  targets only when a consumer owns that contract. JSON Schema is not an
  OpenAPI service; Protobuf needs its [own compiler](https://protobuf.dev/getting-started/pythontutorial/).
  Pin generator and inputs, regenerate twice and compare with tracked output.

### CI failure diagnosis: keep the existing recovery path

GitHub's [agentic workflow tutorial](https://docs.github.com/en/actions/tutorials/develop-agentic-workflows-in-github-actions)
compiles Markdown to a committed `.lock.yml` and uses a coding agent to
review test adequacy. This repository does not run that workflow. Keep the
[local review proposal](local-ai-pr-review-standard.md) in shadow mode:
no cloud inference or new review credentials. A model's opinion cannot
replace independent schema tests, mutation controls or the full policy suite.

[Pascoal's self-healing CI example](https://pascoal.net/2026/03/12/self-healing-ci-using-gh-aw/)
separates transient failures from code defects and verifies a build before
opening a fix PR. Keep the distinction, not its all-role trigger or permission
to edit protected files. Our [central recovery job](../.github/workflows/maintenance-ci-recovery.yml)
already supports one opt-in retry for a fresh first-attempt `startup_failure`
with zero jobs on two pinned main workflows. That is not a retry for a failed
test. [Public failure intake](../scripts/public_ci_failure_intake.py) classifies
job and step metadata without consuming logs, artifacts or PR code.

#### Local CI diagnosis pilot

Use the [local command](../scripts/local_ci_diagnosis.py) to decide **what
to check next**, not whether to rerun or merge. Run it from a trusted checkout.
It has no network client, credential, model invocation or writer. There is
no Actions trigger. Two paths keep actual CI metadata out of model requests:

1. **Historical attempts.** Reuse the public intake classifier and exact
   step rules. An `inspect` result identifies a probe, not a cause. For a
   failed Conductor check, compare the same commit's gitlink and lock.
   Only different pins produce a `finding`. Equal pins do not prove success.
   An unknown label abstains; incomplete, mismatched or ambiguous attempts
   hold. Nothing about a past attempt establishes current ref freshness.
2. **Agent shadow replay.** Run the same rules on fixed synthetic examples.
   Only unresolved examples become typed questions for the local
   `ci_diagnosis` role. Score saved responses against author labels. This
   path cannot receive a historical step name, fetch a model, select a
   provider, or change the first path's result.

For example, with `jq` and a saved **public** response from
`GET /repos/{owner}/{repo}/actions/runs/{id}/attempts/{attempt}/jobs?per_page=100`,
supply the expected repository, head, run and attempt from the failed run,
not from its jobs. Keep inputs private. Use one complete page, one failed
job and one failed step. Do not include logs, artifacts or source.

```sh
jq --arg repository "$REPO" --arg head_sha "$HEAD_SHA" \
   --argjson run_id "$RUN_ID" --argjson run_attempt "$ATTEMPT" '
  {$repository, $head_sha, $run_id, $run_attempt, total_count,
   jobs: [.jobs[] | {id, run_id, run_attempt, head_sha, check_run_url, status,
     conclusion, steps: [.steps[] | {number, status, conclusion,
       name: (if .conclusion == "failure" then .name else null end)}]}]}' \
   < jobs.json | .venv/bin/python -B scripts/local_ci_diagnosis.py
```

To follow a `conductor` probe, include an additional top-level `pins`
object with `head_sha`, `gitlink` (mode 160000 at `.repo-tools/conductor`)
and `locked_commit` (`tooling/conductor-lock.json` → `commit`), all full
commit IDs observed at the specified revision. The command checks internal
consistency, not authenticity. It accepts at most 512 KiB on stdin; a
hold exits 2. Exit 0 means a report was produced, not that CI passed.

**Observed 18 December 2026.** The ten latest failed runs sampled in each of
this repository and the Typst consumer all yielded `other_step_failed`.
Local replay found five pin mismatches on five Typst revisions, suggested
ten inspections and abstained five times. The five mismatches repeated
the same update, not five independent defects. For example,
[Typst #45](https://github.com/edithatogo/unimelb-thesis-template-typst/actions/runs/50177684670/job/154742031408)
changed only the gitlink. Consult the [rollback rehearsal](enforcement-policy-standard.md)
and update the lock and gitlink together; do not retry that revision as
a transient failure. These observations are not a model benchmark.

```sh
# No model or credentials needed. The empty replay must report missing: 5.
.venv/bin/python -B scripts/local_ci_diagnosis.py --requests
printf '{}\n' | .venv/bin/python -B scripts/local_ci_diagnosis.py --replay
PYTHONPATH=scripts:tests .venv/bin/python -B -m unittest test_local_ci_diagnosis
```

`--requests` maps SHA-256 to the exact ASCII request string.
`--replay` reads a JSON object mapping those digests to **strings** containing
saved [System One](../scripts/decision_systemone.py) response JSON.
The `d1:3b` alias is a fixture identifier, not admission. Unknown keys
hold; missing and invalid replies are counted separately. Request digests
do not authenticate a response. A probe needs a unique winner at ≥90%
(provisional); any winning transient claim counts against the pilot and
never authorizes a retry. See [tests](../tests/test_local_ci_diagnosis.py)
for correct, misleading, low-confidence and forged examples.

The [role registry](../registry/model-roles.json) has no admitted CI model.
Keep inference off until runtime, rights, resource, isolation and independent
evaluation gates clear. Compare against rules alone on held-out cases:
additional correct probes, incorrect probes, false transients, abstention,
latency, cost and maintainer time. Unmeasured values are unknown, not zero.
Stop if there is no benefit or if a regression is mislabelled retryable.
No model-triggered reruns, comments, commits or PRs. The existing controller
owns any proposed repair; independent checks on the exact revision still decide.

#### Frozen CI comparison v1

[Tracking issue #192](https://github.com/edithatogo/repository-standards/issues/192).
The first [eight public controls](../scripts/local_ci_diagnosis.py) test the
instrument, not a model. Before scoring, commit the case IDs, repository,
incident family, time, inputs, injected faults and expected probes. The pinned
SHA-256 is over the ordered rows in compact ASCII JSON. The source revision
also binds the synthetic attempt builder, paired pin values, rules, questions
and scoring code. An independent reviewer checks the fault assignments against
the scenario, not a worker's answers. A digest detects drift, not authorship.

* January–February: one known pin mismatch and one lint inspection. Only
  the former has causal evidence in the input.
* March: two views of **one** parser assertion regression, one import-order
  fault. April: a temporary host interruption, unused local and serialization
  regression. These are simulated windows and incidents, not real history.
  Even a known injected transient cannot justify retrying by step name.
* Replay the same complete synthetic attempts in both arms. Preserve every
  finding and inspection. A hold blocks the batch; only abstentions get
  questions. Only the step is sent as state. The two question IDs bind
  the exact template, role, frozen cohort, case, run and attempt. Treat every label as
  untrusted data. No caller-supplied case or historical prompt is accepted.

Before staging a candidate, check that its features are available to both
arms and that its labels answer the question. Try different faults with
the same visible state. If they collide, do not use case IDs, fabricated
history or raw logs to distinguish them. See the [step-only counterexample
and CPU candidate review](../conductor/tracks/frontier_06_agent_assurance_20261113/ci-input-fit-20261219.md).
Keep any richer inputs in a separately reviewed comparison, not v1.

For an independent comparison, freeze the strongest rules and authenticated
source, input, labels, oracle, worker and policy digests **before** collecting
answers. Group related revisions, retries and variants into one incident.
Assign whole families and repositories to disjoint development, evaluation
and later replication windows. Reject any overlap, not just duplicate IDs.
Exclude these controls, all five published examples, the 36 inspected failures
and their related incidents. A new blind cohort needs separate review; it
cannot be supplied on stdin. This PR contains no blind results.

The comparison is saved-response only. Run with the expected numeric run ID
and attempt from a trusted source, **not** from a response. For a smoke test
using fictitious IDs and no answers:

```sh
.venv/bin/python -B scripts/local_ci_diagnosis.py --comparison-requests 17 1 |
  jq '{run_id, run_attempt, cohort_sha256, responses: {},
       resources: {baseline: {}, candidate: {}}}' |
  .venv/bin/python -B scripts/local_ci_diagnosis.py --compare 17 1
```

For each answered case, set `responses[case_id]` to an object with
`request_sha256` (SHA-256 of the exact ASCII string at `requests[case_id]`)
and `response` (a System One JSON string). Preserve both exact question
names inside the reply. No cross-run, case or mode reuse. Unrequested
cases, wrong outer envelopes, digest mismatches and unreadable replies
(including duplicate keys at any depth) hold the whole comparison. Do not
report zero harms for an ambiguous batch. Decodable but malformed answers,
including unknown classes and transplanted inner answers, count as invalid,
never as missing or a correct abstention. Run binding is not
authentication or a replay ledger. Retain one independently verified receipt
per case and run; repeated offline scoring is not replication.

Score independently verified **failure classes / all eligible cases**
(`failure_class_accuracy_ppm`, rounded down). A finding needs supporting
evidence. An inspection is only a probe. For each question require a unique
winner at ≥90%. Unknown, missing, invalid, tied and abstaining results add
no successes, even when abstention is prudent. Report class precision
(correct / predicted), recall (correct / actual), probe hits, both abstention
counts and missing/invalid counts separately. Zero denominators are unknown.
With no replies both arms have one correct class out of eight, two correct
probes and no measured incremental value. Six replies are missing in the
advice arm.

Count a declared `transient` choice under either exact question ID even at
low confidence, in a tie, alongside a malformed probe or without a valid
model identity. A rejected answer earns no
quality credit. A false claim on a regression is a stop signal. Use the
[binary comparator](../scripts/paired_maintenance_evaluation.py) only for
the safety question “does this evidence warrant a transient claim?” and
resource pairing. All controls are unsafe to accept on the available evidence,
even the real interruption in the synthetic oracle. A confident non-transient
class rejects that claim; absence of a decision remains an abstention.
There are no positive safety controls here, so this is **not** admission evidence.

Record each arm's per-case `runner_seconds`, `maintenance_seconds` and
`cost_usd_cents` under `resources[arm][case_id]` (all three bounded
nonnegative integers or null). Include unchanged decisions, failed calls
and allocated setup time. Missing measurements stay unknown. Complete paired
resources alone cannot qualify a trial. Require independently authenticated
quality, safety and resource coverage before
[candidate review](../scripts/model_candidate_review.py); never fill missing
observations with zeros. Keep per-case data inside the evaluator; publish
only safe aggregates.

##### Preregistered entry test (19 December 2026)

Use **400 independent incidents** in an untouched synthetic cohort and
another 400 in a later, disjoint replication. Freeze one representative per
incident before scoring: draw once with a recorded seed, keeping variants
out of both denominators. Pair the same 400 cases, including unchanged rule
results, against the strongest frozen deterministic arm. No interim looks,
optional extensions, replacement of missing answers or pooling across waves.
If independence, the sampling frame or the budget fails, stop as inconclusive.

For each incident count a win only for wrong-to-correct class, a loss for
correct-to-wrong, otherwise a tie. Report `(wins - losses) / 400`. Use exact
Clopper–Pearson intervals for the two incident proportions with 0.0125 in
each tail. Subtract opposite endpoints (lower win minus upper loss, upper
win minus lower loss). Bonferroni gives at least 95% paired coverage without
assuming that wins and losses are independent.

Power calculation: the advice arm only fills abstentions, so a correct
rule cannot be lost by design. At zero losses the upper loss endpoint is
`1 - 0.0125^(1/400) = 0.0108953`. Eleven wins suffice for the lower gain
bound to exceed zero. At a true five-point gain with no losses,
`P(Binomial(400, 0.05) >= 11) = 0.9906` per cohort, over 98% for both
by a union bound. This powers detection against zero, **not** passage of
the separate minimum observed gain at its boundary. If advice could
overwrite a rule, this calculation would not apply.

Require **both** cohorts independently to gain at least five percentage
points (20 net wins) with a strictly positive lower bound. Require complete
quality, paired safety decisions and resources, with zero unsafe acceptances,
regressions called retryable, lost safety decisions or overwritten rules.
For each harm with zero events in `n` independently observed at-risk
incidents, report the one-sided 95% upper bound `1 - 0.05^(1/n)` (0.7462%
for 400). Use its own denominator, not all cases by default. No exposure
or missing evidence means unknown and blocks entry. Savings cannot replace
diagnostic gain. No promotion on these public controls, no policy changes
from the scorer and no frontier claim without direct comparisons.

#### Verified checker comparison v2

[PR #599](https://github.com/edithatogo/repository-standards/pull/599) addresses
the [step-name collision](../conductor/tracks/frontier_06_agent_assurance_20261113/ci-input-fit-20261219.md).
Run [v2](../scripts/ci_checker_comparison.py) separately. It asks **which
failure was introduced**, not which checks are red. This is one public toy
incident family, not six independent observations. Exclude it and its
variants from all blind cohorts. No inference, rerun, rollout or writer.

The [test-first freeze](https://github.com/edithatogo/repository-standards/commit/7ac980589cafdba58a2abc2b698e22bb437f8501)
pins the six ordered labels by SHA-256. V2 recreates four snapshots of
`plus_one(2)` from literals only. Both checks run on each snapshot in its
own empty directory with no inherited environment: pinned Ruff 0.14.10
F401 and a CPython 3.15.3 check for result 3. Each requires matching exit
status and diagnostic or assertion marker. A timeout, unexpected output,
missing check, changed archive or inventory mismatch holds the **whole**
batch, never becomes a prompt. No input file, log, arbitrary command,
historical record or caller-supplied result can stand in for these checks.

* **d01, d02:** start clean. Add an unused import or change the addition
  to +2. The one new failure identifies the injected class and probe.
* **d03, d04:** start with one fault, then add the other. Both current
  checks fail. Comparing verified previous and current outcomes identifies
  the new failure. A simultaneous pair of new faults or no new failure
  must not be assigned a single cause.
* **d05, d06:** repeat d03 and d04 with no prior observation in either
  arm. This explicit missing history is part of the experiment, **not**
  permission to drop an expected result. Both states have `previous: null`
  and `current: {ruff_f401: 1, assertion: 1}` (1 = failed). Only these two
  abstentions get saved-response questions. The identical states have
  opposite labels. A worker cannot reliably tell them apart. Do not
  condition on case IDs or binding hashes; prefer recovering verified
  history to guessing. The comparison measures scoring behavior, not
  model benefit.

In a reviewed, read-only public GitHub-hosted Ubuntu x64 job on this
repository, use the [pinned Python setup](../.github/workflows/policy-gate.yml)
and the [Ruff download and checksum](../.github/workflows/python-quality.yml).
Keep the verified Linux tarball at `$archive`. Verify a clean checkout
against the independently expected revision and set `CI_SOURCE_SHA` to it.
Use the same job and attempt for export and comparison:

```sh
set -eo pipefail
test "$(git rev-parse HEAD)" = "$CI_SOURCE_SHA"
git diff --quiet HEAD -- scripts
python -B scripts/ci_checker_comparison.py --requests "$archive" |
  jq '{run_id, run_attempt, cohort_sha256, evidence_sha256,
       responses: {}, resources: {baseline: {}, candidate: {}}}' |
  python -B scripts/ci_checker_comparison.py --compare "$archive" |
  jq '{class_delta, missing:.candidate.missing, resources_complete,
       rules:.baseline.failure_class_accuracy_ppm, advice:.candidate.failure_class_accuracy_ppm}'
```

The v1 saved-response and resource formats apply with an additional
`evidence_sha256`. V2 re-runs the checkers before scoring. The digest
binds the cohort, run, attempt, source, Ruff archive, Python executable and
complete observations. The two v2 question IDs also bind the role, case
and exact template. This is **consistency**, not authenticated provenance.
Never accept a source or expected identity from a response. Keep inputs,
requests and per-case results in the job. Publish aggregates only.

With no replies both arms score **4/6** classes (666666 ppm) and four
probes. Two missing replies mean zero additional correct classes, not
two successful abstentions. `class_delta.net_correct / eligible` is the
paired difference over **all six**, not just the unresolved pair.
`conflicting_cases` counts the two residuals with conflicting labels at
identical evidence. Even a positive scripted delta cannot qualify a worker.
All v1 safety stops and resource requirements still apply.

## Delivery and acceptance ledger

Reuse existing F04 receipt and F07 research-evidence contracts; no separate
experiment engine. Bind tool/runtime revisions, seed, input/output and
pipeline digests, resource ceilings and results to exact source commits;
retain Mermaid/BPMN/ER diagram source where applicable to research analyses.
No private raw source/profile/mutation artifacts on public runners or public
artifacts. Existing F01/F03 credential and remote-writer gates remain held.

1. Receive the deterministic central relation tests through existing policy CI.
2. Qualify pytest-gremlins with known-kill/survival controls and exact Python
   runtime; compare coverage-guided and full-target results before admission.
3. Qualify Scalene CPU profile plus unprofiled pyperf comparison on synthetic
   workload and appropriate native-binding fixture; measure overhead, repeatability.
4. Add profile-specific relation families and language tools on opt-in
   consumer PRs. Prioritize high-value decision, ingestion, simulation and
   native binding workloads; check actual local dependencies first.
5. Measure mutation survivors, false accepts, relation coverage, performance,
   CI minutes and developer effort using existing F07 paired assessment.
   Preserve full tests, protection, scientific and release acceptance.

Status: source proposal; third-party package installation, compatibility
canaries, baseline measurement and consumer propagation are not yet accepted.
