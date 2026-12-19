# OSF CLI exact public-source finding review

## Scope and source roles

The [failed full audit](https://github.com/edithatogo/osf-cli-go/actions/runs/50479678036)
ran at public consumer commit `47db49e1d7b655a5521b3fe17cce49ccb0b2b5ab`
using shared action `985503bc8eae58e7d6ef36a6e5427d0077e0193c`.
It reported five `generic-api-key` findings. Independent immutable-source
inspection establishes two package paths, two deterministic redaction fixtures
and one derived copy-idempotency identifier. Public visibility alone does not
establish these source roles.

| Historical source | Established noncredential role |
| --- | --- |
| [Receipt, line 8](https://github.com/edithatogo/osf-cli-go/blob/b52a0f42e299f1e4a2298e374f796fc868193d7c/docs/cross-provider-sandbox-validation-evidence.md#L8) | The same-revision generator hashes canonical request metadata. The receipt writer copies that derived operation identifier. It is not authentication material. |
| [Ownership plan, line 16](https://github.com/edithatogo/osf-cli-go/blob/cee7faf47886b48d2c97d24ac2ace4f21b3c06f9/conductor/parallelization.md#L16) | A literal internal package path in prose assigning the API client and its fixtures. |
| [Technology plan, line 13](https://github.com/edithatogo/osf-cli-go/blob/70da99df559c77220770c56fb318091fe649258b/conductor/tech-stack.md#L13) | A literal internal package path describing the planned API client. |
| [Redaction test, line 179](https://github.com/edithatogo/osf-cli-go/blob/881fbe18c48d05411e0aba35ce9e80a1de0bcd0e/internal/auth/auth_test.go#L179) | Four deterministic groups of consecutive letters and cyclic digits test multiline-token redaction locally. |
| [Historical redaction test, line 256](https://github.com/edithatogo/osf-cli-go/blob/881fbe18c48d05411e0aba35ce9e80a1de0bcd0e/internal/auth/auth_test.go#L256) | A deterministic alphabet/digit sequence tests long-token redaction locally. Today's line 256 is a different source location. |

The [idempotency generator](https://github.com/edithatogo/osf-cli-go/blob/b52a0f42e299f1e4a2298e374f796fc868193d7c/internal/crossprovider/model.go#L342-L357)
and [receipt assignment](https://github.com/edithatogo/osf-cli-go/blob/b52a0f42e299f1e4a2298e374f796fc868193d7c/tools/crossprovidervalidation/main.go#L101)
provide the independent semantic evidence for the receipt match. The two auth
tests make no network request. Neither test value is copied into this producer.

## Exact identity and qualification boundary

The old audit's safe summary exposes only path, starting line and rule. It does
not expose the scanner's commit, fingerprint or matched-value digest. The
candidate commits come from immutable source and introduction history; the
candidate digests came from applying the upstream 8.30.1 capture expression to
those public bytes without printing matched values. After the workspace
reconnected, an actual checksum-verified Gitleaks 8.30.1 replay observed all five
exact commits, paths, rules, starting lines, value digests and source blobs.
The local replay detected five findings, reviewed exactly five and left zero
blocking findings. Mandatory hosted reproduction remains a receiving gate.

The [source canary](../.github/workflows/osf-privacy-qualification.yml) fetches
only the immutable consumer commit into a new repository, with its complete
ancestry and no other branch or tag refs. It executes the checksum-verified
Gitleaks binary through the existing private-report wrapper. A test observer
recognizes only the five already reviewed public-value hashes at their original
path/rule/line. It records their actual scanner commits and immutable blobs,
then calls the unchanged production exact matcher. Observation cannot admit a
finding. Any missing, additional, different-coordinate or different-blob match
fails the qualification. Unknown values and raw reports are never emitted.

The observer's complete identity set must agree exactly with all five registry
entries in memory. The canary verifies the exact identities and aggregate counts
before emitting only repository/source scope and the proven aggregate result.
Observed identities and scanner values are never serialized; equality failures
use fixed diagnostics. The earlier local identity agreement remains historical
evidence in the
[qualification receipt](../conductor/tracks/privacy_secrets_rollout_20261110/evidence/osf-public-source-review-20261219.json).
A hosted disagreement requires source review and repair on this same PR.
No guessed coordinate, path allowance, generic hash exemption or temporary PR
merge admission is permitted. This pinned-ancestry canary does not reproduce
all remote refs from the original audit. The separately updated consumer must
run its real full locally reachable-history scan after central qualification.

The existing registry schema is content-addressed by original commit, path,
rule, starting line and matched-value SHA-256. Immutable URLs bind the evidence
to `edithatogo/osf-cli-go`; no unsupported repository field or consumer override
is added. New occurrences, changed values and staged matches remain blocking.

## Behavioral controls and hard bound

The [focused regressions](../tests/test_secrets_osf_reviews.py) retain all 299
prior records, check the five exact candidate entries, and use invented values
in disposable Git repositories. Actual Gitleaks must detect all five shapes,
admit only their exact reviewed identities, reject a mismatch on every identity
coordinate, reject the same content in a separate merge or staged input, and
block an additional unreviewed credential-shaped value. The synthetic controls
contain no production matched value.

The 304-entry registry is 233,513 bytes. Its hard cap increases from 224 KiB
(229,376 bytes) to 232 KiB (237,568 bytes). A valid registry at exactly that
limit is accepted; one additional byte fails closed. All previous records
remain semantically identical and in order. Scanner rules, default-rule
inheritance, exact comparison, private report handling and staged behavior are
unchanged.

## Acceptance and remaining coverage

The initial source candidate was assembled while the task executor was offline.
After reconnection, 51 focused tests passed with the verified Gitleaks binary
and no skips, the separate exact-source canary passed, and actionlint passed.
The local runtime was Python 3.12.16; the hosted scanner lane retains the
isolated Python 3.15.2 runtime. The attempted direct public Git fetch failed;
the successful local replay used the existing immutable Git objects in a fresh
detached repository with no branch or tag refs. The hosted workflow independently
fetches the same public commit. Initial capability skips and the corrected
workflow-context lint failure remain recorded in the qualification receipt.

The logging repair passed 56 focused tests with no skips, including the actual
pinned-source canary and four output-boundary regressions. Independent review
confirmed the unchanged exact equality and production matcher delegation.
Fresh hosted CodeQL must verify the repair for alert 111; the alert is neither
suppressed nor dismissed by this change.

No complete central policy or hosted pass is claimed here. Before producer
acceptance, require the canonical full policy suite, real scanner behavioral
workflow, complete shared-action canary, this exact-source qualification and an
independent current-source review. Record hosted run URLs and source identity.
A skipped source canary is not qualification.

After protected central integration, the consumer needs an explicit immutable
action-pin update, its required checks and a fresh full audit. Preserve the
original failed run. The original Presidio result remains 0 blocking and 34
advisory findings, with 767 of 769 files scanned. A submodule and a binary logo
remain coverage gaps; the advisories have not been adjudicated here. No claim
of complete privacy coverage, historical PII coverage or estate-wide rollout
completion follows from these five Gitleaks dispositions.

The owning [privacy rollout track](../conductor/tracks/privacy_secrets_rollout_20261110/plan.md)
and consumer [issue 131](https://github.com/edithatogo/osf-cli-go/issues/131)
retain the producer and receiving gates.
