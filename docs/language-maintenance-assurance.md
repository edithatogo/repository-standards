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

## Candidate catalogue and existing-tool reuse

The order is deterministic transformation, compatibility, resource efficiency,
then residual agentic proposals. Check actual installations and supported
versions before adopting; no global lockfile or workflow change is implied.

| Profile | Preferred candidates by capability |
| --- | --- |
| Cross-language | ast-grep for structural patterns, Difftastic for review, Tree-sitter only where a maintained parser/tool does not suffice; Weave/Mergiraf/GitWand for isolated merge comparison; gitresolve shadow-only pending fail-closed qualification. |
| Python | Ruff (retain), selected type checker (compare ty with existing mypy/Pyright rather than run all), LibCST for codemods, Griffe for API compatibility, deptry/import-linter/Vulture for hygiene, Hypothesis, pytest-gremlins, Scalene, pyperf; pytest-testmon advisory against full-suite oracle. |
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
