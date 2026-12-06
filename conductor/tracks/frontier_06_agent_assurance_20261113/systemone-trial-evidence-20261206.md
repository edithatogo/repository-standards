# System One trial evidence bundle — 6 December 2026

Refs #192/#331/#332/#334/#336/#337/#338. D05/F07 increment; stack on
#338 exact head 968e2c34bb0610ea733f1a59d59320c1ea936c90. D03 merged
at 5f11fd39d610d78e4d805b2f54e012de5f832026 and D04 at
ffe4f54af7f6cd2b70d4c55d65a2d32212d4b8e5 after independent current-head
review and ten successful checks each. #337 is in serial receiving.
No change to F03 recovery owners or existing attestation code.

## Contract

- Recompute the exact frozen campaign and require its independently
  retained manifest digest. Bind selected model, endpoint, operation,
  request and evidence identities to all nine required receipt categories.
- Require exact private source artifact inventory and SHA-256 byte
  matches; enforce bounded per-file and aggregate bytes. No raw source
  receipt contents in the canonical signing bundle or return report.
  Reject cross-category digest reuse; the same category may reuse a
  source digest across models. Selected models must share one claimed
  spend allocation, matching the existing trial ledger contract.
- Recheck evidence at observation time. Enforce a one-day maximum
  bundle lifetime, each evidence expiry and each evidence freshness
  window. Reject a changed manifest or wrong/missing source artifact.
- Delegate independent verification to existing F07
  attested_evidence.authenticate_bytes with caller-provisioned producer
  repository, exact revision, workflow, run ID, attempt and expected
  digest. Require matching artifact digest and verified producer/run
  identity. The bundle must match canonical bytes recomputed from the
  independent inputs before verification is attempted.
- Producer provenance does not establish provider truth, owner approval,
  actual spend, reservation release, admission or inference authority.
  There is no new signer workflow, live attestation result, model call,
  credential handling, transport or writer. The proposed workflow name
  in fixtures is illustrative and not an existing trusted producer.

## Validation

Local test-first RED: missing module; GREEN seven focused methods.
Two additional negative controls initially failed (distinct spend
allocations and expiry beyond evidence freshness); corrected before
transfer. Nine focused and all 54 staged local System One methods
passed on Python 3.13.5; compileall passed. Source/test blob hashes
d542af4912c2498d3bd3b2c7f6be4eca90a206d3 and
a907143b944732ab8842f80d400eb789c483dad0. The local subset does not
contain native coexistence integration or the actual F07 verifier.
Mocked verifier tests qualify wiring and denial behaviour, not a
genuine attestation. Existing SQLite test ResourceWarnings were
observed; no failure. Full hosted Python 3.15.2 policy, independent
review and receiving-main verification remain required.

Next: independent latest protected ledger checkpoint and restoration
rehearsal, then genuine run-bound F07 verification in the protected
producer context, separately authenticated provider and spending
evidence, and bounded synthetic-only transport after explicit approval.
