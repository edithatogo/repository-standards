# SearchRight exact fixture and toolchain reviews

## Scope and source evidence

The [failed full Privacy scan](https://github.com/edithatogo/searchright/actions/runs/49350814082/job/151871272579)
used shared action `985503bc8eae58e7d6ef36a6e5427d0077e0193c`.
The bounded replay inspected public SearchRight main
`444c5199c0887c0259fe47c3d2545b5c6b877d6d` and actual historical Gitleaks
findings. It established four nonsecret identities and 31 nonidentifying
numeric spans. This candidate adds those exact records to the two trusted
registries. All 293 previous secret records and 225 previous privacy records
are preserved. Scanner code, rules, severity, registry schemas and size limits
are unchanged.

The four secret-scanner identities all use the upstream `generic-api-key`
rule. Each registry entry includes the actual matched-value SHA-256; no matched
value or raw report is published.

| Immutable source occurrence | Established source role |
| --- | --- |
| [Redaction policy check, line 28](https://github.com/edithatogo/searchright/blob/fe0a7daaf67539a54af9a16c68f1e3e284b16118/scripts/check_redaction_policy.py#L28) | A fixed invented token passed to deterministic redaction checks against an example.test endpoint. |
| [Institutional redaction test, line 110](https://github.com/edithatogo/searchright/blob/b6f14a5fb35ec5bbc7a158248b5d495b980c4b6a/tests/test_institutional_governance_privacy_collaboration.py#L110) | The same invented token in the corresponding synthetic test. This is a separate historical identity. |
| [Review-bundle self-test, line 380](https://github.com/edithatogo/searchright/blob/cc288fe52baff18f3eda0e87c41ec270acae3bef/scripts/review_bundle.py#L380) | A fixed invented token written into a disposable .env file to prove that packaging a prohibited file is rejected. |
| [Rust tooling manifest, line 101](https://github.com/edithatogo/searchright/blob/dc029032ae057f9ef60abfadf47ba900eb0a32a0/requirements/rust-tools.json#L101) | A dated Rust nightly compiler selector used by rustdoc/public-API checks. It has no authentication role. |

Source review checked the historical Python assignments and self-test context
against the actual scanner matches, and checked the toolchain match against
the JSON scalar. Public visibility alone is not the reason for admission.
These records do not approve other occurrences of the same literals, field
names, paths or rules.

## Synthetic YAML benchmark

The 31 `PHONE_NUMBER` matches occur at lines 1663 through 1783, every fourth
line, in
[`third_party/noyalib/benches/fixtures/large_list.yaml`](https://github.com/edithatogo/searchright/blob/444c5199c0887c0259fe47c3d2545b5c6b877d6d/third_party/noyalib/benches/fixtures/large_list.yaml#L1663-L1783).
The immutable Git blob is `55e440fa75445fa0886faef13cb14a052aec4f14`.
Each match is the complete decimal `value` scalar of a synthetic parser
benchmark. The
[pinned benchmark source](https://github.com/edithatogo/searchright/blob/444c5199c0887c0259fe47c3d2545b5c6b877d6d/third_party/noyalib/benches/comparison.rs#L50)
explicitly identifies `large_list` as synthetic.

All 500 records were independently checked: IDs run from zero to 499,
names are `item_<id>`, values equal `id * 3.14` formatted to two decimal
places, and even IDs have the true boolean. A zero-input generator reconstructs
all 29,175 bytes, including whitespace, and reproduces the source Git blob.
The source role is intrinsically numerical. No contact field, row label,
partial scalar or cross-field match is admitted.

The registry stores the actual native recognizer's entity, line, Unicode
offsets and SHA-256 of each matched UTF-8 span, together with the whole blob,
exact path and repository profile. A changed file, even an added blank line,
invalidates the prior blob admission. The sensitive profile and staged scans
continue to block these matches. The registry is content-addressed rather than
repository-name-bound; the reconstruction establishes why these particular
bytes have an intrinsically nonidentifying role.

## Qualification and receiving boundary

The identity replay used the original hash-locked Presidio 2.2.366 runtime,
phonenumbers 9.0.43 and checksum-verified Gitleaks 8.30.1 on Python 3.12.16.
Original and current privacy scanner implementations agreed on the 31 spans.
Both the main-only and recorded local-ref secret scans reproduced exactly four
identities. Raw secret reports were restricted to mode 0600 in a mode 0700
temporary directory, scanner streams were discarded, and deletion was checked.
Only safe identities and source-role evidence were retained.

The regression module
[`tests/test_privacy_searchright_reviews.py`](../tests/test_privacy_searchright_reviews.py)
checks the actual four historical registry identities and regenerates the exact
numeric blob and all 31 span coordinates. Its real Presidio cases cover exact
admission, every identity-coordinate mismatch, sensitive/staged rejection, an
unreviewed neighboring phone and a changed blob. Its real Gitleaks case uses
new deterministic synthetic values in the same fixture/toolchain field shapes,
then exercises every identity mismatch for all four records, staged rejection
and an additional unreviewed credential-shaped input. The synthetic values are
created only in disposable repositories.

See the owning [Conductor handoff](../conductor/tracks/privacy_secrets_rollout_20261110/reviewed-findings.md#searchright-fixture-and-toolchain-reviews--17-december-2026)
for current execution evidence and open gates. Candidate review, required
producer checks, protected integration and a separately qualified consumer pin
change remain necessary. The consumer's repository-local Gitleaks gate retains
its own exact historical review process.

This review does not close the existing advisory findings or the binary
coverage gap for `examples/review-bundle/example.srpack`, and does not claim
a full historical personal-data audit. The secret registry now contains 297
records in 227,908 bytes, below its unchanged 224 KiB bound. The privacy
registry contains 256 records in 227,825 bytes, below its unchanged 256 KiB
bound.
