# Merge conflict implementation increment — 2 December 2026

Owner lane: F03/F06, [#192](https://github.com/edithatogo/repository-standards/issues/192).
Source base: `a876dbd4438c9a7f7caceef954b1814899e6bf5b`.
At the initial readback the sole open PR was #258, changing only the separate
offline-security promptfoo dependency files. No overlapping open PR was found.

## Scope

- Receive the original containment donor
  `2572c7b22b9fbd02a5c758e0bf90e59b5ce217c9` onto current source while preserving
  current action pins and policy setup. Keep model inference held and run the
  existing harmless timeout/hold tests in a validation-only job.
- Observe every main update; retain the six-hour sweep, schema-v1 signed archive
  and read-only token. Add bounded parsing, a native process deadline and a
  fixed-text job summary. Refresh the three reviewed inventory component pins
  with the exact changed bytes; do not alter #69 request budgets or traversal.
- Compose native Git, bounded JSON proposals and exact-content candidate
  validation. Provide an executable offline candidate command and an end-to-end
  synthetic local Git/repair/CAS/rollback receipt.
- Add a role-specific immutable local model shortlist and an evidence/budget
  planner. No model weights, inference, promotion or proprietary inference API.

See the [operational guide](../../../docs/merge-conflict-workflow.md) and
[model guide](../../../docs/merge-conflict-models.md).

## Qualification record

The implementation uses the documented Python 3.15.2 environment and hash-verified
policy requirements. RED cases are preserved outside the repository. Containment
tests reproduced the absent hold and TERM-ignoring process failure before repair.
The deterministic fallback first demonstrates a real native Git content conflict.
Independent review reproduced a boolean/integer equality false-green in the
synthetic oracle; explicit value types and boolean/float mutation controls correct
it before acceptance.

Independent review also reproduced a clean 4,097-file tree bypassing the candidate
budget. Bounded Git preflight now precedes native merging for head, base and
ancestor; clean output trees are checked too. Regression cases cover oversized
unchanged blobs, ancestor-only attributes and unambiguous unresolved-tree receipts.
An independent batched-Git stress check processed 492,000 input bytes and 588,000
output bytes without a pipe deadlock. Canary reports refuse source destinations,
existing files and symlinks. The observation capture has an explicit byte cap.

Final local validation under Python 3.15.2: 1,123 tests in 27.219 seconds; 1,081
passed, 39 existing capability skips, two failures and one error. All three
non-passing tests are existing `test_offline_dlp_socket_contract` cases: this
execution environment denies Unix socket creation with `PermissionError: [Errno
1] Operation not permitted`. The same three outcomes reproduced on an unchanged
checkout of the source base. No socket code, test skips or permissions were
changed. Hosted policy qualification remains required. Compilation and
`git diff --check` passed.

Two independent automated reviews found no remaining actionable issue in their
reviewed scopes. The separate scanner review passed 32 producer/provenance/ingestion
tests and accepted an independently constructed 100-PR schema-v1 receipt with the
existing consumer. The final workflow/pin review passed seven provenance tests.

Record the exact published head and hosted checks in the PR. The source-byte canary
rejects a declared revision whose executed files do not match. The new workflow
publishes only its invented-input receipt, with no model or remote write authority.

## Acceptance boundary and next receiving step

This increment supplies executable local proposals and synthetic qualification.
Actual remote App writer/protection/rollback evidence under #24 is still required.
F01/F02, model rights/runtime/security/held-out evaluation and the opt-in consumer
pilot retain their own gates. The registered historical NLI experiment is not an
admitted repair model. Receive this source under normal required checks, verify
the main producer's signed artifact and the synthetic canary at that exact
receiving revision, then continue the existing remote canary lane.
