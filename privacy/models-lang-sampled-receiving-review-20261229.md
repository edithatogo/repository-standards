# models_lang sampled receipt and receiving-squash review

Date: 29 December 2026. Coordinating issue:
[Repository Standards #780](https://github.com/edithatogo/repository-standards/issues/780).
This is a bounded increment of the existing
[privacy rollout track](../conductor/tracks/privacy_secrets_rollout_20261110/index.md).
The root integrator owns publication and receiving. Independent candidate
review, complete hosted validation and consumer adoption remain pending.

## Actual findings and source provenance

The historical [models_lang PR #87 privacy failure](https://github.com/edithatogo/models_lang/actions/runs/52522056460/job/162493692220)
reported 140 blocking detections across its scanned range. That summary alone
did not identify their private matched bytes. It remains a failed historical
job. The current [received-main privacy job](https://github.com/edithatogo/models_lang/actions/runs/52535228163/job/162542201638)
also remains failed. Neither job is rewritten as successful by this review.

Independent private replay with the unchanged central scanner and verified
Gitleaks **8.30.1** observed the following exact ranges:

| Range | Detected | Unique complete identities | Reviewed before this append | Blocking before this append |
| --- | ---: | ---: | ---: | ---: |
| `8d3661f98bd821644538a2691ce97b222ee51e01..25ebac672b4c5d819e8a4b0453def8e7834f47c7` | 70 | 1 | 0 | 70 |
| `13bf4bf3c01f5048d6af091e31e5ce62c699196a..c4225a078815e13e730fc2e433786dc5a529d874` | 70 | 1 | 0 | 70 |

These are two separately observed occurrences, not a classification of every
finding in the earlier 140-detection job by analogy. The original and actual
receiving squash each have one parent. Both contain the same regular file:

`conductor/tracks/qualification-system_20261229/evidence/native-sampled-20261229/run-52515117129/receipt.json`

Its complete Git blob is `fba51b872250d6e944d374e54749797fb69f6b7c`, size
**235,222 bytes**, SHA-256
`6986af38ddba2281c8cac8f2b84d3f415000fe8157b5bc2e08421691d911ffa0`.
All detections use `generic-api-key` on line 1. The matched-value fingerprint
is `bbdc3022fb0b3d735ef4172d45c0f0c1932be32df30b5f30b1570da64a84e1bc`.
Only this fingerprint is recorded; matched values and raw scanner reports are
not copied into the registry, review or regression fixture.

## Independent derivation from supplied inputs

The retained original archive from native run
[52515117129](https://github.com/edithatogo/models_lang/actions/runs/52515117129)
has SHA-256
`31679ca0ce6cc467df8a8381fe17773af7a620f114812c12743ab9d5459a6396`.
Its `receipt.json` is byte-identical to both committed receipts. The archive
was supplied locally; the run's artifact-list endpoint currently returns no
artifacts. This review does not claim the archive is still downloadable there.

The archive's `metadata-target.json` is **2,827 bytes**, SHA-256
`af8825a2686e52b4b4be61b0ee57ebbd186eaa5934a9ca1b67db82f908dd0256`.
Its `/tokenizer_witness/fields` contains eleven supplied field-manifest rows.
Sorting JSON object keys, retaining list order, using compact separators and
UTF-8 encoding produces **1,420 bytes**. SHA-256 of those supplied bytes equals
the metadata's existing tokenizer checksum. Hashing that checksum's UTF-8
text reproduces the exact matched-value fingerprint above.

All 70 receipt fields at
`/verifier_witnesses/{0..69}/saved_transaction_witness/tokenizer_sha256`
equal that recomputed checksum. The supplied manifest also equals the complete
field manifest in the earlier immutable
[public metadata record](https://github.com/edithatogo/models_lang/blob/8ffde4a5804272590d04ef2583d061f25ed71a6a/conductor/tracks/qualification-system_20261229/evidence/native-load-20261229/run-52465040043/metadata-target.json).
The earlier 2,252-byte file and the sampled archive's larger metadata wrapper
have distinct file digests; only their exact field manifests are asserted equal.

The [native source at the recorded revision](https://github.com/edithatogo/models_lang/blob/a519efb1c4577c150fe97a4e292cdf81faae2f89/training/decision_models/paired_decoder_llama_adapter.py)
defines this tokenizer content-integrity calculation. Its complete source-file
SHA-256 is `d4c0ac7a057499082397e163dce7d93ebf79e3fa0f7f9d1650cf5f03d9a5b76a`.
These fields bind supplied metadata and have no authentication role. No model
execution, tokenizer reconstruction or credential testing is part of review.

The native run remains **failed**, with the original resource-observation
failure and `admission: none`. Privacy classification does not establish
sampled-decoding fidelity, functional completion or a performance benefit.

## Minimal registry scope

The source review appends two exact identities: one for original
`25ebac672b4c5d819e8a4b0453def8e7834f47c7`, one for the observed squash
`c4225a078815e13e730fc2e433786dc5a529d874`. The latter cannot inherit the
original's exact identity because its commit and ancestry differ.

One separate existing-contract copy binding anchors the complete received
file at `c4225a0`. It requires the same regular-file mode, complete blob,
SHA-256, exact match coordinates and actual preimage in a descendant
two-parent merge, with complete provenance. A temporary actual Git merge
constructed only for scanner testing produces 140 detections: 70 at the
received anchor and 70 at that merge. With the binding withheld, the merge's
70 detections remain blocking; with it, all 140 are reviewed.

The binding covers a receiving PR scan only when it actually reobserves this
unchanged file in a descendant merge. The two observed sole-parent ranges need
only their exact entries. The binding covers neither the historical PR #87 test merge nor any
new sole-parent squash. Such distinct ordinary identities require separate
actual observation and review. No generic checksum, field, path or rule is
exempted. Existing staged and unreviewed-neighbor rejection remains intact.

All earlier registry objects and their existing textual prefix are preserved.
Canonical-prefix digests use compact sorted-key UTF-8 JSON with non-ASCII
characters retained:

| Registry | Preserved entries | Prefix SHA-256 | Candidate entries / bytes | Unchanged cap / headroom |
| --- | ---: | --- | --- | --- |
| findings | 445 | `7e871fb5693474c13e891d908e30d62572867bd182f56fb315e7ae540cb25267` | 447 / 310,473 | 311,296 / 823 bytes |
| merge copies | 13 | `358b9afc47d29994806b6f17e18e66ec07f17cf327637f6b96ef93963092d3e2` | 14 / 15,720 | 16,384 / 664 bytes |

## Verification and receiving

The new [focused regression](../tests/test_secrets_models_lang_sampled_review.py)
was written before the append. Its two registry assertions failed on the
unmodified baseline and passed after the exact entries were added. The first
combined run also caught an ASCII-versus-UTF-8 mismatch in the test's expected
prefix fingerprint; recomputation from the untouched baseline fixed that test
constant. No earlier registry object changed.

On Python **3.12.16**, all **seven focused tests passed without skips** in
**10.860 seconds**, using binary SHA-256
`88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509`.
The original and received ranges each change from 70 detected / zero reviewed /
70 blocking to 70 detected / 70 reviewed / zero blocking. Actual Gitleaks
fixtures additionally preserve blocking on every changed identity coordinate,
staged content, an identical ordinary copy and an unreviewed neighboring value.
The existing whole-file merge tests cover altered complete bytes, mode,
preimage, source anchor and ancestry; this increment does not change their logic.
Ruff **0.14.10** and `git diff --check` pass.

The existing secret-scanner, whole-file copy and prior models_lang review
modules discovered **81 tests** in **28.725 seconds**: 67 passed and 14
explicit optional historical-source tests skipped because their separate
inputs were not requested. The seven new tests above did receive their exact
source/archive inputs and did not skip. This focused compatibility check is
not full repository discovery.

The machine-readable [review record](models-lang-sampled-receiving-review-20261229.json)
retains exact identities, derivation, counts and remaining gates. Local tests
use the available interpreter and do not substitute for required Python
**3.15.1** hosted validation. `.github/workflows/privacy-guard-tests.yml` discovers
the new `test_secrets_` module with installed Gitleaks; exact original-source
tests explicitly skip unless their three supplied source/archive inputs are
present. Full policy discovery and applicable security/source checks remain
required. No scanner implementation, configuration, cap or consumer receipt
was edited.

After independent review and protected producer receiving, the consumer must
adopt that exact immutable shared-action revision and complete a fresh privacy
check on its actual candidate and received source. Existing failed jobs remain
historical evidence. Issue #780 cannot be closed solely on this source append.
