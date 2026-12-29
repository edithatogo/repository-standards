# Native archive evidence intake — issue #761

Status: the original offline metadata-only increment was received in #774;
the optional caller-context comparison was independently reviewed,
hosted-tested and received in #779. This is a deliberately narrower
increment than admitting a native-binary F05 archetype. The existing six
F05 kinds, verifier, SEC-21 transport and wheel workflow are unchanged.

Reviewed producer main `8df686d5d608f2345173b0b3fd90e0db842f7f6b`. The existing v1 schema blob
`c898a9a1a167b2b992b7a8973942375c33638fda` and wheel-specific reusable
workflow blob `4514aa3677b34f44116a8f1a4f3823c1cdeb81fc` do not establish
native package inventory or multi-target release acceptance.

## Bounded implementation

The standalone [schema](../../../schemas/native-archive-intake-v1.schema.json)
and [offline assessor](../../../scripts/native_archive_intake.py) accept
in-memory declared metadata only. They identify a declared source and run,
required target set, artifact references and archive/member digest fields,
and explicitly missing inventory and per-target-contract digest references.
Duplicate targets/artifact IDs, undeclared targets and invalid metadata are
rejected. Missing required targets are reported, not silently omitted.
A complete declaration remains held. This is not a trusted input or
authenticated artifact receipt; the required set itself is declarative,
not a policy-owned acceptance list. Transport, identities, actual bytes,
resolved inventory, audit and provenance are not independently verified.

No workflow, runtime, archive extraction, native build, publication route,
consumer pin or SLSA claim is introduced. The existing producer and consumer
acceptance gates remain in force. Native profile admission will require
separate review of the per-target F05 contract and real evidence before
any production integration.

## Validation receipt

Isolated fixture directory on CPython 3.13.5, jsonschema 4.26.0:
`PYTHONPATH=scripts python3 -m unittest discover -s tests -p test_native_archive_intake.py -v`.
Test-first run failed to import the missing module; following implementation,
eight tests passed. Draft 2020-12 schema check passed. Tested Git blob IDs:

- `scripts/native_archive_intake.py`: `f4ccd0ac44d58d135c2d90e1ccbc625caaac9f97`
- `tests/test_native_archive_intake.py`: `6f78fc76bebf331d66548aa32edcbe6d59559fa2`
- `schemas/native-archive-intake-v1.schema.json`: `07971c5ae4f63f49e8e426423af690ca3b0393d6`

This is not full repository discovery, the declared 3.15.1 environment, or
central hosted qualification. Independent review, full policy checks,
receiving, actual native F05 profile and consumer acceptance remain open.

## Hosted environment correction — 29 December 2026

