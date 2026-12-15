# Workbench attended dictation local-flow review — 15 December 2026

Status: **reviewed source proposal; central and consumer receiving gates open**.

The owner's instruction to continue [Workbench PR 147](https://github.com/edithatogo/aegisworkbench/pull/147) covers this bounded receiving-control repair. Its final consumer source is `5c9dc7424a979a134f33afdd80b9a798c9a20866`, tree `f0762e92042394cc1ebc04587ec7c55ebdebb94e`. The dictation workflow transcribes selected documentation using a fixed local transcribe.cpp provider; it does not interpret the documentation. Source, native/browser qualification and remaining accuracy/device acceptance belong to the consumer's existing Archive track.

## Scope and acceptance

One writer owns the consumer-specific `security/offline-ai/.opengrep/archive-local-flows.json` receipt and this note/index link. The scanner, rules, source normalization, target-set binding and blocking behavior are unchanged. The central base is `57361753585f606546b32b3c3d5d300578686871`; the only observed open central proposal, PR 446, owns unrelated Go dependency work.

- [x] Reproduce the source-bound failure and inspect the existing receipt.
- [x] Run the exact pinned scanner and its positive/negative fixtures on the frozen consumer source.
- [x] Review every reported local flow and independently review the new dictation flow and export boundaries.
- [x] Bind the reviewed coordinates to the exact source, rules and target set without suppressing findings.
- [x] Run the required complete central policy suite, preserve its environmental failures, and independently recompute the source/rule/target/coordinate bindings.
- [ ] Obtain passing full hosted policy validation on its pinned setup-python runtime before reception.
- [ ] Publish reviewed central source, then a descendant changing only its immutable runtime policy pin; qualify the hosted source/image gates.
- [ ] Repin only the consumer's central workflow SHA and verify its exact receiving checks. Do not infer deployment or dictation-accuracy acceptance.

## Reproduced failure and source identities

