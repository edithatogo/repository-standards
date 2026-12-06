# Incomplete native provider metadata diagnostic — 6 December 2026

Refs #192 and #333. The discovery qualifier failed on runs 47604895018 and
47606287529 after eight API requests with incomplete_provider_metadata,
coverage_complete=false, no results and no queue publication. The earlier
artifact 15968364342 was downloaded and independently SHA-256 verified:
96aba19c23479da8a043fc7bc2bfe4f3185b7a6c4d49a6215f61aa66557d9ead
(4959 bytes). Its discovery progress identifies the repository page phase,
page size five, initial PR page size 25 and eight responses, with zero page
reductions. The separate queue load succeeded. These receipts do not identify
the deficient metadata field or establish the underlying provider cause.

Test-only head 970751224ed424e7eefddf8f2a50733b55a0b64a: policy run 47606454169
job 145946030887 reproduced six missing-diagnostic errors, 1725 tests total
and 39 existing skips. The change adds a fixed-field shape diagnostic only
when the existing normalizer refuses incomplete_provider_metadata. Missing,
null and wrong-shaped fields are distinct; nested initial PR rows and
continuation pages are distinguished. No raw values, repository identity,
PR numbers, labels or provider exception content are added to the diagnostic.
The original error, retry budget, all-pages requirement, no preparation,
no publication and incomplete-coverage semantics are unchanged.

A reported field describes an observed shape defect, not proof of its cause.
Do not skip an inaccessible or malformed row, manufacture a snapshot, or prune
an incomplete queue to clear the gate. Use the resulting bounded diagnostic to
decide the next verified remediation. Exact-head qualification and independent
review remain required. No new credentials, provider calls, permissions,
release, model execution or remote writer.