The initial [Policy gate](https://github.com/edithatogo/repository-standards/actions/runs/52502212162/job/162426727461) at `976354a8487325500f5c69a3067a8396db9bf935` failed to import the new test module because the pinned CPython 3.15.1 environment does not provide `jsonschema`. The other 365 modules passed; the summary was 4728 tests, zero assertion failures, one import error, 140 skipped. The separate maintenance workflow failed in its agent loop; its branch publisher and PR creator were skipped. No maintenance retry or permission change is proposed.

Reproduced the import error locally on the exact original bytes by blocking the `jsonschema` import. Reused the established `fastjsonschema` dependency with defaults disabled and a draft-07 schema (all used keywords are supported). Explicitly require actual integer IDs and byte counts and literal false authority flags; tests written before the correction exposed four previously accepted integral-float cases. No dependency lock or existing F05 contract changes.

Ten focused isolated tests passed on CPython 3.13.5 / fastjsonschema 2.21.2 with the `jsonschema` import blocked. Corrected exact tested blobs:

- `scripts/native_archive_intake.py`: `bd0a24e6cdd23f731b5d7556a62d4fd3140e38dc`
- `tests/test_native_archive_intake.py`: `ba7e2e583381a492db81b0891b66071161e82f32`
- `schemas/native-archive-intake-v1.schema.json`: `b84806044632bb05428f45255078740d25ee73a7`

At that correction checkpoint, full hosted policy checks and independent
review/receiving were still pending. The subsequently observed results below
supersede only the pending hosted/receiving statements. The contract remains
metadata-only and held; it cannot establish artifact identity, resolved
inventory, provenance or publication authority.

## Original receiving reconciliation — 29 December 2026

Re-observed producer main `47d11100b2be3174c9f00d2031e532e3171eb304`.
The original workflow job logs, check-run results and Git trees establish:

| Increment | Source and receiving | Observed original hosted result |
| --- | --- | --- |
| [SEC-21 #758](https://github.com/edithatogo/repository-standards/pull/758) | Head `622d6de6fb1e28b9feaff4d29c252c8f521424bb`; PR checkout `bc2040a77122596fb674687d5050c5fd504bd830`; received `92aa80d788a9540748f2e43c31e58a4ec2008436`; identical tested/received tree `0a1c0a65ffe418b81d054d3398ad52312bac3f17` | [Policy job](https://github.com/edithatogo/repository-standards/actions/runs/52470755486/job/162321585397): 4,663 tests, 357/357 modules, zero failures/errors, 130 capability skips. Head checks: 28 success, 10 skipped. [Wheel transport canary](https://github.com/edithatogo/repository-standards/actions/runs/52470755403) passed. |
| [Native intake #774](https://github.com/edithatogo/repository-standards/pull/774) | Head `d873d46a079daa6158eeaf442ac289d43d3ab8ab`; PR checkout `45e3916848102db531e1b019c55d971a769b84f3`; received `861502242835c78fec6c8c0c702658ad7504b71a`; identical tested/received tree `83bb4d6bde88943e8974303f53b6c0a72c2a80e8` | [Policy job](https://github.com/edithatogo/repository-standards/actions/runs/52507380651/job/162444224776): 4,737 tests, 366/366 modules, zero failures/errors, 140 capability skips. Head checks: 22 success, eight skipped. |

The SEC-21 canary provider metadata identifies build artifact `18123447799`
with archive SHA-256
`c49209930151c8a59c6bc16e46cd91fd6bd694c39c9bc3cab5feafb4ed02fd1e`
and evidence artifact `18123739194` with archive SHA-256
`47d2eddb8d98571f5529887c5f4dff0c4d81f6607c927d042e879936b3f4b570`.
Both were unexpired when re-observed. This reconciliation inspected their
provider metadata and original hosted results; it did not independently
download and rehash these artifacts or repeat the build.

Both PR review lists were empty when fetched. The #774 comments recorded
independent review as outstanding before receiving, and no original panel
acceptance receipt was located in the inspected track records. Do not infer
that acceptance from merge status or green checks. A fresh review must name
the source and scope it actually inspects and cannot retrospectively establish
the missing historical observation.

The received SEC-21 workflow is wheel-specific and inventories bounded
dist-info metadata. It does not establish a complete transitive built SBOM.
The six-kind F05 schema remains unchanged; [issue #761](https://github.com/edithatogo/repository-standards/issues/761)
is still open for actual native profile admission and consumer qualification.

## Optional caller-context comparison candidate

The existing `assess_intake(document)` call and result are preserved. A caller
may pass `expected_context` as a keyword argument containing exactly `source`,
`run` and `required_targets`, with the same field shapes as the intake.
Supply these from a separately selected acceptance policy or observed context,
not by copying the intake being assessed. All three fields are required when
the argument is present, preventing an accidental partial comparison.

The assessor reuses the existing field schema, requires integer run/attempt
IDs without numeric coercion, and compares the complete source/run values
and target sets. Target declaration order is immaterial. Incomplete, invalid
or mismatched expected context raises `ValueError`. Matching context still
reports missing target records and pending inventory/contracts. Neither input
is mutated. The result remains `declared_metadata_only`, held, with all three
authority/attestation flags false; the caller's context is not authenticated.

Test-first execution on CPython 3.15.1 / fastjsonschema 2.22.3 ran 17 tests:
the ten existing tests passed and the new cases produced 20 subcase errors
because the keyword did not yet exist. After the correction, all 17 tests
passed with zero failures, errors or skips. This local focused evidence
preceded the separate review, hosted checks and receiving recorded below.
No schema, release workflow, consumer pin,
signing permission, native support claim or publication path changes.

Focused command: `PYTHONPATH=scripts python -m unittest discover -s tests -p test_native_archive_intake.py -v`.
Tested Git blobs:

- `scripts/native_archive_intake.py`: `3dbad11b00a490ccf7c5e2d9ee61fb00c3d2ff0d`
- `tests/test_native_archive_intake.py`: `3b1f2f50c6ccbad1bdc391488cecad17bad5b964`
- Unchanged intake schema: `b84806044632bb05428f45255078740d25ee73a7`

`python scripts/agent_preflight.py --changed-only` passed: one isolated test
module, 17/17 blob/integrity checks, 4/4 Conductor checks and 4/4 compile/diff
checks. Workflow hygiene was not applicable because no workflow/action
manifest changed. The initial preflight failed Conductor installation because
the checkout's submodule was uninitialized. Restoring its existing locked
commit `7a5c560a4fdf5297be58594cc37527eb12790272` from an available clean local
checkout resolved that environment prerequisite without changing the gitlink,
lock, validator or other source. Both failed and successful local receipts
were retained for integration review. The subsequent original hosted policy
result is recorded below, separately from local preflight.

Fresh independent review of the implementation and test blobs listed above
found no substantive defects. The reviewer independently reran all 17 tests
and corroborated the original receiving records. Integration review accepted
the reuse of the existing schema, backwards-compatible optional argument and
unchanged held result. This review covers current correctness, maintainability,
privacy, supply-chain/evidence boundaries and Conductor compliance; it does
not retrospectively establish missing historical review.

## Caller-context comparison received — 29 December 2026

[PR #779](https://github.com/edithatogo/repository-standards/pull/779) was
received at `535380b9da2579ac0a49961c3d9e6cb6bccc5e0d` from independently
reviewed head `4725342e03c9e7f1a201c151e2db3000a416aab3`. The original
hosted PR checkout was `7aa4318ca99ec3a81ce8281d1194424c3368b124`.
All three commits have tree `8a1e26ec3fb4bd4142c36aef2f58ba941b409e95`.

The original [policy job](https://github.com/edithatogo/repository-standards/actions/runs/52524792478/job/162503017842)
reported **4,806 tests across 370/370 modules, zero failures/errors/crashes/
timeouts and 140 capability skips**. Exact-head check reconciliation found
**29 completed checks: 23 successful, six skipped, zero failed or pending**.
The PR state, commit trees, checks and original job log were re-read through
the GitHub API for this snapshot; no rerun is represented as original evidence.

Acceptance is limited to caller-context declaration comparison and the
receiving-documentation correction. The assessor remains held-only; native
F05 profile [#761](https://github.com/edithatogo/repository-standards/issues/761),
actual transport/inventory/provenance, consumer qualification and release
authorization remain open. This retrospective snapshot changes no acceptance
scope or release authority.
