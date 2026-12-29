# models_lang D03 source-inventory checksum review — 29 December 2026

## Exact noncredential finding

The original models_lang [PR91 candidate](https://github.com/edithatogo/models_lang/pull/91)
is `9ee8170fe894ae5a2f21363f16d04560de5c098c`, tree
`62d5c5ec1d4728179a64920a8a5ca131cb190c19`, with sole parent
`35af8227bc62824fd2170e3965dbfaaa98e7fe7c`. Its unchanged public verification
receipt has Git blob `be3957fca31c9a183cb65275c0d7c7f24c02d301`, 39,480 bytes
and SHA-256 `d052111dd0fe8ee060dd39df418cedaab0d33e5b52ae8b75a16f43c4a543e697`.
The path is
`conductor/tracks/qualification-system_20261229/evidence/native-d03-52557266059/d03-native-52557266059-independent-verification.json`.
Gitleaks 8.30.1 reports one `generic-api-key` occurrence at line 884 of that
original commit. It is a `producer_source_files` content-integrity field.

The referenced public Python file is `training/decision_models/liquid_prompt_tokens.py`
at 35af. Independently retrieved original base64 bytes reproduce Git blob
`4999d9885aa8e75d9296b6bf21a2bd175622738f` and a length of 23,716 bytes.
SHA-256 of those exact bytes equals the receipt value. The registry stores
SHA-256 of that hexadecimal value's UTF-8 bytes:
`e57390c57985360cd3d4ae24ef121d144dbfd665aed78420a858fd69069f2a77`.
The value has no authentication role. Public visibility alone is not the basis
for this decision; the exact source preimage reproduces it. The
[machine-readable proof](models-lang-d03-source-review-20261229.json) retains
the immutable source, receipt, scanner and registry identities. It does not
include a raw private scanner report.

The original staged scan had no commit identity and remains ineligible for
admission. An actual scan of the immutable 35af..9ee range independently
confirmed the full original coordinate and matched-value fingerprint. The
initial hosted [privacy run 52565710186](https://github.com/edithatogo/models_lang/actions/runs/52565710186)
also failed, with original and test-merge occurrences. That failure is preserved;
the test merge is `fa83261f2f55e6268e5661ee0e6a5b988fafd849`.

## Narrow disposition and unchanged limits

One exact entry covers only the actual 9ee original commit, canonical path,
rule, line and value fingerprint. One separate whole-file copy binding anchors
that original receipt for the existing two-parent descendant-merge proof. This
requires unchanged regular-file mode, full Git blob, SHA-256, preimage and
complete ancestry. It covers neither a new ordinary commit nor a future
sole-parent receiving squash. Such a squash needs its own observed exact review
after it exists. No repository setting is changed to avoid that boundary.

All 447 prior finding records remain byte-preserved before the append. The
448-entry file is **311,175 bytes**, below the unchanged 311,296-byte cap.
The two originally pretty-printed merge-copy records are compacted by removing
only JSON whitespace; all 14 prior copy records retain their values and order.
The 15-entry copy file is **16,275 bytes**, below the unchanged 16,384-byte cap.
The 1 MiB source-preimage limit also remains unchanged. Canonical prefix hashes
in the tests prove conservation of every previous value, reason, evidence URL
and ordering, independently of formatting.

Scanner implementation, default detector rules, identity matching, resource
limits and the original model evidence are unchanged. No suffix/path exclusion,
inline ignore, consumer-controlled admission or missing-commit exception is
introduced. This disposition grants no model execution, task qualification,
release, data-use or deployment permission.

## Regression evidence and receiving gate

The new [eight-test module](../tests/test_secrets_models_lang_d03_source_review.py)
was written first. Four assertions failed against the unchanged registries:
the two missing production bindings and their original/merge scan effects.
The public-source derivation and all authored rejection controls already
passed. After the exact append and whitespace-only copy compaction, all eight
tests passed with the verified Gitleaks 8.30.1 binary on CPython 3.12.16.
This local interpreter is not the repository's required hosted Python 3.15.1.

Actual original-range counts change from **one detected / zero reviewed /
one blocking** to **one / one / zero**. A private authored two-parent Git fixture
uses the actual complete immutable source and parents: withholding the copy
binding leaves **two / one / one**, while the binding gives **two / two / zero**.
That fixture is explicitly not an observed GitHub receiving commit.

Authored native-scanner controls prove that changed commit, path, rule, line or
value still blocks; staged input blocks even when a copy binding exists; a
sole-parent squash blocks; altered complete bytes and incorrect source proof
fields block; and an additional unreviewed neighbouring value remains blocking.
Summaries withhold the matched values. Existing scanner, merge-proof and prior
sampled-review companion execution ran 67 tests: 64 passed and three optional
historical-source tests were skipped. Pinned Ruff 0.14.10 and the six-path
staged scanner check passed; the staged check found zero detections.

To reproduce the exact public-source checks, provide a complete local Git
checkout containing the actual 9ee source and 35af parent. No model or evaluator
is invoked:

```sh
PYTHONPATH=scripts:tests GITLEAKS_BINARY=/path/to/verified/gitleaks \
  MODELS_LANG_D03_REVIEW_SOURCE=/path/to/models_lang \
  .venv/bin/python -m unittest test_secrets_models_lang_d03_source_review -v
```

An absent source path explicitly skips the three original-source tests; a
requested but incomplete source or wrong binary fails. The pinned binary
SHA-256 is recorded in the test and proof. Native scanner execution here means
Gitleaks, not model inference.

This isolated author checkout contains 35 exact current-main files rather than
the full repository. Complete policy discovery under Python 3.15.1, independent
patch review, protected producer receiving, then an immutable consumer pin and
fresh hosted consumer scan remain required. Concurrent Repository Standards
main work is preserved by integrating only these six owned paths onto the
actual current base. A changed source or receiving identity needs fresh checks;
historical success is not evidence for new bytes.
