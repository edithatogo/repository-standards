# Workbench Dictate preparation source review — 15 December 2026

Status: **code-control review complete for the frozen first receiving source;
central reception and exact consumer qualification remain pending**. Engineering
closure and clinical G2 remain open. This note approves neither a release nor a
replacement for a recorded failed attempt.

## Source and controls

This review covers Aegis Workbench `d7cf9ceeff5ed164d4ba7916fc7f0f3d17253cea`.
The clean, unchanged tracked source has normalized SHA-256
`c47d41574c82b2188807d486baea3a0ff2aa50bee11a8ae780992e4514642a4d`.
All tracked files contribute to this identity, including Conductor, documentation
and evidence files. Only the exact central workflow SHA in
`.github/workflows/offline-ai-security.yml` is normalized. The first receiving source stays frozen apart from that caller pin. Candidate
execution receipts and receiving confirmation stay external or in PR metadata
for this phase. A later engineering closure or archive changes the tracked
source and needs its own exact-source review; T4 is not predeclared complete.

The unchanged strict OpenGrep 2.0.0 executable, SHA-256
`37e93f4da5fd04a18c5c1febbdd12f7e98dfccd4d0c9cf2593bcb25eeb462da0`,
ran once with the existing strict/no-suppression/intrafile flags, 30-second rule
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
other consumer. The combined central tree requires fresh complete hosted
policy, image and receiving checks before the Dictate consumer advances.

This source review does not establish complete detector recall, interception
of every output, vulnerability disposition, scanner redistribution, isolated
runner registration or a product release. Clinical G2 still requires actual
managed-device/microphone acceptance, representative licensed documentation
recordings with independent references, specialist adjudication and the owner's
acceptance decision. Public-fixture software results do not satisfy those gates.
