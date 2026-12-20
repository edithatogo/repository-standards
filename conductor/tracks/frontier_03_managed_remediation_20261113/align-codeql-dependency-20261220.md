# Align receiving dependency: patched CodeQL action

The existing Align enrollment work package in [PR #622](https://github.com/edithatogo/repository-standards/pull/622)
also updates the six existing CodeQL action references in the canonical producer
workflow from 4.39.5 to **4.39.7**. This is the existing workflow, with its scope
decisions, job names, permissions, concurrency and triggers preserved.

During Align's A17 implementation on 20 December 2026, the official upstream
[release](https://github.com/github/codeql-action/releases/tag/v4.39.7) identified
a security fix for [GHSA-r4rr-x8p7-qv2x](https://github.com/github/codeql-action/security/advisories/GHSA-r4rr-x8p7-qv2x).
The release also changes the default CodeQL bundle to 2.27.7. Its upstream tag
`v4.39.7` resolves through annotated tag object
`faf3e3d1797bc5b1e86869552ce4a683cbc8d678` to commit
`536ab0cf61cdc964bbc218ac93b5274e7c297b2c`, which is the new immutable pin.
The API did not report a verified signature for that annotated tag; this record
claims official source and object identity, not a separately verified signature.

No external repository or registry token, old `tools` override, scanner exception
or new secret is introduced. No exploitation or exposure reproduction was used.
An open-PR search found no dedicated existing update for this action in the
canonical repository at this observation. The existing enrollment integrator
therefore owns this bounded update on the same candidate.

Actual workflow lint, independent source review and the ordinary required hosted
CodeQL jobs must qualify the updated source. The official fixed release and the
source edit do not prove historical token exposure, absence of exposure, native
alert closure or receiving-main acceptance. Align's separate caller uses the
same fixed action and retains its own scan/receiving gates.

This record extends the existing [enrollment](align-enrollment-20261220.md)
without activating F03, changing repository protections or closing the operating
acceptance of issue #565. The [prior code-scanning ledger](../../code-scanning-remediation-20261216.md)
remains historical evidence for its original source and observations.
