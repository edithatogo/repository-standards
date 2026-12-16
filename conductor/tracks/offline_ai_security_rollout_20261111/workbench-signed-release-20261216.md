# Workbench signed release review, 16 December 2026

Reviewed Workbench `32f22ae41b88c2574947aa4c96d686538303c921` against
`b0a0eca7daae92714894ff6432a4a74fb6d8f9b8`. The source SHA-256 is
`140291de83993bfa9875aae4cc7bdee1c5775c92f346dfae0964dd233df6648a`.
Only the caller policy revision is normalised.

The release workflow verifies staged files with read-only permissions.
The local verifier reads an explicit package directory and private runtime
receipts. It checks seven names and digests, a pinned public certificate,
a detached signature, the source and module revisions and the five portable
target identities. The separate staging command requires a reviewed digest
and an existing empty draft targeting the selected commit. It uses the
fixed repository and numeric release ID. It excludes the private receipts
and has no release creation, overwrite or publication operation.

Strict OpenGrep 2.0.0 checked 135 targets. Removing only
`scripts/release_assets.py` reproduced the previous 134-target digest.
All 20 reported identities and source spans matched the reviewed baseline.
The rules, dispositions and scanner are unchanged. The old binding blocked
all 20 until the source and target digests matched. Independent source,
target and rule changes each blocked 20. Duplicate and additional results
each blocked one. Incomplete and error reports were rejected.

This binding covers the reviewed Workbench tree only. It confers no signing,
staging, redistribution or publication authority. Revert the binding with
its consumer through review if the change must be withdrawn.
