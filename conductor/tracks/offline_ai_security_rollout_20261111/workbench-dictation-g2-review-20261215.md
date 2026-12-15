# Workbench Dictate preparation source review — 15 December 2026

Status: **code-control review complete for the frozen fixture-corrected receiving source;
central reception and exact consumer qualification remain pending**. Engineering
closure and clinical G2 remain open. This note approves neither a release nor a
replacement for a recorded failed attempt.

## Source and controls

This review initially covered Aegis Workbench `d7cf9ceeff5ed164d4ba7916fc7f0f3d17253cea`.
That original clean tracked source has normalized SHA-256
`c47d41574c82b2188807d486baea3a0ff2aa50bee11a8ae780992e4514642a4d`.
All tracked files contribute to this identity, including Conductor, documentation
and evidence files. Only the exact central workflow SHA in
`.github/workflows/offline-ai-security.yml` is normalized. The active combined
source below stays frozen apart from that caller pin. Candidate
execution receipts and receiving confirmation stay external or in PR metadata
for this phase. A later engineering closure or archive changes the tracked
source and needs its own exact-source review; T4 is not predeclared complete.

The unchanged strict OpenGrep 2.0.0 executable, SHA-256
`37e93f4da5fd04a18c5c1febbdd12f7e98dfccd4d0c9cf2593bcb25eeb462da0`,
ran once on d7 with the existing strict/no-suppression/intrafile flags, 30-second rule
limit and 600-second process limit. It completed in 3.315 seconds with exit 1,
20 findings, 133 targets and zero scanner errors. Exit 1 records detected findings.

The rule digest remains
`06e57369245d8895b85feabb8b936151c4233071edc81a5f9f47d193592636c0`;
the checker remains
`3e7bdfd95947f5ab244fa8c9b3572142dd95499549a4d48d875e57d27580c9d4`.
The complete target digest is
`64cd0e6e02b61c38aa38dd4f113911e98a0832772ce2ae6c3b7f7ee2b33d7099`.
The private report digest is
`7be2e5af694a2774acfb2f55c87c6c260b00badb5241ce6c8500170c67a9b84c`.

## Combined export and licence review

The preceding frozen combined application source was
`1e92f09f34ffffe4f4d452d9c4ca5cb18240ee90`, tree
`35be1912b6627e7c55abf633677e1ffaf3bf4e02`, with d7 and the reviewed PR153
candidate `c4d743eb9e0ba2422040773284bf893abae3154e` as parents. Its clean
normalized source is
`eb7d8be264a04c39b8eebf44e911721d660dfcefc0b3c94da1c61124b9975629`.
PR153 was independently received as
`4b70cf8671d2cbc76fd4b073c3b0c6d78218b15d`, tree
`e26064965d97af000c2406f80201e2c065510038`, identical to the adopted c4 tree.
This history observation does not change the frozen combined application bytes.

The retained strict d7 report is reused only after independently comparing every
one of its 133 target files with both committed and checked-out combined bytes.
All are identical. None of the 23 changed paths is a scan target; no ignore file
changed and no Python, JavaScript or TypeScript source file was added. Rules,
checker, target digest and all 20 disposition entries remain verbatim. The old
source receipt rejects the combined tree. The updated exact matcher reports
20 reviewed and zero blocking; all seven mismatch/incomplete-evidence probes
still reject. This is unchanged-scan-input revalidation, not a newly executed
local OpenGrep scan. A fresh actual hosted consumer scan remains mandatory.

The export changes were reviewed separately. Archive-local Git attributes omit
four historical machine-evidence groups from repository and subtree exports,
while preserving their original records in Git. The exported review notes lose
machine-local paths; this does not establish general anonymisation. Four exact
module-relative LF rules preserve Archive's licence, speech lock, evaluation
plan and notice as their existing Git bytes. The new regression compares both
export roots with Git blobs, avoiding a matching-CRLF-checkout false assurance.
The provider, model, native patch, browser controls and supplied Windows-runtime
licence are separate unchanged inputs.

The first paired software candidate remains historical. Its full Workbench
manifest includes the excluded records, and both packages carried Archive's
licence in CRLF form; the standalone allowlist contained none of those records.
A corrected pair therefore needs a new source-bound package and fresh existing
software qualification. Five prospective documentation/planning updates keep
T4 and G2 open and preserve the frozen comparison procedure. The required second
ordered CPU comparison stays separate from the first; no pooling, selected-best
result, new acceptance threshold or documentation-model diagnostic rerun is
introduced. The original recording packet, workbook and saved handover remain
historical until a verified replacement handover is issued.

