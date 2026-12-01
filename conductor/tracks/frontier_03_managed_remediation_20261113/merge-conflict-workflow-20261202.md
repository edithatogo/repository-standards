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

Initial local validation under Python 3.15.2: 1,123 tests in 27.219 seconds; 1,081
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

The first hosted full suites exposed a separate native-provider incompatibility:
`ubuntu-latest` selected Ubuntu 26.04.1, while the passing focused containment job
used the production `ubuntu-24.04` image. Ubuntu 26.04 defaults to uutils and
retains GNU tools with `gnu` prefixes ([official release notes](https://documentation.ubuntu.com/release-notes/26.04/summary-for-lts-users/#rust-coreutils)).
The failing descendant test correctly detected a surviving process/pipe after the
monitor's deadline. Released uutils 0.10.0 has a matching code path: its
[group-signal helper](https://github.com/uutils/coreutils/blob/28b6856d7b215bf844b4223589cb54ade84f5223/src/uucore/src/lib/features/process/unix.rs)
tries to ignore SIGKILL before sending it, and the
[timeout caller](https://github.com/uutils/coreutils/blob/28b6856d7b215bf844b4223589cb54ade84f5223/src/uu/timeout/src/platform/unix.rs)
ignores that error after signaling the direct child. The initial hosted log does
not identify the exact utility binary version, so this is a matching upstream
mechanism, not a claim of byte-identical runtime provenance.

The receiving correction explicitly selects and verifies GNU timeout and records
its version. It retains the actual descendant fixture, production 180-second
deadline/five-second kill interval and scaled test deadlines. It changes neither
shared policy runners nor skip rules. The hold is simplified to literal YAML
`false`, with identity-sensitive mutation checks, resolving the linter's static
expression annotation while preserving unconditional containment.

Corrected local suite: 1,128 tests in 27.709 seconds, 1,086 passed, 39 skips and
the same three pre-existing socket-capability failures. All 23 containment/provider
tests passed, and an independent rerun passed all 23. AST comparison confirmed
the original four native scenarios and cleanup method were unchanged. Shell
syntax and whitespace checks passed. Corrected full-log SHA-256:
`13cfa947c7c7218514b2aeb1779fd3823f8a865262362839c4dc2ea8f595846c`.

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
