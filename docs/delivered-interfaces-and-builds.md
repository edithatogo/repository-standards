# Interfaces and build evidence

This index connects the repository's documented interfaces to their input,
output and construction contracts. It was reconciled with source
`7a7eb98f4990025a811124fead870a51d6d165db` on 16 December 2026.
Consumers adopt reviewed immutable revisions and retain the acceptance gates
of the selected component. This index does not promote draft profiles or
establish complete interface coverage for the Best Practices application.

## Source and exchange interfaces

| Interface | Inputs and outputs | Authoritative reference |
| --- | --- | --- |
| Community snapshot audit | Consumer and account-default checkouts, observed-settings JSON and policy JSON; report written outside the input roots | [Command and setup](../README.md#usage-audit-a-repository-snapshot), [field and result contract](community-bootstrap-standard.md#snapshot-audit-and-evidence) |
| Conformance and inventory | Registry classifications and captured evidence; required, advisory and unknown outcomes | [Continuous conformance](continuous-conformance-standard.md), [estate evidence](estate-evidence-standard.md) |
| Work packages and context | Existing package, ownership, milestone and source declarations; bounded validation and context outputs | [Work-package contract](work-package-standard.md), [schema](../schemas/work-package-v1.schema.json) |
| Conductor execution cycle | Explicit consumer configuration, existing package/context and durable private state; reviewed local candidate or held checkpoint | [Execution contract](conductor-cycle.md), [configuration schema](../schemas/conductor-cycle-config-v1.schema.json), [reusable workflow](../.github/workflows/reusable-conductor-cycle.yml) |
| Issue lifecycle | Selected public issue and source identities, explicit worker configuration and a private coordinator ledger; assessment, bounded patch, review and verified closure observations | [Commands, worker requests and results](issue-lifecycle.md), [read-only default policy](../profiles/issue-lifecycle.json) |
| Rust evidence gate | All eight checked `GateInput` fields; `Disposition` or an `ExplainedDisposition` with ordered reason codes | [Public API and contracts](../crates/evidence-gate/README.md), [input schema](../schemas/evidence-gate-input-v1.schema.json) |
| Standalone project starters | One of seven catalogue profiles, an absent destination and optional Conductor initialization; generated project files and explicit initialization status | [Generator options and native verification](../templates/README.md), [catalogue](../templates/catalog.json), [generator](../scripts/create_project.py) |
| Verification and research exchange | Source-bound checks, aggregate outcomes and explicit authority limits | [Verification schema](../schemas/verification-receipt.schema.json), [research schema](../schemas/research-evidence-run.schema.json), [research contract](research-experiment-evidence-standard.md) |
| Reusable Actions and workflows | Declared inputs, outputs and permissions; component-specific artifacts and exit status | [Reusable CI security](reusable-ci-security.md), [action declarations](../.github/actions), [workflow declarations](../.github/workflows) |
| Privacy and static-analysis profiles | Selected source and configured scanner capabilities; scoped reports and findings | [Privacy contract](privacy-secrets-standard.md), [OpenGrep contract](opengrep-sast-standard.md), [local hook setup](../privacy/local-hooks.md) |
| Optional offline security profile | Approved assets and source, explicit application adapters, bounded Python/Node socket messages | [Profile and broker interfaces](../security/offline-ai/README.md), [asset and image contract](../security/offline-ai/docker/README.md) |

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

These linked entrypoints are the consumer-facing routes covered by this index.
Helpers under `scripts/` also implement internal policy and qualification
steps. Their presence alone is not an additional supported API declaration.
Existing documented interfaces remain subject to their own contracts, including
ones not yet fully enumerated here; this index does not withdraw support or
claim that its table is an exhaustive interface census.

## Construction and reproduction

The core Python policy commands run directly from source. Follow the
[Python 3.15.2 installation](../README.md#installation-and-development), including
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
The [catalogue workflow](../.github/workflows/template-catalog.yml) generates
fresh projects and invokes their native harnesses. Preserve each profile's
runtime, dependency locks and build-tool prerequisites.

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

Git SHA-1 object identifiers are also used for native interoperability and
source comparisons. They are not interchangeable with an authenticated
SHA-256 artifact receipt. The complete classification of those uses, effective
RSA key lengths and transport-key settings remains unresolved in the badge
application. This index supplies no new cryptographic approval or credentials.

## Best Practices evidence boundary

The [16 December application and evidence](../conductor/tracks/frontier_07_observability_certification_20261113/best-practices-20261216.md)
identify supported answers and unresolved criteria, preserving the
[12 December application](../conductor/tracks/frontier_07_observability_certification_20261113/best-practices-20261212.md)
as dated history. A source index, automated
build, completed fuzz campaign, external in-progress enrolment and passing
badge are different outcomes. Broader interface completeness and release-wide
qualification remain unknown where their evidence has not been established.
