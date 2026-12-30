# F05 native binary archive profile v1

Status: offline implementation received through
[PR #783](https://github.com/edithatogo/repository-standards/pull/783) at
[`598ee311a32e246cb1b0c467cfc9e1a3276ba7a4`](https://github.com/edithatogo/repository-standards/commit/598ee311a32e246cb1b0c467cfc9e1a3276ba7a4).
Broader release and support acceptance remains open under
[issue #761](https://github.com/edithatogo/repository-standards/issues/761).
This profile processes supplied evidence bytes; it performs no build, device
operation, download, signing or publication.

## Isolated release-evidence tooling

From a complete pinned producer checkout, F05 and native-profile callers install the
[dedicated tooling lock](../tooling/release-evidence-requirements.txt) in their
isolated Python environment:

```sh
python -m pip install --disable-pip-version-check --only-binary=:all: --require-hashes \
  -r tooling/release-evidence-requirements.txt
```

This includes the existing estate schema lock and the existing hash-pinned
PyYAML dependency required by F05's action-pin helper. Installing only the
estate schema lock does not supply that transitive native-profile dependency.
The shared estate and community-bootstrap locks remain unchanged. The reusable
F05 verifier installs this same release lock; unrelated estate and community
callers retain their existing routes. Tooling installation grants no native or
release qualification.

## Additive contract and compatibility

The [target schema](../schemas/native-binary-archive-v1.schema.json) uses
`profile: native_binary_archive/v1` and the genuine `native_binary_archive`
archetype and artifact kind. It retains all fifteen F05 evidence sections and
adds target-specific archive, inventory and audit bindings.

The original [F05 v1 schema](../schemas/release-supply-chain-v1.schema.json)
remains unchanged, with its original six kinds. Existing verifier calls retain
that default. The optional `schema_profile` argument selects the native target
profile by the closed name `native_binary_archive_v1`; it accepts no caller's
schema, path or URI. Native archives are never relabelled as source crates.

Shared references resolve only from the fixed local F05 v1 and received native
intake schemas. Other external references are rejected before compilation;
schema resolution makes no network request. Consumers must pin the complete
reviewed producer revision, including helper modules and schemas.

## Per-target evidence

[`verify_target_contract`](../scripts/native_release_profile.py) reuses F05
semantic verification, `grype_scan` inventory/audit evaluation, strict JSON,
held native-intake context validation and SEC-21 digest/size primitives.

| Native field | Validation and boundary |
| --- | --- |
| `target`, `os`, `architecture`, `abi` | Exact caller-expected triple and consistent Linux/macOS/Windows metadata; no runtime qualification. |
| `minimum_runtime` | Nonblank declared boundary, including explicit unknowns; runtime acceptance remains held. |
| `run` | Exact caller-owned run ID and attempt; floats/booleans are not coerced to integers. |
| `archive_format`, `members` | One tar.gz or ZIP archive; exact flat regular-file manifest with one executable and optional licence/documentation files; actual names, sizes and digests match. |
| `inventory` | Target-build declaration bound to target/archive, explicitly `synthetic_fixture` or `reported_build`, retaining known gaps. |
| `inventory.license_report` | Byte-bound JSON object; no licence-expression parsing, legal acceptance or complete-notices claim. |
| `inventory.source_lock_inventory` | Optional distinctly named source-lock JSON and digest; contributes no target-built completeness or package count. |
| `audit_inputs` | Actual Grype report/database-status bytes and strict exit code; inventory format/counts, report counts/outcome, scanner identity and database timestamp reconcile with F05 declarations. |

Expected contract digest, source repository/commit/tag, run/attempt, target,
trusted builder IDs and timezone-aware freshness window come from the caller,
outside the downloaded contract. Tag/ref agreement and all shared F05 checks
apply. `files` is the exact basename-to-bytes mapping referenced by the contract;
missing/extra files and aliased filenames fail.

Contracts and JSON sidecars retain F05's one-MiB bound. Archive bytes, expanded
tar bytes and total member payloads retain SEC-21's 64-MiB bound. At most 256
flat regular members are admitted. Directories, links, sparse/encrypted entries,
duplicates and mismatched/missing/extra members fail. Members are read in
memory and never extracted or executed.

The result reports observed package/unmatchable-component counts, known gaps
and any separate source-lock digest. A producer's `target_build` label cannot
prove complete compiled/static/dynamic dependencies. Actual producer and built
inventory qualification remain necessary. Reproducibility declarations are
checked for consistency; independence of the builds is not established.

## Exact-target aggregate and API

The [aggregate schema](../schemas/native-binary-archive-aggregate-v1.schema.json)
uses `profile: native_binary_archive_aggregate/v1`. Its `intake` embeds the
unchanged held metadata contract received through #774/#779.

`verify_aggregate_contract` requires independent expected source, run/attempt
and required-target context. `target_inputs` maps every required target to
`{"contract": contract_bytes, "files": files}`. The verifier requires equality
of expected, declared and supplied target sets and reverifies every target's
bytes. Intake rows bind contract, archive/size, executable-member and inventory
digests. Duplicate targets/artifact IDs, missing/extra targets or reused
mismatched contracts fail; ordering does not affect membership.

Both functions take `expected_digest`, `expected_context`, `trusted_builder_ids`,
`not_before` and `now`. Target verification also takes `files` and
`expected_target`; aggregate verification takes `target_inputs`. Source context
contains `repository`, `commit`, `tag`; run context contains `id`, `attempt`.
Aggregate context additionally contains `required_targets`. The received intake
requires a full 40-character commit and a `v`-prefixed tag. Fixed validation
reason codes use `SupplyChainError`.

Provider artifact IDs and transport digests remain declarations in
`verify_aggregate_contract`; it does not fetch/authenticate GitHub artifacts.
The additive composition below joins supplied transport and profile evidence.
The profile's immutable-transport gate remains open for actual native releases.

## Explicit native transport prerequisite

Status on 30 December 2026: independently reviewed, hosted-qualified with an
inert tar.gz and received through
[PR #799](https://github.com/edithatogo/repository-standards/pull/799) at
[`4350153a8f0fb264da1c17a428c4b3610b6d1ec4`](https://github.com/edithatogo/repository-standards/commit/4350153a8f0fb264da1c17a428c4b3610b6d1ec4).
The [receiving record](../conductor/tracks/frontier_05_release_supplychain_20261113/native-transport-receiving-20261230.md)
and original receipt index were subsequently received through
[PR #800](https://github.com/edithatogo/repository-standards/pull/800) at
`1313d04e369aed9cbd23064cb44ebecc51ebf23d`. The
[earlier local checkpoint](../conductor/tracks/frontier_05_release_supplychain_20261113/native-artifact-transport-20261230.md)
remains historical, including its then-pending review and original red result.
Neither receiving push triggered a further transport canary.

The existing [reusable producer](../.github/workflows/supply-chain-evidence.yml)
keeps `artifact-kind: python_wheel` as its default, with the received wheel
inventory behavior and receipt shape. Its closed optional selection
`artifact-kind: native_binary_archive` accepts a single flat `.tar.gz` or `.zip`
basename. The caller builds/uploads once, passes the numeric artifact ID and
upload archive digest, and independently computes the original payload digest
and byte count before upload. `artifact-size` is required for native transport;
it is not derived from the downloaded archive or provider metadata.

The native selection uses the same SEC-21 bounded provider-ZIP download and
verification: exact artifact, repository, head repository, run, source head,
attempt-specific name, expiry, provider byte length/digest, actual downloaded
digest, exact single regular member, and independently expected payload
digest/size. Both outer provider ZIP and inner opaque payload retain the 64-MiB
bound. Transport compares bytes; it does not open, extract or execute the
inner native archive. The command-line selector is
`--artifact-kind native_binary_archive`, with mandatory `--run-attempt` and
`--expected-size`; it writes verified opaque bytes as `payload.native` and a
held transport receipt.

| Identity | Transport receipt | Native profile/intake relationship |
| --- | --- | --- |
| Numeric provider artifact | `artifact_id` | Corresponds to the expected intake row's `artifact_id`. |
| Downloaded provider ZIP | `archive_sha256`, `archive_bytes` | Its digest corresponds to intake `transport_sha256`. |
| Original native archive inside that ZIP | `payload_filename`, `payload_sha256`, `payload_bytes` | Digest and size correspond to native `archive_sha256` and `archive_size_bytes`; these are distinct from the provider ZIP. |
| Caller-owned source/run context | `provider_head_sha`, `run_id`, `run_attempt`, `repository_id` | The composition requires independent provider-head/repository identities and the same profile run/attempt; provider head and actual profile source are distinct identities. |
| Exact reusable producer revision | `standards_sha` | Separately expected Repository Standards commit; it is not the consumer source commit. |

The offline API compares supplied metadata and expected values. Actual provider
retrieval is performed only by the reusable workflow, using the existing
read-only Actions/contents permissions. Native transport rejects wheel contract
inputs and inventory-retention requests; the wheel Syft/inventory steps do not
run on that route. The one evidence upload retains the held transport receipt,
without the payload or an asserted native SBOM. No signing or publication job
is introduced.

The same-run [canary run 52644509772](https://github.com/edithatogo/repository-standards/actions/runs/52644509772)
passed all six jobs, using one tiny tar.gz containing only `inert.txt` and the
existing wheel canary. The actual standards source was
`beb95477d234c3515508e2b48ba6f34d24b22e8f`; its tree equals the received #799 tree.
Local tests cover tar.gz and ZIP payload names; hosted native evidence covers
tar.gz only. That result qualifies the narrow inert transport path; native
execution, member/profile verification, complete target inventories,
authenticated build provenance, independent rebuilds, actual release-consumer
integration, support and release authorization remain separate requirements.
No actual release build is converted by this increment.

## Offline transport and profile composition

`verify_transported_aggregate_contract` adds an offline composition around the
unchanged `verify_aggregate_contract` and SEC-21 `verify_transport` functions.
At the source-preparation checkpoint on 30 December 2026, independent review,
exact-candidate hosted checks and protected receiving remained pending, as
recorded in the [owning plan](../conductor/tracks/frontier_05_release_supplychain_20261113/plan.md#offline-transport-and-profile-composition-on-30-december-2026).
Later review, hosted qualification and receiving are established by their
immutable evidence records; this snapshot does not predict its own acceptance.

It takes the existing aggregate arguments plus `transport_inputs`,
`expected_transports`, `expected_repository_id`, `expected_provider_head_sha`
and `expected_standards_sha`. Both transport mappings must contain exactly the
independently required target set. Each `transport_inputs[target]` is
`{"receipt": receipt_bytes, "archive": provider_zip_bytes, "metadata": provider_metadata}`.
Each `expected_transports[target]` has exactly these fields:

| Expected field | Required independent identity |
| --- | --- |
| `receipt_sha256` | SHA-256 of the original retained hosted-native receipt bytes. |
| `artifact_id` | Numeric original provider artifact ID for this target. |
| `archive_sha256`, `archive_bytes` | Digest and byte count of the outer provider ZIP. |
| `payload_filename`, `payload_sha256`, `payload_bytes` | Original native archive name, digest and byte count inside that ZIP. |

Expected values must come from outside the supplied evidence bundle. Profile
source repository/commit/tag and run/attempt retain their existing independent
context. The provider head, actual profile source commit and central producer
revision are separately named; a PR head is not relabelled as its tested merge.
The caller still needs independent evidence for repository-name/ID and
provider-head/tested-source relationships. This offline function authenticates
neither those relationships nor the supplied provider metadata.

The verifier rechecks the outer ZIP and opaque payload using SEC-21, then
requires the full retained native receipt to match the observed values and
primitive types exactly. The producer's `standards_sha`, fixed `execution_class`
and `claim_boundary` fields are included; the bare intermediate CLI receipt is
not this retained hosted-receipt contract. Strict JSON and the existing one-MiB
receipt bound apply. Caller-provided success or authorization fields are never
accepted as proof. Intake artifact/transport identities, native archive
digest/size/name and exact target-profile payload bytes must all agree. The
existing aggregate verifier rechecks every member and inventory evidence input.

Success reports `transport_receipt_consistency_verified: true` and the bound
receipt digest for each target, with
`evidence_class: offline_transport_receipt_and_profile_consistency`.
It retains `immutable_transport_verified: false`, all nine open real-release
gates and every unconditional hold below. This is supplied-evidence consistency,
not a new hosted execution, authenticated provenance or a complete release.
The inert fixtures cover both archive formats and exact eight-target membership;
they contain no actual builds or physical-platform observations.

## Unconditional holds and qualification

A successful return always has `status: held`, `slsa_level_claim: none` and
false publication, write, hosted-attestation, inventory-completeness,
licence-compliance, independent-reproducibility and production-support flags.
A caller attestation boolean cannot change the native profile's holds.
Nine gates stay open: native execution, immutable transport, inventory
completeness, licence review, independent provenance, independent rebuild,
minimum-runtime/package lifecycle, consumer/support acceptance and publication
authorization. Successful offline validation is never publisher permission.

`tests/test_native_release_profile.py` uses inert members and explicitly
synthetic inventory/licence/audit records. Its eight-target aggregate models
Linux GNU/musl x64/ARM64, Windows x64/ARM64 and macOS x64/ARM64; it supplies no
native builds or runtime observations. The [owning plan](../conductor/tracks/frontier_05_release_supplychain_20261113/plan.md)
records actual red/green results, protected receiving, preserved failures and
cancellations, and the remaining release/support gates.

## Received implementation evidence

The offline implementation received independent review after correcting R1's
malformed-evidence error boundary. The reviewer independently passed 96 focused
tests. Original hosted policy [run 52542602719](https://github.com/edithatogo/repository-standards/actions/runs/52542602719)
then reported PASS for 4,829 tests across 371/371 modules, with 140 skips and no failures,
errors, crashes or timeouts.

| Identity | Immutable value |
| --- | --- |
| Reviewed final head | `5b343d2c16e7efba188bd1dea57d71654b306aca` |
| Actual hosted policy checkout | `e2f0bfd6c5ff5846e722f51f677cbf52430cdaf2` |
| Protected receiving commit | `598ee311a32e246cb1b0c467cfc9e1a3276ba7a4` |
| Identical tree for all three | `b8022ca69d0db9fbea0b1b232f1e618712e31e08` |

The three required contexts passed before protected receiving at
`2026-12-29T14:39:15Z`. By `14:43:05Z`, all 34 check runs had completed:
25 success and nine skips. Separate PR-target startup failures remain in the
[receiving record](../conductor/tracks/frontier_05_release_supplychain_20261113/plan.md#protected-receiving-of-the-offline-profile),
alongside the superseded candidates and cancellations.

The successful policy job measured and validated 44,125 of 52,160 lines across
240 files and retained test/coverage artifacts. A separate publisher verified
the coverage artifact digest and submitted it for the actual tested checkout;
external processing completion was not independently observed. The receiving
record supplies the original job, artifact IDs, provider digests and claim
limits. These receipts qualify the offline machinery and leave all nine gates
above open.

Issue #761 was observed closed immediately after merge and reopened at
`14:43:16Z`; the provider now records it as open. The full native release,
consumer, actual-release transport, provenance, inventory and support requirements remain
outstanding. The receiving record preserves the closure and reopening events.
