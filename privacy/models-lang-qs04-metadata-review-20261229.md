# models_lang QS-04 metadata review — 29 December 2026

## Scope and original failure

This producer candidate is based on `a69fba58c4088503ffa9ce589dd0efba393b804b`
and belongs to the existing [privacy rollout track](../conductor/tracks/privacy_secrets_rollout_20261110/plan.md).
It adds three exact historical nonsecret identities and three complete-file
merge-copy bindings through the existing trusted registries. It changes no
detector rule, matching algorithm, file exclusion, registry limit or consumer
setting. The original [models_lang PR #72](https://github.com/edithatogo/models_lang/pull/72)
privacy job `162310741236` remains failed; this candidate does not rewrite that
observation or the native run's raw receipts.

All three `generic-api-key` findings are at line 1 of metadata files introduced
by `8ffde4a5804272590d04ef2583d061f25ed71a6a`. Their source directory is
`conductor/tracks/qualification-system_20261229/evidence/native-load-20261229/run-52465040043/`.
The scanner matches the retained `tokenizer_witness.tokenizer_sha256` values.
These values are reproducible checksums of metadata field manifests, with no
authentication, account-access or credential role. Public visibility alone is
not the basis for that classification.

| Immutable source | Complete file bytes | Retained fields | Canonical manifest bytes | Git object proof |
| --- | ---: | ---: | ---: | --- |
| [metadata-target.json](https://github.com/edithatogo/models_lang/blob/8ffde4a5804272590d04ef2583d061f25ed71a6a/conductor/tracks/qualification-system_20261229/evidence/native-load-20261229/run-52465040043/metadata-target.json) | 2,252 | 11 | 1,420 | [Exact blob](https://api.github.com/repos/edithatogo/models_lang/git/blobs/611384743e6e03608476fade66f6b1c39b97dfca) |
| [metadata-dflash2.json](https://github.com/edithatogo/models_lang/blob/8ffde4a5804272590d04ef2583d061f25ed71a6a/conductor/tracks/qualification-system_20261229/evidence/native-load-20261229/run-52465040043/metadata-dflash2.json) | 2,395 | 12 | 1,551 | [Exact blob](https://api.github.com/repos/edithatogo/models_lang/git/blobs/bfb53356154d8d116a41579364d37a7bc97acdb4) |
| [metadata-dspark.json](https://github.com/edithatogo/models_lang/blob/8ffde4a5804272590d04ef2583d061f25ed71a6a/conductor/tracks/qualification-system_20261229/evidence/native-load-20261229/run-52465040043/metadata-dspark.json) | 2,393 | 12 | 1,551 | [Exact blob](https://api.github.com/repos/edithatogo/models_lang/git/blobs/7603933de3b883fbc6738ba3d50821c65b15d946) |

Independent source review reconstructed all three manifests from those exact
Git objects. Canonicalization is UTF-8 JSON with sorted keys, compact separators
and `ensure_ascii=False`. SHA-256 over the retained field list reproduces the
stored aggregate, and SHA-256 over that aggregate's UTF-8 representation matches
the scanner identity stored in the registry. The two draft manifests have the
same aggregate value but remain separate file/commit/line identities.

The focused source test independently repeats this calculation and checks the
complete-file hashes, regular-file blobs and exact source coordinates. It reads
the existing public JSON and Git ancestry only. It does not download or load
model weights, recompute every field against GGUF tensor bytes, or requalify the
metadata reader or native model. Raw matched values, scanner snippets and raw
scanner reports are not reproduced in this review note or test constants.

## Exact admission boundary

The [review registry](reviewed-findings.json) binds the actual original commit,
path, rule, line and matched-value digest. All 420 prior records retain their
order and contents. Their canonical prefix SHA-256 is
`9eada53ea66922fa0faff9fb060f40df5320f92f08796277edf694f916f671f0`.
The 423-entry candidate occupies 289,491 bytes under the unchanged 294,912-byte
limit. Later independently reviewed appends are permitted by the regression;
they must preserve this historical prefix and these exact three identities.

The [merge-copy registry](reviewed-merge-copies.json) adds the three exact
complete blobs, their SHA-256 identities and source line 1. It occupies 5,757
bytes under its unchanged 16,384-byte limit. The existing mechanism additionally
requires a genuine two-parent descendant merge, complete ancestry, unchanged
regular-file bytes and an exact match within the approved source line. These
bindings do not admit a directory, field name, generic digest, altered file or
unrelated merge.

The tested PR merge is `823fea73798f5fbf3d14ea90fc664ec5a4d3253d`, whose parents
are base `5283a57a15b4ccd49cf71257a57f9d15f67b8011` and candidate
`a90badbd1d8af74c05c94433406f94ecad551a27`. All three files retain their original
blobs in the candidate and that merge. The source repository permits squash
integration only. An eventual squash introduces different commit identities;
the two-parent merge-copy mechanism does not cover that ordinary commit.
Reconcile the actual squash findings, receive their exact producer records and
repin through a normal consumer follow-up. Do not change repository settings or
extend the detector/copy mechanism to bypass that receiving requirement.

## Focused verification

[The focused regression](../tests/test_models_lang_metadata_review.py) uses the
qualified CPython 3.15.1 environment and the existing verified Gitleaks 8.30.1
binary. Seven tests cover prefix and size preservation, exact review/copy
bindings, immutable source reconstruction, coordinate/value mismatches,
disabled review, missing commit, altered complete-file hashes/blobs and native
range/staged classification. No optional source capability was skipped in the
local run.

| Native scan scope and review set | Detected | Reviewed nonsecret | Blocking | Exit |
| --- | ---: | ---: | ---: | ---: |
| Fixed base to candidate; three new review groups absent | 3 | 0 | 3 | 1 |
| Same range; exact historical reviews present | 3 | 3 | 0 | 0 |
| Fixed base to test merge; new merge-copy bindings absent | 6 | 3 | 3 | 1 |
| Same merge range; all exact review/copy bindings present | 6 | 6 | 0 | 0 |
| Identical three receipts staged in an isolated fixture repository | 3 | 0 | 3 | 1 |

Every native finding is also checked against the expected immutable identity
set. The scanner's private temporary-report handling is reused; tests retain
only safe digests and counts outside the scanner callback. Mismatched identities,
disabled admission and absent commits remain unreviewed. These bounded ranges
are not a full-history or historical personal-information audit.

To request the optional source/native checks against an existing complete local
clone and the verified scanner binary:

```bash
MODELS_LANG_REVIEW_SOURCE=/path/to/models_lang \
MODELS_LANG_REVIEW_BINARY=/path/to/verified/gitleaks \
PYTHONPATH=scripts:tests .venv/bin/python -m unittest test_models_lang_metadata_review -v
```

Without either variable, the two registry tests run and the source/native tests
are explicit skips. Once either variable requests the source canary, both
capabilities are required; a missing capability fails instead of silently
skipping the requested check. The consumer checkout and its index are not
modified. Staged controls use a disposable synthetic Git repository.

## Receiving still required

Focused verification and independent noncredential classification do not replace
the producer's complete documented validation, fresh hosted checks and normal
protected reception. The consumer must then adopt the exact received privacy
action revision, update its obsolete Python-3.12 tooling comment and obtain a
fresh hosted scan under the action's isolated CPython 3.15.1 installer. Its
application runtime and dependency constraints stay unchanged.

The original native run remains a failed load-only condition with confirmed
cleanup, an observed standard-target health response, no attempted draft loads
and zero inference attempts. Resolving these privacy false positives supplies
no runtime, decoder-fidelity, task-quality or personal-device qualification.
