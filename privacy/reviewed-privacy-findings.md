# Reviewed privacy nonidentifiers

`reviewed-privacy-findings.json` is a trusted, size-bounded registry carried by
the pinned scanner. Each reviewed span binds the exact Git blob, canonical path,
entity, line, Unicode character offsets, matched-value SHA-256 and repository
profile. The accompanying reason and immutable evidence links explain why that
specific span is not an identifier. The scanner reads the registry afresh and
rejects malformed or duplicate complete identities. Target files, environment
variables and inline text cannot supply reviews.

Reviews apply only to blocking matches in committed blobs under the repository
profile. They do not apply to staged content or the sensitive profile. Changed
blobs and other spans still receive normal detection and severity. The public
report counts reviewed nonidentifiers separately without emitting matched text;
unsupported files and advisory findings remain visible.

The identity is content-addressed and is not bound to a repository name. The
same bytes at the same path in another repository can receive the same review.
Only intrinsically nonidentifying spans should be entered; a value whose privacy
depends on surrounding records or repository context must remain blocking.

## Voiage synthetic fixtures — 16 November 2026

Eighteen spans are reviewed: 15 are decimal outputs in a deterministic synthetic
health example, two are aggregate numbers in a normative result fixture, and one
is a fictional process-table literal in a resource-sampling test. Each entry
links its immutable source and supporting generator or fixture documentation.
These entries do not review any other data or establish scientific acceptance of
the paper. A local full scan also reported binary and submodule coverage gaps;
reviewing these spans does not close those gaps.

## Innovate vendored matrix fixture — 17 November 2026

