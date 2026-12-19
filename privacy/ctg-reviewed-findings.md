# CTG synthetic quality percentages — 5 December 2026

This review adds two exact `PHONE_NUMBER` dispositions to the existing
[reviewed nonidentifier registry](reviewed-privacy-findings.md). Both matches
are complete numeric quality-percentage fields in the saved synthetic CTG
prototype receipt. This is an engineering disposition under the existing
registry contract; recognizers, severity, profiles and gate requirements stay
unchanged.

## Exact source and numeric meaning

The immutable source is
[`tests/fixtures/ctg_reference/prototype_receipt.json` at rcagent commit
`df291053d7dfd3b2addd8fdcd7d995051b3e4531`](https://github.com/edithatogo/rcagent/blob/df291053d7dfd3b2addd8fdcd7d995051b3e4531/tests/fixtures/ctg_reference/prototype_receipt.json).
Its [reference-fixture documentation](https://github.com/edithatogo/rcagent/blob/df291053d7dfd3b2addd8fdcd7d995051b3e4531/tests/fixtures/ctg_reference/README.md)
records its synthetic provenance.

| Source identity | Value |
| --- | --- |
| Git blob | `382bc792744833a60a8c910208308ac2d136e175` |
| SHA-256 | `0edfaf267a399d0f678fb64edf99a09ad5f0e03a0acfa2ef88f7cc808df2824a` |
| Size | 21,706 bytes; 21,706 Unicode characters |
| Entity, line and profile | `PHONE_NUMBER`, line 1, `repository` |
| Matched-value SHA-256, both spans | `fe68480005a67259a7ed08516f3219acb71a7770ea4316c39f2dbaf1ffaa8dea` |

| JSON field | Unicode span, half-open | Verified numeric meaning |
| --- | --- | --- |
| `waveform.fhr.ambiguous_percent` | `[2322, 2330)` | Percentage of 4 ambiguous samples among 481 samples |
| `waveform.fhr.signal_loss_percent` | `[7727, 7735)` | Percentage of 4 ambiguous plus 0 missing samples among 481 samples |

Each span is the entire numeric token immediately after its named JSON field.
The file is ASCII, so these Unicode offsets also equal the byte offsets.
Inspection of the saved arrays found 477 observed, 4 ambiguous and 0 missing
samples. Both stored percentages equal the existing producer's formulas,
rounded to six decimal places; see the immutable
[signal-loss formula](https://github.com/edithatogo/rcagent/blob/df291053d7dfd3b2addd8fdcd7d995051b3e4531/adapters/ctg_evidence/__init__.py#L287)
and
[ambiguity formula](https://github.com/edithatogo/rcagent/blob/df291053d7dfd3b2addd8fdcd7d995051b3e4531/adapters/ctg_evidence/__init__.py#L288).
The matched text is numeric signal-quality output rather than an identifier.

## Receipt and owner boundary

The registry owns only the exact committed blob/path/span dispositions under
the repository profile. All 144 previous records remain unchanged. The 146
records occupy 128,621 bytes, within the unchanged 128 KiB cap. Staged and
sensitive scans, changed blobs or paths, and unreviewed neighboring matches
retain their normal blocking behavior. Registry identity is content-addressed,
so identical bytes at the same path have the same disposition in another
repository.

The CTG lane continues to own source binding, digitization, evidence-schema
compatibility and synthetic validation. These two dispositions neither qualify
clinical use nor approve a research-schema mapping, trial, clinical inference
or real-record processing. No source fixture was changed or copied into this
repository. The wider privacy rollout and offline-security runner acceptance
remain separate.

See the [qualification receipt](../conductor/tracks/privacy_secrets_rollout_20261110/ctg-numeric-review-2026-12-05.md)
for the preserved failing baseline, actual-recognizer controls, scanner suite
results, immutable receiving-range replay and remaining hosted/adoption gates.
