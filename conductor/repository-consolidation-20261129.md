# Repository consolidation delivery map — 29 November 2026

Status: source assessment and bounded draft implementation. Each repository's
Conductor track remains the execution authority. This map coordinates those
owners and acceptance gates; it does not activate an estate writer, replace
F01–F07 policy or declare consumer migrations complete.

## Scope and decision criteria

Start from current source and actual consumers. Prefer removing a verified
duplicate or reusing an existing dependency over another repository, framework
or service. Compare the cost of repeated fixes, CI, release and documentation
against dependency coupling, packaging, migration and rollback. Rankings below
are qualitative engineering judgments, not measured hours or realised savings.

The assessment screened the accessible estate and reconciled earlier plans with
current GitHub evidence. `archive-govt-nz` and every donor lane are excluded.
Private-source migration details stay in their private owning tracks; no private
repository names, source, SHAs, receipts or operational data are published here.
A public package boundary does not authorize exporting a private consumer.

For every candidate record: repository identity and visibility, exact source,
licence/notices, distinct consumers and installed pins, package/API parity,
CI/release ownership, source history, smallest reversible step, negative cases
and rollback. A file move, fixture pass, green producer CI or historical release
does not prove accepted downstream behavior. Unknown access/adoption remains
unknown. Preserve current active owners and use one writer per path.

## Ranked public work and current delivery

The ordering favours maintenance value per unit of effort and risk. Private
suite opportunities are intentionally absent from this public ranking.

