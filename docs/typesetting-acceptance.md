# Typesetting acceptance and maintained ownership

Current observation: **17 December 2026, Australia/Brisbane**.
Owner: [central #5](https://github.com/edithatogo/repository-standards/issues/5).
Implementation belongs to [F04](../conductor/tracks/frontier_04_verification_harness_20261113/index.md),
release evidence to [F05](../conductor/tracks/frontier_05_release_supplychain_20261113/index.md),
and outcome/claim boundaries to [F07](../conductor/tracks/frontier_07_observability_certification_20261113/index.md).

**The original build baseline is received; the full document programme remains
open.** Central #5 owns the six governance checklist items: classification,
release applicability, qualified baselines, active protection, both native
receipt paths and recorded receiving evidence. Consumer UMTHESIS #13/#22 retain
the broader document requirements. This package repairs executable applicability,
consumes native receipts with linked artifacts, and preserves LaTeX replay
evidence in the maintained receiver. Institutional, accessibility and publication
acceptance keep their separate evidence requirements.

This is the mutable current readiness record. The dated
[Typst](typesetting-unimelb-typst-assessment.md) and
[LaTeX](typesetting-unimelb-latex-assessment.md) assessments remain historical
evidence with their original source identities and measurement denominators.

## Maintained ownership

| Capability | Maintained location | Evidence and boundary |
| --- | --- | --- |
| Generic LaTeX/Typst starters | `templates/latex`, `templates/typst` here | [Template consolidation](../conductor/tracks/template_consolidation_20261212/index.md) retains imported lineage and native receiving gates. |
| arXiv publication and distinct CSL/style variant | `publishing/arxiv`, `publishing/arxiv-latex` here | [Source receipt](../conductor/tracks/template_consolidation_20261212/publication-sources.md); root `publication-tools.yml` executes the maintained packages. Nested donor workflows remain provenance. |
| UniMelb Typst, LaTeX and Quarto | [unimelb-thesis-template-typst](https://github.com/edithatogo/unimelb-thesis-template-typst), including `engines/latex` and `engines/quarto` | [Receiver #44](https://github.com/edithatogo/unimelb-thesis-template-typst/pull/44) and [receiving record](https://github.com/edithatogo/unimelb-thesis-template-typst/blob/b4f7b155d25c9cca83cf845a0efc7234d20666f4/conductor/tracks/thesis_consolidation_20261212/receiving-main-2026-12-15.md). |

The thesis receiver imported all 87 LaTeX files from
`846566cac172774d8d5a0168e9ea9fb7120cb84c` and 54 Quarto files from
`ba1bbc0d3122ec3897f96228c5dc1cf004dde2cb`. Observed receiver source is
`b4f7b155d25c9cca83cf845a0efc7234d20666f4`, tree
`32db17309d019654d4800eeed3e2465b2dde746b`.

New engine governance belongs in that receiver. Preserve donor issue history
and transfer unfinished acceptance to existing receiver owners. Closed LaTeX
#18 did not establish full shared-contract acceptance; its remaining obligations
belong to receiver UMTHESIS #13/#22 and central #5. No archival, visibility,
deletion or publication action is part of this reconciliation.

### Classification disposition

The [central receiving reconciliation](../conductor/tracks/template_consolidation_20261212/receiving-reconciliation.md)
and the [thesis receiving record](https://github.com/edithatogo/unimelb-thesis-template-typst/blob/b4f7b155d25c9cca83cf845a0efc7234d20666f4/conductor/tracks/thesis_consolidation_20261212/receiving-main-2026-12-15.md)
establish the maintained successors. The registry now resolves the seven
typesetting entries as follows:

| Repository suffix | Maintenance tier | Release maturity | Canonical status | Maintained successor |
| --- | --- | --- | --- | --- |
| `arxiv-paper-template` | `historical` | `not_released` | `superseded` | Central `publishing/arxiv` |
| `arxiv-latex-template` | `historical` | `not_released` | `superseded` | Central `publishing/arxiv-latex` |
| `template-solo-latex` | `historical` | `not_released` | `superseded` | Central `templates/latex` |
| `template-solo-typst` | `historical` | `not_released` | `superseded` | Central `templates/typst` |
| `unimelb-thesis-template-latex` | `historical` | `experimental` | `superseded` | Thesis receiver `engines/latex` |
| `unimelb-thesis-template-quarto` | `historical` | `not_released` | `superseded` | Thesis receiver `engines/quarto` |
| `unimelb-thesis-template-typst` | `maintained` | `experimental` | `canonical` | Existing combined thesis workspace |

The five `not_released` entries have no GitHub release objects in the full
collections read on 17 December. This describes the observed release channel;
it does not assert absence of distribution elsewhere. Typst has historical
releases through v0.2.1, and the LaTeX donor has v1.2.0 with its original
11,752-byte PDF. The preservation record explicitly retains that PDF's historical
truncation. The `experimental` classification is a conservative current maturity
disposition: the full shared-contract and published-bundle assurance remain
unqualified. It neither changes historical release tags nor asserts stable
institutional acceptance.

Existing `published` supply-chain applicability for both UniMelb templates
remains required. Quarto's `none` disposition follows its absent release objects
and unchanged source-only import; a future package or PDF release requires a new
published-artifact assessment. Original provider evidence, import pins, visibility
and support declarations are preserved.

The existing rollout planner excludes `historical`/`superseded` donors from new
standalone rollout targets. This is the intended source-ownership cutover to
the already received components; the registry retains their identities and
evidence history. Component qualification remains separate from live-consumer
canary acceptance. No donor is archived, deleted or made private here.

## Executable applicability and coverage

The document profile remains `latex`, `typst` or `research-paper`. The legacy
auditor now combines inherited executable applicability, bounded regular Python
source observations and explicit coverage/receipt declarations. Incomplete trees
remain unavailable. Source inventory selects controls; it does not prove tests,
provider uploads or passing receipts. This does not add a coverage collector to
the separate F01 estate-evidence pipeline.

The `arxiv-paper-template` registry's previous
`not_applicable_no_executable_coverage` assertion is withdrawn. Observed source
[`7a657c3a861c5f5e1dad69e322b665be05f8bf59`](https://github.com/edithatogo/arxiv-paper-template/tree/7a657c3a861c5f5e1dad69e322b665be05f8bf59)
contains seven Python helpers and `tests/test_readiness.py`. Coverage is warranted.
The [18 December Codecov evidence](../conductor/tracks/frontier_01_evidence_inventory_20261113/codecov-public-receiving-20261218.json)
qualifies the recorded donor default-branch scope; PR report processing was
observed without a provider status. The receiving package preserves seven helper
roles. This does not revive donor development or rewrite import pins.

| Current native component | Actual measured scope | Observation and limit |
| --- | --- | --- |
| Typst maintenance | Eleven named helpers; 2,919 statements, 1,174 branches | [Coverage job](https://github.com/edithatogo/unimelb-thesis-template-typst/actions/runs/49532354743/job/152499682758): coverage.py combined **94.11%**. Successful Codecov patch status does not supply a new global provider percentage. |
| Consolidated LaTeX | Nine helpers; 1,075/1,144 lines, 465/500 branches covered | [Engine job](https://github.com/edithatogo/unimelb-thesis-template-typst/actions/runs/49532354722/job/152499683532): **164 passing tests**, displayed combined **94%**, line **93.97%**, branch **93.00%**. |

Both concern the receiver revision above. TeX/Typst layout, PDF semantics and
whole-repository coverage are outside these denominators. Historical provider
evidence revisions in the registry remain unchanged. Current measurements do
not silently replace earlier Codecov qualification or change coverage floors.

## Inspected native baseline

The [Typst native job](https://github.com/edithatogo/unimelb-thesis-template-typst/actions/runs/49532355468/job/152499685692)
executed 127 contract and 349 maintenance test methods, native/rendered corpora,
21 bounded adapter cases, 64 supplied-data policy fixtures, eleven replay controls
and ten actual receipt/tamper controls. These remain different denominators.

| Native object | Identity |
| --- | --- |
| Provider artifact | `16876106157`, `template-verification`, 35,803,445 bytes |
| ZIP SHA-256 | `0598469faada06f73087c103f3cff4dd542bd16e80f25f09be3fe2dfa2e859d7` |
| Central-v1 wrapper SHA-256 | `aea7cf6597e2913148c4f223af19fb581d341f8583601ad09b609a238df400ae` |
| Generated | `2026-12-15T11:49:14.704574+00:00` |
| Producer review deadline | `2026-12-22T11:49:14.436458+00:00` |

The wrapper result is **partial: two passes and 52 skips**. Its native sidecar
records all **51 requirements: 15 blocked and 36 unexecuted**. All 1,397 distinct
wrapper-listed artifact digests were checked; the native producer's 1,395 payload
count excludes two derived outputs. Preserve both scopes. Schema v1 is unchanged.

The central consumer reuses `verify_receipt.py` for expected digest, repository,
revision, required checks and time bounds, then checks confined artifact bytes
and source-bound native sidecars. It preserves partial status. The complete
bundle is internal provenance, not a public/reviewer-safe projection. Byte
consistency is not independent producer authentication or release authorization.

Run `scripts/verify_typesetting_receipt.py` with the extracted bundle directory
and independently sourced `--sha256`, `--repository`, `--revision`, `--tree`,
`--not-before` and `--review-by` expectations. Repeat `--require-check` for the
complete expected check inventory and `--requirement-id` for all expected
requirement identifiers. Do not derive those expectations from the bundle being
checked. The command emits JSON to stdout without executing bundle contents.
Exit **1** means a consistent partial/failing result; exit **2** means invalid,
unavailable or inconsistent evidence. This bounded projection cannot return
whole-programme acceptance. See `--help` for optional receipt/sidecar paths.

LaTeX artifact `16875651812` has ZIP digest
`053bcfc46a4c485cf195178a4f559fb09529e1c8f57a1e1638721f8232789e40`.
It contains a fresh 20-page example, 18 canonical fixtures and one rendered
metadata/abstract specimen. Logs show matching PDF bytes, normalized text and
page counts across two same-toolchain clean builds. A later fresh provenance
step deletes replay output before upload; the receiver repair retains it first
in a separate evidence directory. Successful replay logs are distinct from a
retained replay sidecar or independent cross-environment reproducibility.

### Bounded LaTeX receipt path

The receiver-owned `scripts/export_latex_receipt.py` operates outside the
preserved `engines/latex` import. It projects the available contract,
verification, replay, provenance, rights and accessibility reports into the
unchanged central schema v1 and a versioned native sidecar. Its six bounded
observations and seven unresolved gates produce a **partial** receipt.

The central `scripts/verify_latex_receipt.py` consumer checks that projection
against independent source, contract, fixture and time expectations. Its CLI
requires the bundle directory, `--sha256`, `--repository`, `--revision`, `--tree`,
`--contract-revision`, `--contract-sha256`, `--fixture-manifest-sha256`,
`--fixtures` pointing to trusted canonical fixture JSON, `--rendered-fixture`,
`--not-before`, `--review-by`, and repeated `--require-check` arguments for the
complete thirteen-check inventory. Obtain those expected identities through the
trusted receiving/source route; the bundle cannot supply its own expectations.

The metadata rendering is a native reported observation. Its temporary specimen
PDF is **uncollected** and its bytes are **unverified**. Binding the report's
recorded digest does not replace the missing PDF. The retained example/replay
PDFs are separate artifacts and keep their own identities. Institutional,
accessibility, rights, full-contract, independent-replay and release gates
remain unresolved. Exact final source execution and actual bundle consumption
are required before this path contributes to central governance closure.

## Protection and remaining acceptance

The [live receiver ruleset](https://github.com/edithatogo/unimelb-thesis-template-typst/rules/27266891)
already requires conversation resolution, zero approving reviews, no CODEOWNERS
dependency, strict current-base checks and owner recovery. All thirteen desired Actions-bound contexts are now active. The five additional
checks were saved through GitHub and independently read back through the
connector, all with integration `15368`:

- `LaTeX engine and preserved capabilities`;
- `Quarto Typst and HTML books`;
- `Quarto LuaLaTeX books`;
- `CodeQL CI (actions)`;
- `CodeQL CI (python)`.

Live ruleset `27266891` records the update at `2026-12-17T08:46:35.817+11:00`.
The prior reauthentication hold is resolved. The complete thirteen-context set,
strict checking, zero approvals, conversation resolution and owner recovery were
read back after the save; no bypass or protection weakening was used.

| Acceptance requirement | Current disposition and existing owner |
| --- | --- |
| Original reusable/template smoke baseline | Received; [central #6](https://github.com/edithatogo/repository-standards/issues/6) is closed. Qualified compiler floors and exact build pins are retained. |
| Mixed-component applicability and receipt consumption | This F04 package; exact-head local and hosted results below precede reception. |
| Receiver protection delta | Complete: all thirteen desired contexts saved and independently read back on 17 December; existing protection/recovery settings retained. |
| Full shared metadata/order/invalid-input contract | Receiver UMTHESIS #13/#22; compatibility contract remains planned/unexecuted for full adapter acceptance. |
| Institutional, rights and accessibility acceptance | Existing consumer owners; actual approvals, final binary rights projection and PDF/UA/PDF/A qualification remain absent. |
| Reproducibility | Bounded synthetic replay in one observed environment; complete environment image, independent rebuild and release-bundle qualification remain open. |
| Published-artifact supply chain | F05 and consumer release owners; artifact-bound SBOM/provenance and independent published-bundle verification remain open. Existing `published` applicability is retained. |
| Central governance closure | #5 requires both Typst and LaTeX receipt consumption, resolved classification and exact-head hosted reception. Until those results are recorded, the issue remains open. |
| Programme and estate completion | F04/F05/F07 and consumer UMTHESIS #13/#22 retain their unresolved requirements independently of central governance closure. No exception or certification flag suppresses incomplete requirements. |

## Implementation and validation

Central base: `f5ddb9438ee5fcd2583fb256549cc3a477a1d3af`.
Candidate: `codex/issue-5-typesetting-acceptance-20261217`.
One integrator owns registry/docs/Conductor and reception; separate writers own
the applicability auditor and receipt consumer. The thesis receiver owns its
separate evidence-retention package. Independent reviewers are read-only.

On qualified Python 3.15.3, the applicability change passed 68 focused tests and
the linked-artifact consumer passed 19 tests. The actual native bundle consumer
verified 1,397 linked artifacts (24,324,148 bytes) while preserving its partial
result. Canonical changed-path preflight passed isolated tests, all 17
pin/integrity checks, four Conductor coherence checks and compile/diff checks.
No workflow-hygiene check was applicable to the central source increment.

The additional LaTeX consumer passed 17 focused tests alongside the 19 existing
Typst-consumer tests on Python 3.15.3. Synthetic exporter-to-consumer integration
preserved a partial result for eighteen normalization cases, thirteen linked
artifacts and one explicitly uncollected reported specimen. This tests interface
compatibility; it is not a native compiler run or receiving acceptance.

Independent source review found no material correctness or security defect in
the applicability change, linked-artifact consumer or receiver replay repair.
Its registry whitespace finding was corrected. Independent supplemental Python
3.12.16 runs passed all 19 consumer tests and four receiver regression tests;
these are separate from qualified Python 3.15.3 evidence.

The full documented policy command was attempted but interrupted before its
summary by workspace disconnections. No complete local result is claimed.
Exact-head hosted full-suite acceptance and protected reception remain required.
Temporary checkouts were restored from exact remote revisions after an earlier
workspace reset. No checks or failures were suppressed to obtain a passing result.

Final source review, hosted checks and protected receiving evidence belong to
[central PR #555](https://github.com/edithatogo/repository-standards/pull/555),
[receiver PR #50](https://github.com/edithatogo/unimelb-thesis-template-typst/pull/50)
and the dated receiving checkpoint in [#5](https://github.com/edithatogo/repository-standards/issues/5).
Those later records supersede candidate readiness without changing the source
identities or denominators of the inspected baseline above.
