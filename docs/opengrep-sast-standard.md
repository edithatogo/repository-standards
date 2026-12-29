# OpenGrep SAST pilot standard (20 November 2026)

## 29 December 2026: frozen-profile review evidence

The separately frozen MIT profile now has an opt-in
[version-two exact review validator](opengrep-reviewed-findings.md). It binds
the engine, original/effective rules, producer implementation, complete source
and index census, and whole native finding identities. It records matching
WARNING/ERROR declarations without filtering findings or changing either gate.
The legacy workflow's version-one contract below remains distinct and unchanged.

An [immutable upstream concordance](../conductor/tracks/opengrep_sast_20261120/evidence/immutable-reference-concordance-20261229.json)
compared every selected MIT rule against GitLab revision
`33f1b38cd66c74655cf5b12fc0e3dec303804fb9`. All 68 canonical detection projections
match; 66 files change only metadata. This establishes an admissible source
reference, not additional coverage, native finding equivalence or historical
registry parity. Complete native findings include metadata, so a future metadata
update still invalidates affected dispositions. SEC-11 remains open for its
coverage decision, exact reviewed finding admission and consumer qualification.

## 9 December 2026: WARNING and ERROR coverage candidate

The staged registry gate now explicitly selects both `--severity WARNING` and
`--severity ERROR`, with both blocking severities recorded in the pilot profile.
OpenGrep 1.33.1 treats repeated severity options as an inclusion set; the earlier
WARNING-only command excluded ERROR rules. This is a bounded extension of the
historical gate, not a claim that its previous receipts covered ERROR rules.

The existing explicit-target canary now runs the existing contract-test module
with the digest-verified 1.33.1 executable. Two repository-authored rules match
inert assignment markers at WARNING and ERROR. The test observes the historical
WARNING-only omission, requires each configured severity to be detected, and
requires an ordinary unmatched assignment to pass. These source files are
scanned as text and never executed. Local runs without the executable explicitly
skip this runtime test; that skip is not scanner acceptance. Exact-head hosted
canary, full policy checks and independent review remain required before receiving.

The binary, mutable `p/python` registry alias, selected source directory,
read-only permissions, no-upload policy and separate Qodana supplement remain
unchanged. Production logs retain aggregate counts only; the control uses
invented rules and source, not real findings. Per-rule provenance, parser/skip
inventory and consumer finding disposition remain separate qualification holds.
Consumers adopt only the accepted immutable commit after their own review.

## 30 November 2026: pinned Qodana Python supplement

The current candidate adds the 68 Python rules from Qodana commit
`ef50bd41b9200455901676fa816c9597e5b3b3a0` as a separate supplementary check.
The original `p/python --severity WARNING` gate below is unchanged. Qodana
findings at INFO, WARNING and ERROR are advisory during qualification; missing
rule bytes, engine/configuration/parser failures, skipped rules and incomplete
tracked-file coverage fail the supplementary step.

The exact rule sources, original IDs, languages, severities, Git blob identities
and SHA-256 digests are in [the manifest](../opengrep/qodana/manifest.json).
Its SHA-256 is `a004b78f0f7cbe4594fdfeed85e6238e5fb3b405a9d7df4b71e42f2db0ea532b`.
All 68 selected rule files declare MIT/GitLab attribution. They retain their
original headers and [licence](../opengrep/qodana/LICENSE), with the selection
explained in [NOTICE](../opengrep/qodana/NOTICE.md). Other upstream directories
have different licences and are not implicitly included.

The reusable workflow pins the [supplementary action](../.github/actions/opengrep-qodana/action.yml)
to `1a07bac74f4d7bfbc3933eff1f127ff445363a2c`. The action uses the caller's
existing digest-verified CLI and source directory, selects tracked regular
`.py`/`.pyi` files using literal Git paths, and verifies the complete loaded-rule
and scanned-file inventories. Source and rule symlinks are rejected. It fetches
no registry pack and prints only aggregate results; temporary raw reports and
diagnostics are deleted. It runs after the original gate, so a failing original
gate prevents the supplementary step from running.

Qualification used the existing OpenGrep 1.33.1 Linux binary, the selected rule
bytes and an ordinary Python file containing `value = 1`. The engine reported
all 68 original rule IDs, one of one files scanned, no findings, no analysis
errors and no skipped rules or paths. This proves parsing and bounded runner
compatibility, not each rule's sensitivity or equivalence with the historical
registry pack. Independent automated correctness/security and integration
reviews found no remaining blocking implementation defect after a literal
pathspec regression was corrected. Hosted candidate and receiving acceptance
remain separate.