| Order / group | Expected savings / effort / risk | Smallest useful option and current candidate |
| --- | --- | --- |
| 1. [NwauCore](https://github.com/edithatogo/NwauCore.jl), [registered Julia wrapper](https://github.com/edithatogo/NationalWeightedActivityUnitWrapper.jl), [MCHS](https://github.com/edithatogo/mchs) | Medium / low for notice, higher for release / low for docs, high for silent API cutover | Retire duplicated feature maintenance first. [NwauCore #13](https://github.com/edithatogo/NwauCore.jl/pull/13) and [MCHS #425](https://github.com/edithatogo/mchs/pull/425) preserve the registry route and add installed compatibility gates. |
| 2. [conductor-next](https://github.com/edithatogo/conductor-next), [canonical fork](https://github.com/edithatogo/conductor-upstream-canonical) | High / low–medium / medium | One product implementation; retain upstream reference and accepted consumers. [Product #48](https://github.com/edithatogo/conductor-next/pull/48) adds the missing npm launcher and GUI/CLI fixes; [fork #38](https://github.com/edithatogo/conductor-upstream-canonical/pull/38) records ownership and parity gates. |
| 3. [Hermes hub](https://github.com/edithatogo/hermes-training), [Gemma lab](https://github.com/edithatogo/hermes-gemma-lab), [LFM2 lab](https://github.com/edithatogo/hermes-lfm2-lab), [Ollama pack](https://github.com/edithatogo/hermes-ollama-pack) | High / medium / medium | Extract only the six identical lab helpers first. [Hub #13](https://github.com/edithatogo/hermes-training/pull/13), [Gemma #10](https://github.com/edithatogo/hermes-gemma-lab/pull/10), [LFM2 #10](https://github.com/edithatogo/hermes-lfm2-lab/pull/10) preserve standalone entrypoints and exact candidate dependencies. Accepted hub gitlinks and pack remain unchanged. |
| 4. [Authentext](https://github.com/edithatogo/authentext), [distribution](https://github.com/edithatogo/authentext-distribution) | Medium / low–medium / medium for install URLs | Canonical generation is already implemented. [Source #351](https://github.com/edithatogo/authentext/pull/351) qualifies host install/update/CLI parity/rollback before retiring a delivery surface. |
| 5. [AegisArchive](https://github.com/edithatogo/aegisarchive) archive/knowledge/motion/forge lanes | High / high / high until receiving history and native evidence | Continue the existing [#108](https://github.com/edithatogo/aegisarchive/issues/108) migration owner. R11 remains local-only. [Aegis #111](https://github.com/edithatogo/aegisarchive/pull/111) adds the bounded owner track and action matrix after mandatory guards passed. |
| 6. [SourceRight](https://github.com/edithatogo/sourceright), [SearchRight](https://github.com/edithatogo/searchright), [CiteWeft](https://github.com/edithatogo/citeweft) | High / medium–high / medium–high | Reuse existing neutral provider core per qualified adapter. [SourceRight #162](https://github.com/edithatogo/sourceright/pull/162) adds the consumer-owned qualification track; products and extraction remain separate. |
| 7. [DNZ](https://github.com/edithatogo/dnz), [pydnz](https://github.com/edithatogo/pydnz) | Medium / medium / high for package/rights replacement | Qualify the existing compatibility facade; preserve GPL reference. [DNZ #74](https://github.com/edithatogo/dnz/pull/74) fixes repeated filter values and records package/runtime/rights gates. |
| 8. [OSF Go CLI/MCP](https://github.com/edithatogo/osf-cli-go), [Python MCP fork](https://github.com/edithatogo/osf-mcp-server) | Medium / medium / medium–high for unique tools | Retire only proven duplicate consumer paths. [OSF #156](https://github.com/edithatogo/osf-cli-go/pull/156) records actual Go/Python parity and remaining consumers; no forced cross-language merge. |

Draft PRs are review candidates. Their source commits do not imply accepted
consumer promotion, package publication, archival, visibility changes or
completion of all GUI operations.

## Four-option comparison and preserved boundaries

| Group | Full merge | Shared dependency / generated source | Keep separate | Retire only duplicate |
| --- | --- | --- | --- | --- |
| Julia | A source monorepo is useful; immediate archival freezes registry-facing release work before the handoff is qualified | Preferred development source plus deterministic registry-facing projection after parity | Keep delivery route and direct-Git compatibility while required | NwauCore maintenance notice first |
| Conductor | A single product source is useful, but fork topology and upstream provenance must survive | Product may consume qualified upstream pins | Retain canonical upstream/reference role and pinned consumers | Stop parallel feature development after the 23 divergent paths are reconciled |
| Hermes | Possible later if labs no longer need independent distribution | Preferred first step: one source-only helper package for two real consumers | Keep distinct model configs, training/evaluation and pack/model delivery | Replace six duplicate helpers with thin entrypoints |
| Authentext | Source already converged; another merge adds little | Existing builder generates portable/host packages | Keep old delivery URLs while installed consumers require them | Retire only redundant delivery after host acceptance |
| Aegis | Existing four-module ordinary-source plan; preserve exact history | External providers remain dependencies | Keep native/security owners and unrelated providers separate | Remove only reconciled internal duplication after receiving acceptance |
| Source/Search | Couples citation, legal, editorial and review products unnecessarily | Existing `evidence-search-core` and existing CiteWeft dependency | Preserve CSL/sidecar, review/PRISMA and extraction consumers | Remove one legacy provider only after real consumer dual-run and rollback |
| DNZ | GPL fork versus MIT replacement and colliding package/import names prevent a casual merge | Existing independently implemented facade, qualified contract | Preserve GPL reference/history and old consumers until parity | Replace only consumer paths whose package/API behavior is proven |
| OSF | Go/Python merge couples distinct APIs without removing implementation cost | Reuse provider semantics/fixtures where useful, not a speculative cross-language runtime | Preserve unique Python registration/wiki-content/cache/download/write consumers | Remove a duplicate tool only after that consumer accepts Go behavior |

GitHub [repository archival](https://docs.github.com/en/repositories/archiving-a-github-repository/archiving-repositories)
makes code, tags and releases read-only. For Julia, the concern is the unqualified
handoff of future releases and source ownership; archival itself is not source deletion.

### What already moved; what remains uncertain

- **Julia:** the two small standalone implementations match after module rename.
  General points to NationalWeightedActivityUnitWrapper, while MCHS already has
  CLI/service/native source. Return types, keywords, errors, commands and Julia
  versions differ despite both National manifests saying `0.1.0`. Preserve UUID
  `58dad789-f56a-4ab3-a66f-c15139bf9cbe` and the registered tree. MCHS #425 holds
  installed parity, native Julia CI, release projection and rollback.
- **Conductor:** the inspected baseline has 415 identical common blob paths,
  23 divergent common paths, 35 product-only paths and zero fork-only paths.
  The historical `edithatogo/conductor` URL redirects to the canonical fork.
  Existing npm licence/repository metadata and package identity require separate
  qualification; a root licence does not automatically fix package metadata.
  Product #48 fixes launcher and command forwarding; the normal compiler output
  and source map have been regenerated, committed and independently tested.
- **Hermes:** the six original shared helpers comprise 828 duplicated lines per
  lab. The draft extraction keeps their origins and file hashes, direct command
  names, root/cwd semantics and explicit immutable source installation. It adds
  lazy native imports for configuration-only use and a current-interpreter fix.
  Root source licensing remains unresolved; no new licence assertion or dataset/
  weight movement is made. Native training and accepted-consumer promotion remain open;
  clean wheel and isolated installed-entrypoint checks have passed. Existing hub gitlinks are not silently promoted to candidates.
- **Authentext:** source PR #325 and distribution PR #1 already converged
  generation. Observed release evidence is v3.2.0; source metadata 3.3.0 is not a
  release. Existing installation URLs and historical receipts do not reveal all
  current consumers. Preserve MIT notices, exact source/artifact digests and the
  registry receipt authority. Open #327 retains protected-edit/builder ownership.
- **Aegis:** the [R11 receipt](https://github.com/edithatogo/aegisarchive/issues/108#issuecomment-7250129198)
  records local candidate `e09d437680e8e8c5843b6b10429eb9f8b5415cd3`; current
  source snapshot was `874685617389121d5e37ae2ef496e98577143f21`. Its owner merged
  privacy #105, advancing main to `46b642cd0b9c0d459f3f09292e02994c356d67e2`;
  #111 is based on that current source. Local history or other PR greens do not
  qualify the receiving migration head. #91/#107/#109 and the merged privacy
  implementation retain their separate security, native and provider boundaries.
- **Source/Search:** CiteWeft extraction is already separate, with differing
  accepted consumer pins. Searchright owns an existing neutral crate and migration
  packet; Sourceright currently has no `evidence-search-core` Cargo dependency.
  The producer passport names an older consumer revision. Reconcile it before
  cutover. Source/Search manifests declare MIT OR Apache-2.0; CiteWeft's MIT
  LICENSE versus dual-licence Cargo metadata is an explicit release/provenance
  discrepancy, not permission to relicense.
- **DNZ:** the new compatibility facade exists, but a few fake-client tests do
  not prove installed parity with pydnz. Both use the `dnz` distribution/import
  identity. Preserve the MIT/GPL source boundary, reference history and supported
  Python/Rust qualification. Repeated-filter correctness is a bounded fix,
  not evidence of completed replacement.
- **OSF:** current Go inventory contains 23 read-only MCP tools, including wiki
  listing and DOI resolution. Python retains distinct capabilities. Its metadata
  claims MIT but the inspected root has no licence file; resolve source rights
  before copying or redistributing. Go's Apache licence and v1.0.0 release do not
  qualify every Python consumer. [Homebrew](https://github.com/edithatogo/homebrew-osf)
  and [Scoop](https://github.com/edithatogo/scoop-osf) remain delivery repositories.

## Every GUI aspect must have a CLI route

This requirement covers every user-performable action and inspectable state in
an owned GUI, including navigation, selection, filters, preferences/theme, help,
configuration, execution, approvals, cancellation, diagnostics, export, history,
undo and recovery. Use the same application/service implementation through thin
adapters. A callable library function, HTTP/MCP method, ADB test or `--help`
response by itself is insufficient.

Each owning track must maintain an action-level matrix:

| Required field | Acceptance |
| --- | --- |
| GUI action and state | Actual command/button/view, supported host version and current observed behavior |
| CLI invocation | Documented executable/subcommand/flags or supported configuration operation; literal argument boundaries and noninteractive mode |
| Contract | Same inputs, selected data, settings, outputs, side effects, permissions and validation |
| Failure/recovery | stdout/stderr, machine-readable output where applicable, exit status, cancellation, idempotency, undo and rollback |
| Evidence | Exact source/build/host refs, same positive and negative fixtures, actual receiving test |
| Status/owner | Verified, partial, missing or unavailable; named owning track and next concrete step |

Unknown or externally unavailable host operations remain gaps. Preserve approval,
authentication and logging controls; command access must not bypass them.
Do not mark an entire GUI covered from command count or a partial smoke test.

### Aegis owner handoff: source-inspected gaps

Read against [capture GUI](https://github.com/edithatogo/aegisarchive/blob/874685617389121d5e37ae2ef496e98577143f21/web/index.html),
[viewer](https://github.com/edithatogo/aegisarchive/blob/874685617389121d5e37ae2ef496e98577143f21/web/viewer.html)
and [capture CLI](https://github.com/edithatogo/aegisarchive/blob/874685617389121d5e37ae2ef496e98577143f21/cli/aegis_cli.py).
This records source evidence, not native interaction proof.

| GUI aspect | Existing terminal route / remaining work |
| --- | --- |
| Profile selection and editing | Capture consumes `--profile`; list/create/edit/validate need product commands |
| Start capture, confirm or cancel | Existing profile/output/max-pages/depth/log options; equivalent consent/cancel behavior, native/browser route and authorized robots override remain qualification gaps |
| Pause/resume/stop-finalize | No corresponding terminal action demonstrated |
| Saved-session recovery and hiding recovery prompt | Explicit terminal status/select/resume/recover/preferences remain gaps |
| Debug, diagnostic summary, coverage, audit CSV/JSON | `--log-file` is partial; distinct inspection/export commands remain |
| Saved location and raw export fallback | Output selection exists; discover/status and the GUI's raw .warc/.cdx fallback downloads need explicit equivalent commands |
| WARC/CDXJ/WACZ export and verification | Existing `cli.export_mirror` subcommands; does not establish audit-report export |
| Viewer selection, filters, history and selected-record download | Replay serving exists; terminal record actions remain incomplete |
| Catalogue and document search | Existing `portable.archive_search_intake` and `portable.document_search`; preserve handling and optional agentic-mode boundaries |
| Help, theme and persistent presentation settings | Explicit terminal equivalents still need qualification |
| Quarantine, retention, removal and safe export | Library operations alone are insufficient; add supported CLI with identical authorization/handling |

The owner-scoped matrix and follow-up track are now in [Aegis #111](https://github.com/edithatogo/aegisarchive/pull/111).
Preserve package/launcher names and external providers while qualifying actual
commands and receiving behavior. After execution resumed, required baseline,
leak, station, profile and staged whitespace/Gitleaks checks passed before commit.
The published tree equals the guarded local tree; no required pre-commit guard
was bypassed. The existing R11 history migration and full GUI/CLI implementation
remain distinct acceptance work.

## Wider screen: preserve useful separation

| Repositories | Decision and first reversible follow-up |
| --- | --- |
| [OpenFisca Aotearoa](https://github.com/edithatogo/openfisca-aotearoa), [Better Rules fork](https://github.com/edithatogo/openfisca-aotearoa-br) | AGPL lineage and divergent branches/upstream work require a branch-by-branch consumer inventory before any fork retirement |
| [powerbi-cli](https://github.com/edithatogo/powerbi-cli), [pbi-cli](https://github.com/edithatogo/pbi-cli) | Cloud Node CLI and Desktop/PBIR Python/.NET tooling serve different consumers; assess upstream packages per actual consumer, retain Microsoft component terms |
| [CallTrack](https://github.com/edithatogo/CallTrack), [AndroidCallLogSync](https://github.com/edithatogo/AndroidCallLogSync) | Native calendar versus HTTP delivery and active upstream contribution remain distinct; no full product merge or complete operator CLI claim |
| [Mailweft](https://github.com/edithatogo/mailweft), [Dapane](https://github.com/edithatogo/dapane), [Kairos](https://github.com/edithatogo/kairos), [Rust4PM](https://github.com/edithatogo/rust4pm) | Keep independent capability ownership and releases; reuse qualified dependencies instead of absorbing providers into an application |

Completed historical imports should be reconciled in their owner tracks rather
than reopened merely because the old repository remains visible.

## Validation, delivery and next reversible steps

The local executor was interrupted during implementation and subsequently
returned. Ordinary GitHub source commits preserved reviewable candidates during
the interruption; qualification resumed from separately fetched exact heads.
No encoded payload or workflow writeback mechanism was added.

Independent review identified and corrected Conductor's leading-option argument
handling and Hermes' interpreter mismatch. Restored checks now establish:

- Conductor: normal TypeScript compilation, committed JavaScript/source map, six
  Node tests and 19 Python CLI tests, literal-argument CLI smoke and executable
  npm package dry-run. Independent review reran tests against the committed JS.
- Hermes: eight offline contract cases across the exact hub and both lab
  candidates, a clean inspected source-only wheel, and 17 isolated installed
  entrypoint checks using Python isolation without source-tree imports.
- DNZ: four facade tests on Python 3.12 and supported Python 3.14.10. The fake
  native builder means these remain facade diagnostics, not native-wheel proof.
- Authentext: current Conductor, distribution and docs validators plus ten
  relevant Node tests, changed-file JSON/links and whitespace checks.
- SourceRight: changed-file JSON/links, whitespace and pinned Markdown lint,
  including track files normally excluded by the repository's lint ignore.
- MCHS: Ruff 0.17.3, three maintenance-configuration tests, JSON/links and diff
  checks on Python 3.15.1. Full pytest collection remains blocked because the
  native `nwau_py._rust` extension is not built; Julia/native acceptance is open.
- Aegis: 391 baseline tests with 12 skips, 19 station tests and 96 Node tests,
  CLI/profile/leak checks, 70 local links and actual staged whitespace/Gitleaks
  pre-commit checks passed for the documentation candidate on Python 3.15.2.
- Central policy: the documented Python 3.15.2 suite completed 597 tests with
  38 optional Presidio/Gitleaks checks skipped. Skips are not scanner execution.

Native VS Code interaction, running-child cancellation, supported-platform
packages, native MLX/model evaluation, DNZ wheels, Julia/API parity, host installs
and actual migration rollback remain separate gates. Current hosted checks and
any known workflow failures must be resolved before integration. Source review,
local checks and historical receipts do not establish full GUI/CLI or consumer
acceptance.

| Work | Next reversible step |
| --- | --- |
| Julia notices/track | Review and integrate documentation after current checks; capture actual installed-consumer contracts before selecting a release projection |
| Conductor | Qualify actual native GUI/CLI interactions and supported-platform installed packages; compiler output and focused tests are now verified |
| Hermes | Retain the passing eight-test and isolated-wheel evidence, then qualify native Apple Silicon training/evaluation and any accepted consumer promotion |
| Authentext | Reuse existing builder/tests for one actual host's clean install, update and rollback with old URLs retained |
| Aegis | Use the existing migration owner to qualify the exact R11 receiving history and implement/test one action from the now-recorded CLI matrix |
| SourceRight | Select one provider with an existing producer parity case and run the actual old/new consumer adapters without changing defaults |
| DNZ | Build/install the supported native wheel and run the broader facade/API matrix; retain the passing supported-interpreter filter diagnostics, GPL reference and old pin |
| OSF | Inventory actual Python-tool consumers and dual-run one equivalent Go tool; retain unique tools and distribution routes |

Rollback for documentation is a normal revert. For runtime extraction, retain
the original helper/source blobs and exact old pins. Later migrations must
restore prior package IDs/configuration and demonstrate recovery without data
loss. No repository is archived, renamed, made public, published or merged by
this delivery map. Current native checks, independent source review and applicable
owner-specific guards remain integration requirements.

## Central candidate scope

Owned files are this map and its Conductor index link. No profile, schema,
registry, managed writer, security policy, workflow, F01 live inventory or F03
apply permission changes. The central Python 3.15.2 policy suite passed with the optional scanner skips
recorded above, alongside ten local link checks and diff validation. This final
evidence update requires the same affected checks before acceptance. Keep this
PR draft pending current hosted qualification; no live policy deployment is
claimed.
