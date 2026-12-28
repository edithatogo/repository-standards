# Interfaces and build evidence

This index connects the repository's documented interfaces to their input,
output and construction contracts. It was reconciled with source
`ece689c342512afd7ab6bb92de06a99a2c073f65` on 16 December 2026; the accompanying
change adds the documented RSA key-admission control. The supply-chain workflow
and managed SLSA template are reconciled with F05 wiring received in
`401a34fa053f3766e99a7e64db928c0dcc02692d`; bounded-execution and lineage
interfaces reflect B01–B03 received in
`bf60d09842daf88a7eaed8601d1c9e9cc1a9d0fe`; the native-boundary snapshot checker
reflects `15010236bfbdd7cc43628dbb823dea893a097b2c`. Expanded F02 enforcement
contracts and simulation reflect `4f35f01b43d916e3a5b6205d242b5988324cecbe`.
Python/data starter test selection reflects `9551fb291a8b335848addee3ab5cdcd45b57e4a2`.
The offline F06 agent-assurance harness (D1–D5 and edge-inference receipt compatibility) reflects `#681` received in `620c0aa82d3f3c872050d485047d9719d325474f` and review hardening `#686` received in `e039110f7c27d25cefc6933f58a1917d44af8589` (which also hardened `#677`/`#680` publication and `#679` F04/F07 helpers).
Consumers adopt reviewed immutable revisions and retain the acceptance gates
of the selected component. The [interface reference](interface-reference.md)
describes command parameters, exchanged records, exposed libraries and all
eight composite Actions (31 inputs), nineteen central reusable workflows
(55 inputs), and the separate managed consumer SLSA template (eight inputs). The
[release notes](release-notes.md) explain existing component tags and source
updates, including runtime and compatibility consequences.

## Source and exchange interfaces

