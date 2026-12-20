# Closer-to-Whom retained-input checksum review

The original one-occurrence review below was received through
[producer PR #615](https://github.com/edithatogo/repository-standards/pull/615)
at `934cb949ac47f5705c40336dd174c7ee5fc2cab9`. Its historical proof remains
scoped to the original source. The
[actual receiving squash follow-up](#actual-receiving-squash-follow-up)
records the additional occurrence and its separate native acceptance gate.

## Exact source and independently checked role

The [failed receiving job](https://github.com/edithatogo/closer-to-whom/actions/runs/50562346438/job/156015562289)
used shared guard `985503bc8eae58e7d6ef36a6e5427d0077e0193c` and reported one
`generic-api-key` finding in the retained-candidate verification receipt. The
original [receipt field at line 105](https://github.com/edithatogo/closer-to-whom/blob/886b46438664990c25c46af374ca0beec2dce81f/conductor/receipts/CTW-080g-retained-verification-2026-12-20.json#L105)
records the SHA-256 of a retained aggregate SA2 vehicle-access Parquet. Its
immutable Git blob is `edad5e97add1953fb12805155a81e31ebae6d45e`.

Independent review hashed the restored 51,418-byte Parquet and checked the
current and embedded prior candidate inventories. Both inventories contain the
same size and checksum. The earlier [public receiving receipt](https://github.com/edithatogo/closer-to-whom/blob/5e46a3484e55a2183bd5e2d9fd64755680ba34e6/conductor/receipts/CTW-080-current-method-candidate-2026-12-19.json#L64-L65)
independently records that input path and checksum. This establishes a concrete
input-integrity role; public visibility alone is not the reason for admission.
The data checksum and raw scanner match are not copied into this central review.

The one added registry record binds the actual scanner identity:

| Coordinate | Exact value |
| --- | --- |
| Commit | `886b46438664990c25c46af374ca0beec2dce81f` |
| Path | `conductor/receipts/CTW-080g-retained-verification-2026-12-20.json` |
| Rule | `generic-api-key` |
| Starting line | `105` |
| Matched-value SHA-256 | `2761e53dd5bdba448ee565eefb854d901b81399a21921c5f78c63a15f40342ca` |

The value digest hashes the 64 UTF-8 characters of the recorded data checksum,
without a newline. It is distinct from the checksum of the Parquet itself.
Checksum-verified Gitleaks 8.30.1 reproduced this complete identity and the
source blob on the exact original range:

```text
a2cb63f0ec7943a31bf8a560451690ec36822eec..886b46438664990c25c46af374ca0beec2dce81f
```

The unchanged base registry at `d88303bf133e887c68a05602c462b5f8fd3f894e`
reported one detected, zero reviewed and one blocking finding. With the single
new entry, the same native scan reports one detected, one reviewed and zero
blocking findings. This is local source qualification; it does not change the
historical failed run or establish hosted consumer acceptance.

## Native canary and unchanged blocking boundaries

The [source canary](../.github/workflows/ctw-privacy-qualification.yml) follows
the existing OSF qualification pattern. It fetches the exact public source into
a new detached repository, verifies complete ancestry and the absence of other
branch or tag refs, and scans only the original range. It uses the existing
checksum-verified installer and private-report wrapper. No scanner or installer
code changes are required.

The test observer recognizes only the exact known identity and checks its Git
blob. It delegates every admission decision to the unchanged production matcher.
An unknown, missing, duplicated or different-coordinate finding fails either
identity equality or the exact aggregate check. Equality is checked in memory;
only fixed repository, range and aggregate metadata is printed after success.
Failure diagnostics never serialize an unexpected identity or scanner value.

The [focused native regressions](../tests/test_secrets_ctw_review.py) use an
invented checksum in a disposable Git repository. They require original
detection, exact admission, rejection on all five identity axes, rejection of
staged content and of a repeated occurrence in a separate merge, and continued
blocking of an additional unreviewed credential-shaped value. A separate check
shows that an explicit `report_field` label and `sha256` value produce clean
current text while historical detection and exact review remain in effect.
The receipt-output controls reject unknown, missing, duplicated and failed
results without emitting a qualification receipt.

All 306 prior registry entries remain identical and in order. The resulting
307-entry registry is 236,451 bytes, within its unchanged 237,568-byte bound.
The upstream rules, exact five-coordinate matcher, private report handling,
staged behavior, target-ignore rejection and size limit are unchanged. No path,
field name, generic hash pattern or temporary PR merge receives an admission.

## Representation and receiving boundaries

The consumer retains its complete original verification receipt externally.
Its current public projection separates report-field labels from explicit
`sha256` metadata, following the earlier [source-field representation repair](https://github.com/edithatogo/closer-to-whom/commit/6dbf5ad22774ddb815d709978f680c3e222bc6c6).
The field/value mapping must remain reversible and byte-identical in meaning.
This avoids creating fresh ambiguous field occurrences during later merges or
squashes; it does not remove or bypass the original commit-range finding. The
historical `886b464` occurrence still requires this exact reviewed record.

Initial native checks ran on Python 3.12.16 and 3.15.2 with the verified 8.30.1
binary. The canonical policy suite uses Python 3.15.1; its outcome and final
source hashes are recorded separately in the qualification evidence.
The hosted canary retains the existing Python 3.15.2 workflow runtime and must
independently fetch the public source. The local replay uses existing immutable
Git objects in a new detached repository; it is not evidence of a successful
hosted public fetch. A skipped native or source canary is not qualification.

Before producer acceptance, require the canonical policy suite, real-scanner
behavioral lane, shared-action canary, this exact-source canary and independent
source review on the submitted revision. After protected central integration,
the consumer must explicitly adopt the received immutable guard pin and pass
its actual receiving scan. Temporary merge identities are not guessed or
admitted by analogy. The [owning track](../conductor/tracks/privacy_secrets_rollout_20261110/plan.md)
retains these separate producer and consumer gates.

This finding disposition grants no new scientific qualification, replacement
input freeze, national report publication, historical PII coverage or broader
privacy acceptance. The original scientific input hold and the failed receiving
attempt remain part of the record.

## Actual receiving squash follow-up

Closer-to-Whom PR #269 was independently squashed to actual main
`7e53e1d8485d0733cbcf39134ecc87956ac99348` before the lossless current-receipt
projection and new privacy pin landed. Its sole parent is
`a2cb63f0ec7943a31bf8a560451690ec36822eec`. The
[received receipt at line 105](https://github.com/edithatogo/closer-to-whom/blob/7e53e1d8485d0733cbcf39134ecc87956ac99348/conductor/receipts/CTW-080g-retained-verification-2026-12-20.json#L105)
has the same immutable blob `edad5e97add1953fb12805155a81e31ebae6d45e` as the
original receipt. The retained-input role and matched-value digest above are
unchanged, but the commit is a different coordinate.

The actual [main privacy job](https://github.com/edithatogo/closer-to-whom/actions/runs/50566431821/job/156028301886)
reported one `generic-api-key` finding at that path and line and exited one.
Its redacted log does not expose the scanner's commit or matched value. The
additional registry record is therefore a source-bound candidate identity until
the real Gitleaks canary proves the full tuple on
`a2cb63f0ec7943a31bf8a560451690ec36822eec..7e53e1d8485d0733cbcf39134ecc87956ac99348`.
The original `886b464` qualification does not establish this new native result.

The original received-main candidate at
`471d4374546a295df6010e0c2cd0b8872d1840b7` appended only the actual-main record,
retaining all 307 preceding entries byte-for-byte and in order. That historical
308-entry registry occupied 237,269 bytes.

A bounded formatting update now compacts existing records 284–307 using the
registry's established compact representation. It removes 1,593 whitespace bytes
outside JSON strings; every value, string escape, key and record order, full
reason and evidence URL remains identical. The 307-record canonical prefix and
its existing tests are unchanged. The standalone 308-entry candidate used
235,676 bytes. [PR #618](https://github.com/edithatogo/repository-standards/pull/618)
was then received at `21c97b2d69c622dde35599423f75c673e9c6e96d`. Its unchanged
record is retained as number 308, followed by this new CTW record as number 309.
The current combined registry uses 236,522 bytes under the unchanged
237,568-byte cap, leaving 1,046 bytes of headroom. Both append orders pass the
unchanged registry loader; the submitted tree preserves the received order.
This size proof does not grant a new admission.

No temporary-merge or generic content-hash admission is added. Scanner,
installer, configuration, runtime pins and the existing native mismatch,
staged, arbitrary-merge and neighbor controls remain unchanged.

The workflow fetches the two explicit immutable heads into separate detached
directories, each with complete ancestry and no other branch or tag refs.
One helper accepts only those two heads, binds each to its own exact identity,
and refuses an unknown source before scanning or emitting a receipt. Each range
must independently produce exactly one detected, one reviewed and zero blocking
findings. Cross-head identities, missing or duplicate observations, changed
blobs and failed aggregates emit no receipt. Only fixed source/range metadata
and proven aggregate counts are printed; the production matcher decides every
admission.

The eight-test module retains the original registry assertion, adds the actual
main assertion, pins the 307-entry prefix, and runs both separate source canaries
with the existing synthetic controls. Missing verified binaries or source
checkouts remain explicit capability skips. Such skips do not qualify either
native occurrence. Current-source hosted policy, native behavior and both source
canaries remain required before ordinary protected producer integration; the
consumer then needs the received immutable pin, lossless projection and its own
actual receiving scan. Earlier passes and failures keep their original scope.
