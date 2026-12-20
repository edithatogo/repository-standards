# Digital Equity historical nonsecret review — 20 December 2026

Status: proposed exact review; independent review, protected producer reception
and consumer adoption remain required. This document records source roles and
local qualification separately from hosted receiving acceptance.

The existing [privacy rollout track](../conductor/tracks/privacy_secrets_rollout_20261110/index.md)
owns this work; its [bounded continuation](../conductor/tracks/privacy_secrets_rollout_20261110/digitalequity-history-review-20261220.md)
records ownership and the remaining reception gates without editing the shared plan.

## Actual receiving failure

The [full-maintenance privacy job](https://github.com/edithatogo/digitalequity/actions/runs/50594617061/job/156115777117)
scanned receiving commit `d550f352435fca5fd7614a823660be37f7aa496b`
with producer `cde1264b18dcac210b2325ede9e5531349e01285`.
Its actual Gitleaks 8.30.1 result was 40 detections, four already reviewed
nonsecrets and 36 blocking `generic-api-key` findings. A fresh local replay
with the unchanged pinned wrapper and verified native binary reproduced those
same counts and all 36 historical identities.

The 36 occurrences originate in commits dated 15–16 December, before the
receiving merge. Full-history detection still matters even where current text
has moved or changed. This increment does not rewrite those commits, alter
archived receipts, change labels to evade detection, or replace a failed result.

## Exact source roles

The nine fingerprints below are SHA-256 of the privately processed native
matched value. They are not the matched values themselves.

- **Fingerprint `a819c9928a2e`, four occurrences:** source-file SHA-256 inventory.
  The retained 55,595-byte `src/care_access.rs` blob reproduces the checksum.

- **Fingerprint `43f08fd8bc54`, six occurrences:** earlier source-file SHA-256
  inventory. The retained 54,489-byte `src/care_access.rs` blob reproduces it.

- **Fingerprint `c26be40e27f9`, eight occurrences:** archived receipt checksum.
  The exact 4,413-byte `conductor/verification/track-02/p3-access.json`
  reproduces it.

- **Fingerprint `61635849ef3f`, ten occurrences:** sorted required-road-key set
  digest in a public report receipt. The original external key set is unavailable
  in this review environment.

- **Fingerprint `40ad6250f737`, two occurrences:** a distinct required-road-key
  set digest in the same receipt, with the same external-input limit.

- **Fingerprint `40f19a42aaaf`, two occurrences:** earlier historical occurrences
  of the already reviewed public MyHospitals OpenAPI payload checksum. The exact
  matched-value fingerprint agrees with the producer's existing source review.

- **Fingerprint `1e293a88d712`, two occurrences:** `care-access.csv` digest in a
  public demonstration output inventory. The original external CSV is unavailable.

- **Fingerprint `ddc423a8cc3c`, one occurrence:** ordinary prose fragment in the
  historical intervention-outcomes specification's discussion of access
  restrictions and confounding.

- **Fingerprint `0671afb1a597`, one occurrence:** ordinary prose fragment in the
  historical `GA_NHSD_LEGACY` access note about decommissioning and a restricted
  successor.

For source-file checks, native private matching was compared with the SHA-256
of immutable Git bytes, then the checksum text was hashed again for comparison
with the stored finding fingerprint. The later source version is Git blob
`b503b0f95ca9d8797c11055b8be079e39f06f309`, available at
[commit 4a8ad0c](https://github.com/edithatogo/digitalequity/blob/4a8ad0cbb89759b4746960a214b88716d78be190/src/care_access.rs).
The earlier version is blob
`8fcde4106ec3497682cc4dc1fe3c4bfea388fed7`, available at
[commit 64413f5](https://github.com/edithatogo/digitalequity/blob/64413f5570cf378685ca9627865793d77eb84e43/src/care_access.rs).
Some declared pre-publication build commits in the historical receipts are not
objects in the current clone. This review verifies the retained source bytes;
it does not reconstruct those build executions or assert missing historical
objects have been recovered.

The [preserved Track 02 receipt](https://github.com/edithatogo/digitalequity/blob/d550f352435fca5fd7614a823660be37f7aa496b/conductor/verification/track-02/p3-access.json)
is Git blob `cbb718231da9fd9f3fcf8c29462d54331e418db2`; its independently
recomputed checksum text yields finding fingerprint `c26be40e27f9` above.
All the affected JSON receipt blobs remain identical at the receiving head.

The [road projection implementation](https://github.com/edithatogo/digitalequity/blob/05b74ae459bf91e0913104fa2a4452b5f6bbde6b/src/runtime.rs)
creates `required_key_sha256` from JSON serialization of a sorted set of road
keys. The report records six 3,135-key projections. This proves the typed field
and producer role, not the unavailable original key sets or their prior runtime
results. The CSV field is likewise explicitly nested under the public
demonstration's portable output checksum inventory. Its review makes no claim
to reproduce the absent CSV. Classification of these 14 exact occurrences as
nonsecrets does not validate the scientific result or renew runtime acceptance.

The two prose matches are each 21 characters with no digits. Their surrounding
immutable documents describe research confounders or data-source access,
rather than authentication assignments. Raw matched text remains private.
The registry links every occurrence to its actual original public blob and line.

## Bounded change and retained controls

Append exactly 36 records in `privacy/reviewed-findings.json`, binding original
commit, path, rule, line and matched-value digest. There are no wildcard
entries, generated merge admissions or consumer override files. Only the
unchanged trusted matcher can apply these records.

All 311 previous parsed records, every field value and their order remain
identical. A whitespace-only, one-field-per-line JSON rendering fits 347
records into 244,898 bytes under the unchanged 245,760-byte bound. The canonical
SHA-256 of the first 311 records, using sorted keys and compact separators, is
`225a762bda9f2f2b2443080eec442a6d225a59c290ef964f0c7c11a50363b1d1`.
No scanner code, detector configuration, limit, binary pin, dependency lock or
existing review is changed.

The dedicated test module binds all 36 original identities, preserves the
previous registry prefix, reproduces source and receipt checksums from Git
bytes, and uses native Gitleaks on an isolated complete history at the receiving
commit. Each of the five identity coordinates and staged-scope admission is
tested against the privately held actual matches. The existing native scanner
suite supplies neighboring-unreviewed-secret, range, merge, malformed registry,
consumer override and private-report cleanup controls. An explicitly requested
source canary fails when its source or native Gitleaks capability is unavailable.

## Local verification of the proposal

On Python 3.15.1 with checksum-verified Gitleaks 8.30.1, the dedicated native
module passed all six methods without skips. It observed the unchanged baseline
as 40 detections, four reviewed and 36 blocking; the isolated candidate recorded
the same 40 detections, 40 reviewed and zero blocking. The original failed
baseline remains preserved.

The complete `test_secrets*.py` inventory ran 104 methods: 98 passed and six
optional external-source canaries were skipped. All six new Digital Equity
history methods executed. The skipped source canaries were Align, CTW's two
source ranges, the earlier Digital Equity four-match merge demonstration, OSF
and Rare Venomics routing. Their missing exact source contexts are not counted
as executed acceptance. Existing synthetic neighboring findings, immutable
coordinate mismatches, staged refusal, malformed-registry and override controls
passed.

The four separate coordinate proposals were tested with the unchanged native
Presidio implementation and a temporary review set outside the candidate.
The original fixture retained four blocking phone classifications and one
advisory card classification; the proposed exact records reclassified only
those four spans. Twenty-eight single-coordinate mutations still blocked
their target match. Changed blob, changed path and staged scopes retained four
blockers; the sensitive profile retained five. An added synthetic phone in a
changed blob retained five blockers. A separate calculation confirmed all four
numeric `tile_y` fields equal the centroids of their authored rectangular
polygons. The active shared privacy registry remains byte-identical to cde1264.

The documented full local policy command subsequently ran 3,731 methods on the
cde1264-based candidate: six failures, one error and 62 capability/source skips
in 485.762 seconds; exit 1. This is a failed local qualification. Three unchanged
Unix-socket cases fail because this executor refuses socket construction; four
unchanged process-fixture cases fail when an interpreter alias cannot locate
its standard library. Independent minimal controls reproduce both conditions. A
bounded replay of
those exact seven cases against an unchanged cde1264 checkout, with the same
interpreter and environment, reproduces the same six failures and one error
without skips. The existing [PR 630](https://github.com/edithatogo/repository-standards/pull/630)
owns the interpreter-fixture repair. No test, assertion or dependency was
changed to conceal these outcomes. The full log SHA-256 is
`e527750edb2bbede64e95fad57360cfe6f26f6ff470930c74f20378877621ed7`.

After that run, source-preserving reconciliation onto received main
`08d471098131c563ad18b26861b36dafb1e6b04a` incorporated nine disjoint skill-update
files. All four existing candidate files were byte-preserved at reconciliation.
The new test module was then formatted and its independent standard-library
imports sorted; a normalized AST comparison proves its behavior unchanged.
The existing qualification workflow was extended with a separate immutable
d550 receiving-history checkout and an explicitly requested new source canary.
It preserves the older 742b source and original module steps, the verified
Gitleaks installation, read-only permissions and public Ubuntu runner.
Three existing action-version comments received required whitespace only.

The original 742b source and merge-copy workflow command passed all 18 tests
without skips against the proposed registry. The review's initial unprovisioned
preflight failed solely because the official Conductor submodule was absent;
its failure is preserved. Normal dependency provisioning fetched the official
Conductor repository at declared gitlink
`7a5c560a4fdf5297be58594cc37527eb12790272`. Final changed-path preflight then passed.
The combined final native and workflow selection passed all 41 methods without
skips on the reconciled and formatted source. Native actionlint 1.17.1, strict
yamllint 1.37.1, Markdown checks and Ruff checks/formatting also passed.

These are local source and proposal tests, with a retained failed broad run.
They do not replace current hosted producer checks, a consumer pin adoption or
a new receiving full privacy scan. The earlier broad result is not transferred
to the reconciled and formatted final candidate as a pass.

## Separate privacy finding and receiving holds

The same hosted job also found four blocking Presidio `PHONE_NUMBER` spans
within numeric `tile_y` fields in the authored synthetic connectivity fixture.
The exact Python 3.15.1 / Presidio 2.2.366 / phonenumbers 9.0.43 replay reproduces
lines 6, 19, 32 and 45 of blob
`df5aa86af5823ddf31f7e21710a24f26ceabd353`. The fixture README, typed native SQL
and validation establish their synthetic geometric-coordinate role.

Those four proposed whole-blob/path/entity/line/span/digest/profile reviews are
kept outside this candidate. [PR 624](https://github.com/edithatogo/repository-standards/pull/624)
currently owns the shared privacy registry. Its writer or a later reconciled
candidate must integrate them without overwriting its four Workbench additions.
A successful Gitleaks proposal test is not a passing combined privacy job.

The full Presidio scan also retained 179 advisory findings and eight explicit
coverage gaps: a symlink, a submodule, one Parquet file, one ZIP, two spreadsheets
and two Git bundles. Its `coverage_complete` value was false. Exact finding
reviews do not remove those gaps or constitute a complete privacy assessment.

Independent review, the full applicable producer policy suite, current hosted
producer checks, normal protected reception, an explicit new consumer pin and
the actual receiving full scan remain required. Preserve the failed hosted job.
Manual scans do not satisfy natural-schedule evidence. This change neither
enables the Conductor controller nor resets its attempt state, and it confers
no scientific, clinical, source-rights or publication acceptance.
