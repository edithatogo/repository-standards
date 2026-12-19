# Dapane/MCHS receiving — 12 December 2026

Status: source corrections and local replay verified; fresh central and consumer
hosted qualification required. This does not close the estate rollout or permit
MCHS retirement by itself.

## Purpose and exact scope

[Dapane PR 141](https://github.com/edithatogo/dapane/pull/141) imports the
maintained MCHS provider. At receiving commit
`11457701a8d422659deadae8881d74ff819b147b`, the shared scanner reported 54
identifier matches in numerical reference data and one secret match in an
explicitly synthetic UUID fixture. These are reviewed individually in the
central policy rather than excluded by file type, path prefix or detector score.

The 54 Presidio records bind repository/profile, exact Git blob, path, entity,
line, Unicode offsets and value SHA-256. The integrator independently matched
every span to the published receiving bytes, its decimal CSV cell and the
unchanged donor Git blob. All 147 previous records remain unchanged. The sole
Gitleaks addition binds the original import commit, exact path/line and value
hash; all 161 previous central records remain unchanged. The existing Dapane
offline-policy lineage had 160 records and receives the same single identity
in `d71c7e8614a6e570b4970600a8a65307958d4d9b`.

See [the numerical review](../../../privacy/dapane-numeric-review.md) for column
meanings and [the scanner receiving note](../offline_ai_security_rollout_20261111/dapane-hosted-receiving-20261212.md)
for the immutable producer and consumer-policy boundary. The registry's bounded
size limit rises from 128 KiB to 256 KiB; the exact-boundary and one-byte-over
negative controls remain enforced. No finding rule or coverage requirement is
relaxed.

## Observed verification

- Ten focused review tests, 60 privacy tests and 43 secret-scanner tests passed
  using the real locked tooling, with no capability skips in those runs.
- Replaying the migration range at the recorded receiving commit returned zero
  blocking findings: one reviewed Gitleaks match and 54 reviewed Presidio spans.
- Presidio still reports 1,148 advisory findings and its existing six binary
  coverage gaps. It scanned 1,821 of 1,827 selected files; `coverage_complete`
  remains false. The six retained files are software distribution archives and
  synthetic Parquet fixtures, recorded by the receiving migration inventory.
- The combined central suite ran 2,290 tests: 2,235 passed, 52 capability skips,
  two failures and one error. The three unchanged socket cases all fail at
  `socket.socket(AF_UNIX)` with platform `EPERM`; a direct probe reproduced the
  limitation. No test was removed, skipped or weakened to obtain a pass.

The value-free [privacy receipt](evidence/dapane-mchs-local-20261212.json) and
[scanner receipt](../offline_ai_security_rollout_20261111/evidence/dapane-hosted-source-20261212.json)
record source hashes and the actual limits. Hosted central policy, fresh image
qualification and Dapane scans on the receiving heads remain acceptance gates.

## Receiving and rollback

The central source commit is followed by a child changing only the immutable
policy checkout reference. Dapane receives that qualified immutable workflow
and action pin, keeping the required check names. Verify each receiving head and
the eventual integrated main; local replay cannot substitute for those runs.
Rollback restores the prior consumer pins. Registry review records are exact
identities and do not authorize new source bytes or a different consumer.
