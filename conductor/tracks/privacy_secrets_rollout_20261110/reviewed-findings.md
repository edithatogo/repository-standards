# Bounded reviewed-finding follow-through

Status: implementation and local verification; publication and consumer adoption pending.

The initial rollout exposed two false positives in a public repository's exact
workflow-publication inventory. Independent review established that both matched
values are Git blob identifiers, recomputed from public object bytes, for the
qualified privacy workflow. The [registry](../../../privacy/reviewed-findings.json)
records the immutable finding identities and public evidence. Native repository
scanner handling remains separate.

Owned paths: `scripts/secrets_scan.py`, `tests/test_secrets_scan.py`,
`privacy/reviewed-findings.json`, `privacy/reviewed-findings.md`, the shared
privacy standard, and this track's index/follow-through note. This slice changes
no Presidio recognizer, upstream Gitleaks rule, consumer pin, target ignore
configuration or rollout status.

The [review process](../../../privacy/reviewed-findings.md) requires exact
commit/path/rule/line/value-digest matching and a trusted-source registry.
Malformed or ambiguous metadata fails closed. Staged and unmatched findings
continue blocking. Raw match processing is confined to private temporary files;
public summaries expose counts and safe locations only.

Verification must include exact admission, every identity mismatch, malformed
and duplicate registry data, untrusted overrides, additional real findings,
actual CLI behavior, post-write file permissions and cleanup on failure. Run the
complete existing policy/privacy suites and preserve their actual outcomes.
Independent review is required before proposing publication; fresh hosted gates
and an explicit consuming pin change remain necessary before adoption.

## Local qualification

- The complete suite passed all 99 tests on Python 3.12.14 with real Presidio
  2.2.366 and Gitleaks 8.30.1, with no skips. This retains the existing 84 cases
  and adds 15 admission/privacy-boundary cases with further negative subcases.
- The repository's Python 3.15.1 policy suite passed 99 tests with 24 explicitly
  skipped Presidio cases; the separate supported tooling run supplies those results.
- Ruff check/format and Git whitespace checks passed. The previous pinned guard
  found zero secrets or supported personal identifiers in the staged source patch.
- Independent review accepted the exact-match model and public-object evidence.
  A separate seven-case harness verified actual error/timeout handling, malformed
  reports, unsafe modes/links, real Gitleaks permissions, safe output and cleanup.
- A real full-history scan of the affected public repository admitted exactly
  the two reviewed findings and still blocked an additional historical finding.
  That finding was not automatically imported from its native scanner policy.

These results qualify the local change only. Publication, new-head hosted checks,
consumer pin adoption and resolution of unrelated findings remain unclaimed.

## Native capsule follow-through — 14 November 2026

Chat `01a1d426-0c2d-7ed2-b91a-fa5f2e2c5372` owns the bounded public `tobac`
capsule finding repair in the isolated Git clone
`/Users/doughnut/Documents/repository-standards-privacy-20261114`, branch
`codex/tobac-privacy-fingerprint-20261114`, based on `592903c`.
The managed-worktree request stalled and Git readback showed this clean clone.
Owned paths are the reviewed-finding registry, its review note, the focused real
Gitleaks regression and this handoff. Next, reproduce the historical fingerprint,
verify its public source bytes, exercise a nearby credential control and publish
through the existing hosted gates. The consuming pin and signed receipt update
belong to this chat's separate `tobac` checkout.

The full-history secret scan reproduced six unmatched coordinates. Source review
verified the capsule workflow SHA-256, four `data-sitekey` occurrences in one
immutable HTML blob across two commits, and the release-scanner log digest.
Both retained original logs reproduce that digest. The trusted registry now
contains those six exact identities alongside its two previous entries. The
real full-history scanner reports six detected, six reviewed and zero blocking
findings. The qualified-hash regression still blocks a nearby hexadecimal API
credential, and both SHA-1 and SHA-256 admission controls pass.

Repo-local Python 3.15.2 passed the documented complete policy command, 109 tests
with 24 Presidio capability skips. The real Gitleaks cases executed. The shared
hosted scanner suite supplies supported Presidio execution. Active policy-tool
workflow defaults and current runtime guidance now select the qualified 3.15.2
patch. Those workflow declarations, `conductor/workflow.md` and
`conductor/tech-stack.md` are also owned by this slice. Hosted publication and
the consuming immutable pin are pending.

