# models_lang QS-04 received-squash checksum review

## Actual receiving identity and failure

[Producer PR #770](https://github.com/edithatogo/repository-standards/pull/770)
was received at `e4d77d7a74b97d436025d1cc63810e46efb19f50`.
Its receiving checks completed with 40 successful jobs and seven conditional
skips. [models_lang PR #80](https://github.com/edithatogo/models_lang/pull/80)
was received as squash `6ac688654892db42626e9d4326c457c02ff1794a`,
tree `53477cdd9f30b01bbb745b1515b4b4ec416bc3d9`, with sole parent
`bd9799aa64b67fa271e9960a1ec30635b7ecc25c`.

The [receiving privacy job](https://github.com/edithatogo/models_lang/actions/runs/52494629761/job/162401115337)
used that producer pin and failed with exit 1. Its commit-range Gitleaks result
was 12 detected, zero reviewed and 12 blocking, all `generic-api-key` findings
on line 1 of three retained evidence files. Repeated values at one coordinate
produce eight distinct review identities. Presidio separately reported 11
advisories, zero blocking findings and 81/81 tracked-text files scanned. These
are actual scan scopes, not a claim that all history or content is clear.

The [original review](models-lang-qs04-token-review-20261229.md) binds original
commit `977ef0482cc6451bf45bf7a95a4e1337d76a2ae9` and explicit two-parent
merge copies. It correctly does not admit a new sole-parent squash by analogy.
The failed receiving job remains part of the record.

## Source verification

The [sanitized receiving record](models-lang-qs04-receiving-review-20261229.json)
binds the received ancestry, exact finding coordinates, complete files and
supplied generation proofs. All three blobs were independently read and
compared with the original reviewed commit and retained native export: all
78,180 bytes are unchanged.

| File | Bytes | Occurrences | Exact identities | Complete Git blob |
| --- | ---: | ---: | ---: | --- |
| `dflash2-receipt.json` | 19,046 | 6 | 4 | `7232d0e4d3f20efd6c6428e4dd1a857c1d936083` |
| `dspark-receipt.json` | 18,268 | 1 | 1 | `154c1d80cfc75cea5c34f3020198d93086393d0f` |
| `native-summary.json` | 40,866 | 5 | 3 | `3425100efbe3b5f656fa3d9a09de21d23724a977` |

The files remain under
`conductor/tracks/qualification-system_20261229/evidence/native-greedy-20261229/run-52484516541/`.
All are regular mode `100644` files. All 12 field occurrences were checked at
their exact JSON pointer and line against the matched-value digest.

The four fingerprints were reproduced from supplied inputs: eleven tokenizer
field records encoded as 1,420 canonical JSON bytes, and ordered arrays of
24, 9 and 19 integer tokens encoded as 113, 45 and 91 bytes. Five original
completion wrappers supply the arrays; each wrapper and decoded response
length/digest was checked first. These are metadata and returned-output
integrity fields, with no authentication role. No raw matched value is copied
here. No model execution, retokenization or recovery of unknown checksum
inputs was performed.

## Bounded append and receiving

Only eight exact identities for `6ac688654892db42626e9d4326c457c02ff1794a`
are appended. All 437 prior finding objects retain their original bytes and
order; their canonical prefix SHA-256 is
`2a13372d7cdb8807271739f3369a1c56a3972229e407155627349b1c9d2cc1b9`.
The 445-entry registry uses 308,293 bytes under the unchanged 304 KiB
(311,296-byte) limit, leaving 3,003 bytes. The 13-entry merge-copy registry
remains byte-identical at 14,595 bytes under its unchanged 16 KiB cap.

The independent three-test receiving regression passed without skips in
1.829 seconds using CPython 3.15.1 and verified Gitleaks 8.30.1. On actual
`bd9799aa..6ac68865`, withholding only the eight new reviews returned 12
detected, zero reviewed and 12 blocking with existing copy bindings enabled.
The candidate returned 12 detected, 12 reviewed and zero blocking. Tests also
verified the sole parent/tree and unchanged receipt and failed-arm bytes.
The original hosted failure is not rewritten as a pass.

No scanner, rule, limit, copy binding, staged behavior, original source-review
file or consumer receipt changes. Independent review of the complete candidate,
normal producer checks and receiving remain pending. The consumer must then
adopt the received immutable pin and complete a fresh scan on its actual source.
Neither scanner replay nor a privacy pass establishes runtime fidelity or task
qualification: the model run remains five completed arms, one failed and 58
unattempted.
