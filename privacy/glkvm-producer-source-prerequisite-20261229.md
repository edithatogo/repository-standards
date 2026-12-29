# GL-KVM producer source review prerequisite — 29 December 2026

This is the ordered producer prerequisite for held
[PR #794](https://github.com/edithatogo/repository-standards/pull/794).
It transfers one independently reviewed public source identity into the received
registry. The two GL-KVM consumer identities, their review and their tests remain
owned by #794. Normal protected receiving of this prerequisite must precede a
separate adoption of its immutable action pin in #794. The existing workflow pin
and all scanner rules remain unchanged here.

## Exact proof and scope

The original occurrence is in
[`privacy/glkvm-source-identity-review-20261229.json`](https://github.com/edithatogo/repository-standards/blob/cca3690b1301ed76f9af21768a6bb32a7779d4ba/privacy/glkvm-source-identity-review-20261229.json)
at commit `git-commit:cca3690b1301ed76f9af21768a6bb32a7779d4ba`, line 302,
rule `generic-api-key`. The matched-value digest is
`sha256:3d3c82ec0392e4005bdfe6f129b44ca3525c79cc513065a6ad41ce40b0262a4e`.
The complete review blob is
`git-blob:31ada5728c42ccd5f79ff0721724de949d16373e`.

The value records the SHA-256 of the 25,770 immutable public bytes of
[`scripts/secrets_scan.py`](https://github.com/edithatogo/repository-standards/blob/cca3690b1301ed76f9af21768a6bb32a7779d4ba/scripts/secrets_scan.py),
blob `git-blob:67448ce9b633dbc1ab01bb9dad6d1fbe062d446d`. The local native test
recomputes that relationship before scanning. This establishes its source
integrity role; public visibility alone would not establish a nonsecret finding.
Independent correctness/evidence and defensive/privacy reviewers verified these
same immutable bytes for #794. Their retained reports have digests
`sha256:f39fef8518110c8d0955ac9201bb65f1a49491201b8a183553cd165f449744e4`
and `sha256:dcd3df89707d1548c898d088d2fbfbc3ff45265ce7ac6e16fe6b52d3d66ff180`.
Those reviews do not approve this new candidate or its receiving gates.

Only the original commit/path/rule/line/value-digest tuple is transferred.
The historical merge `git-commit:019e8670138cefc9caa391fbc958d9712a452a11`
contains the same blob but has a different finding identity and remains
unadmitted. The separate merge-copy registry is unchanged.

## Why receiving comes first

The corrected #794 candidate is
`git-commit:c4425bf5cebf65abf546a12e7030696044e5b590`; its tested merge is
`git-commit:23e945b71e02fd18ecc3533d8ee02db716f2ae34`.
The [external privacy job](https://github.com/edithatogo/repository-standards/actions/runs/52594356963/job/162743727016)
uses `git-commit:c8ca38b069c7388303863fdc2d80080303dca2f9` and its 287-entry
registry. It reports one detected, zero reviewed and one blocking occurrence.
The [candidate-local canary](https://github.com/edithatogo/repository-standards/actions/runs/52594356947/job/162743727963)
reports one detected, one reviewed and zero blocking occurrences on the same
tested tree. These are different trust boundaries. The preserved contrast
receipt is `sha256:0742d913e0a9c434113c2ff0fcccb726c4d4907bd0083c25491249c466c4e21e`.

The external failure remains a hold. This prerequisite starts from received
main, independently of #794's introducing commit, so the pinned guard can
inspect its submitted range without requiring the newly proposed review.
The exact old wrapper, configuration and 287-entry registry are replayed locally
as a distinct smoke check. That replay does not execute Presidio or qualify the
complete hosted composite action. Fresh applicable hosted checks remain required.

## Preservation and regression evidence

The received registry has 448 entries and 311,175 bytes. Appending this single
identity and removing only 416 bytes of inter-entry whitespace produces 449
entries and 311,296 bytes, exactly the unchanged 304 KiB limit. All 448 existing
object texts, parsed values and ordering remain intact. Its canonical ordered
prefix digest is
`sha256:b89bb2b9b972c7d305915a141daf68b5a3f74dfeabd4f2f1f73dcafa47a8642b`,
computed as UTF-8 JSON with sorted object keys, compact separators and
`ensure_ascii=True`. The resulting file digest is
`sha256:09f72f2690386a082dc6a089aa0cc59bca79acfaf0fbc197736cfc7b712e88ee`.

The focused test-first run records three methods with two expected failures
and no errors or skips. The initial green run records 51 passing methods with
no skips on local Python 3.14.11 and verified Gitleaks 8.30.1. Their original
log digests are respectively
`sha256:15a7cc35ee7e35a6066deae64bba4162b8f0ba9708a3b7562467c0cd3572e2b6`
and `sha256:4703d916b06b2fc9a9c860127be6889667b47b9502097e4da2eb1f737718e987`.
The final test allows subsequent exact reviews while preserving the immutable
448-entry prefix and capacity; a fresh bound run follows that refinement.

The native source test records detected/reviewed/blocking counts of 1/0/1 when
the sole review is withheld, 1/1/0 when applied to the original occurrence, and
2/1/1 on the old temporary merge. Existing scanner tests cover identity
mismatches, staged findings, additional unreviewed findings, private report
cleanup and fail-closed controls. Raw matches and reports remain private and
temporary. No manual Git SHA-1 implementation or new security exemption is added.

## Acceptance and remaining boundaries

The candidate is based on current main
`git-commit:e95df800eaa89dfe6962b955f3e6448e056d9493`, preserving the disjoint
#795 receiving change. Concurrent #796 owns conflict-service work; its paths
do not overlap this registry, test, review or privacy plan.

The final packet must bind all four files to the exact base, candidate tree,
native regression, current-content scan, submitted-range scans with both
proposed and pinned guards, and documented preflight. Independent review,
the complete applicable hosted producer gates, protected receiving and the
separate pin adoption remain open until observed. Historical #794 failures,
skips and startup failures retain their original status.

Complete ancestry is not declared clean. The previously reproduced finding at
`git-commit:926dade4ec7631547bb4b68dac75ac998d120d69` in the F01 historical
rollout record remains separate and unadmitted. Its later read-only source
classification does not constitute scanner admission or receiving. Neither
the current-content nor submitted-range smoke supplies missing full-history,
Presidio, runtime, appliance, scientific or production-support qualification.
