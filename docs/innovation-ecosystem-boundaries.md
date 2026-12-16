# Innovation/native ecosystem boundaries — 7 November 2026

The maintainer requires Innovate to remain a general library for modelling/predicting innovation: policy diffusion, adoption, competition, substitution, complements, hype effects and strategic innovation. Medicines utilisation is a flagship application, not a scope restriction. Hype concerns expectations/attention and their effects, not a mandatory test of exaggerated claims.

## One owner for each reusable capability

| Capability | Owner | What must not be duplicated |
|---|---|---|
| Innovation dynamics, observation models, fit/predict and innovation-specific games | Innovate | No second simulator, general game solver, VOI library or medicines data lake. |
| Native simulation clock/state/events/resources/RNG/replay | Kairos | No host-language preview engine or per-application scheduler. |
| Generic game representation and algorithms | Paignia (`game-runtime` policy key) | Transfer the renamed `paignia-core`/`paignia-solve` seed to its created repository; reconcile Kairos solver overlap while preserving per-method qualification. Static solving does not require a simulator. |
| Game semantics/conformance | UOGTO | Ontology is not an algorithm implementation. |
| VOI, generic decision/perspective/equity and reusable VOP capability | Voiage | `vop_poc_nz` is a proof of concept, not a competing framework. |
| Generic spline surrogate | MARS | Promote only with measured accuracy/cost and decision-preservation evidence. |
| Source acquisition, medicine identity/funding/regulatory evidence | Global Medicines Atlas and Reimbursement Atlas | Consumers use qualified, revision-pinned projections and retain source meanings. |
| Clinical, tobacco, NZ and reimbursement scenarios | Domain applications | Keep institutional assumptions, empirical parameters and application validation here. |

