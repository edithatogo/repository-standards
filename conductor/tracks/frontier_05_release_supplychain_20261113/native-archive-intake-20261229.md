# Native archive evidence intake candidate — issue #761

Status: offline metadata-only candidate. This is a deliberately narrower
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
