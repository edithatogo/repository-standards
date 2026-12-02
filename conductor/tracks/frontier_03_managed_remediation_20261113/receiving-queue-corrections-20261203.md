# Receiving queue corrections — 3 December 2026

Owner lane: F03, [#192](https://github.com/edithatogo/repository-standards/issues/192).
Source base: `5eb47ec40e930d6e8d63d8523e44ccce5dfdfeba`.
The external-check canary uses separately owned files in the same increment;
consumer repositories continue to use their qualified P8 caller revision.

## Observed failures and changes

The first receiving sweep after [#272](https://github.com/edithatogo/repository-standards/pull/272)
prepared four proposals in four repositories. Its actual
[run](https://github.com/edithatogo/repository-standards/actions/runs/46933484392)
exposed two independent issues:

- A changed base followed by preparation-capacity exhaustion was correctly
  deferred in the queue, but the summary used the original observation. The
  controller now returns the fresh snapshot, operation key and pass history;
  the unexecuted attempt remains uncharged.
- The receiving queue occupied 2,044,199 of 2,097,152 bytes. It contained 2,716
  rows across two policy generations, including eight charged records. After
  complete discovery the provider now removes only obsolete metadata with no
  attempt, fingerprint or prepared result. Charged history remains in the
  current queue, including closed PRs and superseded identities.

An independent review rejected an earlier active-only retention draft: returning
to an old head pair, rolling back policy or reopening a PR could reset attempts
because the controller does not reload historical Git parents. The receiving
correction retains full existing-schema records for all charged work. Previous
queue commits remain immutable parents as audit evidence, while the current
queue remains the operative attempt ledger. No item or byte limit is raised.

## Local evidence

The initial seven regression cases produced two failures and four errors before
the correction; one existing preservation case passed. That RED log has SHA-256
`21e13587cef4748895c74b2cd3274211cedb1aa78e25c71c0c1751cdd4f5ec2a`.
The corrected controller/provider suite passes 66 tests in 0.303 seconds under
the qualified Python 3.15.2 environment. Its log has SHA-256
`a0c830452885d21018d8b4a556297d88b6cc4da2ce6dd2276843c35aa8bad940`.

Regressions cover changed heads and bases, superseded-pass history, zero charged
attempts on capacity deferral, preservation of current hard holds, repeated
policy generations, head/policy rollbacks, close/reopen, discovery failure with
no queue publication and non-forced parent-preserving updates. A valid queue of
4,000 charged records exceeds the unchanged 2-MiB limit and refuses every remote
write while preserving the observed head and input state.

Independent review reran all 66 tests and the original returning-revision,
policy-rollback and close/reopen counterexamples. It also confirmed that two
spent transient attempts remain exhausted after an intervening revision. No
remaining source finding was reported. The review receipt has SHA-256
`4492ec3a7af9d5be85481509798c43c4449cbffa5d4e5756b715bf71d8cb1db6`.

Combined-source local qualification, including the separately owned external
checker, ran 1,459 tests in 46.095 seconds: 1,417 passed, 39 capability skips and
the same two failures plus one error in the unchanged AF_UNIX tests. The host
denies Unix socket creation; the baseline comparison is retained. The complete
log has SHA-256
`789528976a29d7a4b7d6a4b6d52ed966a51cfb62f4bcd9b3c917fddfed7901f1`.
Exact hosted evidence belongs in the receiving PR. Unit results do not establish
a new live sweep or queue write.
No PR writer, model executor, general consumer-suite acceptance or release
authority is added. F01/F02 and F03 apply mode retain their separate gates.