The candidate incorporates main `90695c673d4f81e3091b0013ad30887106009fa1`
with the existing pilot. Engine signature/build linkage, historical registry
parity and rcagent's independently owned offline-security checks remain held.
The prior reconciliation below is historical evidence; its restrictions on
copying unidentified registry content do not describe this separately requested,
identified MIT snapshot. No required check or other scanner gate is changed.

This is a **provisional reusable GitHub Actions workflow**, not a universal mandatory check. It supports Python only at present. The tested standalone OpenGrep v1.33.1 Linux binary is pinned by upstream published SHA-256. The workflow checks that the scan directory is inside the checkout, runs synthetic positive and safe controls, and scans the complete selected tracked source directory using `--strict --error --config p/python --severity WARNING`.

## Usage

Consumers should pin the **full accepted commit SHA** of `.github/workflows/reusable-opengrep-sast.yml` in `edithatogo/repository-standards`. The caller uses `workflow_call` with `source_path` pointing at a relative directory; for example `tools` in a Python CLI repository. No external tokens or additional source uploads are needed. The workflow runs in the caller's read-only GitHub runner, retains findings locally in an ephemeral temp file, and prints only aggregate scan counts on success.

## Qualification limitations

The `p/python` alias remains a dynamic remote rule pack, exactly as in the prior Semgrep configurations. It is *not* a cryptographically frozen ruleset. Before making this a required check, independently reconcile rule IDs, parser/skip inventory, findings and rule redistribution rights. Scanner exit status, nonempty file inventory and JSON errors fail closed; it cannot establish that every semantic data-flow vulnerability is detected. Maintain CodeQL, Bandit, Gitleaks, dependency security and privacy gates. Do not treat this reusable workflow alone as evidence of runtime execution or full repository coverage.

Full-estate adoption, branch-protection changes and Rust/JS/TS profiles require separate qualified PRs. Existing CareOps and Neocam implementations are not overwritten. Semgrep migrations in `aegisarchive` PR #93 and `nlp-policy-nz` PR #368 remain independent until their exact-head checks and source provenance have been accepted.

## 30 November 2026 provenance and receiving-evidence reconciliation

**This is a read-only evidence reconciliation, not scanner requalification or
permission to enforce the pilot.** The reusable workflow, scan targets, rules,
permissions, controls and severity policy are unchanged.

### Engine, parser and rule identity

- The GitHub upstream `v1.33.1` tag points to commit
  `092c80faa0817840228349f93eff12a50fb9cf6b`. The published Linux
  `opengrep_manylinux_x86` release asset has SHA-256
  `46e8133cc490f9f50518061590ce2f6be5a08afaeda034471c0ceda4b3899808`.
  The shared workflow checks the downloaded executable against this digest and
  checks its version before execution. The upstream release also publishes
  detached signature/certificate assets, but **no independent signature
  verification, reproducible-build receipt, source-to-binary equivalence or
  separate Python-parser grammar/commit attestation was inspected** here.
  Immutable *executable bytes* are therefore supported; independent parser
  provenance is not.
- The configured `--config p/python` is a **remote, mutable registry alias**,
  not a pinned content digest or immutable rule-ID manifest. Successful
  execution cannot prove that a rerun would load identical rules; it also
  cannot establish one-to-one finding parity with Semgrep. Neither the
  effective rule-ID inventory nor a complete scanned/skipped-file manifest is
  retained in the repository's public receipts. These gaps remain held.
- OpenGrep's documented compatibility with Semgrep-format rules concerns rule
  syntax; it is not a demonstrated semantic, parser or finding-level
  equivalence for these particular source and rule revisions.

### Reuse-rights boundary

- The OpenGrep engine repository identifies **LGPL-2.1** as its software
  licence. This does not automatically license third-party rules bundled,
  referenced or retrieved separately.
