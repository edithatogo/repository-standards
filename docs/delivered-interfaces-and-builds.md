# Interfaces and build evidence

This index connects the repository's documented interfaces to their input,
output and construction contracts. It does not promote draft profiles or
declare complete interface coverage for the Best Practices application.
Consumers adopt reviewed immutable revisions and retain the acceptance gates
of the selected component.

## Source and exchange interfaces

| Interface | Inputs and outputs | Authoritative reference |
| --- | --- | --- |
| Community snapshot audit | Consumer and account-default checkouts, observed-settings JSON and policy JSON; report written outside the input roots | [Command and setup](../README.md#usage-audit-a-repository-snapshot), [field and result contract](community-bootstrap-standard.md#snapshot-audit-and-evidence) |
| Conformance and inventory | Registry classifications and captured evidence; required, advisory and unknown outcomes | [Continuous conformance](continuous-conformance-standard.md), [estate evidence](estate-evidence-standard.md) |
| Work packages and context | Existing package, ownership, milestone and source declarations; bounded validation and context outputs | [Work-package contract](work-package-standard.md), [schema](../schemas/work-package-v1.schema.json) |
| Conductor execution cycle | Explicit consumer configuration, existing package/context and durable private state; reviewed local candidate or held checkpoint | [Execution contract](conductor-cycle.md), [configuration schema](../schemas/conductor-cycle-config-v1.schema.json), [reusable workflow](../.github/workflows/reusable-conductor-cycle.yml) |
| Verification and research exchange | Source-bound checks, aggregate outcomes and explicit authority limits | [Verification schema](../schemas/verification-receipt.schema.json), [research schema](../schemas/research-evidence-run.schema.json), [research contract](research-experiment-evidence-standard.md) |
| Reusable Actions and workflows | Declared inputs, outputs and permissions; component-specific artifacts and exit status | [Reusable CI security](reusable-ci-security.md), [action declarations](../.github/actions), [workflow declarations](../.github/workflows) |
| Privacy and static-analysis profiles | Selected source and configured scanner capabilities; scoped reports and findings | [Privacy contract](privacy-secrets-standard.md), [OpenGrep contract](opengrep-sast-standard.md), [local hook setup](../privacy/local-hooks.md) |
| Optional offline security profile | Approved assets and source, explicit application adapters, bounded Python/Node socket messages | [Profile and broker interfaces](../security/offline-ai/README.md), [asset and image contract](../security/offline-ai/docker/README.md) |

The community auditor is read-only. Exit 0 means its applicable conformance
conditions pass; exit 1 retains required failures or unknowns; exit 2 represents
malformed input. A report concerning private inputs must remain private.
Other tools retain their own documented status contracts: an aggregate status
does not grant write, release, deployment or scientific authority.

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
succeeded. Its source evidence retains 200 CVE/package matches requiring
disposition and false release/runner-qualification flags. This demonstrates
construction of that selected source and asset set; it is not an assertion
that the image is vulnerability-free or approved for production.

The [Rust socket adapter](../security/offline-ai/clients/rust/README.md) remains
explicitly unqualified. Its approved dependency vendor tree, lockfile,
`cargo test --offline --locked` and real broker/model integration remain
prerequisites. This index neither compiles that adapter nor broadens its scope.

## Best Practices evidence boundary

The [dated application and evidence](../conductor/tracks/frontier_07_observability_certification_20261113/best-practices-20261212.md)
identify supported answers and unresolved criteria. A source index, automated
build, completed fuzz campaign, external in-progress enrolment and passing
badge are different outcomes. Broader interface completeness and release-wide
qualification remain unknown where their evidence has not been established.
