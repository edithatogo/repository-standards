# Receiving-main reviewed Go input recovery — 7 December 2026 (Australia/Brisbane)

Refs #180, #368, #369, #372, #373. The previously recorded #368 Go dependency hold was not respected by provider automerge. Receiving main `4bb0d01e413b74e9b60a61d2964e4ab5cbe81c9e` contains only the unqualified go.mod/go.sum update, not the corresponding rebuilt scanner, module closure, reviewed build manifest, or source catalogue. Do not refresh recorded hashes to fit unreviewed inputs.

The actual [#372 policy job](https://github.com/edithatogo/repository-standards/actions/runs/47658258876/job/146109645659) ran 2,031 tests, with one failure, two errors and 40 skips. All three failures originate from this inherited dependency drift: reviewed build inputs, source catalogue policy-input, and the dependency-review test masked by the earlier catalogue mismatch. The new Hermes tests are not the cause.

## Exact evidence-preserving restoration

Restore only the last reviewed Go input blobs from `80fc12c7286c1bac4a6ac588722908dfbd9783ca`:

| Path | Restored Git blob | SHA-256 independently recomputed from retrieved bytes |
|---|---|---|
| go.mod | 3141c82ae87b677fa1751c5ecd65a0145e47fa17 | 2a2e2776e3ff378cd9e28d639a6a8af49619463067acf9807aba2784257fae5e |
| go.sum | a56281d786f860598577b2b79bf555d861d3500f | 9f6e25ad1e377a73f5650e53673d89440d81dfd223a94ececcaa4864f60606d6 |

Both actual SHA-256 values exactly match the unchanged reviewed build.json and sources.json. Current unreviewed hashes are bb24baf6351271b879d9cd42340775f06fe3cd45e9541ab853e943d53c0ddce0 and cf093d7107e991b9b05a2eb47c9f71d9139fc1b1042e2094d9927e570dc05304. The old version v0.0.0-20250218142911-aa4b98e5adaa is the reviewed baseline, not an assertion that it is vulnerability-free. Retain the Dec 4 candidate v0.0.0-20261204235906-32bfc6760be1 in #368 history and the existing #180/#369 hold. Its independent full closure, scanner build, fixture and vulnerability checks, source catalogue and immutable image qualification remain required. No image rebuild, deployment, scanner suppression or release is authorised here.

Add one narrow repository-local Renovate rule for the reviewed scanner input directory: disable automerge and platform automerge for all update types, while retaining normal discovery and the inherited provider configuration. Do not change repository protection or estate-wide policy. Provider rule effectiveness remains to be observed.

Local isolated config test (Python 3.13.5): RED on original missing rule (0 != 1), GREEN 1/1 after the config change. Exact tested blobs 2c3e8a2dadd9f652d83c540b419aca217da5c356 and 5cb995044c65ac9630b5f87f823f77f1405302a7. This is a structural configuration test, not a native Renovate provider canary. Full pinned hosted policy gate is required before merge; afterwards rebase #372 and #373 serially and verify exact-head checks. No unrelated PR content changed.