The stable `game-runtime` profile records [Paignia's chosen identity and merged source transfer](paignia-library-boundary.md), with the former reimbursement incubator retained as provenance. The seed is transferred; packages remain unpublished and unqualified. T17.01–T17.17 retains its IDs: Paignia owns provider implementation while application-consumer and valuation handoffs stay with their respective owners. Static qualification requires two real consumers, independent tests for the claimed algorithms, immutable delivery and dispositions for Kairos's S01–S04 obligations. Core, supported static solvers and the optional dynamic adapter qualify independently; unfinished methods and dynamic execution do not block a smaller supported scope. Keeping old API adapters is allowed; keeping two authoritative implementations is not the target.

## Directed integration

Innovate consumes Kairos through an optional native adapter. Voiage may consume Innovate joint forecasts through an optional adapter with explicit strategy/utility/economic mapping. Neither core imports the other both ways. Voiage-selected designs/policies can return as versioned artefacts through application orchestration. This is feedback in the scientific workflow, not a package dependency cycle.

Preserve joint draw identity/dependence, units, time basis, population/denominator, perspective, discount basis, scenario/strategy/product/region IDs, fit status and source provenance. Transaction counts are not patient counts or utilities. Unsupported mappings fail explicitly.

## Native/Polars support contract

Innovate's new supported release uses Rust scientific execution and Polars/Arrow. Pandas/xarray inputs, conversions, runtime imports and transitive supported extras are retired; historical releases do not become a continuing alternate engine. Isolated independent oracle environments may use established packages, but production dispatch cannot reach them. Host languages configure, marshal and present native results.

Kairos already declares native-only execution. Minimal simulation/numerical crates need not depend on Polars unless data operations require it. Voiage's current hybrid scope remains explicit; this policy does not falsely certify every interface as native.

The central `runtime_accepted: false` means this policy does not grant blanket runtime acceptance; it does not revoke separately verified per-capability receipts.

## Dependency standards

The default scientific interface/tooling candidate is Python 3.15.2; Rust 1.99.1 is the dated native starting candidate. Inspect newer releases/prereleases and exact development commits at each qualification cut. Pin only after security, build, numerical, installed-consumer and resource checks. No rolling main or silent replay/schema changes.

Kairos's current Polars closure is Git revision `96439685eb2f95108f51087d2b76091917f2593c` with the `pola-rs/hashbrown` root patch `d76a6f81abd8f388676aff15068236a8d21c7e1a`. Its manifest marks the crate non-publishable on crates.io until a separately qualified route exists. This is an observed integration constraint, not proof that every consumer has passed. Native Arrow/PyArrow/Polars have independent version lines; qualify exchange and lifetime semantics, not matching major numbers.

Keep core, optional adapter, binding, build, test-oracle and developer dependencies separate. Prefer maintained building blocks when they reduce custom implementation and pass independent references. Domain frameworks such as Gambit/OpenSpiel/PyBLP/DIMORA are valuable isolated comparators; they are not automatically added to the production graph.

## Application promotion

For each useful application method, record source/provenance, intended generic semantics, independent oracle, destination library, public API, accepted provider revision and consumer migration. Verify before copying. Promote decision/perspective/VOI methods from VOP into Voiage; adoption into Innovate; simulation into Kairos. `tobac` and other applications follow the same rule. A method's folder name alone is not sufficient evidence of ownership—for example, screening recall/work-saved metrics are not automatically VOI.

## Execution and release

Innovate PR 570 contains the granular 52-packet programme. Each task has named paths, target interfaces, failing assertions, commands, dependencies and receipts. The shared controls here remain additive: no automatic estate-wide migration, ruleset change, mandatory second human reviewer or publication.

The new policy tests verify central policy contents only. Consumer conformance still requires actual source/dependency scans, Python-absent native execution, clean supported installations, independent numerical/uncertainty validation, FFI safety and exact-artifact release checks.

## Central read-only native-boundary checker

`scripts/innovation_native_boundaries.py` implements the central read-only conformance checker for `scientific-native` consumer snapshots, reusing `scripts/policy_validation_primitives.py` for fail-closed schema, SHA-40, immutable-ref and closed-gate validation.

### Execution and safety contract

- **Strictly read-only:** Inspects a consumer snapshot directory (`boundary-snapshot.json` or `consumer-snapshot.json`) or manifest file without executing consumer commands, importing consumer code or mutating consumer files/settings. Symlinks and path traversal outside the snapshot root fail closed (`UNSAFE_PATH`).
- **Legacy archetypes unaffected:** Non-scientific and legacy repository archetypes declared in `profiles/archetype-profiles.json` (such as `python`, `rust`, `generic-software`, `documentation` and `data-pipeline`) exit `0` with `applicable: false` and `status: "not_applicable"`, leaving their `source_scan`, `resolved_dependency`, `native_execution` and `release_evidence` states explicitly `"unrun"`. Unrecognized archetypes fail closed (`UNKNOWN_ARCHETYPE`, exit `2`).
- **Deterministic machine-readable output:** Prints sorted JSON diagnostics and exits `0` on pass or `not_applicable`, `1` on boundary violations, and `2` on missing, malformed or unsafe inputs.

### Enforced central boundary checks

1. **Hidden Python subprocesses and shell-outs (`hidden_python_subprocess`):** Scans native execution paths (`*.rs`, `*.c`, `*.cpp`, `*.h`, `*.hpp`, excluding declared isolated oracle paths) for `Command::new("python"|"python3"|"uv"|"pip")` invocations, shell indirection calling Python, PyO3 fallback shell-outs/runtime imports of `subprocess`/`pandas`/`xarray`, and undeclared subprocess bridges (`HIDDEN_PYTHON_SUBPROCESS`, `PYO3_FALLBACK_SHELLOUT`, `UNDECLARED_SUBPROCESS_BRIDGE`).
2. **Unsupported tabular dependencies and transitive extras (`unsupported_tabular_dependencies`):** Parses `pyproject.toml`, `uv.lock` and `requirements*.txt` (following `-r` includes inside the snapshot root) to reject `pandas`/`xarray` directly or transitively across supported runtime graphs and extras, including leaks from isolated oracle extras into supported extras (`UNSUPPORTED_TABULAR_DEPENDENCY`, `UNSUPPORTED_TRANSITIVE_EXTRA`).
3. **Native binary and extension artifacts (`native_binary_artifacts`):** Verifies that required Rust/native binaries or compiled extension modules exist, are non-empty, carry a valid compiled binary header (ELF/Mach-O/PE/WASM rather than a `.py` stub), and match any declared SHA-256 digest (`ABSENT_NATIVE_BINARY`, `MISSING_NATIVE_EXTENSION`, `INVALID_NATIVE_ARTIFACT`, `INVALID_ARTIFACT_DIGEST`). When a `native_execution_receipt` is attached, its `source_revision` and closed execution gates are verified fail-closed (`STALE_RECEIPT_REVISION`, `UNCLOSED_NATIVE_EXECUTION_GATE`).
4. **Provider revision pins and directed ownership graph (`provider_pins_and_graph`):** Requires revision pin evidence for every declared provider (`MISSING_PROVIDER_PIN`) using exact lowercase 40-hex commit SHAs (and immutable references where provided) matching accepted provider pins, rejects mutable branches/tags, stale receipts and consumer `runtime_contract` overrides that weaken central policy (`RUNTIME_CONTRACT_OVERRIDE_WEAKENED`), and validates acyclicity and ownership direction across `Atlas -> Innovate -> Voiage`, `Kairos`, `MARS` and `Paignia` (`game-runtime`) with no library-to-application edges (`MUTABLE_PROVIDER_PIN`, `STALE_PROVIDER_PIN`, `WRONG_REVISION_PROVIDER_PIN`, `STALE_RECEIPT_REVISION`, `OWNERSHIP_GRAPH_CYCLE`, `REVERSE_LIBRARY_APPLICATION_EDGE`).

### Claim boundaries

The checker emits independent `declared_policy`, `source_scan`, `resolved_dependency`, `native_execution` and `release_evidence` states where `"unrun"` and `"unknown"` never become `"pass"`, and always reports `"runtime_acceptance_granted": false`. Passing this central read-only check verifies snapshot policy/static/artifact boundaries only; it does not certify cross-repository consumer migrations, live Python-absent execution on target hosts, scientific or numerical accuracy, publishability or release acceptance.
