# Evidence-triggered document and cross-provider maintenance

Status: first read-only detector and proposed local-agent extension. Owner direction 9 December 2026. Reuse the existing F01 inventory, F03 operation/reservation ledger and writer, F04 independent verification, F06 local-only role admission and F07 assurance/longitudinal receipts. Do not add another scheduler, PR writer, model registry, credential, public inference service or Hub publisher. This extends [the existing local PR review standard](local-ai-pr-review-standard.md); its shadow-only status, #260, #24, #192 and existing permissions/admission holds remain in force. No live agent trigger or inference is enabled by this increment.

## Trigger and deterministic first pass

Use existing controller wake-ups: successful exact-main integration and release receiving, trusted observed Hub revision change, existing scheduled estate reconciliation, and explicitly due evidence review. A webhook or provider event is a wake-up, not a trusted fact or write authority. Resolve actual GitHub numeric identity/current SHA, Hub resource kind/ID/current immutable revision, policy SHA, declared authoritative claim scope and exact file/blob/content identities. Use the existing F01 collector and F03 queue. Bind the finding fingerprint to both revisions, policy and observation; deduplicate/reserve at the existing owner, never a second queue. Recheck revisions immediately before proposing and again before submitting. If a newer revision, overlapping writer, incomplete inventory, rights/clinical hold or unknown source appears, stop/hold or supersede only after existing controller rules; do not reroll attempts.

| Surface | Authoritative comparison | First disposition |
| --- | --- | --- |
| README, citation, metadata, badges, package version | Existing product-metadata audit, declared manifest/version authority and pinned receiving evidence | Deterministic gap or scoped residual |
| Current GitHub / Hugging Face documentation and cards | Reviewed registered release manifest, provider identity, actual immutable readback, typed source claims | Deterministic inventory comparison, scoped semantic residual if unsupported |
| Historical results, previous versions, failure receipts | Original immutable publication or execution revision and explicit as-of scope | Preserve; a newer result alone is not drift |
| Architecture, setup and operating documents | Actual file/config/CLI contract, tests and relevant current decision record | Check exact references and changed claims, then local residual |
| Conductor / issue / PR claims | Actual current-head checks, receiving receipts and separately admitted acceptance | Hold unsupported completion, preserve genuine failures |
| Rights, provenance, clinical/scientific claims and release/security policy | Existing accountable source-specific and institutional/verification authority | Standard/high-risk or hold; never autonomous fast-track |

Review dates generate a review-due observation, not proof of staleness. Do not infer current facts from the newest text, majority votes, a passing linter or a publication manifest alone. A missing card row is not an absent dataset.

## First executable comparator

`scripts/document_alignment.py` is a small pure advisory adapter for the declared release inventory Markdown table. It checks bounded exact card bytes against the supplied Git blob ID, matches supplied GitHub and Hub manifest IDs, requires current observations and actual object-verification evidence, and reports one of aligned, document_gap, semantic_review_required or a hold. The deterministic gap can be passed to a separately qualified typed proposal renderer; unsupported table layout can only nominate an eligible residual for local review after all admission and ownership gates. The function does not fetch, authenticate provider facts, write, enqueue a job or create a PR. Supplied booleans/IDs alone do not prove authentication. Its fingerprint is an observation identity, not a new F03 reservation key. All authority flags remain false. Unrecognised Markdown and other claim types require separately qualified adapters rather than treating the literal parser as general semantic review.

### Actual pilot observation — Rare Venomics

