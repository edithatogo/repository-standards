# Explicit central conflict batches and local assets — 2 December 2026

Owner lane: F03/F06, [#192](https://github.com/edithatogo/repository-standards/issues/192).
Source base: `fb45941f5c52e5d3a867a26a16d1b005e50c559c` (received #263).
The user requested the remaining work after central-installation and multimodal
planning refinement. This increment implements explicit local orchestration and
strengthens an existing asset verifier within the same control plane.

## Contract

`scripts/merge_conflict_batch.py` composes the existing candidate command from
one central installation. A strict bounded manifest supplies up to four
nonoverlapping, isolated bare stores, exact head/base IDs, stable local target
labels and allowed JSON conflict paths. The entire input and path separation
are checked before processing. No workstation discovery, object fetching,
consumer checkout, hook installation, remote write or model execution is added.
Each store and the output parent must be exclusively provisioned by the caller.

Sequential results retain private per-target candidate receipts and one private
summary. Exact manifest, target, implementation and receipt digests establish
local integrity bindings; evidence authentication and all authority remain false.
Every declared target is counted as candidate, hold, error or not_run. Any result
other than candidate makes the aggregate incomplete. Existing evidence is never
overwritten. Fixed input, target, output and native-command limits apply; the
240-second launch cutoff is explicitly not a hard whole-process deadline.

The existing synthetic canary exercises two independent stores, checks their
repaired JSON against a separate type-sensitive oracle, verifies a mixed
candidate/hold batch and checks repeat-output refusal and unchanged refs. Its
source binding includes the batch and candidate implementations and the batch
oracle tests. The existing qualification workflow runs the new focused tests
and the expanded actual canary with read-only permissions.

The existing `integration_model_benchmark.verify_assets` function retains its
three-file authoritative checksum manifest and return contract. It now requires
an exact inventory, regular singly linked files, real path components, bounded
streaming reads and stable file identities. It remains read-only and does not
import model engines. The unconditional inference hold, selected model/asset
pins and timeout containment contract remain unchanged. This is a narrow local
integrity improvement, not a generic cache, full-model admission or inference.

## Current operational evidence and remaining requirements

The #263 receiving-main conflict, signed inventory and inventory-ingestion
canaries succeeded. [Scheduled readiness 46754329643](https://github.com/edithatogo/repository-standards/actions/runs/46754329643)
subsequently verified a signed catalogue covering 330 candidates and 14 roles;
every role remained `hold_missing_admission`. The model catalogue is observed
readiness, not a model-qualification producer.

Full assets, tokenizer/processor/configuration and applicable code closure,
rights and exact runtime/security evidence, measured resources, frozen cohorts
and independent held-out task evaluation remain required for model execution.
The existing `attested_evidence` machinery can authenticate actual receipts
against independent producer context once that producer and evidence exist;
caller-supplied matching digest strings do not supply that evidence.

F01 authorized inventory, F02 native protection acceptance and
[#24's scoped App transaction and rollback canary](https://github.com/edithatogo/repository-standards/issues/24)
remain prerequisites for the existing remote writer. The latest observed F01
[scheduled run](https://github.com/edithatogo/repository-standards/actions/runs/46607881287/job/142505630188)
reported `estate_credential_unavailable` before collection; this is a readback,
not a new attempt or a claim about current credential configuration. Apply mode
remains held. No new human approval requirement is introduced.

## Qualification record

Python 3.15.2 and the existing hash-verified policy environment were used.
The batch suite passed 18 tests, including real two-store JSON conflicts and a
separate native merge with an empty fallback allowlist. Initial missing-module
RED log SHA-256:
`35129def83e8f3398e677df6f0e3ca34ef9e383d00e07234b98a45906eeb082e`.
Follow-up regressions exposed a lone-surrogate path escaping fixed diagnostics,
UTF-16/32 acceptance and a dependency exception reusing the local error class.
Strict UTF-8 input/path checks and fixed dependency error reporting corrected
those cases. Boundary RED log SHA-256:
`e672e49baca110493df10c5e592add703fa023f1205af6f01e2dca82f3e88c39`.

Independent review then reproduced Git-store aliasing despite distinct declared
directory identities: `commondir`, discovery of a parent bare repository and
`.git` files could redirect work to another declared or undeclared store. The
canonical candidate guard now refuses these layouts, every native command
explicitly pins its Git directory, and bounded native preflight binds the actual
Git/common directories to the supplied root. Batch preflight inherits the same
guard before output or candidate execution. The real-Git regressions first
produced seven false accepts, with isolation RED log SHA-256
`a7f3b6121bacbe91d54849a3d5aeef67b2b304626bcb5b578afc4bf523999d7a`.
All 42 affected candidate, batch and canary tests subsequently passed.

The expanded canary suite passed eight tests. Its real canary now exercises
18 checks; the added negative oracle rejects a batch proposal that discards one
branch's intent even if it supplies a matching replacement-content digest.
The original six missing batch checks first failed, with RED log SHA-256
`81a5b90850107ccc62927a22ff89a544d5ce4eac3db93f45d18b37f701147239`.

The model verifier suite first reproduced 14 failing snapshot controls, then
passed all 19 benchmark tests. RED log SHA-256:
`6ed48c5499319243c426b8a021b7bbd88fd0313129bdf09a9464e63a5ecf452a`.
The broader benchmark, NLI/offline asset, timeout and hold set passed 54 tests
in 9.290 seconds. Independent review also verified a 2.8 MB synthetic asset
while checking the one-MiB-per-read limit. No model assets or engines were used.

The final canonical local suite ran 1,182 tests in 23.784 seconds: 1,140 passed,
39 existing optional capability skips, two failures and one error. The three
non-passing cases are the unchanged Unix-socket contract tests; this environment
denies socket creation with `PermissionError`, as previously reproduced on the
untouched baseline. Their behavior and skip rules are unchanged. Full log SHA-256:
`4db38bf99d812a1114ca5682aa96fbb1aa7329b236c8ba56ffbe78daa97ea8b9`.
Four evidence/schema acceptance tests, compilation, whitespace validation and
relative documentation file-link checks passed.

Exact tested batch/test blobs are
`662d831b7b7262e5223c874b24260d2c1f224c00` and
`1709e0559edaa7933b816a442bc9b6e2b0b0799b`.
Exact corrected candidate/test blobs are
`a933ae0af61ced2d1413d62d219b643ce7691fa0` and
`c346aea09f7f204cbdf1b8ad2a33caf89ad77e27`.
Exact model verifier/test blobs are
`212c303fb52065f3575b7f034a00d11e164c20f0` and
`ed1aa50823334240f3b4e1b503289340911e9102`.

Record final independent review, source-bound canary and exact-head hosted/
receiving-main receipts in the integration PR. Fresh hosted full-suite results
must qualify the Unix-socket cases; previous #263 receipts do not qualify this
increment. No local capability failure is treated as a passing test.

See the [operational guide](../../../docs/merge-conflict-workflow.md#central-batch-preparation)
for the manifest, command, output interpretation and exact resource limits.
