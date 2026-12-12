# Dapane MCHS exact numerical privacy review

## Source identity and reviewed meaning

This review covers the 54 blocking `PHONE_NUMBER` matches introduced in the
MCHS provider import, across ten CSV paths and eight distinct Git blobs.
The receiving import is [Dapane `2e0f12b`](https://github.com/edithatogo/dapane/commit/2e0f12baff6dbac73ac4bb53b84fb68fdaadb47c);
each complete CSV is byte-identical to its corresponding path in
[MCHS `269d644`](https://github.com/edithatogo/mchs/commit/269d6441bcf45d516cf7c76e12066ce068f6900f).
The later receiving head `11457701a8d422659deadae8881d74ff819b147b` preserves these blobs.

For every match, review independently recomputed the Git blob identifier and
SHA-256 from immutable bytes, replayed the locked Presidio phone recognizer,
and reconciled the complete 54-identity inventory against the earlier
value-free report. CSV parsing established that each span stays wholly inside
one decimal numeric cell with the column meaning shown below. The review
includes the matches omitted by the hosted report cap. No row labels, contact
columns, headers, cross-field spans or source-table values are published here.

All paths below are relative to `providers/mchs/`.

| CSV path | Matches | Reviewed numeric columns | Complete-file SHA-256 |
| --- | ---: | --- | --- |
| `excel_calculator/data/2025/weights.csv` | 3 | `14`, `Age Group - 45-50`, `Inlier` | `95302d8b4eac01873159132c27ebba3efd891ac7a9a0fcf4ba04938f3294f1ac` |
| `excel_calculator/data/weights.csv` | 3 | `14`, `Age Group - 45-50`, `Inlier` | `95302d8b4eac01873159132c27ebba3efd891ac7a9a0fcf4ba04938f3294f1ac` |
| `tests/data/2019/nep19_aa_price_weights.csv` | 1 | `drg_pw_inlier` | `6401f0b8c83bb8345dbcfb5a941515963a6a5b7b9c4085624178afe5fcd8a7b3` |
| `tests/data/2026/drg12_masterlist.csv` | 15 | `MD_count`, `SD_count`, `count` | `370d646c07dd72375c7c556c4f2054a49bc0b5f52b8e086b69dd78680a67a332` |
| `tests/data/2026/nep26_aa_price_weights.csv` | 2 | `drg_pw_inlier` | `9c42363367b41f04e7fa5ffe69ee1d988f72429773025d2c14c8cbcaf997b05a` |
| `tests/data/2026/nep26_sa_snap_price_weights.csv` | 1 | `ansnap_pw_inlier` | `bcc733b3fa5295e0155542c8e3d48b5be56c92a665295ce0d985fa5093a6e565` |
| `tests/data/drg11_masterlist.csv` | 26 | `MD_count`, `SD_count`, `SD_ratio`, `count`, `mean_los_ex_SD` | `e4352b40adb27f5180625aa139d075a112e50c674909c6d4cf1f2a19cec39eb3` |
| `tests/data/nep25_aa_price_weights.csv` | 1 | `drg_pw_inlier` | `6401f0b8c83bb8345dbcfb5a941515963a6a5b7b9c4085624178afe5fcd8a7b3` |
| `tests/data/nep25_sa_snap_price_weights.csv` | 1 | `ansnap_pw_inlier` | `99fc61273025c622041cb82d248639ae6d80c59c5bb090ec3daae3e37d357ded` |
| `tests/data/subacute_expected.csv` | 1 | `NWAU25` | `d4f17739fc1a47c280243b2a1748505528cd72c3277ebb8ebf7fa087c8f04d20` |

The numeric roles are DRG/AN-SNAP parameters, public aggregate counts and
ratios, mean length of stay, and a synthetic NWAU output fixture. Forty-nine
matches cover a complete numeric cell, 51 contain its decimal point, and
three lie within its fractional digits. Each entry records the exact column
name and zero-based index in its reason, with immutable source links.

## Existing admission boundary

The [trusted privacy registry](reviewed-privacy-findings.json) remains the
only source of admissions. Every entry binds the complete Git blob, exact
canonical path, entity, line, Unicode start/end offsets, matched-value SHA-256
and `repository` profile. The complete-blob identity fixes the reviewed CSV
column context as well as its value; changing a header, appending a phone
number or editing any other byte requires a new independent review.

The 54 entries add no path glob, CSV exemption, generic numeric exception,
contact-column exception or recognition-threshold change. An identical value
in another column or file remains subject to ordinary detection. Sensitive
and staged scans do not apply these reviews. The previous 147 entries remain
unchanged, giving 201 entries. The bounded registry limit increases from
128 KiB to 256 KiB; valid JSON at the exact limit is accepted and one extra
byte is rejected. The registry format and all identity checks are unchanged.

The independently reconciled sorted identity inventory has SHA-256
`b2d0892ec7da89e90ad7b9b1f7ee71939e6c82e5e443bba789fdacce70c67fd7`.
Its serialization is `json.dumps(sorted(identity_tuples), separators=(",", ":"))`
encoded as UTF-8, using the scanner tuple order. The focused registry test
requires exactly these 54 identities and no additional MCHS path.

## Synthetic tenant finding

The [secret registry](reviewed-findings.json) adds one `generic-api-key`
admission for the original importing commit, the exact Power Platform
evidence path, line 24 and the SHA-256 of the actual matched UUID.
The [immutable migration explanation](https://github.com/edithatogo/dapane/blob/2e0f12baff6dbac73ac4bb53b84fb68fdaadb47c/docs/mchs-migration.md)
records the replacement of operational identifiers with synthetic placeholders.
The [immutable field](https://github.com/edithatogo/dapane/blob/2e0f12baff6dbac73ac4bb53b84fb68fdaadb47c/providers/mchs/power-platform/evidence/powerapp-runtime-launch-20260525.json#L24)
is `observedRuntimeState.authenticationTenant`, a synthetic tenant UUID,
not a token. The actual Gitleaks finding was processed in private temporary
storage to derive the digest; neither its matched value nor a private mapping
is included in this review. Other commits, paths, lines, rules and values
remain blocking. The secret registry size limit and scanner are unchanged.

## Behavioral qualification and remaining gates

The focused tests use disposable Git repositories and generated fixtures;
they do not copy donor data. They exercise the real locked Presidio and
Gitleaks runtimes. Before adding the records and increasing the size bound,
the two exact-registry assertions and 256 KiB acceptance test failed as
expected, while seven behavioral tests passed. All ten focused tests then
passed with no skips.

The controls retain blocking behavior for a different blob at the reviewed
path, changed numeric or contact headers, a new phone appended to the file,
identical bytes at an unreviewed path, the same digits in a contact cell,
a separate contact on the same row, sensitive/staged scopes, each Gitleaks
identity mismatch and a neighboring unreviewed key. Public summaries remain
value-free. The tests also retain rejection above the registry size limit.

The complete local privacy suite passed 60 tests and the secret suite passed
43 tests, with no capability skips, on Python 3.15.2 using the current main
hash lock and Gitleaks 8.30.1. The current lock differs from the earlier
qualified scanner environment only in `filelock` 4.3.3; that package was
installed with required hashes before these runs. No NLP model was downloaded.

An actual replay of Dapane `d291ef20e48938692ef0712df04d8d69211e16a4` through
`11457701a8d422659deadae8881d74ff819b147b` with the candidate guard exited zero:

| Scanner | Reviewed | Blocking | Other observed scope |
| --- | ---: | ---: | --- |
| Gitleaks commit range | 1 nonsecret | 0 | Full submitted range retained |
| Presidio changed blobs | 54 nonidentifiers | 0 | 1,148 advisory; 1,821/1,827 files scanned; six binary gaps |

The Presidio status remains `incomplete` with `coverage_complete=false`.
The admission does not remove or reclassify any advisory or unsupported file.

Local source qualification does not establish hosted producer or consumer
acceptance. Before adopting a new immutable action pin, require the full
policy suite, complete privacy/secrets suites, independent review and hosted
producer checks; then inspect both actual Dapane receiving workflows.
The migration scan continues to report six binary coverage gaps: MATLAB
and Stata ZIPs, the Smithery MCPB, and two synthetic Parquet fixtures.
Advisories and these unsupported files remain visible. This exact-span
review makes no claim about all repository content, numerical validity,
source rights, historical personal data or operational deployment.
