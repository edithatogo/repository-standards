# Specification

## Problem

Small task-by-task PRs repeat context loading, setup, reconciliation and review.
A package needs a declared common acceptance boundary, one integrator, explicit
writer paths and enough current context to continue compatible work safely.

## Deliverable

One dependency-free Python module and versioned JSON schema provide deterministic
manifest validation, supplied-PR ownership conflicts, relevant Conductor context,
dependency readiness and immutable evidence integrity observations. A thin
consumer adapter uses the pinned central module. No scheduler, independent
scientific status store, remote mutation or autonomous merge authority is added.

The manifest references existing milestone IDs and separates package delivery
status from scientific readiness. Explicit source, current candidate and
receiving checks remain external. Historical policy and evidence remain
accessible without becoming default context for every task.

## Acceptance

1. Unknown fields, malformed types, paths outside the root, symlinks, Git internals,
   invalid DAGs, conflicting ownership and conflicting supplied PRs fail closed.
2. Packets include only declared context hashes and relevant DAG ancestors, with
   explicit absent/unverified snapshot labels and stable deterministic output.
3. Missing/changed evidence and absent or mismatched source declarations remain
   distinct. No function writes a readiness transition.
4. Behavioral tests cover failure boundaries and an actual isolated multi-agent
   consumer pilot; the pinned central full suite and receiving checks pass.
5. Measurement distinguishes actual context reduction from unobserved long-term
   PR, CI, rework and maintenance benefits.

## Exclusions

No changes to the central remediation writer, inference lane, credentials,
protection rules, numerical/scientific gates or unrelated active PRs. No blanket
consumer activation. No new provider, service or runtime dependency.
