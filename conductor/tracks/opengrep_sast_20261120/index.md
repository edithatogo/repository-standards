# OpenGrep SAST: shared qualified Python pilot

Status: **Qodana source received; benign explicit-target canary passed; consumer/parser and enforcement acceptance open**.

- [x] Define pinned binary, strict scan, no-upload and supported-language boundaries.
- [x] Implement reusable read-only GitHub Actions job and offline contract tests.
- [x] Verify the original workflow is callable by an external repository against an immutable commit (retained rcagent #200 receipt).
- [ ] Collect exact-head findings and parser/skip receipts on real code.
- [ ] Freeze and qualify licence-compatible rule bytes.
- [ ] Qualify Rust, JS/TS and other language profiles separately.
- [ ] Enable required checks only after observed green consumer acceptance and protection readback.

This work is independent of P0 enforcement, F01 estate audit and existing owners. No previous track is marked complete by this candidate.

## Qodana addition, 30 November 2026

- [x] Inspect the specified upstream commit and all licence groups; select the 68 MIT Python rules with original attribution.
- [x] Preserve exact YAML bytes and licence; add per-rule Git/SHA-256 manifest and an offline integrity check.
- [x] Add a separately pinned reusable action and supplementary all-severity scan; preserve the existing registry gate.
- [x] Verify rule parsing and aggregate receipts on ordinary benign Python source with the pinned 1.33.1 engine.
- [x] Independently review source integrity, failure handling, target selection and action callback paths.
- [x] Reconcile against current main `90695c673d4f81e3091b0013ad30887106009fa1` without changing the offline/T4 owners' files.
- [x] Obtain hosted central source checks and benign explicit-target receipt for the integrated supplementary step; consumer qualification separate.
- [ ] Qualify rcagent's immutable caller update and receiving-main status before calling the addition accepted.
- [ ] Address other existing OpenGrep consumers one at a time, with each engine/source contract and owner preserved.

The earlier rule-byte acceptance checkbox covers the existing mutable registry
pack and remains open. Historical rule parity is unavailable. The new MIT
snapshot is supplementary; it does not reconstruct that pack. Binary signing
and build/parser linkage remain unverified. Existing offline-security owner
holds and separate T4/Archive/Aegis lanes remain outside this change.

## Separate full-snapshot profiles

The [30 November profile candidate](profiles-20261130.md) incorporates the other
original language and licence groups through a separate action. It retains
the Python pilot's interface and immutable consumer pins, records actual engine
incompatibilities and continues adoption one repository at a time.

## 30 November 2026 — receiving checkpoint

#154 merged at 10b7d90677979485052575051b05bb958197e27e. [Explicit-target canary](https://github.com/edithatogo/repository-standards/actions/runs/46417124880/job/141842546737) ran both entry points with 68 rules and complete 2/2 tracked benign targets. Keep the parser completeness, historical registry parity, independent receiving consumer and enforcement gates open. rcagent #200 is still open; its OpenGrep check succeeded, separate offline security checks queued. [Full issue and programme reconciliation](../../merge-reconciliation-20261130.md).