The first source candidate passed eleven hosted checks, including real scanner
behavior, the complete composite canary, policy validation and both CodeQL
languages. Receiving main then advanced through PRs #130, #77 and #78 to
`e136074`. The source branch incorporates that main through a normal merge.
The combined candidate receives fresh complete-policy and hosted verification
before its guarded merge. The consumer handoff records the resulting source
commit and exact adopted pin.

## Liquid research provenance candidate — 8 December 2026

This local candidate is based on central main
`7c1d806b338d5b0e5dab5b4a1c06e6bf36471c51`. The 10:40–10:42 UTC refresh found
zero open central PRs and no matching Liquid admission among 137 registry
entries. Its scope is two registry additions, one focused real-Gitleaks
regression and this existing follow-through note. Publication and consumer
adoption remain separate, uncompleted gates.

The failed [Liquid receiving job](https://github.com/edithatogo/liquid-finetune/actions/runs/48033639898/job/147364725728)
used source `0b4ce06be120a5fae31f66b4e4f22aeb82ae87d1` and central tooling
`b30b07bcdaa6aebad2c6a57a4d0adc3616dabfe4`. A fresh, complete clone of the public
repository reproduced exactly two `generic-api-key` findings in
`fork-harness/experiments.json`, at original lines 185 and 276. The raw scanner
identified that same introducing commit for both. The checkout's tree was
`44cd9a389a9e630e5167d49071c88649c42ab860`; the local full-history replay included
289 commits reachable from its fetched public refs. That ref snapshot is newer
than the hosted run and is not claimed to reproduce its historical ref inventory.
No private working-clone history was used.

Independent verification confirmed the two distinct roles recorded in the
[immutable source](https://github.com/edithatogo/liquid-finetune/blob/0b4ce06be120a5fae31f66b4e4f22aeb82ae87d1/fork-harness/experiments.json#L182-L277):

- The tokenizer identifier resolves through the publisher's unauthenticated
  model API to the exact recorded public, ungated revision, with tokenizer
  files present. This is a source revision, not an access token.
- The training identifier is reproduced by SHA-256 over
  `json.dumps(table.to_pydict(), sort_keys=True).encode()` for the existing
  synthetic Arrow cache: 833 serialized bytes, six rows, `input_ids` and `length`
  columns, and every length 20. Its immutable generator describes only synthetic
  key/color messages. The 1,296-byte Arrow object's SHA-256 is
  `5b993bedc7d7a63c9361e732d0313da1ab165358b474d51fc6d8d3acc80a9069`.

The [earlier public verification receipt](https://github.com/edithatogo/liquid-finetune/blob/b9e7f581b6d581506eaa06f2ff115d2d07f844bf/fork-harness/experiments.json#L14931-L14957)
corroborates both identities. The registry stores the actual matched-value
SHA-256s and exact coordinates; it does not admit these field names or generic
hashes. During reproduction, the existing wrapper kept raw reports at `0600`
inside `0700` directories, discarded scanner streams and removed the reports.
Deletion was verified. Raw matches and scanner reports are not retained here.

Local validation uses Python 3.15.2, the existing hash-locked policy/scanner
requirements and checksum-verified Gitleaks 8.30.1. The local installer was the
already available uv 0.13.9; no workflow or installer pin is changed.

- Both the deployed `b30b07b` tooling and unmodified current central main report
  two detected, zero reviewed and two blocking findings on that public ref set.
- The local candidate reports two detected, two reviewed and zero blocking.
  The focused regression exercises both provenance field shapes, each of the
  five identity mismatches and an additional neighboring hexadecimal credential.
  Mismatches and the unreviewed credential continue to block.
- The real secret suite passes 41 tests and the real privacy suite passes 51,
  with no skips in either suite. The complete policy command ran 2,038 tests
  in 83.124 seconds, with two failures, one error and 27 capability skips. All
  three failures concern existing Unix-domain socket tests: this executor
  rejects socket creation with `PermissionError(1)`. The unchanged central base
  reproduces those same failures in its six-test socket module. That environment
  limitation remains a validation hold; no tests or security behavior are changed.
- Ruff 0.14.10 lint and Git whitespace checks pass. Whole-file formatting still
  identifies three unchanged baseline regions; the added regression is formatted
  without rewriting those regions.
- The complete candidate privacy wrapper exits zero locally: two reviewed
  Gitleaks findings, zero blocking Presidio findings and 85 advisory instances.
  Current-text coverage remains 259 of 260 files; `banner.png` is skipped as
  binary. This is not complete content coverage or a historical PII audit.

The first draft of the new regression expected three findings but detected
four: appending a JSON field also changed the previous line's comma, creating a
second, unreviewed historical occurrence. The fixture now reserves that field
before replacing its empty value, preserving the intended three-identity test.
Two timing-wrapper attempts and one malformed local test invocation did not
execute suites; the successful invocations above provide the test evidence.

Independent review, current-head hosted central checks, central publication and
a separately reviewed Liquid pin update with a receiving replay remain open.
The existing failed hosted Liquid result is unchanged by this local candidate.

## Liquid merge-coordinate follow-through — 8 December 2026

The prior two-identity change merged through [PR #390](https://github.com/edithatogo/repository-standards/pull/390)
at `e741eac136357241582eb059de755d9da7ea64b4`, after its required hosted checks.
This separate local candidate starts from that receiving source on
`fix/liquid-merge-provenance-review`. Its three owned paths are the registry,
the existing secret-scanner regression and this note. Fresh central metadata
showed 53 branches, zero open PRs and 49 open issues; the newest 100 closed/recent
PRs and issue updates contained no overlapping follow-up.

A fresh full wrapper replay on public Liquid head
`72d08bee4c84aae626e85617c4d88c8ce3c4e364`, tree
`4df36faf642d3f6e3c6bf8f40c7950821dd8a3eb`, found four secret-scanner identities:
two reviewed and two still blocking. This complete public clone has 329 commits
reachable from 14 fetched refs. The additional identities belong to merge
`0b8f558ce9aff3609de544bc3fea8abbb9d5207b`, at
[`fork-harness/experiments.json` lines 195 and 286](https://github.com/edithatogo/liquid-finetune/blob/0b8f558ce9aff3609de544bc3fea8abbb9d5207b/fork-harness/experiments.json#L195-L286).
Each value's UTF-8 bytes and SHA-256 exactly match the previously reviewed
tokenizer revision and synthetic-input digest at `0b4ce06`, lines 185 and 276.
The existing immutable publisher and synthetic-input evidence remains applicable;
the distinct merge commit and line require their own exact registry bindings.

The candidate adds only those two bindings. The existing real-Gitleaks test now
constructs a side-branch provenance commit and a merge with shifted lines. It
proves 4 detected / 2 reviewed / 2 blocking before adding merge identities and
4 / 4 / 0 afterward. Each of the five identity-field mismatches still blocks;
an additional neighboring credential produces 5 / 4 / 1. No scanner logic,
pattern allowance, exclusion, dependency, workflow, image pin or consumer changes.

Using the unchanged Python 3.15.2 tooling and Gitleaks 8.30.1, the real secret
suite passed 41 tests in 16.893 seconds and the real privacy suite passed 51 in
4.591 seconds, both without skips. The full candidate wrapper then exited zero
on that same public head and unchanged ref inventory: 4 detected / 4 reviewed /
0 blocking. Presidio remained at zero blocking, 86 advisory instances and
260 of 261 files scanned, with one binary skip and incomplete coverage. Raw
scanner streams were suppressed and no raw scanner report was retained. Ruff
lint and whitespace checks passed; three unrelated baseline formatting regions
remain unchanged.

The complete policy command ran 2,038 tests in 88.080 seconds, with two failures,
one error and 27 capability skips. The failures are the same three Unix-domain
socket cases previously reproduced on the unchanged baseline: this executor
denies socket creation. Those test and implementation bytes are unchanged.
Current-head hosted policy execution remains a validation hold.

This is local candidate evidence. New publication authority, independent review,
current-head hosted checks and a separately reviewed Liquid consumer pin with
actual receiving checks remain required. The prior offline-image source-selection
hold is unchanged; this candidate does not qualify an image or broader rollout.

## Liquid pretrained-evidence follow-through — 9 December 2026

This separate candidate starts from receiving `32e2544bd6097713662168dd97ba19c784e5bde0`
after [PR #391](https://github.com/edithatogo/repository-standards/pull/391). Its
three owned paths remain the exact registry, existing secret-scanner regression
and this note. A fresh central review covered all 59 branches and six open PRs,
plus the newest 100 closed PRs and updated issue records. None of the open PR
patches overlaps these paths; the historical collections remain bounded.

The [Liquid PR #9 job](https://github.com/edithatogo/liquid-finetune/actions/runs/48204449698/job/147964670229)
reported 8 detected / 4 reviewed / 4 blocking findings. Independent reproduction
bound the four new identities to `ad72d9f404c9aceff4c2a0e695c7ba93ce00f56e`,
`fork-harness/experiments.json`, lines 24084, 24169, 24507 and 24705. Subsequent
public evidence commit `5456eaad8e0fb2ec95970f7d1820a5d13778cdca` adds eight
identities: `fork-harness/PLAN.md` line 1092 and `fork-harness/experiments.json`
lines 3070, 26980, 27065, 27403, 27601, 27815 and 29723. Four existing provenance
lines reappear in that commit's patch: unchanged value bytes do not reuse an
earlier commit/line admission. The registry adds exactly these 12 identities and
preserves all 141 earlier entries.

The tokenizer values independently resolve through the publisher's
unauthenticated API to the exact public, ungated LiquidAI/LFM2.5-230M and
LiquidAI/LFM3-1.7B revisions, each with tokenizer files. The source-test digest
was independently recomputed from the immutable public file at
`55c18fea97454f442b7f7c1730e05f18ec0373c0`. The remaining digest was recomputed
from the retained sanitized auth/inventory receipt for run 48201646594. These
are source identifiers and content checksums. The registry retains only exact
matched-value digests and immutable evidence links; no field name, hash pattern,
path or entire rule is admitted. Raw scanner reports were private, streams were
discarded and report deletion was verified.

Before/after replay used the same complete public clone at
`14501fdc07f3c38ebca6dda7df43c2445118e581`, tree
`8588d570698f9c3d0335e5b87abe74e49a83e843`: 372 commits reachable from 13 fetched
branch refs. The unchanged central wrapper reported 16 / 4 / 12; the local
candidate reported 16 / 16 / 0. Presidio was unchanged: zero blocking findings,
95 advisory instances, 263 of 264 current-text files scanned and one binary
`banner.png` skip. Those advisories are not centrally reviewed admissions, and
this incomplete current-text coverage is not a historical PII audit.

Using Python 3.15.2, unchanged hash-locked requirements and checksum-verified
Gitleaks 8.30.1, the real secret suite passed 41 tests in 18.096 seconds and the
real privacy suite passed 51 in 4.028 seconds, with no skips. The existing real
regression now includes a second tokenizer revision and a source-file digest.
It proves 8 / 4 / 4 before merge-coordinate review and 8 / 8 / 0 afterward;
each identity-field mismatch still blocks (8 / 7 / 1), as does an additional
neighboring credential (9 / 8 / 1). The observed local installer is uv 0.13.13;
no installer, dependency, workflow, image, scanner or consumer pin is changed.

The complete policy suite and staged privacy guard remain separate validation
gates, with their actual results and any capability limitations retained in the
review packet. New publication review, current-head hosted checks and separate
consumer-pin adoption with receiving checks are required. Existing failed Liquid
jobs and the offline-image source-selection hold remain historical evidence.

## Rare Venomics receipt-label review — 10 December 2026

This bounded producer candidate starts from central main
`fa7e62a63b4b703fd98df248b8c226c163ec709c`. Current open central
candidates were inspected for overlapping privacy ownership. Its three paths
are the exact reviewed-finding registry, the existing secret-scanner tests and
this follow-through note. Scanner code, configuration, upstream default rules,
runtime pins, report protection and the 128 KiB registry bound are unchanged.

The failed [consumer run](https://github.com/edithatogo/rare-venomics/actions/runs/48498690478)
used candidate `46f250de85e37b5834226ada1bef36b2eca0f317`.
Its installed staged hook found eight matches; its PR-range privacy job found
16 occurrences across the introducing commit and temporary merge checkout.
The failed run remains failed. No previous source or execution receipt is
rewritten or promoted by this change.

A complete public clone at that candidate and tree
`0ade04ea5818340a1be237f47e8e13cafa449046` contained 13 fetched
public refs and 538 reachable commits. Actual full-history reproduction with
the unchanged central wrapper and verified Gitleaks 8.30.1 found exactly eight
identities, all in the introducing candidate. The registry adds those eight
commit/path/rule/line/value-digest identities and preserves all 153 prior entries.
The temporary PR-merge occurrences receive no admission by analogy.

The two immutable JSON objects are a public evidence review and its structural
checks. Their matched fields are categorical labels identifying which public
receipt is being bound. The adjacent fields separately provide evidence paths,
byte counts and SHA-256 values. Immutable source-line and paired-review links
accompany every registry entry. A separate reviewer inspected all eight exact
contexts and confirmed the nonsecret evidence-label role. Public visibility
alone was not used as a credential-safety argument; no raw match or scanner
report is published in this increment.

Before/after replay on the unchanged public ref inventory reports
**8 detected / 0 reviewed / 8 blocking**, then **8 / 8 / 0**. The
wrapper's private report modes and removal were checked. This is a secret
history result, not a current-source, staged, Presidio or full-CI pass.

The new exact-registry regression failed before the eight additions, while its
real-scanner behavioral companion already passed. After the additions, all
43 secret-scanner tests pass with real Gitleaks and no skips. The invented
receipt-label case proves exact acceptance, each of the five identity-axis
mismatches, continued staged rejection and an additional unreviewed neighboring
credential. No actual matched value enters the public test fixture.

The unchanged-base one-command policy suite ran 2,120 tests on isolated
hash-locked Python 3.15.2 tooling. It retained two failures and one error in
the existing Unix-domain socket cases, plus 30 explicit capability skips.
The candidate's complete command, source pins and actual outcomes are retained
in its qualification handoff; no full-suite success is inferred from the
focused secret tests. Current-head central hosted checks and independent source
review remain publication gates.

Consumer adoption is separate. Its source metadata needs an explicitly bound,
reversible publication projection, while the original proof bytes remain in
immutable history and the retained checkpoint. Its native history gate must
use the qualified central wrapper with full reachable-history semantics; staged
findings remain ineligible for reviewed-nonsecret admission. No consumer pin,
native control or remote ref is changed by this producer candidate.

## Global Medicines Atlas — 12 December 2026

The scheduled history scan in [run 47650029938](https://github.com/edithatogo/global-medicines-atlas/actions/runs/47650029938)
used the independent default rules. A complete remote clone at main
`889402aac321ee280bbd3bc2d777ae62deeb6223` reproduced 122 matches. Gitleaks
8.30.1 with the proposed [exact reviews](../../../privacy/reviewed-findings.md)
classified all 122 as reviewed with zero remaining matches. The 162 earlier
records remain intact. The 96 isolated scanner tests passed on Python 3.15.2.
The broader local suite exposed macOS shell and temporary-path differences.
The policy job on Linux and the receiving repository's checks remain separate.
No raw finding, target-side rule or repository exemption is included.

## Rare-venomics clinical provenance — 13 December 2026

The bounded producer branch
`fix/rare-venomics-provenance-nonsecrets-20261213` starts from
`e5575a1219b7fd24040df7591590bb8d86ee434f`. Current central main matched
that base and the open-PR inspection returned no candidates before editing.
The root agent owns integration; the scope-review agent is the sole writer of
the exact secret-review registry, its documentation, the focused scanner tests
and this follow-through/qualification record. Consumer files remain with the
rare-venomics integrator.

The change adds three verified public provenance identities, preserving all
287 existing registry entries and every scanner control. It changes no scanner
code, rule, trusted registry bound, workflow, installation lock or consumer pin.
An independent agent recomputed the public Git commit and receipt-content
identities; actual Gitleaks supplied the exact historical coordinates. Only
the introducing consumer commit is admitted, with no synthetic merge admission.

The new exact-registry test fails before the entries are added. Its real-scanner
companion uses invented inputs to exercise exact admission, all five identity
mismatches, staged rejection, neutral current labels and an unreviewed neighbor.
The [qualification record](evidence/rare-venomics-provenance-20261213.json)
separates these checks, the one-command policy suite and actual consumer scans
from hosted reception. Earlier failures remain preserved.

Central required checks, independent candidate review and receiving-main
verification must precede adoption of the new immutable consumer pin. The
consumer then requires its own exact current-base native hook, full required
checks and receiving/publication evidence. This repair does not close broader
estate rollout, offline-image or scientific qualification gates.

### Deterministic provenance fixture follow-up

[PR 442](https://github.com/edithatogo/repository-standards/pull/442) received
commit `21da543cafd4bc92dd19fa1e9f1af391a49ebd11` with the exact reviewed tree.
Its PR scanner suite passed, but the
[receiving behavioral job](https://github.com/edithatogo/repository-standards/actions/runs/49116844762/job/151088951968)
then passed 69 privacy tests and failed one of 46 scanner tests: the new
provenance fixture expected three detections and received one. The original
failure log and all earlier passes are preserved.

That fixture had derived the invented source value from its temporary Git
commit, whose identity changes with commit timestamps. The narrow follow-up
uses SHA-1 of a fixed invented seed instead, making both the source value and
its derived receipt digest stable for the detector. No production matched
value is introduced. Every exact-identity, mismatch, staged, neutral-projection
and neighboring-finding assertion remains unchanged, as do the registry,
scanner rules, implementation and limits.

The repaired complete scanner suite passed all 46 tests with verified Gitleaks
8.30.1 and no skips. The earlier full local policy failure and capability skips
remain in the preceding qualification record; they are not relabelled. The
repair requires the normal protected current-head hosted Policy/full suite,
actual scanner canary and receiving-main scanner checks before consumer
adoption. Existing independent offline-image qualification remains open.

## SearchRight fixture and toolchain reviews — 17 December 2026

The isolated candidate `fix/searchright-exact-privacy-20261217` starts from
central main `f5ddb9438ee5fcd2583fb256549cc3a477a1d3af`. Main was rechecked
before edits. The only open central candidate found during reconciliation,
PR #554, owns unrelated offline-security paths. The SearchRight integrator
owns publication and consumer adoption; this slice has one writer for the
two registries, their review documentation, the focused regression module
and this owning-track handoff.

The [source-role review](../../../privacy/searchright-reviewed-findings.md)
records exactly four historical nonsecret identities and 31 numeric spans.
Native reconstruction supplied every coordinate and actual matched-value
digest. A separate read-only review found no blockers and checked all 500
synthetic benchmark rows. Its retained receipt SHA-256 is
`d2551872867a044aa07d458393e490857a755f0bdb631cd3c626d6ddd4a428a0`.
The proposal and safe reconstruction were saved to the author's Library;
their respective SHA-256s are
`a0ba125bb0cadd5de248d59d19db9b84bbf3cebb931150bce6eccc65e00bd068`
and
`44162530da547b5cffa9421ac3712b2c1393688f77998d46355a9ebb39a95aa6`.

All 293 prior secret entries and 225 prior privacy entries are preserved,
including their existing byte prefix. The four additions leave the secret
registry at 227,908 bytes within its existing 224 KiB limit. The 31 numeric
additions leave the privacy registry at 227,825 bytes within 256 KiB.
There is no scanner, policy, recognizer, threshold, workflow, lock or
consumer-pin change.

### Local execution evidence

- The two exact-registry tests first failed against unchanged central main
  because the 35 records were absent. The synthetic generator already
  reproduced the source blob in that run.
- After adding the records, all seven focused methods passed in 11.615 seconds
  on Python 3.12.16, with actual Presidio 2.2.366, phonenumbers 9.0.43 and
  checksum-verified Gitleaks 8.30.1. There were no skips. The methods include
  all identity-coordinate negative subcases, sensitive/staged rejection,
  changed-blob invalidation and new unreviewed neighbors.
- The initial native test draft used an all-zero commit/blob as a mismatch
  control. Both registry loaders correctly rejected that malformed metadata.
  The controls were changed to valid, nonmatching IDs; no production behavior
  changed. The earlier five subcase errors remain in a separate retained log.
- The complete existing privacy suite passed all 82 methods in 19.854 seconds;
  the complete secret suite passed all 47 methods in 21.171 seconds. Both used
  the real scanners above and had no skips. An earlier privacy run failed one
  isolated-subprocess check because PYTHONPATH-only dependencies disappear
  under Python isolation. Installing the already hash-locked package target
  into an isolated Python 3.12 environment's import path resolved that execution
  issue without changing code. Its failure and an earlier interrupted run
  remain in separate retained logs.
- Checksum-verified Ruff 0.14.10 lint passed. The new module was subsequently
  formatted; AST comparison proved the formatting unchanged in behavior.
  A repeat focused run on the formatted file was launched. Its outcome is
  pending collection in this checkpoint.
- The exact prebuilt Python 3.15.3 runtime was restored, and the documented
  hash-locked policy dependencies and immutable models_lang decision package
  installed successfully. The documented complete policy command was launched;
  its outcome is pending collection and is not claimed as a pass.
- Initial agent preflight passed the isolated test module and Conductor view
  audit but found the shallow checkout's missing Conductor installation and
  two new-file EOF blanks. The EOF blanks were removed and the pinned official
  Conductor submodule initialization was attempted. Fresh preflight remains
  a qualification gate. No tracked submodule pin changed.

The focused command was
`PYTHONPATH=<isolated-scanner-site-packages>:scripts:tests GITLEAKS_BINARY=<verified-binary> python3 -B -m unittest test_privacy_searchright_reviews -v`.
The module is already selected by the existing hosted
`test_privacy*.py` behavioral command. Skipped optional capabilities in any
policy-runtime run must remain separate from actual scanner execution.

A fresh independent review accepted orphan tree
`7be04893f2cef3f94c2ef796c0a50e2aa21ca72e` with no blockers and verified
that all 35 additions match the preserved native proposal. The subsequent
candidate changes only formatting and this execution record. The complete
current-candidate policy suite, normal required hosted producer checks and
receiving-main verification must precede consumer adoption. The SearchRight integrator then owns the
separate immutable action-pin update, its repository-local exact Gitleaks
fingerprints and a complete full-history/current-text receiving replay.
Advisory instances and the existing binary coverage gap remain visible.

## Rare-venomics native-receipt provenance — 18 December 2026

The bounded `fix/rare-venomics-native-review-20261218` candidate follows receipt
of the independently reviewed SearchRight exact-finding increment in PR #557.
The integrator owns the one new secret-registry identity, its registry note,
`privacy/rare-venomics-native-review.md`, the dedicated regression module, and
this coordinating note. Other pending work retains its existing ownership.

The [source review](../../../privacy/rare-venomics-native-review.md) identifies
one public commit-provenance field in the immutable rare-venomics native receipt.
Actual scans establish the stable introducing occurrence and a separate
temporary merge occurrence; only the stable occurrence is admitted. Independent
signed-object reconstruction establishes the value's provenance role.

The test-first run fails solely on the absent production identity after an
invalid all-zero mismatch fixture was corrected to a valid different identifier.
The original failed attempt is retained outside source. Native behavioral
controls cover every identity coordinate, staged scans, a different merge,
retained historical detection, and an additional unreviewed neighboring pattern.

All 297 prior entries and the 224 KiB bound remain unchanged. Full policy and
actual scanner qualification, protected central publication, then the consumer's
explicit pin adoption and receiving scan remain required. The wider rollout and
the consumer's scientific milestones remain open.


## 18 December — catalogue receipt source checksum

Root owns the bounded receiving increment on
`fix/rare-venomics-catalogue-receipt-digest-20261218`, starting from the received
PR566 revision. Its scope is one exact source-checksum identity, whitespace-only
compaction of the preceding entry, dedicated native tests and their existing-job
selection, plus review/qualification notes. Prior scanner semantics and all
accepted entries remain intact. No second consumer workflow or publisher is added.

See [the source-bound qualification](evidence/rare-venomics-catalogue-checksum-20261218.json).
This repairs a receiving record introduced by the catalogue integration; it does
not promote scientific candidates, rewrite historical evidence or close estate
rollout. The existing Rare Venomics PR393 receives the qualified producer pin
only through its native and protected gates.


## rcagent cognitive-autopsy static path — 20 December 2026

This isolated producer candidate starts from
`5c19911af31cb6c6b2b6bb00f61987cae4e84ab8`, tree
`fca218e1944d2e4006f156ab37454d7c0dcb3bf8`, after the Digital Equity
history review in PR #632. The six open producer candidates were inspected
again at 09:40:47 UTC; none edits the secret-review registry. The root agent
is the integrator. This writer owns only the registry, the dedicated rcagent
regression and this existing follow-through note.

The [original consumer privacy job](https://github.com/edithatogo/rcagent/actions/runs/50595011742/job/156117003530)
and [squash receiving job](https://github.com/edithatogo/rcagent/actions/runs/50599415274/job/156130689905)
failed on the static path assignment at
`evaluation/results/cognitive-autopsy-structured-20261220/hosted.py:18`.
Actual Gitleaks 8.30.1 observed the two published commits
`182320732f032b6329fe8480503995348f48b3ab` and
`9a865c58893d594f38078a90536a9881ba199847`. Both contain the same
unchanged source blob. Its assignment constructs the relative path of the
public study state file; the matched literal has no credential or
access-granting role. Native values were checked against that assignment's
syntax tree. Raw findings are neither published nor retained.

The registry adds only those two complete commit/path/rule/line/value-digest
identities, with their immutable source evidence. Every field and the order
of all 347 previous records remain unchanged. The new rows were compacted
first. Their literal addition would use 246,878 bytes, exceeding the existing
245,760-byte cap. Removing JSON whitespace outside strings in prior records
285–347 produces 349 records in 245,749 bytes, leaving 11 bytes. No quoted
byte or escape changes. The unchanged parser accepts a valid file padded
exactly to its limit and rejects one extra byte.

The focused source regression first ran against unchanged main: six methods,
three expected failures for the absent pair, continued native blocking and
missing exact admissions. After the registry-only repair, all six methods
passed without skips using Python 3.12.16 and the previously checksum-verified
Gitleaks 8.30.1. For each complete original/squash commit range, current main
reported one detected, zero reviewed and one blocking finding. The candidate
reports one detected, one reviewed and zero blocking findings. Eighteen
admission controls pass: two exact admissions and sixteen refusals for changed
coordinates or value, disabled admission, missing commit and an unreviewed
neighbor. The retained source fingerprints and baseline failures remain
available to the integrator outside the source tree.

The complete `test_secrets_*.py` family also ran 110 tests in 116.623 seconds:
100 passed, ten unrequested external-source canaries were explicitly skipped,
and none failed or errored. All six new methods executed. This uses the same
supplemental Python 3.12.16 runtime and does not replace the documented full
policy suite on the qualified producer interpreter.

The dedicated native canary is requested with
`RCAGENT_COGNITIVE_AUTOPSY_ROOT` pointing to an existing public consumer
checkout and `GITLEAKS_BINARY` pointing to the verified binary. It reads only
the fixed source objects and commit ranges, with no checkout changes or
network acquisition. A requested source canary fails if either capability
is absent; an unrequested canary remains an explicit skip.

The existing hooks perform Gitleaks, ShellCheck, end-of-file and trailing-space
checks. The inspected workflow/preflight commands contain no JSON formatter
that expands this registry. The existing limit and all scanner, detector,
merge-copy registry, dependency, workflow and consumer pins remain unchanged.

These are supplemental local source and native checks. The documented full
policy target on the qualified producer interpreter, independent review,
fresh required hosted checks and protected producer reception remain open.
Consumer adoption needs its own explicit immutable pin and receiving scan.
No historical failure is rewritten, and no model execution, clinical
qualification or estate-wide acceptance follows from this producer patch.


### Independent review and receiving reconciliation

The [candidate receipt](evidence/rcagent-path-20261220/candidate-receipt.json) and
its four logs retain the failed baseline, subsequent six-method pass, wider
secret-test result and clean staged scan without rewriting those observations.
The [independent review](evidence/rcagent-path-20261220/independent-review.json)
completed at 09:49:26 UTC: all six native methods and 32 separate admission
controls passed, with no blocking finding. Its exact source snapshot is the
registry, regression and preceding follow-through text before this receiving
annotation. The registry and regression bytes remain unchanged. The reviewer
is an agent; no human review or clinical qualification is inferred.

The root integrator independently verified all 347 original objects and order,
exact equality of the two appended proposal records, and the unchanged byte
limit. A fresh inspection of open PRs #629, #631, #633 and #635 found no writer
to any of the three owned paths. Current main advanced to
`a4e5b8fec0764e53d27c329c7bc08b959ae6ae37`; none of the three paths or the
scanner source changed from the tested base. The candidate keeps that tested
base and will preserve the unrelated receiving changes through normal merge.

Independent source review is complete. The full qualified policy target,
current-head hosted gates and protected producer reception remain pending.
No consumer pin has been updated, so this is not yet an active admission in
rcagent's pinned historical scanner. The 11-byte remaining registry capacity
is explicit; future additions must continue to meet the unchanged limit.

The first staged scan of the review evidence flagged the scanner's own public
source digest when it was encoded under a path-shaped key containing `secrets`.
The independent review is therefore stored as a lossless structured projection:
path-keyed digest maps become explicit `path`/`sha256` rows. Every observation
and digest is retained, and the declared reconstruction reproduces the original
receipt bytes and SHA256 exactly. No finding is admitted, no scanner rule is
changed, and the original staged failure is retained as this observation.
The new regression also passed the existing environment's Ruff check; this is
supplemental to the producer's qualified full validation.
