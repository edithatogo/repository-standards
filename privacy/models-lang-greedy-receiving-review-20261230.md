# models_lang original greedy receiving review — 30 December 2026

## Exact receiving scope

The original greedy run [52737469376](https://github.com/edithatogo/models_lang/actions/runs/52737469376)
remains failed: six completed, one failed and 57 unattempted arm slots. Its
required cleanup resource observation was unavailable. A later successful
process exit does not repair that failure.

The independently reviewed receiving source is
[`bfa080443d75666719fc586b7cc2e08e61aedd5d`](https://github.com/edithatogo/models_lang/commit/bfa080443d75666719fc586b7cc2e08e61aedd5d),
parent `8284121a5d3799e1cb4a7e7744a7d2eb3fa71fe2`, tree
`a097cca7a892f37b42c4733380a16650464b7d50`. Its three original compact JSON
receipts match the original exports and new receiving ZIP in full. Neither
original formatting nor native outcomes were changed.

The unchanged detector reports 14 occurrences: seven in `dflash2-receipt.json`,
one in `dspark-receipt.json`, and six in `native-summary.json`. They form eight
distinct commit/path/rule/line/value-fingerprint identities. The
[independent supplied-input review](models-lang-greedy-secret-classification.md)
and its [machine-readable proof](models-lang-greedy-secret-classification.json)
reproduce all four checksum values from the retained eleven-field tokenizer
manifest and six original output-token arrays. These public integrity values
have no authentication role. Prior reviews at other coordinates do not admit
these new files.

The candidate adds only those eight exact identities and eight explicit
complete-file copy bindings. The latter use the existing two-parent merge
proof, which verifies full regular-file bytes, source ancestry, Git blob,
SHA-256, line and private matched value. They support the ordinary PR test
merge and receiving merge without inventing a future merge commit. A squash,
unrelated ordinary commit, changed file or staged copy still needs its own
review; none gains an implicit exception.

## Measured capacity change

The existing central registries cannot fit the new records. This candidate
changes only their two finite byte bounds; the parser still reads at most the
bound plus one overflow byte and rejects oversized input.

| Registry | Previous records / bytes | Current records / bytes | Previous bound | Current bound | Remaining bytes |
|---|---:|---:|---:|---:|---:|
| Exact findings | 452 / 311,284 | 460 / 317,955 | 304 KiB | 320 KiB | 9,725 |
| Complete-file copies | 15 / 16,275 | 23 / 25,012 | 16 KiB | 32 KiB | 7,756 |

Every preceding record and its order are preserved. The complete raw prefix
before each array's closing bracket is also unchanged. Independent canonical
prefix hashes verify all 452 prior findings and all 15 prior copy bindings.
The [receiving review receipt](models-lang-greedy-receiving-review-20261230.json)
records the exact before/after hashes and sizes.

The complete source-file bound remains 1 MiB. Detector rules, the report bound,
timeouts, exact identity checks, duplicate-key rejection, ancestor and file-mode
checks, consumer isolation and staged refusal are unchanged. The existing
historical D03 receiving review retains its original observation that its own
earlier candidate did not change these limits.

## Explicit current control identities

The GL-KVM source review from 29 December retains its original bytes and its
historical `unchanged_controls` observation. Its SHA-256 remains
`26f640ba560541c807309890c484c1df1887e039a2e187508deef706dac08ded`.
Independent review identified that its current-state regression still compared
the scanner and copy registry against that historical observation after this
reviewed extension changed their bytes.

The new receiving receipt therefore records an explicit transition for exactly
`scripts/secrets_scan.py` and `privacy/reviewed-merge-copies.json`. The regression
pins the historical receipt, checks both prior identities against that receipt,
checks both current identities against the actual files, and continues checking
every other control directly. The bounded-capacity, exact-identity, complete-file
and preserved-prefix regressions still constrain the change. A missing transition
fails; the historical review is neither rewritten nor treated as a current review
of these changed files.

## Verification and remaining gates

Tests were written before adding the new entries. The two capacity assertions
failed against the previous limits and passed with the bounded extension.
Three exact-registry/source/merge assertions then failed with the unchanged
registries, while supplied original-byte checksum verification passed.

The source replay uses the actual public Git objects and verified Gitleaks
binary. It checks all three complete receipt files, the original receiving
container, four supplied-input checksum derivations and the retained failed
native outcome. Withholding the eight exact reviews leaves 14 blockers;
withholding their complete-file copy bindings leaves the 14 merge occurrences
blocked. Every applicable scope must be independently reviewed and qualified
before central receiving and the explicit consumer action repin.

```sh
GITLEAKS_BINARY=/path/to/verified/gitleaks \
MODELS_LANG_GREEDY_RECEIVING_SOURCE=/path/to/models_lang \
PYTHONPATH=scripts:tests .venv/bin/python -m unittest \
  test_secrets_models_lang_greedy_receiving -v
```

The local source path must contain the pinned commit and complete history.
The test does not download data or execute models. Its two-parent merge is a
temporary scanner fixture, not an asserted GitHub execution or approval.

Whole-history scanning still has separately unresolved historical occurrences.
This review does not admit them, change model qualification or authorize
deployment. The fixed Dapane image workflow exercises a separate immutable
producer; its retained failed advisory disposition requires its own image
qualification work and is not represented as passing here.