Three credit-card-pattern matches cross the minus sign between the real and
imaginary parts of complex coefficients in a sparse matrix test fixture. The
matched characters are fragments of two coefficients, not a standalone payment
identifier. The fixture's Git blob is
`10db683d632277443e5ed5a2730e3aeb5bee85c2`; its SHA-256 is
`da741086a459c084c4b79da1079d6d0b2322a30afd9a72e9e959dc8c4bc291f7`.
The bytes match the [upstream faer fixture](https://codeberg.org/sarah-quinones/faer/raw/commit/0539947ffb757a739d7e703a7d2fa0c792a909c1/faer/test_data/sparse_cholesky/medium-1.txt),
and the pinned Innovate copy's sparse Cholesky test parses it as complex matrix
data. The registry binds each review to the exact blob, path, entity, line,
offsets and matched-value digest. No other values or files are reviewed here.

Changes require exact-source provenance review, neighboring unreviewed-match
tests with the real recognizer, the shared scanner and policy suites, and current
hosted qualification before a consumer adopts a new action pin.

## Limma numeric fixtures — 23 November 2026

The registry adds 123 exact phone-pattern spans in nine paths (seven distinct
Git blobs) at Limma commit `c6a757779c0f5d9869bf71a55df0c64cc69ac7b5`.
All source blobs match the audited upstream revision
`ba41fb6bbf6e3f2524bd44f5be017c827d5c4aaa`. Independent review verified each
blob, line, Unicode offset, matched-value digest, CSV field and pinned generator:
121 matches are fractional digits strictly inside numeric log-intensity fields;
two are whole noninteger numeric covariate fields from a seeded R generator.
None cross fields or match a row label or header. Every entry links the exact
source and the applicable generator. This is a review of those numeric spans;
it neither certifies the dataset as anonymous nor establishes historical
regeneration or scientific acceptance.

The complete original scan reported 123 blocking matches and 61,671 advisories.
Its public report omitted 52,001 finding groups after its reporting cap; the
review therefore used a complete, reconciled inventory from the unchanged
scanner and immutable blobs. All 123 blocking identities were checked, including
the 93 matches absent from the capped report. Advisory findings and the skipped
Conductor submodule remain visible and are outside this exact-span review.

The registry is now bounded to 128 KiB and formatted as one compact JSON object
per finding line. The 144 entries retain all 21 prior records unchanged. Tests
accept valid JSON at the exact byte bound and reject one additional byte. The
larger capacity does not alter recognizers, severity, identity matching, profile
or staged-scan behavior. Future additions must remain within the fixed bound
or undergo a separate reviewed capacity change.

See the [qualification record](../conductor/tracks/privacy_secrets_rollout_20261110/limma-numeric-review-2026-11-23.md)
for provenance, commands, evidence hashes and the remaining hosted/receiving gates.


## UniMelb institutional ABN — 6 December 2026

A single reviewed AU_TFN span in the public Typst source document is a
fragment of a publicly registered institutional ABN, not a personal TFN.
The [immutable source](https://github.com/edithatogo/unimelb-thesis-template-typst/blob/5bad406d03a098e1002aee7cbe776a47158fb77e/docs/source-material/thesis-with-publication.md#L443)
was independently matched against the [TEQSA provider record](https://www.teqsa.gov.au/provider/university-melbourne)
and [Australian Business Register](https://abr.business.gov.au/AbnHistory/View?id=84002705224).
The exact Git blob, canonical path, line, Unicode offsets, span digest and
repository profile are recorded in the trusted registry. The original
source is preserved. No generic ABN or TFN exception is introduced.

The [native recognizer test-first run](https://github.com/edithatogo/repository-standards/actions/runs/47639049706/job/146048949376)
used the locked Presidio runtime: 51 methods, 50 passed, one expected
missing-registry assertion, no skips. It confirmed the exact recognized
fragment and that the real registry does not apply to changed bytes,
a neighboring synthetic TFN remains blocking, and the sensitive profile
still blocks both. The fixture is disposable and does not claim to be the
actual source blob. The exact source span was separately acquired from
the immutable GitHub file and matched to the two public registers.

See [#6](https://github.com/edithatogo/repository-standards/issues/6#issuecomment-7455956446)
and [PR #353](https://github.com/edithatogo/repository-standards/pull/353).
Current-head policy, privacy behavior and independent review are required.
After protected integration, separately repin the Typst caller and inspect
its actual receiving CI, including skip/coverage evidence. No blanket
suppression, change in recognition thresholds or historical source edit.

## Dapane MCHS numerical import — 12 December 2026

Fifty-four exact phone-pattern spans in ten CSV paths (eight distinct Git
blobs) are reviewed as decimal numerical cells. The immutable Dapane import
matches the donor bytes. Review checked each column and field boundary:
DRG/AN-SNAP parameters, aggregate counts and ratios, mean length of stay,
and a synthetic NWAU expected output. No contact column, row label, header,
cross-field match or different file is admitted. The existing whole-blob
and exact-span identity binds this reviewed column context; changing a
column name or any other file byte revokes the admission.

The [bounded review](dapane-numeric-review.md) records the ten file hashes,
source revisions, counts, negative controls and receiving limits without
publishing matched values. The previous 147 records are unchanged; the
registry contains 201 records and is bounded to 256 KiB. A boundary test
accepts valid JSON at exactly that size and rejects one additional byte.
Only registry capacity and these exact records change. Recognizers,
severity, sensitive/staged behavior and coverage reporting remain intact.

## rcagent synthetic blood-gas OCR layout — 13 December 2026

Nineteen exact `AU_TFN` spans cross the numeric `left`, `top`, and `width`
columns in 12 retained Tesseract TSVs. Each is a tab-separated fragment of
image-layout metadata, with no overlap into OCR text. The immutable synthetic
source, exact offsets, complete-blob identities, and value digests are recorded
in the [bounded review](rcagent-blood-gas-review.md). Raw evidence remains intact.

The prior 201 records and the existing 256 KiB bound are unchanged; the registry
now contains 220 records. Real-recognizer tests keep neighboring text matches,
changed identities, staged input, and the sensitive profile blocking. This adds
no generic numeric or TSV exemption. Producer hosted checks and the consumer's
actual receiving scan remain required; advisory findings and binary coverage
gaps are retained.