## Diagnostic repair and fresh scan

The preceding diagnostic application source was
`23ffbdef2d455c8cc592c860c5e89d0a81053638`, tree
`3b563c5d69110c4e385f4181ef5da50dad82b2b2`, with parents
`1e92f09f34ffffe4f4d452d9c4ca5cb18240ee90` and received PR153
`4b70cf8671d2cbc76fd4b073c3b0c6d78218b15d`. Its clean normalized source is
`c7a888b5dacd41ec30d72734ecbe2b762f1ad0dfc513132f471d16a628fb7fbb`.
The eight changed paths contain two qualification helpers, their two tests and
four prospective diagnostic/planning records. Target membership is unchanged;
131 target files are byte-identical to the preceding source. The two changed
targets are `scripts/qualify_dictation.py` and `scripts/compare_dictation_cpu.py`.
Their changed input bytes require a new scan; the old report is not reused for
this source.

The same hash-verified OpenGrep 2.0.0 executable and unchanged rules/checker ran
the complete strict profile once on this clean tree. It completed in 3.247
seconds with exit 1, 133 targets, 20 findings and zero scanner errors. Source
identity was checked before and after scanning. The fresh private report
SHA-256 is
`61dc2842198dd7943800c3d1e4fa39a9389615afe45d2b226b18e41963d3c5c9`.
All 20 actual finding coordinates and disposition reasons match the preceding
review verbatim. The updated exact-source matcher reports 20 reviewed and zero
blocking findings. Rules, checker, target membership and normalization remain
unchanged; this does not establish complete detector recall.

The diagnostic delta was reviewed separately. On a failed child invocation,
the existing wrapper now retains the exit code, measured elapsed time and only
an explicitly allowed error category. Recognition requires exit 2, empty
stdout, at most 256 stderr characters and the CLI's exact single-line error
format. Unknown, extra or private output is classified without copying it.
The comparison records these value-only fields and re-raises before a second
attempt. No captured stdout, stderr, command, recording path or transcript is
added to the diagnostic receipt. Successful parsing, nonzero rejection,
fixture/model/settings, order, source patch, inner 300-second ASR limit and
outer 600-second process limit remain unchanged. This is qualification
observability, not an application ASR or scoring change.

Seven fresh negative receipt probes reject changed source, rules or targets,
missing, duplicate or extra findings, and scanner errors. The five existing
source-binding tests passed under supplemental Python 3.12.16. The Conductor
check initially could not run because its pinned submodule was absent; after
preparing the unchanged exact submodule, the check passed. These focused
results do not replace the required complete hosted Python 3.15.2 policy gate.
The earlier local nonpass and interrupted suite remain recorded below.

