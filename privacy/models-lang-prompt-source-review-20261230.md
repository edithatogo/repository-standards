# models_lang prompt-evidence source review — 30 December 2026

This dependent privacy work package reviews 545 exact original finding identities
and 545 explicit whole-file copy bindings. It preserves the original evidence,
the existing exact-match and merge-copy contracts, all parent records, detector
rules, and the 1 MiB source-preimage limit. This is a noncredential source-role
decision; it grants no model, task, calibration, operational or scientific
qualification.

## Original failure and independently reproduced population

The original [PR93 privacy job](https://github.com/edithatogo/models_lang/actions/runs/52752732236/job/163273477879)
checked out test merge `2b69ac7f8336a6fdbb1a9fa78b25329c2bd85b2e` over
base `8284121a5d3799e1cb4a7e7744a7d2eb3fa71fe2`, using producer
`b1b84b5fe892f0646165605695c799158357ba30`. Gitleaks reported 1,418 detected,
zero reviewed and 1,418 blocking occurrences. Its public finding list stopped
at 100 rows. Presidio reported zero blocking and 2,509 advisory observations;
these are a separate scanner population. The original failed run and decoded
log identity remain in the [machine-readable record](models-lang-prompt-source-review-20261230.json).

An author replay with the exact pinned scanner, configuration and registries
and checksum-verified Gitleaks 8.30.1 reproduced all 1,418 occurrences. There
are 1,114 distinct commit/path/rule/line/value-digest identities. Raw matches
were processed privately and deleted by the existing scanner. Only safe
fingerprints, coordinates and counts were retained.

The dependency, [producer PR805](https://github.com/edithatogo/repository-standards/pull/805),
reviews the inherited greedy receipts. Replaying its exact
`15c2c1fee15c66cac73c5aab825b5b53503042b3` source gives 1,418 detected,
42 reviewed and 1,376 blocking occurrences. Those 42 occurrences are eight
identities at each of three commits. This package preserves that separate
review and does not claim its receiving has completed.

The remaining original source is
`8a66f716147604cb2480d91886b415f8c298e343`. Its 545 identities account for
688 occurrences; the actual test merge repeats those same 688 occurrences.
All new findings use `generic-api-key` on physical line 1. Different matched
values on that line retain separate exact identities.

## Original byte bindings and source-role classification

All eight files are under
`conductor/tracks/qualification-system_20261229/evidence/prompt-receiving-20261230/`.

| Original file group | Files | Exact source identities | Occurrences |
| --- | ---: | ---: | ---: |
| Wave base, rubric, pairs and rank `manifest.json` files | 4 | 4 | 4 |
| Wave base `tokenization.json` | 1 | 121 | 222 |
| Wave rubric `tokenization.json` | 1 | 180 | 221 |
| Wave pairs `tokenization.json` | 1 | 128 | 128 |
| Historical replay `run-52736793503/native-run.json` | 1 | 112 | 113 |
| Total | 8 | 545 | 688 |

Every complete file was independently compared byte for byte with the supplied
original ZIP member. The record pins the archives, member paths, Git blobs,
complete-file SHA-256 values, sizes and finding fingerprints. The largest
source file is 103,800 bytes. None of these original files was reformatted,
redacted or regenerated.

The source-role evidence has three distinct bases:

1. **Four manifest values were recomputed.** Hashing the exact supplied
   `tokenization.json` bytes reproduces each manifest value. Hashing that
   value's UTF-8 representation reproduces its finding fingerprint.
2. **540 token-vector identities have immutable producer provenance.** The
   historical `tokenize_bundle` function at `5283a57a15b4ccd49cf71257a57f9d15f67b8011`
   and wave `count_prompt_tokens` function at `35af8227bc62824fd2170e3965dbfaaa98e7fe7c`
   write these fields directly from SHA-256 of the serialized local tokenizer
   response's bounded integer vector. The original receipts retain the digest,
   token count and prompt identity. These fields record content integrity and
   have no authentication role in those immutable producer functions.
3. **One identity is the public model-asset declaration.** The historical
   receipt value equals `RUNTIME_REFERENCE.model_asset.sha256` in the exact
   original `liquid_issue_canary.py`. It identifies the declared
   `d1-2B-Q4_0.gguf` asset, not a credential. Its two detected occurrences still
   share one complete finding identity.

The supplied archives do not retain the ordered historical token arrays or the
GGUF asset bytes. Their checksums were **not independently recomputed** here.
No unknown inputs were recovered or reconstructed. No retokenization, model
execution, response scoring or credential use occurred. Original writer and
archive provenance establish the narrowly reviewed noncredential role; they
do not establish runtime fidelity or model correctness. Independent source
review accepted this distinction under the existing immutable-evidence
contract. Independent behavioral review of the bounded candidate is complete;
producer and consumer receiving checks remain gates.

## Exact additive admission and finite capacity

Each new original review binds the source commit, complete path, rule, line and
SHA-256 of the matched value. Each copy binding separately binds that original
identity, source commit, complete regular-file Git blob, full-file SHA-256 and
line. There are no exact reviews for the integration or test-merge commits.

The eight complete blobs and mode `100644` are unchanged across source
`8a66f716`, integration `a26e1ec6` and actual test merge `2b69ac7f`. The
checkout is complete, the original is an ancestor, and the test merge has two
parents. The unchanged matcher requires all of that evidence for every copy.
Staged input, new ordinary commits or squash identities, changed files or modes,
changed coordinates, missing ancestry and unreviewed neighbors remain blocking.

| Registry | Preserved parent entries | Added entries | Candidate bytes | Hard limit | Headroom |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exact findings | 460 | 545 | 745,969 | 753,664 (736 KiB) | 7,695 |
| Whole-file copies | 23 | 545 | 571,394 | 573,440 (560 KiB) | 2,046 |

The limits are the smallest sufficient multiples of the existing 16 KiB capacity
step. They are necessary because the closed schema repeats the complete exact
coordinates and explicit copy proof for each identity. This package reuses that
schema and matcher. It introduces no wildcard, field-wide exception, automatic
digest exemption, consumer allowlist or alternative registry.

All 460 parent review objects and 23 copy objects, their order and their literal
serialized bytes are preserved. The first 317,950 and 25,007 bytes respectively
are unchanged; only the final array/object delimiters move after the additions.
The record contains canonical prefix and literal prefix identities. Tests also
preserve the new prefixes without preventing later append-only reviews.

Only the two finite registry-read limits change in `secrets_scan.py`. Source
preimages remain bounded at 1 MiB; raw reports, summary truncation, timeout,
upstream default detector rules and full-history/merge-diff coverage are
unchanged. Tests accept each exact registry bound and reject one byte more.

## Author checks and reproduction

The first eight-test run produced four expected failing assertions: the prior
capacity, missing source reviews and both prior registry population counts.
Original byte verification, field-role checks and native inert refusal controls
already passed. The subsequent focused run passed 23 tests in 22.760 seconds
with zero skips, including the existing merge-copy regressions. These counts
are overlapping development observations, not independent evidence totals.

The first affected-module run reported two failures in the existing GLKVM
current-control check. It correctly rejected the changed scanner and copy-registry
bytes before their explicit transition was recorded. That 125-test failed result
is preserved. The original GLKVM and PR805 review records remain byte-identical;
the new record chains the prior reviewed identities to the two current identities
and explains both changes. The original control assertions still verify the
complete historical chain and exact current bytes. The repaired 12-module run
passed 125 tests in 68.419 seconds, with 24 optional historical-source skips.

Independent review passed the same 23 focused tests in 25.132 seconds with no
skips and the five transition/registry checks in 0.271 seconds. It found no open
substantive source or behavioral issue. The record distinguishes these independent
observations from author execution.

Complete documented discovery ran 5,169 tests in 325.774 seconds: 5,001 passed,
165 skipped, two failed and one errored. All unsuccessful cases are in the
unchanged `test_offline_dlp_socket_contract` module: this executor denies
`AF_UNIX` socket creation with `EPERM` before the intended bind/chmod behaviors.
The six-test module independently reproduces the same two failures and one error.
No test is weakened or skipped for this limitation; this is **not** a clean full
validation pass. Hosted full validation on a capable runner remains required.
An earlier discovery was stopped after the control-binding gap was identified;
the reported complete discovery was restarted against the repaired source.

The exact-base changed-path preflight passes its applicable stdlib-test,
producer-pin, Conductor, compile and diff checks. Conductor installation and
the existing privacy track context check also pass. The source scanner changes
remain exactly the two reviewed finite-capacity literals.

| Native Gitleaks check | Detected | Reviewed | Blocking |
| --- | ---: | ---: | ---: |
| Original source, new reviews withheld | 688 | 0 | 688 |
| Original source, candidate | 688 | 688 | 0 |
| Actual test merge, new copy bindings withheld | 1,418 | 730 | 688 |
| Actual test merge, candidate | 1,418 | 1,418 | 0 |

The real scanner also retains blocking of inert staged and unobserved ordinary
occurrences and an unreviewed neighboring finding. Existing regression controls
cover every identity coordinate, whole-file changes, modes, ancestry, source
size, malformed registries and missing objects. No production match serves as
an inert fixture or appears in the public output.

With a complete public models_lang checkout containing the pinned source and
test merge, and the checksum-verified Gitleaks 8.30.1 binary:

```sh
PYTHONPATH=scripts:tests \
GITLEAKS_BINARY=/absolute/path/to/verified/gitleaks \
MODELS_LANG_PROMPT_REVIEW_SOURCE=/absolute/path/to/models_lang \
.venv/bin/python -m unittest \
  test_secrets_models_lang_prompt_source_review \
  test_secrets_merge_copies -v
```

Without the optional exact source or binary, the corresponding tests explicitly
skip; offline structural checks do not become native scan receipts.

## Receiving boundary

The candidate is based on the reviewed PR805 source above. That dependency's
current-main reconciliation and protected receiving remain owned by its
integrator. Reconcile this package normally after the dependency is received;
preserve all parent decisions and rerun the applicable checks on the final tree.
Required clean hosted full producer validation, final-tree rechecking, hosted
checks, protected producer receiving, the actual immutable consumer pin and a
fresh consumer privacy check remain gates. The bounded independent review above
does not substitute for those receiving observations.

The result covers the observed submitted range. Other historical receiving
identities, including the older native-run receipt outside this range, remain
outside this review. No all-reachable-history clearance is claimed. Original
failed runs, binary-coverage limitations, native model failures and task
qualification boundaries remain intact.