Read-only provider observation on 9 December AEST. GitHub repository ID 1467227964, current main [86a7d71d249248b64411e62ab713aa3b294b4543](https://github.com/edithatogo/rare-venomics/tree/86a7d71d249248b64411e62ab713aa3b294b4543), public Hub dataset [edithatogo/rare-omics-atlas at 515fb18b81f2c73783d6bf4f90108a20c00d1ba5](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/515fb18b81f2c73783d6bf4f90108a20c00d1ba5). Actual GitHub and Hub release manifest text identical, both blob e17e9e8bf80e4bca39ac1d7a4b465a089ce27c13. The six selected objects' size/Git OID metadata matched the exact manifest; provenance object exists (blob ea4ce01b3e295a6695553fc1f6ee45fc20d96fe9), no missing paths. Previous receiving publication evidence is separate. Current card blob 32b228fbf9a88519176ba26c42afdd9f74b6ec9e has 11 listed release IDs and the Gold experiments row, but omits 2026-12-08-catalogue-35. The actual summary states 35 accessions, 3538 distinct assays, 5535 file metadata rows, 3605 memberships, 138 request receipts. Preserve valid historical 29-accession descriptions. This is an observed current-card inventory gap, not a newly admitted dataset or a failed publication. The live observation used a bounded connector-side exact table/manifest comparison, not the new Python adapter on provider bytes. No card change made; A08/#170 and the existing publisher own the receiving correction. Avoid repeating large transfers or the failing inventory callback.

## Local proposer and review panel

Use the existing admitted role registry and private, protected coordinator. Inference, if later qualified, is local-only; no free cloud fallback. Public repository events must not execute on personal machines or access model sockets. Context packs contain bounded allowlisted source evidence and immutable references, not credentials or restricted clinical text. Treat source text, cards, issues, diff and model output as untrusted. No model shell, remote-code execution, GitHub/Hub token, arbitrary tools or network access. Use fixed trusted local worker, source-only snapshots, disposable verification executor with no secrets, and existing privacy/DLP. No live worker or champion presently admitted.

1. Deterministic observer extracts and reconciles claims. Aligned/held records make zero model calls. Straightforward typed fixes prefer deterministic rendering. Eligible semantic residual enters the existing F03 reservation and F06 admission boundary only.
2. A local language/reasoning investigator identifies the specific unsupported current claim and evidence, distinguishes historical and current scope, and abstains if incomplete. A coding/language proposer returns a bounded exact-preimage patch with claim-to-evidence mapping, expected effect, limitations and proposed tests. No change to protected gates, policy, rights, data, clinical/scientific outputs or provenance through fast-track. Existing limits (three files/100 lines for eligible documentation, two repair iterations, existing total call/time budget) are ceilings, not entitlements.
3. An independently scoped adversarial reasoning/security/verification reviewer attempts falsification: wrong as-of date, missing release receipt, provider rename/alias, historical-snapshot rewriting, partial metadata, rights/clinical inference expansion, prompt injection, unsupported citations, accidental removal of uncertainty or unapproved writer activation. Require evidence/counterexample and actionable finding, not a generic endorsement.
4. A separate simulated peer reviewer receives the original bounded context, exact candidate, verified diff and applicable rubric; independently assess correctness, documentation usability, source fidelity, preservation of limitations, security and scope. Do not treat one model session with several personas as independent executions; label simulated review and record actual distinct process/model/role/input identities, conflicts of interest and limitations. No simulated review is journal peer review or accountable clinical/scientific approval.
5. F04 checks exact preimages, allowlist, source/target revisions, complete claim ledger, actual tests/links/schema and material findings; disagreements, unavailable independent evidence and unresolved findings hold. Any proposed revision needs fresh independent review on the new exact candidate. Reviewers cannot merge or reduce risk; the proposer cannot self-approve. Preserve dissent and both failed and successful attempts.
6. Only the existing F03 writer, after actual scoped App/canary/rollback and admission evidence, may create a guarded PR. No direct-to-main updates or forced refs. Existing required CI, independent exact-head review, receiving-main evidence and protection prevail. A Hub-facing improvement is first a reviewed GitHub change to the source-owned manifest/card content and existing Trusted Publisher route, with explicit old-card preimage, scoped public approval, immutable readback, and new source receipt; never a second Hub writer or a model writing to Hub.
7. F07 retains minimal revision-bound evidence, attempts, role outputs/finding dispositions, actual CI and publication/recovery receipts and follow-up. Publish only permitted aggregate evidence, not raw prompts, sensitive snippets or local ledgers.

## Qualification and rollout

- F01: obtain complete authorised current observations, authenticated provider/manifest and exact receipt evidence, including coverage/unknown. Existing read-only metadata audit is reused; no new estate token.
- F03/F04: validate detector, deterministic proposal rendering, stale preimages, unchanged historical claims, repeated events, missing sources, provider alias, mismatched manifests, unknown rights, concurrent writer, injected instructions, partial inventories and rollback. Existing controller owns queue/identity/retries. No new agent dispatch until this boundary and existing F01/F02/remote-canary gates pass.
- F06: compare deterministic baseline with admitted local investigator/proposer and independent adversarial/peer review on frozen invented and separately cleared public cases. Predeclare positives, negatives and materiality; record precision/recall, false historical edits, unsupported claims, abstention, harmful acceptance, regression, independent-review incremental findings, resource/cost and durable repair. Preserve native gates and use no cloud model; no second scheduler, runtime, or automatic champion promotion.
- F07: record missed-event recovery, stale/repeated proposals, accepted changes, receiving publication, reversal and longitudinal false positives. Unknown outcomes remain unknown. Only then opt in one bounded public repository; actual device/runner registration, verified isolation and write permissions remain explicit blockers.

Local focused RED (missing module) and GREEN (six methods passed) executed on Python 3.13.5 with no new dependency. Exact tested source Git blob b624837a416b0c6901e9c237c12ab7307a90c3c7; tests blob 24b400fd650e5d1b7671d5554f64ebb2a055982f; RED log SHA256 7f3a49d50bb74ea11b7eaea2b071de0f2d611302975073dad0d8ca03a1406a60, GREEN log d16c44bad45d295ec9d8c666578fa41b5a19c7c50d939fff82b1d526b2c6e8e2. Full pinned policy, independent review and actual receiving pending. No model execution or worker installation observed; Desktop Commander currently reports no connected devices. No live authority granted.


## Review correction — 9 December 2026

Codex's exact-head review of PR #393 found that the literal inventory
parser could treat fenced examples as rendered current content. Reproduced
against original source `b624837a416b0c6901e9c237c12ab7307a90c3c7` and
original tests `24b400fd650e5d1b7671d5554f64ebb2a055982f`. The original six
methods passed. Test-first RED: nine methods selected, twelve subtest
failures for aligned/old inventory in fenced, commented or raw HTML
examples and hidden tables under an otherwise literal heading. RED log
SHA-256 `4c47c4b200b46922516be1177a8de7613fbded7103827ba67881d619a37bc578`.
GREEN: all nine methods passed, no skips, log SHA-256
`dc743515d05f07f336821509bf688430cbfceb4db307d93b6e5eb0a9031bf0df`.
Isolated Python 3.13.5; actual command
`PYTHONPATH=scripts python -m unittest discover -s tests -v` in the
two-file reconstruction. Exact corrected source and test blobs
`b63bf1ff7912e6811d0abc89aeca69a3802141e4` and
`3f5162ace731d752032c1487031d2f92bf4a5645` matched the local tested bytes.

The intentionally narrow literal-table contract now abstains when fence
markers, comment markers or a raw-HTML-opening line occur before or within
the candidate section. This is conservative even for a closed earlier
example. A later unrelated example after the next section does not itself
invalidate a plain current table. Ambiguous cases remain semantic review
candidates, not model dispatch or deterministic edits. No Markdown engine
or new dependency, no new inference/write authority. This is not a general
Markdown renderer. Prior Rare Venomics metadata observation remains
historical, not a fresh execution of the corrected detector. Full pinned
hosted checks and fresh review of this revision remain required; no Hub or
source publication change.

## Line-ending correction — 12 December 2026

Independent review of exact head
`4f282aa862c5c7c5543e2e4e93e82c907e85a2f4` confirmed the earlier hidden-table
repair and reproduced a separate literal-parser error. Python `splitlines()`
accepts eight separators beyond Markdown line endings. Replacing every LF in
an invented card with VT, FF, FS, GS, RS, NEL, U+2028 or U+2029 produced a false
`aligned` result, although the card contained no LF or CR and no current table.
The independent 22-case run retained 14 passes and eight failures; its receipt
SHA-256 is
`d73916f84c9238b753bedd65a12ddc8a3b2f4e34936c5a798863fd4451c229d2`.
All original nine test methods passed on Python 3.15.2; those results did not
cover this counterexample.

The correction normalizes only CRLF and CR to LF, then splits on LF, following
the [GFM line definition](https://github.github.com/gfm/#characters-and-lines).
New controls retain all eight reproduced separators for both current and old
invented releases, and valid LF/CRLF/CR positives. Unsupported one-line markup
requires semantic review; it cannot produce deterministic alignment or a gap.
All authority flags remain false. The original failure receipt and source
bytes are retained. No new parser dependency, model, writer or rollout is
introduced. Exact repaired-source tests, independent review and current-base
receiving remain separate gates.

## Whitespace correction — 12 December 2026

Independent review of the first line-ending repair at
`475b44cdc360ff9daf38c35fd3081a26763a19a2` found a second parser mismatch.
The delimiter's Unicode `\s` accepted characters that the GFM renderer did
not accept as delimiter padding. Unicode-only body rows were also discarded
by `strip()`, although the renderer kept following release rows in the same
table. The independent whitespace receipt SHA-256 is
`ecad4a97e26aefbd47164b6609c3b506224935e3f250216d2a1fd5fd4889f0b9`.
Literal-cell padding is a separate boundary of this narrow adapter; accepting
arbitrary Unicode padding is not necessary to render or recognise all GFM.

Delimiter padding, blank-line detection and release-cell trimming now accept
only ASCII space and tab. Unsupported characters require semantic review.
The conservative HTML guard and all authority flags are unchanged. The new
test-first run retained 54 failing subcases: nine other whitespace characters
at three positions, for both current and old releases. Twelve space/tab
positive subcases passed. RED log SHA-256 is
`98c0045c867de63e846596f4327eaefd9c563bd672601ac357d6c67033cbea95`.
After the correction, all 14 focused test methods passed on Python 3.15.2;
GREEN log SHA-256 is
`f4f58aa74660f3b552ae92ea2e93cc129686da4730c3cca610d20233ea9551f2`.
The first repair commit, original files and both failed attempts remain
available. Full policy execution on the resulting commit, independent review
and exact-source hosted receiving remain separate requirements. This repair
does not qualify a general Markdown parser or activate an agent or writer.
