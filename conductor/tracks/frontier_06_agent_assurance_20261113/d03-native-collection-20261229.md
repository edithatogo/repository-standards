# D03 native collection and saved-byte replay

Date: 29 December 2026. Existing owners: F03/F06 SM03 and SM08.

Status: **Consumer source implemented and independently reviewed. Actual D03
execution remains open.**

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

## Next execution and quality work

The producer's Liquid condition remains its separate eight-request/100-answer
functional canary. The Qwen scorer condition remains its authored three-pair
functional canary. Actual D03 collection requires its own frozen producer
protocol and bundle, execution condition, tokenization and resource limits,
followed by original saved execution receipts. Derived reranker conditions must
bind the requests prepared from those actual D03 decisions, including a possible
zero-eligible outcome.

SM03 and SM08 remain open for actual paired collection and task qualification.
The current single-candidate diagnostic cannot establish ranking benefit.
Independent multi-candidate labels, retrieval-recall measurements, family-grouped
development/calibration/locked-evaluation splits and predeclared task/error/resource
criteria remain required for that claim. Maintenance cadence and operational
issue-write admission retain their existing contracts.
