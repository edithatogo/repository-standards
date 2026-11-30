# OpenGrep 2.1 parser qualification — 1 December 2026

Status: draft qualification candidate. Native hosted checks and independent
review must pass before provider or receiving caller admission.

The unchanged Workbench MiniSearch asset contains the conditional expression
`!0===t.fuzzy?.2:t.fuzzy`. OpenGrep 2.0.0 treats its question mark as optional
chaining and rejects valid JavaScript. Upstream [PR #945](https://github.com/opengrep/opengrep/pull/945),
merged as `23d8dfecac7ac9d252f5fd3d1c294c98c5a91274`, fixes this exact parser
case in JavaScript and TypeScript. The maintained [2.1.0 release](https://github.com/opengrep/opengrep/releases/tag/v2.1.0)
includes that fix.

## Immutable candidate and preserved behavior

Base: `cadb01d0743b28f30b3ed19d98e31fd3ffbd217b`.

The new Linux x86 engine is 161,695,104 bytes with SHA-256
`d6a68a84c01a3d8ee933f60847decf1b4d0fd7791a26833b32b95922baf28974`.
The earlier 2.0.0 binary remains the negative parser control, 161,274,624 bytes,
SHA-256 `37e93f4da5fd04a18c5c1febbdd12f7e98dfccd4d0c9cf2593bcb25eeb462da0`.

The version admission lists and the two transformation qualification records
include 2.1.0. Their original and derived hashes, all 393 original rule files,
licences, target extensions, strict receipt checks, notices for older versions,
and existing 1.33.1 canary are preserved. No source rewriting, exclusions,
warning wildcard, ignored parser failure or severity filter is added.
The exact two established option notice texts are separately bound to 2.1.0;
native execution must establish that contract.

## Required native qualification

The additional job in the existing explicit-target canary executes
`opengrep/qualify_engine_2_1.py` on CPython 3.15.2, using size/hash-verified
release binaries and a temporary environment without application tokens.

- Reproduce decimal-conditional PartialParsing with 2.0.0; require two
  conditional matches and no optional-chaining matches on 2.1.0.
- Reuse all 18 hash-verified Python wildcard-selector controls. They are static
  scanner inputs and are never imported or executed.
- Check true and false C# lambda/function predicate shapes. This is bounded
  expression compatibility, not certificate validation or full rule efficacy.
- Reuse the existing nine ordinary all-profile inputs; require all eight
  profiles and all 393 IDs, and run the legacy 68-rule Python entry point.
  Forced tracked Python files remain covered despite both ignore files.
- Scan unchanged Workbench
  `cfd77db8cf097a7f7f2e2d85ca6783b3e0e7c14f`; require all 214 targets,
  187 applicable rules, zero errors and complete strict receipts.

A separate requested diagnostic runs the existing offline 2.0.0 command
against the same clean Workbench commit. Its retained JSON contains only
source/rule/target/file hashes, source paths, finding identifiers and
coordinates, error type counts and execution identity. It is explicitly
unreviewed, does not alter the trusted local-flow receipt, and cannot turn a
scope change into acceptance. Raw source, finding messages and scanner
diagnostics are not uploaded.

Local checks in the current Python 3.12.14 environment cover syntax compilation,
YAML structure, exact transformation metadata agreement and rejection of
unqualified diagnostics. They are not native scanner or Python 3.15.2
qualification. The hosted policy gate runs the complete documented test target.
Keep this draft until the exact-head native canary, full policy suite,
applicable security checks and independent review pass. Workbench adoption
then needs its own immutable caller update and receiving-main receipt.

Rollback: revert this candidate and restore the previous version admission
metadata. Existing consumer pins and original source/rules are untouched.

## Intermediate native receipts

Run [46440186739](https://github.com/edithatogo/repository-standards/actions/runs/46440186739)
on `3716e13121c3f7dd5c5f58fc9bb03135ad811bd7` reproduced two 2.0.0
PartialParsing errors and passed the 2.1.0 conditional/optional-chain checks,
all 18 Python cases, C# predicate checks, all 393 IDs/nine source files and the
legacy 68-ID entry point. The unchanged Workbench helper returned success,
but the surrounding candidate asserted the historical 210-file count from
the earlier receiving source. Independent Git-tree enumeration at the exact
current Workbench commit establishes 153 Python, 52 JavaScript-family and
nine Swift files: 214 total. The frozen assertion is corrected to that actual
inventory; the final full aggregate must still pass on the new candidate.

Earlier attempts remain failed history: synthetic directory rule discovery
requires YAML filenames, and native PartialParsing uses a tagged JSON variant
with a location payload. The controls now use the recognized file extension
and validate the exact error tag, code and two expected paths. Production
parser, diagnostics, rules and completeness criteria were not weakened.

## Metadata-only advisory triage follow-up

PR #248 was independently reviewed and received through merge
`7189eee3c8197dfada5f13c9e3975806ec3f4b16`, whose tree exactly matches the
qualified head. Its complete Workbench receipt contains 107 advisory matches:
94 Python and 13 JavaScript-family. Complete scanning does not adjudicate them.

The follow-up canary keeps the same frozen Workbench source, engine identities,
original rules, strict validation and before/after controls. An explicit
diagnostic reuses profile staging, diagnostic checks, exact target/rule receipt
validation and the existing clean-source binding before retaining only finding
IDs, paths, severity, checked start/end coordinates and input hashes. Raw source,
messages, metavariables, traces and raw scanner reports are not uploaded. Two
local tests prove field allowlisting and rejection of unusable coordinates.
The diagnostic cannot produce acceptance: its status is `unreviewed-advisories`.

The initial frozen source supplies triage evidence only. Receiver repairs and
other accepted PRs must be present before the final source is frozen and scanned
again. The offline source/rules/targets review remains a separate exact receipt;
only the existing normalized offline caller SHA may differ. The diagnostic
changes neither production scanner gates nor trusted review entries. Receiving
changes, revised flow reasons, final native execution and independent review
remain with the integrating owners.

## Interim integration diagnostic

The next diagnostic pins the combined Workbench integration source
`14be4b96f8a0f1fec94d8d4d2cd0b12b9152e4b7`, tree
`8c2af88b6064ea233fbb375e13f6d43a3c4f2083`. Independent enumeration of that
complete Git tree gives 155 Python, 53 JavaScript-family and nine Swift files:
217 total, with the same 187 applicable rules. The canary checkout and strict
receiver assertion move together to that immutable source; engine, rule,
diagnostic and coverage controls are unchanged. This interim run obtains
updated Qodana advisory metadata and the separate exact 2.0 offline receipt.
Neither source is a final freeze or an adjudication. Any identified source
repairs require a further integrated-source run and independent flow review.

## Final integrated source and reviewed findings

The integrating agent froze Workbench
`14be4b96f8a0f1fec94d8d4d2cd0b12b9152e4b7`, tree
`8c2af88b6064ea233fbb375e13f6d43a3c4f2083`, after reviewing all 111 individual
Qodana dispositions and the relevant current UI, server and CLI boundaries.
Only the existing normalized offline-provider caller pin may change without a
new source review; every other source change invalidates the offline receipt.

Native [run 46444864102](https://github.com/edithatogo/repository-standards/actions/runs/46444864102)
at provider `42088cca319c5c141c6246ab921dabd014e04e3f` passed both canary jobs.
The unchanged qualification controls cover the 2.0 parser failure, corrected
2.1 conditional parsing, Python and C# derivative controls, all 393 original
rule IDs, both entrypoints and the complete 217-file receiver. The receiver
loaded 187 applicable rules with zero analysis errors and 111 advisories:
93 Python, 18 JavaScript-family and zero Swift.

The exact, source-bound dispositions are retained in
[the Python review](evidence/workbench-14be4b9-python-review.json) and
[the JavaScript review](evidence/workbench-14be4b9-javascript-review.json).
The Python review covers 52 intentional test oracles and 41 context false
positives: 11 SQL, 17 URL-opening, six XML, four subprocess, two timing-jitter
and one legacy SHA-1 fixture record. Its 30 source files and eight original
rules were hash-verified. Six hostile or oversized sitemap controls were
rejected before parsing; one scoped positive control passed without network
requests. The JavaScript review covers 18 context false positives, including
the custom DOM lookup helper, fixed fixture/import values, validated browser
navigation and a function callback misidentified as string evaluation.
Independent integrating-agent review of both sets found no blocker. These
records establish bounded dispositions, not universal vulnerability absence.
Their original author-review metadata is retained; the independent integrating
review is recorded here. No Qodana rule, vendor byte, exclusion, threshold or
production scanner gate changes as a result of these dispositions.

The same native run emitted the exact strict OpenGrep 2.0 offline diagnostic:
11 findings, 105 targets, zero errors and scanner exit 1. The checked source is
`30f95ae301eef30fd671888de56e90b7cae72170f4aeb2582f2d702891bc3a43`,
the unchanged rules digest is
`06e57369245d8895b85feabb8b936151c4233071edc81a5f9f47d193592636c0`,
and the complete target digest is
`5f18963d1c890825a77f486312110e482e9fb2bdefa75217b4b14a143f10d205`.
The integrating agent and a separate agent reviewed each source-to-sink flow;
the [independent receipt review](evidence/workbench-14be4b9-offline-review.json)
also recomputed the full source and target bindings. The new browser fixture
emits only fixed status/workflow names and platform/browser metadata; its
capability URL stays in a private child pipe and external navigation is
aborted. The carried Knowledge result moved by 18 lines; the other carried
source contexts are unchanged.

`security/offline-ai/.opengrep/archive-local-flows.json` now records exactly
those 11 reviewed local flows. Matching their native metadata through the
unchanged summarizer produces 11 reviewed matches and zero blocking matches;
source/rule/target changes, extra or duplicate findings and incomplete scans
retain their existing blocking behavior. This is a precise receipt update,
not a rule suppression. The 17 existing source-scope and immutable-policy
tests passed locally on CPython 3.12.14. The actual full image controls,
inventory and vulnerability evidence must pass on the new immutable source
before its consumer pin is admitted; local tests do not replace that run.

Source commit A retains all reviewed bytes. Its direct child B changes only
the reusable workflow's internal policy SHA to A, preserving the existing
ancestry and byte-equivalence check. Hosted check URLs and actual image
identities are recorded in PR #252 after execution, avoiding a documentation
edit that would invalidate the source selected by B. No provider merge or
consumer activation is implied by this source record.

The separate [Scorecard SAST history audit](evidence/workbench-scorecard-sast-history-audit.json)
retains the bounded review of main `573107dbc793c0fa426bebe899e20f85697147f2`:
all 30 sampled commits map to six merged PR heads, each with successful CodeQL
language jobs before merge. Their security suites occur at positions 31 or 32
in the observed REST results. Scorecard 5.7.0 source uses a first-30 check-suite
query/cache; this supports the detection-limit explanation. The original
GraphQL response was not captured, so the REST ordering is not presented as
an observed GraphQL payload. The integrating agent and a separate agent
reproduced the history evidence. This audit supports only the documented
SAST-history false-positive disposition; it changes no workflow or SAST rule.