Replacement operation
[49546006465](https://github.com/edithatogo/aegisworkbench/actions/runs/49546006465)
at the preceding 1e92 source remains failed. Its native preparation, repeated
standalone assembly and relocated native/browser qualification passed before
the conservative comparison child returned exit 2. The retained evidence did
not establish that child's inner error or elapsed time. It did not reach the
dispatch comparison, paired Workbench qualification or candidate upload. The
failure index SHA-256 remains
`6b8d8205344f86bd7b660b821378422160ad9ca999a80f1d42d71486ccbff5bd`.
The prospective repair authorizes one subsequent source-bound operation with
every existing limit and acceptance assertion preserved. Another failure ends
candidate attempts in this lane. Neither this code review nor that prospective
operation supplies actual-device, microphone, representative-corpus,
specialist or owner acceptance. G2 remains unchanged and open.

## Test-fixture corrected receiving source

The active frozen application source is
`27e659f531cdcd6c10fcc40f055e3e2c796ac31b`, tree
`561217153a6a517a9e4c6be0e46d64c06a645e85`, with sole parent 23ff. Its clean
normalized source is
`0f67155a2504a7e559e15893e740e3ecf5bc75264da48111fe309e21d4a5fb61`.
Every one of the 133 actual 23ff scan inputs was compared against both the
committed and clean checked-out 27e bytes; all are identical. The four changed
paths comprise one test and append-only protocol, review and ledger records.
None is a scanner target. No ignore control, target membership, rule, checker
or runtime source was added or changed. The actual 23ff report is retained and
reused on that complete byte comparison; no new scan is claimed for 27e.
The stale 23ff receipt rejects the new all-tree fingerprint. The updated
receipt retains every disposition verbatim and matches all 20 findings with
zero blocking findings. Fresh hosted consumer execution remains required.

Operation
[49553079013](https://github.com/edithatogo/aegisworkbench/actions/runs/49553079013)
at 23ff failed its synthetic comparison regression before native preparation
or any real ASR. The global subprocess mock saw two calls where the test
required one. Actual failed-run mock arguments were not retained. Pinned
CPython source supports a possible live `platform.machine()` subprocess
fallback; that exact invocation remains an inference. The isolated repair
adds only a synthetic `AMD64` machine beside the existing synthetic Windows
system. Every assertion, including the one-call check, is retained. Production
helpers, native recipe, model, workflow, settings, process limits, order and
success-only upload gates remain unchanged.

The new prospective protocol explicitly records the test-only continuation
after this pre-native failure. It permits one execution of the corrected
tests and the still-unexecuted native diagnostic operation, preserving both
failed workflows. It authorizes no retry or selection of a failed native
measurement. The original G2 requirements and owner acceptance remain open.
The prepared central 23ff commit was never published; its scan and review
remain retained, not relabelled as an actual 27e scan or a receiving pass.

## Reconciled local flows

Nineteen received dispositions retain their exact coordinates and reasons.
Their containing files are byte-identical to received Workbench `069f2e6`.
The remaining Dictate fetch statement is also byte-identical, but moved from
41:28–43:50 to 43:28–45:50 after two UI control lines were added. Its refreshed
reason describes the actual prepared-WAV and raw-result download behavior.

The request callers remain fixed `/status`, `/transcribe` and `/format` routes
on the current loopback origin. The server's Host, Origin, bearer-token and CSP
checks remain in force. The fetch helper does not itself declare a redirect
refusal option; the fixed server does not redirect. Explicit prepared WAV and
raw JSON exports use local Blob downloads. Raw JSON preserves transcription
and source provenance, keeps `reviewed:false`, and does not read editor changes.
The separate nonempty clinician-reviewed export gate remains.
Prepared/raw filenames use a normalized-audio hash prefix.

Clear removes page references and revokes the playback URL. It does not erase
saved downloads or establish browser-internal RAM/disk erasure. Downloaded files
remain under the operator's storage policy. Existing explicitly requested
readiness output includes a SID and token metadata; it is not anonymous output.
A review checkbox is not an authenticated signature.

The only added scan targets are `scripts/compare_dictation_cpu.py` and
`scripts/qualify_dictation_workbench.py`. Both reuse the existing validated
adapter and pinned public fixture. They introduce no alternative ASR
implementation and accept no arbitrary private recording. The bounded native
process environment fixes `TRANSCRIBE_BACKENDS=cpu`; the general
`max_output=None` path is unchanged. Verified local assets and a restricted
environment are not an OS or network sandbox. The dispatch-only CLI initialization
patch remains explicitly disclosed in provider provenance.

## Validation and preserved failure

The exact-source receipt matches all 20 current findings with zero
blocking findings. Seven negative probes rejected changed source, rules or
targets, missing, duplicated or additional results, and scanner errors. Independent code-control review traced all 20 current flows and confirmed the
changed disposition. This is an independent agent review, not human clinical
adjudication. The five existing Archive source-binding tests passed locally on
Python 3.15.3.
These focused tests do not replace the complete central Python 3.15.2 suite
or actual hosted image qualification. No rule, checker, normalizer, selector,
permission or scanner-scope change is proposed.

Before the received-base update, the required complete local suite was run
on central base `157e069` with the hash-verified Python 3.15.2 runtime and the
repository's hash-locked tooling: **2,467 tests in
155.240 seconds; 8 failures, 21 errors and 66 skips**. All 29 nonpassing test
identifiers match the previous retained local run exactly. The current errors
again include the runtime guard and Unix-socket EPERM, with their follow-on
assertions. This local interpreter is 84,265,616 bytes, above the unchanged
64 MiB runtime limit. No limit, test or skip was changed. The full local gate
remains nonpassing; a fresh passing hosted gate is required. The private full
log SHA-256 is
`635eefc32781c1d49c2e498a532924a4b306a0fd4316c686d2314355bdbe598e`.
The installed, pinned Conductor check passed for this track. Optional tool/model
skips are not executed scanner controls.

After that base reconciliation, the installed Conductor check passed again.
The complete suite was started on the exact received base with the same
Python 3.15.2 runtime, but its process ended with exit -9 after 71.849 seconds
as the executor disconnected. It produced no unittest completion summary and
did not reach the configured 600-second limit. The partial log SHA-256 is
`42acf64ddaf68c9414001d4c43301fcd5ab8de0ad4b7b23f7c2ed92b5b09aa46`.
This interrupted attempt is neither a local pass nor evidence of a new code
failure. It was retained without a blind retry. Fresh complete hosted policy
qualification remains required.

Workbench [run 49534888757](https://github.com/edithatogo/aegisworkbench/actions/runs/49534888757)
(job 152508509362) at `61f49e3b795c830fdec12d270e109dfd77335169` remains failed.
Its scanner image passed all eight actual controls. The application scan then
rejected the stale receipt: `scope_changed`, 20 detected, zero reviewed,
20 blocking, 133 targets, exit 2. ZIP 16875554857 has SHA-256
`0471ae535c3545aac5b0b6e9b0038b89a1396d465844b690de84a4710752e4d4`.
That workflow retains the coarse summary and scanner receipts, not the temporary
raw application SAST report. No exact old coordinates are inferred from the ZIP.

## Receiving and limits

The base was reconciled with received central
`8824b1c2d2b1ee9342b330f72d59a6be363f6883` before publication. Its self-binding
workflow and selector are received base content and are not edited by this
four-file review. The selector validates the clean committed HEAD, so this
review needs one source commit and no internal pin-only commit. The earlier
unreferenced source/pin objects were never attached to a branch or PR. Preserve
the beta history and require actual hosted identity, policy, image and consumer
checks before reception. Consumer repinning waits for the qualified received
policy; no inferred workflow identity substitutes for observed execution.

The first published head `a908144281bf477c3a0e482fe444027528e3c717`
passed the complete hosted policy gate: 2,475 tests in 95.889 seconds,
66 skips and no failures or errors. Both hosted image jobs executed all eight
controls and their fresh artifact bindings were verified. These results apply
to that historical head, not to a later merged tree.

During qualification, main advanced through PR489 to
`262e21910c84712a7caf40861e4c614ab584b3f6`. This review merges that received
history without rewriting it. Its explicit failure exits in the reusable
workflow, matching selector and tests are preserved byte for byte, along with
the Windows export and beta review history. That immutable policy remains
available for the separate Workbench PR153 source
`2c20bd00a4a04d0b161e07ef94a4fea5820a8a7dc0fde68b205421a66a71528b`
and its 131 targets. This new policy revision retains the independently
reviewed d7 source and its 133 targets; it does not extend either review to the
other consumer. Intermediate head
`cb87c3c953ec4602795097c6cc59aee7498a6c94` and its qualification remain bound
to the earlier d7 receipt. This later receipt updates only the source fingerprint
for the explicitly reviewed combined application above. Its new central tree
requires fresh complete hosted policy, image and receiving checks before the
Dictate consumer advances. Earlier qualifications are not relabelled.
The subsequently received central base
`57ae9bfef3a36479b2ee1dc6f4f581e58ffde4cc` is merged without altering its
four unrelated canary-workflow consolidation paths.

Historical head `4bbca9213e095bdadcbedd9278ee2a0b32df0e71`, bound to the
preceding 1e92 source, passed all 21 emitted checks. Its complete hosted policy
suite ran 2,475 tests in 143.997 seconds with 66 skips and no failures or errors.
Both fresh image artifacts and all eight actual controls per image were
verified. The main image retained 220 all-layer vulnerability matches; Dapane
retained three matches with their exact recorded backport dispositions.
Raw review-pending and release holds remain in force. Those results are not
relabelled for this diagnostic source or the next central head.

This forward reconciliation preserves received central
`c90ac14df0e3bb524fac302fa0e540b6c796068d` and its ancestry, including the
previously reviewed `24100b7d9b632d8837c7e2aa3f091ed76c505722`. Its 18 changed
paths since 57ae concern validation primitives, coordination helpers/tests,
unrelated canary/conflict-reconciliation workflows, registry evidence and the
received parallel policy runner. None overlaps these four review paths or
changes the offline scanner inputs. The received changes are preserved without
edits, including the canonical full policy runner with four workers. This
newly combined central head requires its own complete hosted policy and actual
image-control qualification. A fresh hosted consumer scan and actual receiving
identity remain required before advancing the consumer pin. Subsequent
unrelated main movement is not silently represented as qualification of
different bytes.

The executor disconnected after the actual scan, 27e input comparison and
local preparation, before publication. The four files were reconstructed from
immutable published 4bb content and the reviewed bounded edits. All four
intermediate 23ff file hashes matched their already recorded local values;
the final 27e receipt also matches its recorded hash. Publication uses the
verified GitHub objects and a leased forward ref update. No local complete
suite pass or saved post-disconnection filesystem record is claimed; the
new head's complete hosted qualification remains mandatory.

## Receiving conflict with the keyboard-focus source

The published central head `ece0864c8c10e0117eba394231c3c9220f89abfe`
passed all 21 emitted checks. Its canonical hosted policy run completed
224 of 224 modules, 2,536 tests and 66 skips with no failures, errors, crashes
or timeouts. Both actual image artifacts and all eight controls per image
were independently bound to their sources and evidence. Main retained 220
all-layer advisory matches; Dapane retained three matches and their exact
recorded backport dispositions. Existing raw review-pending and wider holds
remain. These results stay attached to ECE and do not qualify a later tree.

Receiving then encountered actual server rejections: the merge method was
rejected by linear-history policy, and the following squash attempt was
rejected because the base had changed. The new received base is
`c831a90a98f97055089675212e1309fd48633717`. A three-way reconciliation from
the shared c90 base conflicts only in the source-bound Archive receipt.
This refresh addresses that actual conflict; it is not a qualification reset
solely because an unrelated base advanced.

Received PR499's [keyboard-focus review](workbench-keyboard-focus-20261215.md)
covers separate Workbench `a7faddfefd7eef6b01f279229c599b0b672f01b9`,
normalized source
`a3f5b36821094c6d1fb79cd5831a46f584281216e8634030a61725c672e0cd71`,
with 131 targets. Its browser-summary span is 219:9–222:111. Frozen 27e has
133 targets and the independently verified span 205:9–208:111. A receipt
cannot describe both source identities or borrow the other source's coordinates.
The exact 27e receipt therefore remains unchanged, SHA-256
`446cd8d398ae551c8b1c999e98eade5b45ba4325c2339ab5494f09a47c5c56a2`.
The immutable c831 policy and its keyboard-focus review remain available for
that separate source. This new revision does not extend or overturn that review.

Every other received c831 file, including the keyboard-focus note, Pelican
review records and their tests, is preserved byte for byte. The existing Dictate
index entry is already at its Workbench-specific anchor and required no move.
Application 27e, its 133 scanner inputs, all 20 dispositions, rules, checker,
workflows, settings and G2 requirements are unchanged. No scanner or native
operation is repeated for this reconciliation. The new central head requires
fresh complete hosted policy, actual image-control and receiving checks; the
eventual squash identity and consumer execution must be observed separately.

This source review does not establish complete detector recall, interception
of every output, vulnerability disposition, scanner redistribution, isolated
runner registration or a product release. Clinical G2 still requires actual
managed-device/microphone acceptance, representative licensed documentation
recordings with independent references, specialist adjudication and the owner's
acceptance decision. Public-fixture software results do not satisfy those gates.

## Receiving the separate keyboard-routing correction

Central head `5a0411cc15bf856d5b1939833656fd81e1a0d1ba` passed all 21
emitted checks. Its policy run tested GitHub merge
`1fea453b9de4e33287ac2af5c606d47bf5bc45a2`, tree
`2cd2c08d46678fba1acb9ac2dd3b111491cdee4a`, combining received 44d with
5a: 225 of 225 modules, 2,539 tests, 67 skips and no failures, errors,
crashes or timeouts. The two image jobs separately qualified their explicit
producers, 5a and pinned Dapane bd1, with all eight actual controls each.
Their fresh evidence retained 220 and three all-layer matches respectively,
zero ignored matches, and the exact three Dapane backport dispositions.
Those receipts retain their original source identities and wider holds.

The protected squash then failed with an actual merge-conflict response after
main received `c9b75bc61ea261a1c30d6778ea6d4d6e1a2585d5` (PR502).
That received correction changes only the separate keyboard-focus review note
and its consumer source digest. It covers Workbench
`203cae08d39bb76124d4fc87f1efbbd32501bc11`, normalized source
`068a02fd9e4ef59b00c8d946896289bd77d75d7f06393f1bb2aa40852bb7a31e`,
with 131 targets and the previously reviewed keyboard-source coordinates.
The immutable c9 policy remains available for that source. Its complete updated
note and all other received files are preserved. This forward reconciliation
resolves only the conflicting active receipt to the unchanged 27e binding;
it does not reinterpret or reverse the separate keyboard-source review.

The complete offline security subtree and image workflows are byte-identical
to 5a after that resolution. The verified 5a image evidence therefore remains
relevant evidence for those unchanged components, with its original producer
identity. It is not relabelled as a new-head execution or used to suppress a
required check. The current image workflow triggers on the receipt path and
selects the new immutable head; it provides no existing evidence-reuse mode.
The changed-head qualification required by AGENTS and all emitted hosted
checks remain mandatory before reception. No scanner, model or native dictation
operation is repeated for this central conflict resolution. Application 27e,
its 133 targets, all 20 dispositions and the original open G2 gates stay unchanged.

## Combined source after actual keyboard-correction reception

Workbench PR154 was actually received as
`ad15edcee288ecec70b157e6a428fc21595fbd6e` after central b522 was published.
The new clean consumer is `381abc257c5de93e992e8f34794e082bccb87bcd`, tree
`3e305d3faf3dece42e9bfc6e5ec522623b8c622b`, with parents frozen 27e and
received ad15. Its normalized source is
`96ab85ba36b0fa9917a0e2ee1df21d74900479d1731c2ced286125a2d5b3b863`.
Only five incoming paths differ from 27e: the reusable caller pin, received
verification history, Workbench UI script and HTML, and its browser
acceptance runner. Standalone Dictate, shared speech/provider/model files,
frozen evaluation protocols and G2 requirements are unchanged. The qualified
27e software candidates remain evidence for their original packaged source;
this merge does not relabel them as packages built from 381abc2.

A fresh actual OpenGrep 2.0.0 scan used the unchanged strict, suppression-disabled,
intrafile-taint command, rules and checker. The reacquired executable matched
its original 161,274,624-byte pin and SHA-256
`37e93f4da5fd04a18c5c1febbdd12f7e98dfccd4d0c9cf2593bcb25eeb462da0`.
The scan completed in 3.659 seconds with exit 1, 133 targets, 20 findings and
zero scanner errors. Clean normalized source was checked before and after.
Report SHA-256 is
`d1cdbd78251030e8663306c26f54b096498fe7a729d66effaabbb8b021590bdd`;
the target digest remains
`64cd0e6e02b61c38aa38dd4f113911e98a0832772ce2ae6c3b7f7ee2b33d7099`.
Rules remain `06e57369245d8895b85feabb8b936151c4233071edc81a5f9f47d193592636c0`
and checker remains `3e7bdfd95947f5ab244fa8c9b3572142dd95499549a4d48d875e57d27580c9d4`.

Direct committed-byte comparison confirms 131 unchanged targets and exactly
two changed inputs: `ui/app.js` and `scripts/workbench_browser_acceptance.cjs`.
The UI change preserves focus on the active, available action during a request;
the existing `perform()` busy guard still refuses repeated execution before
invoking the action. It adds no endpoint, download, storage or logging sink.
The browser test holds only the exact loopback `/api` request inside its single
context route, after the existing origin rejection, releases it in `finally`,
and verifies two Enter presses produce one request while focus is retained.
External-navigation rejection and fixed diagnostic output remain intact.

The only reported coordinate change is that runner's summary, from
205:9–208:111 to 219:9–222:111. Its exact span bytes, and all other 19 reported
spans, are identical. The same 20 disposition reasons remain applicable;
only the source digest and those two line numbers change in the receipt.
The old receipt blocks all 20 findings. The current receipt matches all 20
with zero blocking findings. Altered source, rules and target scope each block
all 20; missing findings and scanner errors are rejected; duplicate and extra
findings each produce one blocker. No target, rule, suppression or permission
was broadened to obtain these results.

Received keyboard-review history and all previous failed and passed attempts
remain intact. The b522 qualification stays attached to its original 27e
binding. This new central source requires complete fresh hosted policy, actual
image-control and receiving checks, followed by the fresh consumer scan using
the received policy. No local full pinned-runtime pass, new native operation,
clinical accuracy approval or G2 completion is asserted by this source review.