The [failed consumer job](https://github.com/edithatogo/aegisworkbench/actions/runs/49462341698/job/152262230020) completed scanner preparation and Archive application controls, then reported `scope_changed`: 19 detected flows and 19 blocking. The existing receipt was correctly bound to consumer base `c6a4a563287274d51e868e905fc98005ee3ce830`, normalized source digest `9dfd892691f687c540781e4ab98689c35f7a306285db6fc896dd1d675c146d64`. It could not authorize the new source or expanded target set.

The final local development scan used the unchanged central strict command: `scan --strict --disable-nosem --taint-intrafile --timeout 30 --config RULES --error --exclude .git --json .`. OpenGrep returned 1 with 19 findings, zero errors and all 130 selected files scanned. Its existing positive/negative fixture verifier returned 0. This is actual local scanner execution, not isolated-image qualification.

| Identity | SHA-256 |
| --- | --- |
| OpenGrep 2.0.0, 161,274,624 bytes | `37e93f4da5fd04a18c5c1febbdd12f7e98dfccd4d0c9cf2593bcb25eeb462da0` |
| Rules | `06e57369245d8895b85feabb8b936151c4233071edc81a5f9f47d193592636c0` |
| Final normalized consumer source | `04a45eb55c26c75302fbe72b7e0ec70854279ea5ee2b7e4479d31f14a8dc93ca` |
| Complete selected target set | `12e57d1b61dd8f4df2376143e0a6b899b19e44c925a4484fddbb5f345fa3552e` |
| Private final scanner report | `fb32a961c01da81189333a0ad11e2c70364c5d9484c9ea122bd98aeed9d858a0` |

The binary identity comes from the existing central `provision/sources.json` pin. Raw reports remain outside Git and public artifacts. Only coordinates, rationales, counts and identities are recorded here. The final findings and target set exactly match the earlier independently inspected consumer source `64956e9c8a1799a05502e58f1d4104fc623b229f`; its later changes were documentation and evidence. The final source binding was recomputed rather than reusing that earlier source digest.

## Flow review

All 18 previously reviewed flows were inspected again. Fifteen remain in byte-identical files: selected Forge, Knowledge, Motion and Archive CLI output; scoped Archive capture/replay loopback requests; benchmark progress/aggregate output; portable-input receipts; and the synthetic browser test receipt. The three Workbench sinks retain their behavior. Its acknowledged non-sensitive local generation call is unchanged; two local JSON-output coordinates moved eight lines after the separate early Dictate dispatch.

The new `portable/dictation_web/app.js` finding is the common request helper at lines 41–43. Every caller supplies a fixed relative path: `/status`, `/transcribe` or `/format`. Recording contents, returned text and file metadata cannot choose the URL. The selected WAV is sent only after the operator selects Transcribe. Returned text is sent to `/format` only when the operator requested deterministic spoken-punctuation formatting.

The shared server binds `127.0.0.1`, requires exact Host and Origin plus the session bearer token before reading a POST body, permits only those three routes, and implements no redirects. The page supplies CSP `connect-src 'self'`; the request omits browser credentials and cache storage. The helper does not set Fetch `mode: same-origin` or `redirect: error`; this review relies on its actual fixed callers, server behavior and CSP rather than claiming absent controls.

The source review also followed selected-file/microphone preparation, bounded temporary upload, the verified native provider, display and export. Transcript content reaches textarea values and text nodes. Editing clears the reviewed state. Explicit reviewed text/JSON export uses a local Blob download with fixed filenames. It neither posts to an EHR nor executes generated content. The CLI uses a new selected output file outside immutable source/assets and exclusive creation with mode 0600 on supporting systems.

Browser-session Blob data can use browser-managed temporary storage; no RAM-only retention or secure-erasure claim is made. The application adds no browser persistent-storage API or automatic recording/transcript database. Browser and operating-system storage, physical microphones, representative documentation accuracy and managed-device policy require their own acceptance. Independent agents and the root integrator checked the new flow; no blocking source-to-sink regression was identified for these exact bytes.

## Receiving procedure and limits

### Local validation result

The unchanged checker re-executed the strict scan with this receipt and returned `reviewed_local`: 130 files, 19 detected, 19 reviewed, zero blocking, and exact source/target agreement. The receipt SHA-256 is `bd9cfbd0c66049d30a308a733e1bb161cdec159d7c1137eda9b0be9cc96a9544`. An independent agent recomputed the clean consumer tree, normalized source, rule, target and report identities and all 19 unique coordinate tuples. The five existing negative/source-binding tests passed in the full suite; no checker or rule changed.

The required command `PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v` ran on Python 3.15.2 with bytecode writing disabled. It completed **2,393 tests in 82.435 seconds, with 8 failures, 21 errors and 66 capability skips**. This is not a full-suite pass. Every failure/error was classified:

| Existing test family | Observed result | Cause |
| --- | --- | --- |
| Native conflict installation/recovery | 20 errors, 3 failures | The available standalone Python executable is 84,265,616 bytes; the unchanged runtime identity limit is 64 MiB. It is rejected before installation. One follow-on error refers to the consequently absent manifest; failure-injection counters also remain zero. |
| Hosted Python preparation | 3 failures | The same executable exceeds the unchanged 64 MiB preparation limit before target creation and the isolated-startup probe. |
| Offline DLP Unix sockets | 1 error, 2 failures | The executor denies `AF_UNIX` socket creation with `EPERM`, before the normal or injected bind/chmod operations. |

Three representative cases on a separate clean checkout of central base `57361753585f606546b32b3c3d5d300578686871` reproduced all three causes: one failure and two errors. The complete local suite log SHA-256 is `3ebaa9c7f0298b0f8770196d68c3d2788e90016ffcb1380df50e50914023caf6`; the private baseline comparison log SHA-256 is `4aa6ded0f3ebc8e3c50445d470e1722185a6e6b6ec0095acca31200b99d975b8`. No ceiling, test, socket restriction or runtime identity check was changed. Full hosted validation on the existing pinned setup-python runtime is required before reception; capability skips are not scanner-execution evidence.

After source review, publish the central receipt/evidence as source commit **S**. Create a descendant **P** changing only the reusable pipeline's runtime policy SHA to the actual remote **S**. The existing `select_policy.py` ancestor and byte-identity checks must pass, followed by hosted policy/image qualification. A reconstructed or squashed commit needs its actual receiving identity; a local equivalent commit is not a substitute.

The consumer may then change only the normalized central workflow SHA and run its receiving gates. Any other consumer change invalidates this review and requires a fresh strict scan and source/target-bound disposition. The review does not remove findings from scan results, relax tests, replace the scanner or rules, qualify the complete image, accept residual vulnerabilities, register a runner or grant merge/release authority. The wider offline-security track remains open.