- The [Semgrep Rules License v1.0](https://semgrep.dev/legal/rules-license/)
  permits internal use subject to its terms but does **not** permit
  redistribution or making those rules available as a service. The public
  `opengrep/opengrep-rules` archival licence also carries a Commons Clause
  condition. The effective origin and rights for **each resolved `p/python`
  rule** were not independently inventoried: these general documents must
  not be treated as proof that every fetched rule has identical terms.
- Do not copy registry rules into this public repository, package them for
  downstream consumers, publish rule contents or raw scanner findings, or
  claim a redistribution/service right without a per-asset provenance and
  licence determination. A future immutable snapshot requires a separate
  rights-cleared, independently reviewed change; none is authorised here.

### Existing execution and receiving compatibility

- The unmodified #154 workflow at commit
  `59a82e66216601bd07409aaeb0871a46753d6996` was called by
  [rcagent PR #200](https://github.com/edithatogo/rcagent/pull/200) at
  `287b94fce2fe2f7a860461db3e3d5e92954ec5a1`.
  [Retained hosted job 135855553779](https://github.com/edithatogo/rcagent/actions/runs/44607662431/job/135855553779)
  recorded **78 Python files scanned, 0 findings and 0 analysis errors**, with
  its existing synthetic scanner controls passing. This is successful
  *selected-source execution*, not evidence of whole-repository coverage or
  an immutable rule bundle. No new scanner runs, test fixtures or third-party
  scans were commissioned for this reconciliation.
- The original #154 head had eight successful checks and two expected skips;
  these are historical exact-head results, not new acceptance on current
  `main`. The receiving #200 head had 13 successful checks and two
  **cancelled** offline-security jobs; cancellation is not a pass.
- On 30 November the #154 PR remained open/draft, based on
  `4264e4056c3f7236e136edc05731d6017c28b09a`; current `main` was
  `586252ddf7e4b2ed46a3e0bf6f0f7796f5e3105a` (57 commits
  ahead of that historical base). No rebase, protected-check change,
  deployment or integration was performed. The current source branches
  do not include this workflow on `main`.
- No submitted independent PR review or receiving-owner acknowledgement was
  observed on #154 or #200. Actual acceptance remains blocked on that review,
  rights provenance, comparison with current base, and rule/parser inventory.
  Existing separate [T4/Archive #229](https://github.com/edithatogo/repository-standards/pull/229)
  and Aegis workstreams retain their own branches and owners; they are not
  modified or evaluated by this document.

Sources:
[OpenGrep v1.33.1 release](https://github.com/opengrep/opengrep/releases/tag/v1.33.1),
[engine licence](https://github.com/opengrep/opengrep/blob/v1.33.1/LICENSE),
[rule-archive licence](https://github.com/opengrep/opengrep-rules/blob/main/LICENSE),
and [Semgrep rules terms](https://semgrep.dev/legal/rules-license/).

## 10 December 2026: exact reviewed-finding disposition candidate

The optional `reviewed_findings` workflow input names a tracked JSON data file.
It qualifies an independently reviewed finding's applicability to exact source
bytes. It does not disable a rule, change severity, rewrite source to avoid a
match, or hide the raw finding count. Without the input, findings and scanner
failures remain blocking as before.

The version-one document contains only `schema_version`, `engine_version`,
`source_path`, `files` and `findings`. The engine must be `1.33.1`, the report
must identify that version, and the source path must equal the workflow input.
Every `files` item contains an exact canonical relative `path` and lowercase
`sha256`. Their set must equal the complete reported scanned-file census,
without duplicate or omitted paths. This binds the selected scan scope; it
is not an expansion to whole-repository or previously unscanned source.

Every `findings` item contains `path`, `finding_sha256`, a nonempty `reason`,
and a permalink to the independent GitHub review in `review_url`. The finding
hash is SHA-256 over the UTF-8 canonical serialization of the complete native
result object, with sorted keys, compact separators, non-ASCII characters
preserved and nonfinite numbers rejected. The canonical settings are:

```python
json.dumps(result, sort_keys=True, separators=(",", ":"),
           ensure_ascii=False, allow_nan=False).encode()
```

The declaration and all bound source files must be regular stage-zero tracked
files, have no symlink components, and match both their current and Git-index
bytes. The declaration permits no extra fields, duplicate keys, patterns or
unbound findings. The complete scanned-file set and every source SHA-256 must
match. An edited source, changed finding metadata, additional finding, stale
unused disposition, omitted expected path, analysis error or unexpected
scanner exit remains a failure. A review URL records the independent decision;
the checker does not interpret it as an automatic authority or fetch its page.

The log retains the actual scanned-file, raw-finding and analysis-error counts,
then reports reviewed-not-applicable and undisposed counts separately. No raw
registry finding or rule content is uploaded or copied into public evidence.
The existing mutable registry, language/parser, skipped-file and redistribution
limitations above remain. The separate Qodana supplement is unchanged.

The motivating consumer case is two format-required Git object identity hashes
whose source already declares nonsecurity use and independently checks payload
size and SHA-256. The consumer's independent review binds its exact source and
whole-finding identities. This is not a general SHA-1 exemption. Subsequent
publisher changes require fresh scan and review before a replacement receipt.

The pre-implementation acceptance control failed on the unchanged raw finding.
The new tests cover exact acceptance with visible counts, changed current/index
bytes, changed/added/removed findings, missing scan paths, scanner errors and
unexpected exits, and stale/duplicate/untracked/unstaged declarations. The
existing native-engine canary also scans an inert assignment marker, accepts
only its exact reviewed result and rejects a changed result. No exploit or
third-party target is used. Full current-source policy, actual hosted canary,
independent review and protected receiving precede consumer adoption.
