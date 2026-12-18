# Scientific/native qualification

The approved cohort and directed ownership graph live in [the scientific profile](../profiles/scientific-native.json). This profile is additive: it does not silently change repository archetypes, activate rulesets, replace numerical tests or certify runtime behaviour.

The 7 November 2026 [innovation ecosystem update](innovation-ecosystem-boundaries.md) makes Innovate's Rust-core/Polars direction mandatory, retires pandas/xarray support in the new release, records VOP as a proof of concept with Voiage-owned generic methods, and consolidates game-runtime ownership. Existing exact-source evidence remains historical evidence; consumer migrations require their own acceptance.

Use the repo-local qualified interpreter. Python 3.15.2 is the new interface/tooling candidate; source execution and installed consumers must be requalified rather than relabelling older receipts:

```sh
python scripts/scientific_ecosystem.py policy profiles/scientific-native.json
python scripts/scientific_ecosystem.py candidate candidate.json
python scripts/scientific_ecosystem.py receipt resource-receipt.json
PYTHONPATH=scripts python -m unittest discover -s tests -v
```

Candidate records bind identity, exact revision and security/build/numerical/consumer/resource checks. A qualified candidate requires all five passes. A blocked candidate records blocker, affected capability, owner and revisit condition. Releases, prereleases and pinned nightlies may be candidates; no preference for obsolete floors or unqualified upgrades is implied.

Resource receipts distinguish runtime-build, compiler-bootstrap, hpc-install and scheduler-run. Record exact source hashes, toolchain, argv, runner/cache state, concurrency, timestamps, terminal exit/stop state, descendant RSS or cgroup peak, disk growth, measurement interval and limitations. Missing counters are not zero; failed/partial jobs do not pass. Historical process-group samples are not relabelled descendant measurements. Compiler bootstrap records identify the packaging requirement, binary bootstrap and source-built components.

Structural validation cannot authenticate producer claims. Consumers independently verify artefacts, hashes, actual outputs and relevant numerical/ABI contracts. The existing verification receipt remains the overall summary; resource evidence is referenced by SHA-256.

Separate core, binding, backend, build-only, isolated test-oracle and development dependencies. Arrow Rust, PyArrow and Polars versions are independent release lines: qualify schema/buffer/lifetime interchange. No Python/GPU/plotting dependency belongs in a minimal native core solely to share a policy file. The current Kairos Git-Polars/root-patch and packaging constraints are documented in the linked boundary update.

Profile compiler timings/resources before optimisation. An SDK runtime build never proves compiler-from-source or full HPC acceptance. Existing Voiage HPC requirements remain open until explicitly changed and qualified; this policy does not waive them.

## Focused testing and native dataframe boundaries

Repository owners must declare affected test selectors and preserve full milestone gates for dependency, packaging, shared-fixture and integration changes. Reverse-import selection is an optimization, not proof of dynamic plugin coverage. Unknown impact requires explicit integration selectors or a complete milestone. Keep pytest cacheprovider enabled; an empty failure cache does not verify tests. Zero retries is the default.

For repositories declaring a native Polars boundary, distinguish production source, test oracles and legacy scripts. Enforce imports and conversion boundaries with regression checks and a pandas-absent installed-package replay. Do not claim the whole repository is pandas-free while development or script consumers remain. Preserve numerical predicates, error/presence semantics and immutable oracles during migration.

Qualify optional test tools on each repository's declared supported interpreter. This repository's policy-tooling runtime is [Python 3.15.3](../README.md#installation-and-development). Hypothesis requires meaningful invariants; mutation reports require exact targets and surviving/killed/error dispositions. Dead-code findings require review of public keyword and dynamic entry-point compatibility. Network denial and bounded timeouts belong to qualified local unit workloads; they must not silently interrupt native mutations. Parallelism and randomized order require fixture isolation and reproducible RNG contracts before adoption. Prefer one authoritative development dependency group, with separate optional consumer roles, rather than overlapping tool lists.

Distinguish an explicit performance requirement, a hang timeout and a property-generator timing heuristic. Retain correctness predicates and explicit hang bounds under coverage/mutation instrumentation. Preserve heuristic timing failures and their explanation; do not conceal them with retries or describe them as numerical defects. A small mutation target proves only the generated operators and exercised consumers recorded in its receipt.

## Package and automation identity

SCM-derived versions require full checkout history and tags in build jobs. Runtime version reporting should read installed distribution metadata. Qualify any source-archive fallback explicitly; a fallback version does not prove release/tag identity. Pin build tools and verify the actual wheel built from the source distribution.

Source-only releases require an explicit payload allowlist, exact packaged-source comparisons, a complete licence check, typing markers where applicable and consistent version/runtime metadata. Exclude workbooks, datasets, manuscripts, notebooks and private coordination/evidence when they are outside publication authority. Keep input qualification and privacy screening separate from archive path checks. An installed-package replay remains separate from an editable-environment test run.

Pin automation actions/hooks to reviewed immutable revisions and retain updater support for those pins. A successful Renovate extraction or configuration validator does not prove the hosted bot updated the lock, and Codecov YAML validation does not prove upload processing or delivery of the required coverage statuses. Record exact local runtime/tool versions and unresolved native-module fallbacks rather than modifying another owner's shared installation.

## Logging and security boundaries

Library diagnostics use module logging; application entry points own root logging configuration. Do not log credentials or raw secret configuration/validation payloads. Authentication adapters must deny when no trusted credential verifier is supplied, revoke stale principals on failed switches and retain separate web/session integration qualification. Sensitive configuration needs authenticated encryption and explicit key custody/migration; a reversible encoding is not encryption. Preserve existing files and keys until migration is authorized and verified.

## Research experiment evidence and dataset preservation

For substantive research and method-qualification runs, apply the single
[research experiment evidence standard](research-experiment-evidence-standard.md),
coordinated in [#370](https://github.com/edithatogo/repository-standards/issues/370).
Reuse local manifests and verification receipts; preserve eligible inputs and
outputs with immutable Hugging Face dataset references and independently
verified transfer receipts. Retain source rights, privacy, scientific and
consumer acceptance gates. No automatic publication or replacement schema.
