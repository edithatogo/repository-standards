# Plan

## A — Ownership and dependency graph
- [~] Record exact revisions, manifests, locks, feature choices and active owners.
  - *Observed evidence (26 December 2026):* Public `main` heads and root manifest presence/sizes/blob SHAs (`Cargo.toml`, `Cargo.lock`, `pyproject.toml`, `uv.lock`) for all 7 targets (`kairos`, `innovate`, `voiage`, `careops-sim`, `tobac`, `vop_poc_nz`, `paignia`) are recorded in [dependency-snapshot-20261226.json](dependency-snapshot-20261226.json) (captured `2026-12-26T10:57:03Z`–`10:59:01Z` UTC); feature-choice and active-owner edge classifications remain open under A.2–A.4.
- [ ] Classify runtime, bindings, optional backends, build, test and tooling edges.
- [ ] Review proposed duplicates against source and independent semantic tests.
- [ ] Phase verification and agent review.

## B — Shared qualification controls
- [x] Add scientific/native profile and capability graph with negative tests (PR116).
- [x] Add candidate and resource receipt validation; qualify Python 3.15.1 CI (PR116).
- [x] Run full policy gate, agent review, fixes and integrate (PR116, 1bc9f5e).

## C — Library modernisation
- [ ] Kairos: reconcile upstream accepted line and minimal native data features.
- [ ] Innovate: qualify Python 3.15.1, Arrow and accepted Kairos revision.
- [ ] MARS: separate optional Python binding from native runtime and qualify both.
- [ ] Voiage: reconcile shared dependencies through its existing integrator.
- [ ] Phase verification and agent review for each repository.

## D — Installed consumers
- [ ] CareOps Sim–Kairos outside-checkout and deterministic fixture acceptance.
- [ ] tobac/VOP–Voiage numerical, unit, weight and installed import acceptance.
- [ ] Innovate/MARS producer fixtures and interface qualification.
- [ ] Phase verification and agent review.

## E — Capacity and delivery
- [ ] Bind ordinary build and hotspot measurements to exact sources/configuration.
- [ ] Review each Voiage compiler bootstrap requirement; retain full HPC gates.
- [ ] Complete linked native builds and deployment proofs without inferred passes.
- [ ] Final correctness/security review, CI, integration and archive.
