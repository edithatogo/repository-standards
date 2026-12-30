# F05 native binary archive profile v1

Status: offline implementation received through
[PR #783](https://github.com/edithatogo/repository-standards/pull/783) at
[`598ee311a32e246cb1b0c467cfc9e1a3276ba7a4`](https://github.com/edithatogo/repository-standards/commit/598ee311a32e246cb1b0c467cfc9e1a3276ba7a4).
Broader release and support acceptance remains open under
[issue #761](https://github.com/edithatogo/repository-standards/issues/761).
This profile processes supplied evidence bytes; it performs no build, device
operation, download, signing or publication.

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

Provider artifact IDs and transport digests remain declarations in this helper;
it does not fetch/authenticate GitHub artifacts. The explicit SEC-21 native
transport prerequisite below is separate from profile/aggregate verification.
The profile's immutable-transport gate remains open for actual native releases.

## Explicit native transport prerequisite

Status on 30 December 2026: locally implemented and tested; independent review,
hosted inert-canary qualification and protected receiving remain pending. The
[dated F05 record](../conductor/tracks/frontier_05_release_supplychain_20261113/native-artifact-transport-20261230.md)
binds the source baseline, tests, preserved red result and remaining acceptance.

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
| Caller-owned source/run context | `provider_head_sha`, `run_id`, `run_attempt`, `repository_id` | Must be reconciled with the separately expected profile context by a future consumer. |

The offline API compares supplied metadata and expected values. Actual provider
retrieval is performed only by the reusable workflow, using the existing
read-only Actions/contents permissions. Native transport rejects wheel contract
inputs and inventory-retention requests; the wheel Syft/inventory steps do not
run on that route. The one evidence upload retains the held transport receipt,
without the payload or an asserted native SBOM. No signing or publication job
is introduced.

The same-run canary adds one tiny tar.gz containing only `inert.txt` and retains
the existing wheel canary jobs. Local tests cover tar.gz and ZIP payload names;
the proposed hosted native canary covers tar.gz only. A hosted inert result
will qualify that narrow transport path, not native execution, member/profile
verification, complete target inventories, authenticated build provenance,
independent rebuilds, consumer integration, support or release authorization.
No actual release build is converted by this increment.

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
consumer, transport, provenance, inventory and support requirements remain
outstanding. The receiving record preserves the closure and reopening events.
