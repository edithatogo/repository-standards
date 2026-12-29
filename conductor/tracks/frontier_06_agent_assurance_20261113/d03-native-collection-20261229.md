# D03 native collection and saved-byte replay

Date: 29 December 2026. Existing owners: F03/F06 SM03 and SM08.

Status: **Consumer collection source received. Offline native-bundle preparation
extends the collection boundary; actual D03 execution remains open.**

## Implemented collection boundary

The [collection interface](../../../docs/systemone-issue-collection.md) reuses
the existing D03 benchmark and native adapters. It exports ten exact native
requests containing 111 questions, preserving the four deterministic controls
outside inference. The 14 authored cases retain fixture SHA-256
`ab233f9d9ca6819c9509e9d4c2e66b1cb62059caef0b2d2a2501d1e160363456`.
The cohort still has one candidate-bearing request and one candidate pair.

The `export`, `prepare-reranks` and `replay` commands operate on bounded local
files. Exact request wire strings preserve their field order; original saved
decision and reranker response bytes remain unchanged. Digests bind source
bytes, request identities, artifact sizes and saved responses. Collection
metadata, case IDs, labels, family and split stay outside model text.

Second-stage requests are recomputed from supplied valid decision responses.
Missing, invalid, unavailable, refused and blocked observations retain their
separate counts. A zero-eligible result is valid; a foreign, stale-bound or
ineligible second-stage record is rejected. The existing paired evaluator
retains the original advisory decision when the reranker fails.

## Evidence and receiving

[PR #751](https://github.com/edithatogo/repository-standards/pull/751) received
the collection interface at `c2295df0a283dbf154e36bab336cd1f1f6686db5`, tree
`77f3f51d3281ac30861d4df771c7beed3e8ec6cf`. The final head settled all 28
receiving checks: 22 successes and six intentional skips. The
[hosted policy job](https://github.com/edithatogo/repository-standards/actions/runs/52448925485/job/162249965781)
passed 350/350 modules and 4,548 tests, with 125 skips and zero failures or errors.

The implementation adds 15 focused collection tests; the combined collection,
benchmark and native-reranker selection passes 40 tests. Independent review
confirmed original-byte preservation, downstream binding changes, eligibility,
failure denominators and the separation of caller declarations from verified
bytes. The receiving PR must retain final source/tree identities and current
hosted checks. Source acceptance does not establish a native observation.

Caller-supplied source revisions and execution origins remain explicitly
unverified. A claimed execution receipt must be bound to original artifact
bytes, but this importer does not authenticate its runtime or execution claims.
All collection/replay operations report zero local model calls and retain
unqualified, no-promotion and no-write states.

## Offline native-bundle preparation

The separate [execution-bundle adapter](../../../scripts/systemone_issue_execution_bundle.py)
reuses the received collection validator and the pinned native 0.2.0 contract.
It preserves every exact request wire string and emits a distinct D03 protocol,
schema-2 request bundle, zero-invocation preflight receipt and file manifest.
The collection module, authored cohort, producer launcher and historical
execution conditions remain unchanged.

The five-file artifact set distinguishes the collection's logical digest,
the original consumer cohort digest and the actual saved-file digests. Its
native fixture binding names the frozen collection-file bytes. The protocol
binds that collection; the bundle binds the protocol and fixture; the manifest
binds the other four saved files without a digest dependency cycle. The preflight's
timestamp records the offline preparation, not a model execution.

The D03 protocol explicitly disables execution and retains unknown rendered
tokenization and resource fit. Source revisions and model/runtime identities
remain declarations unless separately verified. This source prepares the next
producer integration without changing its admission or qualification registry.

## Next execution and quality work

The producer's Liquid condition remains its separate eight-request/100-answer
functional canary. The Qwen scorer condition remains its authored three-pair
functional canary. Actual D03 collection requires the separately prepared D03
protocol and bundle to be bound to its own received execution condition,
complete tokenization and resource limits, followed by original saved execution
receipts. Derived reranker conditions must
bind the requests prepared from those actual D03 decisions, including a possible
zero-eligible outcome.

SM03 and SM08 remain open for actual paired collection and task qualification.
The current single-candidate diagnostic cannot establish ranking benefit.
Independent multi-candidate labels, retrieval-recall measurements, family-grouped
development/calibration/locked-evaluation splits and predeclared task/error/resource
criteria remain required for that claim. Maintenance cadence and operational
issue-write admission retain their existing contracts.
