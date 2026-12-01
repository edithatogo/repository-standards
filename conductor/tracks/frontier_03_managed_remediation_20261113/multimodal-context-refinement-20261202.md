# Central installation and multimodal context refinement — 2 December 2026

Owner lane: F03/F06, [#192](https://github.com/edithatogo/repository-standards/issues/192).
Source base: `5b80bd331764d1cdfee3830ab80caeb63f6ac69f` (received #260).
This continues the existing integration lane. The user requested further model
and workflow refinement and asked whether one central directory can serve other
repositories. That question does not enroll repositories or authorize a
workstation scan.

## Resulting contract

One verified standards checkout and policy environment can serve explicitly
selected repositories through the existing absolute-path command interface.
Repository-specific objects, exact commits, allowed paths, candidate outputs and
verification remain isolated. A future admitted model cache can share immutable
assets without sharing repository content or authority. The operational guide
distinguishes central installation, consumer GitHub adoption and per-clone hooks.
No automatic coordinator, hook installer, cache or local-repository discovery is
introduced. GitHub automation still observes this repository only.

Model profile version 2 preserves the original eight candidate rows and adds
four exact IBM Granite candidates: Docling V2 500M and 2B, Vision 5.0 4B and
Embedding 748M Vision R2. The parser, visual extraction and visual retrieval
task roles map to the existing vision/embedding admission ownership. The
fourteen-role registry and null champions remain unchanged. The small parser is
the first experiment; 2B requires explicit escalation and hardware evidence.
The previous version 1 profile contract remains supported.

Visual planning requires typed document/image descriptors, native-baseline
evidence, page/image/pixel ceilings, output completeness requirements and
processor identity. Visual retrieval additionally requires a lexical gap and
separate corpus/index identity and storage evidence. Exact weight lists count
both Vision shards and the embedding projection. Weights-only hashes do not
substitute for the complete asset/runtime closure. The embedding model's custom
loader adds its own code-review receipt requirement. Every receipt remains
unauthenticated documentary input and every authority flag remains false.

CodeRankEmbed and the two official Docling MLX variants are recorded under
surveillance only. Native parser/type-checker and Tree-sitter context, typed
routing/CI diagnosis, and independent counterexample/test proposals are considered
as additional roles without installing another inference engine. Model outputs
never replace native independent oracles, protected tests or repository rules.

## Qualification

The documented Python 3.15.2 environment and hash-verified policy dependencies
were used. All 37 focused model-policy tests passed: the original 18 and 19
multimodal/CLI cases. Negative controls cover multi-file accounting, Dense-file
substitution, v1 compatibility, input/role mismatches, native-first routing,
page/image/pixel/output/index bounds, incomplete processor/custom-code/runtime
evidence and attempted authority injection. Duplicate JSON keys, NaN, Infinity
and exponent overflow are rejected by the CLI.

Independent review found that an input exceeding the absolute summed-pixel cap
was held rather than rejected as documented. A failing regression reproduced
the mismatch; source validation now rejects both single-image and aggregate
hard-cap overflow, while a smaller caller budget still produces a hold. The
regression's RED log SHA-256 is
`46725335132f4d8827e0191cf930c4cbea7dbb3c38586431dee7bab9cd6b6ba5`.
An automated PR review also identified the obsolete flat `EVIDENCE_KEYS`
constant after validation moved to per-candidate required fields. It was removed;
independent review confirmed that no references or behavior changes remain.
The final tested planner/test blobs are
`e4daf167a7c0648cfbaa0327422a1e340e042509` and
`767787fc93ffe3d6ff7249863f15f16a859f9831`.

The final local canonical suite ran 1,147 tests in 21.991 seconds: 1,105 passed,
39 existing optional capability skips, two failures and one error. All three
non-passing cases are the unchanged Unix-socket contract tests: this environment
denies socket creation with `PermissionError`. The same three outcomes reproduced
on the untouched source base. No socket behavior, skip rules or assertions were
changed. Final full-log SHA-256:
`bd4f3d01d1f5bffcef73d7146a42b054ba35b451b6a11799635fa04a94cff47a`.
All four evidence/schema acceptance tests passed, as did Python compilation,
whitespace validation and relative documentation file-link checks.

Independent review confirmed that every original candidate row is unchanged and
that v1 planning preserves the baseline output. Separate provider metadata
readback confirmed the four exact Granite revisions/licenses and all listed
safetensors, including both Vision shards and the Dense projection, without
acquiring weights. Record actual exact-head hosted checks and receiving-main
results in the integration PR; local capability failures require hosted
qualification. A passing planner test is not a model benchmark.

## Acceptance boundary

This increment changes central policy, a non-executing planner and operational
guidance. No weights are acquired, models executed, consumer repositories
enrolled or remote writer activated. F01/F02 and #24 remote App/protection/
rollback evidence remain open. Full asset, rights, runtime/security, hardware
and held-out task evaluation remain required for model admission. The rollout
sequence remains a disposable write canary, an opt-in `standards_check` pilot
and registry-directed acceptance; never automatic activation of every directory.

See the [model guide](../../../docs/merge-conflict-models.md),
[operational guide](../../../docs/merge-conflict-workflow.md), and
[preceding implementation receipt](merge-conflict-workflow-20261202.md).
