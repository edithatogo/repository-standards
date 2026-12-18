# Workbench Motion bridge review, 16 December 2026

Reviewed Workbench `9b569dec29dcd7e8f9485e0cdfd63556f403172c` against
`c77546dbcb93562e9a92bbc2ce3dbd53a317d9f8`. The checked source SHA-256
is `be3b38aa56d5ea0ed8d500782c8c668f16f964f0cabc3054d2bf1505d8fa8cf0`.
Only the caller workflow revision is normalised.

The optional Motion bridge replaces the unmaintained chrono dependency.
The new build helper verifies four selected local crate archives against
pinned SHA-256 values before extraction. It prepares a new directory with
the bridge sources and edited dependency manifests. It does not fetch
data, run the dependencies or read observations. The build and operator
verification of the selected executable remain separate.

Strict OpenGrep 2.0.0 scanned 134 targets. Removing only
`modules/aegis-motion/optional/rust4pm-bridge/prepare.py` from this inventory
reproduced the previous 133-target digest. All 20 results matched the same
rule, location and bytes. All previous dispositions and rules are unchanged.
The prior receipt blocked 20. The updated source and target digests accepted
20 reviewed local flows with zero blockers. Altered source, targets or rules
each blocked 20. Missing results and scan errors were rejected. Duplicate
and additional results each produced one blocker.

Confirm the policy pin and run the receiving checks before integration.
This review grants no release or device approval.

## Export protection follow-up

Both reviewers identified the need to protect unpacked source and runtime
directories as well as Git checkouts. The preparer now recognises the suite
and portable manifests. Its example stops on shell failure. A synthetic
regression verifies both refused destinations.

The revised Workbench commit is `21c4bf160733da19f55cc63af359b9b196aca93d`.
The final source digest is
`675dd50067569bcaa76550148cb44b1439404431ee84ab3e99dcd73b560e0155`.
The same 134 targets, 20 byte-identical results and all seven negative
controls passed a fresh review. Only the source digest changed in the receipt.