| Interface | Inputs and outputs | Authoritative reference |
| --- | --- | --- |
| Community snapshot audit | Consumer and account-default checkouts, observed-settings JSON and policy JSON; report written outside the input roots | [Command and setup](../README.md#usage-audit-a-repository-snapshot), [field and result contract](community-bootstrap-standard.md#snapshot-audit-and-evidence) |
| Conformance and inventory | Registry classifications and captured evidence; required, advisory and unknown outcomes | [Continuous conformance](continuous-conformance-standard.md), [estate evidence](estate-evidence-standard.md) |
| F02 enforcement and simulation | Profiles, registry/inventory and supplied observations; contracts, desired policies, offline gate verdicts, audited dry-run plans and conflict-free candidate batches. Live enforcement and write authority remain false. | [Commands and Python entrypoints](interface-reference.md#f02-enforcement-and-offline-simulation), [F02 standard](enforcement-policy-standard.md), [schema and record definitions](../schemas/enforcement-policy.schema.json) |
| Work packages and context | Existing package, ownership, milestone and source declarations; bounded validation and context outputs | [Work-package contract](work-package-standard.md), [schema](../schemas/work-package-v1.schema.json) |
| Conductor execution cycle | Explicit consumer configuration, existing package/context and durable private state; reviewed local candidate or held checkpoint | [Execution contract](conductor-cycle.md), [configuration schema](../schemas/conductor-cycle-config-v1.schema.json), [reusable workflow](../.github/workflows/reusable-conductor-cycle.yml) |
| Issue lifecycle | Selected public issue and source identities, explicit worker configuration and a private coordinator ledger; assessment, bounded patch, review and verified closure observations | [Commands, worker requests and results](issue-lifecycle.md), [read-only default policy](../profiles/issue-lifecycle.json) |
| Rust evidence gate | All eight checked `GateInput` fields; `Disposition` or an `ExplainedDisposition` with ordered reason codes | [Public API and contracts](../crates/evidence-gate/README.md), [input schema](../schemas/evidence-gate-input-v1.schema.json) |
| Standalone project starters | One of seven catalogue profiles, an absent destination and optional Conductor initialization; generated project files and explicit initialization status | [Generator options and native verification](../templates/README.md), [catalogue](../templates/catalog.json), [generator](../scripts/create_project.py) |
| Verification and research exchange | Source-bound checks, aggregate outcomes and explicit authority limits | [Verification schema](../schemas/verification-receipt.schema.json), [research schema](../schemas/research-evidence-run.schema.json), [research contract](research-experiment-evidence-standard.md) |
| Bounded execution and two-tier lineage | Python runner source for read-only AST inspection, or an independently digest-bound manifest plus staged bytes; structural checks, byte/root verification and explicit runtime/provenance/scientific limits | [Module APIs and rejection behavior](interface-reference.md#bounded-execution-and-lineage-inspection), [B01–B03 standard](bounded-execution-merkle-lineage.md), [lineage schema](../schemas/two-tier-merkle-lineage-v1.schema.json) |
| Native consumer boundary inspection | Consumer snapshot, central policy and optional accepted provider pins; separate policy/source/dependency/native/release states and detected violations, with no runtime acceptance granted | [CLI and result codes](interface-reference.md#policy-community-and-work-packages), [Python API](interface-reference.md#native-consumer-snapshot-inspection), [read-only contract](innovation-ecosystem-boundaries.md#central-read-only-native-boundary-checker) |
| Reusable Actions and workflows | Declared inputs, outputs and permissions; component-specific artifacts and exit status | [Reusable CI security](reusable-ci-security.md), [action declarations](../.github/actions), [workflow declarations](../.github/workflows) |
| Release supply-chain verification | Built subject and optional digest-bound F05 contract; SBOMs, checksums, provenance request and a separately retained offline contract receipt. Managed consumer verification takes an artifact digest, signed provenance and expected source/builder identities. | [Evidence workflow inputs](interface-reference.md#supply-chain-evidence), [managed SLSA template inputs](interface-reference.md#managed-consumer-slsa-verification-template), [F05 acceptance contract](release-supply-chain-standard.md) |
| Privacy and static-analysis profiles | Selected source and configured scanner capabilities; scoped reports and findings | [Privacy contract](privacy-secrets-standard.md), [OpenGrep contract](opengrep-sast-standard.md), [local hook setup](../privacy/local-hooks.md) |
| Optional offline security profile | Approved assets and source, explicit application adapters, bounded Python/Node socket messages | [Profile and broker interfaces](../security/offline-ai/README.md), [asset and image contract](../security/offline-ai/docker/README.md) |
| Locked npm and Renovate tooling | Frozen dependency graphs, reviewed private adapters and source archives; validated configuration, native tooling results and reconstructed distributions | [npm distribution](../tooling/npm-cli/README.md), [Renovate installation](../tooling/renovate-validation/README.md), [narrow adapter API](interface-reference.md#private-renovate-compatibility-packages) |
| Publication components | LaTeX source, bibliography, metadata and selected build profile; PDF, source bundle, HTML and readiness reports | [Current arXiv build](../publishing/arxiv/README.md), [legacy required gate](../publishing/arxiv-latex/README.md), [command reference](interface-reference.md#native-tooling-and-publication-commands) |
| Continuous publication projection and planner | Typed evidence projection, optional cache index/root, inert Typst/Astro fixtures, metadata event or public repository inventory; deterministic DAG plan, review receipt, bounded reconciliation state or applicability report | [Profile](../profiles/continuous-publication.json), [projection schema](../schemas/publication-projection-v1.schema.json), [receipt schema](../schemas/publication-review-receipt-v1.schema.json), [contract](research-publication-profile.md) |
| Agent assurance harness (F06 D1–D5) | Context pack, frozen adversarial corpus, execution usage/limits, unified diff, seeded canary cohort or edge-inference receipt; offline pass/fail diagnostics with `model_admission_granted: false` and zero live model/write authority (`#681`, `620c0aa`; hardened `#686`, `e039110`) | [Context-pack schema](../schemas/agent-context-pack-v1.schema.json), [offline harness](../scripts/agent_assurance_harness.py), [contract](agent-assurance-harness.md) |
| Local agentic maintenance (opt-in) | Event metadata, optional task/check overrides, and pinned `llama.cpp` `b11960` + `Qwen3.5-9B`/`4B` MTP GGUFs; deterministic pre/post validation, bounded `mini-swe-agent` candidate patch, and isolated write-scoped PR creation with zero cloud LLM APIs | [Standard](local-agentic-maintenance-standard.md), [setup action](../.github/actions/setup-local-llm/action.yml), [reusable workflow](../.github/workflows/local-agent-maintenance.yml), [agent config](../config/mini_swe_agent.yaml), [router](../scripts/local_agent_maintenance.py) |

The community auditor is read-only. Exit 0 means its applicable conformance
conditions pass; exit 1 retains required failures or unknowns; exit 2 represents
malformed input. A report concerning private inputs must remain private.
Other tools retain their own documented status contracts: an aggregate status
does not grant write, release, deployment or scientific authority.

The issue lifecycle's committed policy permits observation and disables
execution and closure. Its worker configuration and native receiving contract
must be satisfied before those operations are used. The Rust gate has no model,
network or storage dependency; callers supply checked observations to
`gate_disposition` or `explain_disposition`. A returned disposition cannot
authenticate those observations or authorize a clinical decision or write.
The seven starters provide skeletons whose generated native harnesses test
those skeletons; they do not qualify an application subsequently built on them.

The detailed reference follows actual external entrypoints and contracts.
Private helper functions and fixed qualification fixtures retain their owning
command's scope. Documented draft interfaces remain visible with their explicit
qualification limits; the reference does not make them production-ready.

## Construction and reproduction

The core Python policy commands run directly from source. Follow the
[Python 3.15.1 installation](../README.md#installation-and-development), including
hash-verified dependency installation and the separately pinned PyYAML build
tools. The one-command policy suite is:

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
```

This command reports optional capability skips explicitly. Passing unit tests
do not replace a scanner's actual execution or a required hosted observation.

The dependency-free Rust evidence gate has its own reproducible native route:

```sh
cargo fmt --manifest-path crates/evidence-gate/Cargo.toml --check
cargo test --manifest-path crates/evidence-gate/Cargo.toml --offline
cargo clippy --manifest-path crates/evidence-gate/Cargo.toml --all-targets --offline -- -D warnings
```

Its [hosted workflow](../.github/workflows/evidence-gate.yml) pins the toolchain.
These are the documented commands, not a new execution receipt from this index.
For a standalone starter, run the generator and the selected profile's
`make verify` as described in [the starter guide](../templates/README.md).
The Python and data starters also provide `make test-fast` for local iteration:
it excludes tests marked `slow`. Their full `make verify` and CI routes retain
the complete suite; see the [Python](../templates/python/CONTRIBUTING.md) and
[data](../templates/data/CONTRIBUTING.md) contribution guides.
The [catalogue workflow](../.github/workflows/template-catalog.yml) generates
fresh projects and invokes their native harnesses. Preserve each profile's
runtime, dependency locks and build-tool prerequisites. The
[starter catalogue run](https://github.com/edithatogo/repository-standards/actions/runs/49755185237)
on `ece689c342512afd7ab6bb92de06a99a2c073f65` successfully generated and verified
all seven native profiles and the shared Typst route.

The publication components also have automatic construction routes:

| Source component | Build route and outputs | Source-bound evidence |
| --- | --- | --- |
| `publishing/arxiv` | Its Makefile and `build_submission.py` build the PDF, source package, variants and readiness reports; the publication workflow additionally performs LaTeXML conversion. | [PDF/source job](https://github.com/edithatogo/repository-standards/actions/runs/49755185126/job/153276122085), [LaTeXML job](https://github.com/edithatogo/repository-standards/actions/runs/49755185126/job/153276122101) at `ece689c342512afd7ab6bb92de06a99a2c073f65`. |
| `publishing/arxiv-latex` | `make required-gate` builds and checks the legacy manuscript/PDF/source artifacts using its declared prerequisites. | [Legacy required gate](https://github.com/edithatogo/repository-standards/actions/runs/49755185126/job/153276121657) at the same source. |
| `publishing/project-pages` | Local JavaScript/configuration overlay and a reconstruction patch for its pinned upstream base. Stock HTML/CSS/media remain upstream; there is no locally compiled binary. | [Overlay contract](../publishing/project-pages/README.md) and the owning publication/browser checks. |
| `tooling/npm-cli` | `python3 tooling/npm-cli/rebuild_distributions.py` reconstructs both archives from checksum-pinned source, exact patches and frozen build tools, then requires exact archive hashes without overwriting committed artifacts. | [Reconstruction record](../tooling/npm-cli/vendor/metadata-representation-qualification.json), field `fresh_distribution_checks.deterministic_reconstruction`. |

The npm reconstruction route requires Node 26.15.0 and the installed locked CLI.
Its [hosted security run](https://github.com/edithatogo/repository-standards/actions/runs/49755185169)
executes frozen installation, audit and native compatibility checks; that
workflow does not execute reconstruction. The separately retained reconstruction
record supplies that evidence. The Renovate validator runs from its frozen
installation on Node 24.24.0; its [README](../tooling/renovate-validation/README.md)
lists native manager and adapter checks.

These hosted receipts describe the exact received source named above. They are
not new runs of a later candidate. Retained Lemmalog experiments are
negative-result research harnesses, not adopted runtime builds; their reported
experimental assertions remain part of the research evidence.

The [receipt-fuzzing guide](../tests/fuzz/README.md) specifies deterministic
corpus/oracle replay and the separate official OSS-Fuzz helper build and run
commands. The [Dockerfile](../.clusterfuzzlite/Dockerfile) and
[build script](../.clusterfuzzlite/build.sh) package the Python target and schema.
The [fuzz workflow](../.github/workflows/receipt-boundary-fuzz.yml) runs the
reviewed construction automatically. Its builder identity is derived from the
canonical digest-pinned Dockerfile and recorded with that file's SHA-256.
The accepted parser subset rejects unsupported whitespace, continuations,
directives and additional stages; it does not implement arbitrary Dockerfile
syntax. Locally observed images remain distinct from independently attested
executed-container identities.

The optional offline image has a separate automated
[online asset preparation](../security/offline-ai/provision/README.md) and
[offline build and qualification](../security/offline-ai/docker/README.md).
Use the exact reviewed base-image digest and externally approved supplied-asset
manifest described there. Construction, image controls, vulnerability review,
redistribution and runner activation are separate decisions.

The actual locked image
[build and control job](https://github.com/edithatogo/repository-standards/actions/runs/47725637565/job/146323152822)
succeeded in the earlier reviewed image scope. Its source evidence retains
200 CVE/package matches requiring
disposition and false release/runner-qualification flags. This demonstrates
construction of that selected source and asset set; it is not an assertion
that the image is vulnerability-free or approved for production. Later
consumer-specific qualifications are recorded in the
[offline profile](../security/offline-ai/README.md#qualification-evidence-and-remaining-scope);
they do not retroactively replace the earlier image's finding inventory.

The [Rust socket adapter](../security/offline-ai/clients/rust/README.md) remains
explicitly unqualified. Its approved dependency vendor tree, lockfile,
`cargo test --offline --locked` and real broker/model integration remain
prerequisites. This index neither compiles that adapter nor broadens its scope.

## Authentication and cryptographic evidence scope

The documented project-owned commands operate on repository, workflow,
artifact or local-process inputs. They do not provide an external-user account
system or store passwords to authenticate external users. The
[audit credential broker](../scripts/estate_audit_credential.py) receives an
existing GitHub token or supplied GitHub App private key; its App path signs
a short-lived JWT in memory and requests a narrowly scoped installation token.
This service-credential handling is distinct from a user password database.
The optional DLP broker uses a privately owned Unix socket, and the offline
scanner profile invokes approved tools inside a container with network access
disabled. This statement covers those documented interfaces, not every service
that an upstream dependency could offer in a different configuration.

The project uses standard cryptographic implementations for SHA-256 digests,
RSA/SHA-256 signing, TLS and provider attestation verification. The inventoried
security-relevant nonce paths use Python `secrets.token_hex` or `uuid.uuid4`;
several temporary names and request identifiers also use those APIs. File and
process ownership checks remain necessary regardless of unpredictability.
Other production identifiers serve different purposes: the
[hosted image qualification script](../security/offline-ai/provision/qualify_hosted.sh)
combines Bash `$RANDOM` and its process ID for a Docker container name, while the
[Cargo inventory generator](../scripts/cargo_lock_sbom.py) uses deterministic
UUIDv5 for an SBOM serial. Neither value is a cryptographic key, authentication
secret or cryptographic nonce. The registry name is a local lifecycle handle;
the SBOM retains the source identity and SHA-256 lockfile digest separately.
Deterministic `random.Random` fixtures and the Rust test-only timestamp nonce
are test data.
The [dated application inventory](../conductor/tracks/frontier_07_observability_certification_20261113/evidence/best-practices-application-20261216.json)
records exact source references and the census scope.

The [cryptographic controls reference](cryptographic-controls.md) records
reviewed mechanisms, purposes and transport defaults. The accompanying
credential-broker change validates an actual RSA modulus of at least 2,048 bits
before issuing an RS256 JWT, retaining existing credential and provider scope.
Native Git SHA-1 IDs remain part of interoperability and some source comparisons;
their known collision weakness is explicit. They do not replace independent
SHA-256 digests or signatures required by receipt, asset and private-installation
interfaces. A 160-bit Git ID is not presented as a strong security hash.

## Best Practices evidence boundary

The [16 December application and evidence](../conductor/tracks/frontier_07_observability_certification_20261113/best-practices-20261216.md)
identify supported answers and unresolved criteria, preserving the
[12 December application](../conductor/tracks/frontier_07_observability_certification_20261113/best-practices-20261212.md)
as dated history. Detailed interface and release references supply concrete
documentation for the current follow-up; the application owns criterion status
and external submission. A source index, automated build, completed fuzz
campaign, external in-progress enrolment and passing badge remain different
outcomes. Draft adapter and consumer qualification limits remain in force.
