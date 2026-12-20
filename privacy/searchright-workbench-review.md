# SearchRight public Workbench literature-field review

## Source and scope

The [original failing privacy job](https://github.com/edithatogo/searchright/actions/runs/50492063388/job/155796633679)
reported four blocking matches in SearchRight's retained public Workbench
archive at commit `59f0e30553207fb0a96263695fdef4695e8f7920`.
The four Git blobs are unchanged at the repaired consumer candidate
[`df23bc82`](https://github.com/edithatogo/searchright/commit/df23bc82035325b1676175f0607ade41986bcae6).
Only the exact eight-coordinate privacy identities below are proposed for
review. The archive's bytes and historical checksums remain intact.

The [later receiving job](https://github.com/edithatogo/searchright/actions/runs/50577458709/job/156062934893)
again reported these four blocking paths, entities and lines on the unchanged
archive. Its larger 673-file range scanned 670 text files, retained 31 advisories
and reported three SQLite binary coverage gaps. Gitleaks passed. That execution
still used the older consumer producer pin and Python 3.12.16; the complete
eight-coordinate proof below comes from the actual current native canary.

All paths in this table are relative to `benchmarks/workbench-public/`.
Offsets are zero-based Unicode character positions with an exclusive end.

| Path | Git blob | Native entity, line, offsets | Verified source role |
| --- | --- | --- | --- |
| `editions/independent/results/AW.json` | `be3c57407f041e0916e12215151b70e51da82e38` | `CREDIT_CARD`, 44, `[3774,3791)` | Complete `/3/identity` field containing two public publication identifiers |
| `editions/independent/review/cases.csv` | `abb39aa44c27a07849043dc949f65f89a54f96fd` | `CREDIT_CARD`, 24, `[27255,27272)` | CSV projection of the same bibliographic identity field |
| `editions/independent/review/cases.json` | `8c493a1aad80ac2085ec06dd8696bca175f50823` | `CREDIT_CARD`, 1157, `[76315,76332)` | JSON case projection of the same identity field and trial metadata |
| `editions/open-research/data/previous.json` | `366048b138803f33deba99059847f8e1e7bd6572` | `PHONE_NUMBER`, 3827, `[123677,123687)` | Numerical fragment wholly within `/73/raw/result`'s aggregate effect and confidence interval |

The first three matches each equal one entire `identity` field containing two
space-separated eight-digit PubMed identifiers. The associated trial metadata
identifies the original publications, independently checked against NLM's
records for [pembrolizumab plus chemotherapy in advanced endometrial
cancer](https://pubmed.ncbi.nlm.nih.gov/36972022/) and [dostarlimab in primary
advanced or recurrent endometrial cancer](https://pubmed.ncbi.nlm.nih.gov/36972026/).
Their shared matched-value digest is
`492cadabd8a89cfb723df2f7f1bf6f71275c76475190f7d6f03b02830b8b33cf`.

The fourth match lies entirely inside a numerical hazard-ratio and confidence-
interval expression in a literature result summary. The aggregate outcome is
independently present in the [original COURAGE trial abstract](https://pubmed.ncbi.nlm.nih.gov/17387127/).
The match contains numerical punctuation and digits, with digest
`461d1c2f8ad861fadc5941ac15092af3eb65252d1bdad1998d5887359d14081f`.
No individual contact or patient record is involved in these source fields.
The full blob binding retains their reviewed field context.

The complete four-identity inventory SHA-256 is
`72e53960738105ff13b9f023f072757a7ab096cea4118fa436876efb9d3e35a0`,
computed over sorted native identity tuples as UTF-8 compact JSON. Each entry
also binds `profile=repository`. No matched value is reproduced in this review,
test source, public scanner report or canary receipt.

## Native verification and retained controls

The unchanged installer and scanner from the initial producer base
`21c97b2d69c622dde35599423f75c673e9c6e96d`, retained at reconciled base
`700caf123209bfbdd0fe12458e6c0f9c14c92aee`, ran locally under CPython 3.15.1,
using the hash-locked source-built Presidio 2.2.366 compatibility wheel.
This is the current producer runtime. It does not retroactively qualify the
earlier `17e4415` producer's Python 3.15.2 execution; that consumer replay has
its own immutable runtime and receiving evidence. Local installation used
uv 0.13.15; the hosted workflow retains the producer's pinned uv 0.13.10.

Before adding the entries, both expected assertions failed: the registry
lacked the four identities and actual native candidate scanning still blocked
them. After adding only these records and a fail-closed capability regression,
all eleven new tests passed independently with no skips.
The canary observes the unchanged scanner's actual membership requests and
delegates each decision to the real trusted set. It emits fixed aggregate
evidence only after complete identity and result equality checks.

| Exact four-blob replay | Blocking | Reviewed | Advisory | Coverage |
| --- | ---: | ---: | ---: | --- |
| Received base registry | 4 | 0 | 2 | 4/4 files; no skips or omitted findings |
| Candidate registry | 0 | 4 | 2 | 4/4 files; no skips or omitted findings |
| Sensitive profile | 6 | 0 | 0 | 4/4 files; no skips or omitted findings |

Controls change each of the eight identity coordinates for each source span
and confirm 32 rejections. Exact staged bytes and modified committed blobs
remain blocking. Identical source bytes copied to four unreviewed paths remain
blocking while the original four reviews still apply. Adjacent synthetic
card and reserved fictional phone identifiers reach the real recognizers and
remain blocking, including a disposable same-blob control that reviews only
the original numerical span. Those disposable identities never enter the
published registry. Missing, duplicated, altered or incomplete canary results
emit no success receipt.

Independent review reproduced an initial canary defect: explicitly requesting
the source canary without Presidio skipped all six native methods and allowed a
successful suite result. The repaired requested canary now fails during class
setup if native Presidio is absent. Optional source-dependent tests skip only
when no source canary is requested; a regression simulates the missing native
capability and asserts an unsuccessful result with zero skips.

All 256 earlier records and their order are retained. The registry now has
260 records and 232,042 bytes within the unchanged 256 KiB limit. Scanner code,
recognizers, dependencies, severity, staged/sensitive behavior, schema, secret
reviews and coverage reporting are unchanged.

The dedicated [public-runner canary](../.github/workflows/searchright-workbench-privacy-qualification.yml)
fetches only immutable public Git source revisions into a bare repository,
checks all four source blobs and file SHA-256 values at both revisions, and
runs the native suite. It executes no consumer application code and uses only
read permissions. See the [Conductor record](../conductor/tracks/privacy_secrets_rollout_20261110/searchright-workbench-review-20261220.md)
for full policy/scanner validation and remaining receiving gates.

The complete local native privacy suite passed all 98 tests without skips.
The native secret suite ran 80 tests: 75 passed and five other pinned-source
canaries were explicitly unavailable. The Workbench native canary was exercised
in the privacy suite. Corrected six-path preflight passed after restoring the
official pinned Conductor checkout and current remote-tracking base.

The documented full policy run remains a failed qualification: 3,716 tests,
six failures, two errors and 67 capability/source-input skips. A bounded replay
retained the same tests, deadlines and isolation flags. After correcting the
local private copied interpreter's standard-library layout, five of the eight
failed cases passed. The three remaining Unix-socket cases raise `EPERM` at
socket creation, also reproduced from an immutable archive of unchanged main.
The original timeout, runtime startup failures and full result are preserved;
the replay does not turn that full run into a pass. Hosted full qualification
remains required before protected reception.

## Acceptance limits

The local canary covers these four blobs. It does not replace a full consumer
changed-range scan; advisories and binary or unsupported coverage findings in
that larger range remain visible. Hosted producer policy, privacy behavior,
shared-action canary and this exact-source canary must qualify the actual
published candidate before ordinary protected reception and consumer repinning.

The public archive contains historical teaching examples and answers. This
review grants no unseen-benchmark status, sealed-label access, scientific
acceptance or clinical conclusion. The export root describes public evidence
while one nested historical README retains private-bundle wording; those source
instructions and provenance records are preserved. The four reviewed numerical
roles do not authorize broader publication or disclosure. Estate rollout and
all unrelated consumer gates remain open.
