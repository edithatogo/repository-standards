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

## Receiving and historical-fixture follow-up

[Producer PR #762](https://github.com/edithatogo/repository-standards/pull/762)
received at `b25997a3d728f0c239ca9394573cd34502fc7046`, with tree
`3fc18dc39c4553e950fb51220ba0b14ec8a33892`. The required policy gate and
Actions/Python CodeQL checks passed. The separate
[Digital Equity historical canary](https://github.com/edithatogo/repository-standards/actions/runs/52469881965/job/162318703150)
failed before its historical native scan: its test fixture substituted the first
311 historical finding reviews but retained the current merge-copy registry.
The three newly received copy records reference origins outside that historical
prefix, so the unchanged production loader correctly raised
`invalid_reviewed_merge_copies`.

The bounded follow-up changes only that historical test fixture and this note.
The fixture now pairs its historical finding list with the complete existing
copy records whose original identities occur in that list. Both temporary
registries still pass through the real production loaders. A new regression
requires the inconsistent combination to keep failing and the paired fixture
to load exactly its applicable copies. Existing native source, count, mismatch
and staged-scope assertions are preserved. Production scanners, registries,
limits and rules are unchanged by this fixture repair.

The original complete local producer run recorded 4,621 tests in 377.084
seconds, with 97 skips, two failures and one error. All three nonpassing cases
were `test_offline_dlp_socket_contract.py` attempts to create AF_UNIX sockets,
which this executor rejects with `PermissionError` / `EPERM`. That capability
limit and the original test results remain recorded; neither the implementation
nor those tests are changed. `DIGITAL_EQUITY_HISTORY_ROOT` was absent locally,
so that optional historical native canary was skipped there. Its hosted failure
is separate evidence and must be checked again on the repaired source.

Focused follow-up verification on CPython 3.15.1 and verified Gitleaks 8.30.1
ran 61 tests in 31.059 seconds: 57 passed, four explicitly skipped, and none
failed or errored. This includes the existing secret-scanner suite, all seven
models_lang source/native checks and the historical registry tests, including
the new inconsistent-pair rejection control. The four skipped cases are the
unchanged optional Digital Equity native-history checks whose source checkout
is absent. This local result does not claim their hosted canary has passed.

The fixture repair is prepared for the same central follow-up that will receive
the actual consumer squash identities. It does not add those unknown future
identities in advance or replace the consumer's explicit pin and fresh hosted
receiving requirements. The earlier failed hosted job remains part of the
record.

## Actual consumer squash and exact-identity follow-up

The consumer [PR #72](https://github.com/edithatogo/models_lang/pull/72) received
at `c58832d5e77fe39bb196272fde285c0f97eb4e6f`, with tree
`79b3be1b85afbff834cd63c95898a86f5a06e85f` and the single parent
`5283a57a15b4ccd49cf71257a57f9d15f67b8011`. All seven applicable PR checks
passed with the privacy action pinned to producer
`b25997a3d728f0c239ca9394573cd34502fc7046`; the native job was skipped. This
receiving result records no additional native model execution.

The receiving squash preserves all three source blobs, complete-file hashes,
metadata manifests and matched-value digests recorded above. It introduces
three new exact commit identities. The original reviews and the existing
whole-file copy mechanism for genuine two-parent merges do not admit these
single-parent identities. An exact-source Gitleaks replay therefore reported
three detected, zero reviewed and three blocking findings before the follow-up
reviews. The actual [receiving privacy job](https://github.com/edithatogo/models_lang/actions/runs/52471214147/job/162323076143)
also failed on the received source; all five other applicable push checks
passed and the native job was skipped. Both this failure and the original
privacy job `162310741236` remain part of the evidence.

The combined producer follow-up appends exactly three reviews for commit
`c58832d5e77fe39bb196272fde285c0f97eb4e6f` and the same three paths, rule,
line and matched-value digests. The registry now contains 426 records and
292,118 UTF-8 bytes. Its unchanged 288 KiB limit is 294,912 bytes, leaving
2,794 bytes. The first 423 records are preserved in order; their canonical
JSON SHA-256 is
`2582da5f18956e964277b3600ebbbf5652f692e47b1c0249c4a97ecff0f4d97b`
using the same UTF-8, non-ASCII-escaped, sorted-key, compact serialization as
the earlier prefix proof. The existing merge-copy registry remains unchanged
at five records and 5,757 bytes. No copy record or detector exception is added
for the squash.

The focused source/native suite now has nine tests, including the actual
squash identities and preservation of the earlier 423-record prefix. The
author run passed all nine in 5.578 seconds, and the independent review run
passed all nine in 5.336 seconds. Independent review also accepted the exact
three-record append and the historical-fixture repair described above.
Complete local discovery on received `b25997a3` plus this follow-up ran 4,644
tests in 379.998 seconds, with 97 skips, two failures and one error. All three
nonpassing cases are the same `test_offline_dlp_socket_contract.py` AF_UNIX
permission failures described above. This is not a clean full-suite pass.
The historical source-dependent checks remain explicit skips locally; their
fresh hosted canary must supply the actual result. No test or production
behavior was changed to accommodate this executor's socket limit.

The candidate subsequently incorporated the disjoint SEC21 changes received
in `92aa80d788a9540748f2e43c31e58a4ec2008436`. All five privacy-package paths
remained unchanged by that integration. Local results above are bound to their
stated base; the current integrated candidate needs its own hosted checks.

This follow-up combines the actual squash reviews with the bounded historical
fixture repair. It still requires normal producer receiving, an immutable
consumer action-pin update to that received producer, and a fresh hosted scan
covering the actual consumer squash. The repaired historical canary also
requires its own hosted result. Scanner logic, rules, limits, repository
settings and original receipt bytes remain unchanged. Privacy review does not
establish model load, inference, fidelity or task qualification.

## Full-history receiving follow-up

Producer [PR #764](https://github.com/edithatogo/repository-standards/pull/764)
received at `30e8c925627599704f5cf5e1d6d84baceb12ee4c`; its required policy,
Actions/Python CodeQL, privacy and six exact-source canaries passed, including
the repaired historical canary. The subsequent consumer
[full-history scan](https://github.com/edithatogo/models_lang/actions/runs/52476581220/job/162340692390)
used that producer at models_lang main
`6e12697f63e663822db5fb1ed1d46d2974b7966b` and failed with six Gitleaks
findings: three reviewed and three blocking. This failure is retained.

The remaining identities occur at lines 183, 265 and 347 of
`conductor/tracks/local-model-qualification_20261108/evidence/lfm3-gguf-preflight-20261224/observed-reader-library-metadata.json`
in commit `04cbc7b54fa040915b73a12a01d933a3662caf95`. The complete 26,365-byte
file has Git blob `066a47c9efb86303395ceb48d951b0a344c3e130` and SHA-256
`06d5e08d85a0dbaf214a95e88d32b947b3cb491ccbcf52e5adfbf9af595cb473`.
That commit is outside main's ancestry, on retained ref
`origin/conductor/lfm3-reader-evidence-receiving-20261224`; the file is absent
from both the consumer squash and the scanned main tree. Its original
[reader-evidence job](https://github.com/edithatogo/models_lang/actions/runs/51467162600/job/159046902104)
succeeded for head candidate `211ae3e`, with actual tested merge checkout
`20d07272c6b0f7f3712ba35e26e4ebeaad44d63a`. Independent log review matched
all three complete archived metadata objects. That historical result is
separate from privacy receiving of these source identities.

Independent source review reproduced the same canonical tokenizer manifests:
11 fields / 1,420 bytes for the target and 12 fields / 1,551 bytes for each
drafter. The SHA-256 of the matched target value is
`bbdc3022fb0b3d735ef4172d45c0f0c1932be32df30b5f30b1570da64a84e1bc`;
the matched drafter-value digest is
`6e5d7ef4991814b2d2226effca58cd3daf02599de95f4bf2e859f0e0a201b570`.
These noncredential metadata values need their own exact historical reviews.

The bounded follow-up on received producer
`beefcd15985eb3ccc8ab3dfd0c28abf2b198109c` appends three records, preserving
all 426 earlier objects with canonical prefix SHA-256
`407d82f72922b77de8d8254a2a8c6b14e22eaa0305ba23a615c326a6e9b079fe`.
The 429-record registry is 294,497 bytes, leaving 415 bytes under the unchanged
294,912-byte cap; its exact-file SHA-256 is
`33124ee13be88943f9585c2a9526cbf49bb106f71206aba5ef78fd01fd56ca09`.
Independent candidate review is complete. All 12 focused source/native tests
passed without skips: the author run took 6.193 seconds and the independent
run 5.764 seconds. The nine existing test methods are AST-identical; three
new tests cover these historical identities. The native full-history
regression fixes refs to main `6e12697f` and historical commit `04cbc7b5`:
without the three new reviews it fails with six detected, three reviewed and
three blocking findings; with them it succeeds with six detected, six reviewed
and zero blocking. All 426 previous registry objects remain unchanged.

Complete local discovery on `beefcd15985eb3ccc8ab3dfd0c28abf2b198109c` plus this candidate ran 4,675 tests in 268.445 seconds with 134 explicit skips, two failures and one error. All three are the unchanged `test_offline_dlp_socket_contract` cases: this executor denies AF_UNIX socket creation with `PermissionError`/`EPERM`. The log is retained; this is not a clean local full-suite pass. The subsequent `fd705eb9b89b365de20c2f19dcb9dddc2f65face` base adds three disjoint conflict-handoff paths, preserved in the integrated candidate. The integrated 12 review tests and 10 new-base handoff tests passed together: 22 tests in 5.863 seconds. Hosted receiving of
[PR #767](https://github.com/edithatogo/repository-standards/pull/767), opened
at `103bea25a0dcc05d6b7737046030a7e05982b365`, remains pending, followed by
a received consumer pin and a fresh hosted full-history scan. The local
fixed-ref regression does not replace that consumer result. Original evidence,
scanner logic, rules, limits and the merge-copy registry remain unchanged.

Presidio reported 193 advisories and zero blocking findings, with coverage of
386/390 inputs. The four skipped paths share prefix
`training/fine-tuning/lfm2.5-1.2b-intel-lora-smoke/`: `adapter_smoke.pt`,
`model.onnx` and `openvino-int8/model_int8.bin` were classified as `binary`;
`openvino-ir/model.bin` as `non_utf8_or_binary`. Their exclusion remains a
coverage limitation. This result establishes neither an exhaustive privacy
pass nor model qualification.
