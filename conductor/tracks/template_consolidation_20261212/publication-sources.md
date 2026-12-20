# Publication source receipt and receiving work

Observed 13 December 2026, Australia/Brisbane. The repository owner authorized
source PR reception first, followed by consolidation. The two obsolete offline
drafts were closed only after the published central handoff; their unfinished
requirements remain open.

## Admitted source commits

| Source | Final admitted commit | Ordinary source PRs | Other disposition |
| --- | --- | --- | --- |
| arxiv-paper-template | `0334455cd2f930d995b62ebe96d0a6d79dc67bd6` | [#11](https://github.com/edithatogo/arxiv-paper-template/pull/11), [#23](https://github.com/edithatogo/arxiv-paper-template/pull/23), [#36](https://github.com/edithatogo/arxiv-paper-template/pull/36), [#38](https://github.com/edithatogo/arxiv-paper-template/pull/38) merged | Offline [#19](https://github.com/edithatogo/arxiv-paper-template/pull/19) superseded; duplicate [#37](https://github.com/edithatogo/arxiv-paper-template/pull/37) closed after its complete one-line change was received through #38 |
| arxiv-latex-template | `0f4e8832a31d10c6993831a20edc02b24ddd8943` | [#10](https://github.com/edithatogo/arxiv-latex-template/pull/10) merged | Offline [#7](https://github.com/edithatogo/arxiv-latex-template/pull/7) superseded |
| Academic-project-page-template | `21882b8089b83cf933808143b8b2e07a0ca911bf` | [#5](https://github.com/edithatogo/Academic-project-page-template/pull/5) merged | Upstream fork; no visibility or archive change performed |

All three sources had zero open PRs at the source freeze. The paper's final
receiving manuscript, TeX Live matrix, HTML, privacy, security and reconciliation
checks passed. The LaTeX required gate, manuscript PDF and preflight passed on
its final source; the website's final receiving privacy check passed. Exact
heads, merge commits, check URLs, preserved source issues and duplicate proof
are in [the machine-readable receipt](publication-source-receipts.json).

Paper #11 needed a real artifact-retention repair: rebuilding the source package
deleted an earlier readability report. The report now runs after the final
rebuild and variant preparation; an eight-test suite protects that order. Native
artifact inspection confirmed the report is retained. #23 pinned all five
runner-hardening actions and avoided adding a second updater. #38 preserved the
NLTK security update, removed obsolete version literals from the pinning test,
and installed a current hash-verified runtime set. Its actual native corpus,
readability, PDF, source and HTML checks passed. The local NLTK downloader
refused a configured proxy under its SSRF protection; no bypass flag was used.

Website #5 originally proposed ESLint without a configuration. The received
repair adds real flat configuration for the maintained entrypoint, removes an
unused binding, preserves plugin calls and runs ESLint 10.17.0 under Node
24.24.0. Independent source review reran the linter. No browser UI test was
claimed. The reference patch reconstructs the admitted website Git tree
`44d2fd1ce5cdad880a0eba5c900b9f1b42576c35` exactly from common upstream
`db5604084c8f0c585a8f0c5cf772a9bd7563e46f`.

## Receiving boundary

The canonical publication package is `publishing/arxiv`; the distinct CSL/style
variant remains `publishing/arxiv-latex`. Root
`.github/workflows/publication-tools.yml` must qualify actual relocated builds.
Nested donor workflows remain provenance only. The website reference retains
its complete ten-file delta in the exact patch, nine source overlay files after
removing obsolete Dependabot configuration, upstream README, source manifest and
new npm lock without duplicating the stock media, fonts or site HTML/CSS.

The root Git index and `.gitmodules` must contain these exact gitlinks:

| Root path | Source repository | Commit |
| --- | --- | --- |
| `publishing/arxiv/.repo-tools/sourceright` | edithatogo/sourceright | `f0c2c7c5dc9c2a25724e11985eb2b906d34c7c17` |
| `publishing/arxiv/.repo-tools/authentext` | edithatogo/authentext | `ca67b2a974f91c19dba5dc092eebf6a4f70a804c` |

The nested donor `.gitmodules` alone does not initialize these submodules.
Keep the existing official Conductor root mapping. Source archives omit gitlink
contents; preserve the pins and checkout contract instead of recording empty
directories as complete dependencies.

### Native updater discovery on 20 December 2026

The receiver's root `.gitmodules` is authoritative for native Renovate submodule
discovery. Its manager is scoped to `includePaths: [".gitmodules"]`; the nested
donor file remains admitted provenance. Native discovery previously selected
both files and attempted to resolve the donor's unprefixed paths from the
receiver root, producing a mapping warning even though the actual publication
gitlinks are present under `publishing/arxiv/.repo-tools/`.

This discovery correction does not change either manifest blob or any gitlink.
The root mapping continues to expose both publication tools; Conductor retains
its separate stable-release update owner. Candidate qualification and receiving
observations belong to the
[skill-update follow-through](../skill_dependency_updates_20261216/plan.md#publication-submodule-discovery).
The historical admitted source pins above retain their original date and scope.

Neither manuscript donor had a repository licence file. Their imported material
is not relicensed by the root Apache licence. The website's inherited CC BY-SA
statement, upstream attribution and separate asset terms remain. Each component
records its own licence scope.

## Source backlog carried forward

These source issues remain open obligations, not automatic completions. Their
full original bodies are retained in the JSON receipt. Assign final completion
only after receiving evidence or a documented applicability decision.

| Source issue | Receiving ownership and acceptance |
| --- | --- |
| arxiv-paper-template [#7](https://github.com/edithatogo/arxiv-paper-template/issues/7) | Publication roadmap: current arXiv processor surveillance, portable clean-room preparation, accessibility/tagging and figure fixture, bibliography-quality assessment, provenance-tool pins, explicit submission gates |
| arxiv-paper-template [#13](https://github.com/edithatogo/arxiv-paper-template/issues/13) | Publication testing and CI applicability: preserve replay/failure contracts and the relocated native compiler/HTML/PDF/variant gates; document exclusions instead of claiming universal coverage |
| arxiv-paper-template [#14](https://github.com/edithatogo/arxiv-paper-template/issues/14) | Central sole-maintainer security/context, branch protection and recovery, healthy single updater, applicability of real coverage evidence |
| arxiv-paper-template [#15](https://github.com/edithatogo/arxiv-paper-template/issues/15) | Parent of #13/#14; close only after their received evidence or explicit exclusions |
| arxiv-paper-template [#28](https://github.com/edithatogo/arxiv-paper-template/issues/28) | Historical Renovate dashboard; receiving Renovate must discover publication requirements, Actions and npm locks before donor retirement |
| arxiv-latex-template [#1](https://github.com/edithatogo/arxiv-latex-template/issues/1) | Legacy publication test/CI applicability and native required-gate receipt |
| arxiv-latex-template [#2](https://github.com/edithatogo/arxiv-latex-template/issues/2) | Central sole-maintainer security/context and single-updater applicability |
| arxiv-latex-template [#3](https://github.com/edithatogo/arxiv-latex-template/issues/3) | Parent evidence closure for #1/#2 |
| arxiv-latex-template [#4](https://github.com/edithatogo/arxiv-latex-template/issues/4) | Historical dependency dashboard; verify the receiver provider before retiring donor automation |

The [offline security handoff](offline-security-handoff.md) preserves isolated
runners, immutable scanner images, local model assets, no-network runtime
qualification and actual finding review. Closing source drafts neither deploys
those systems nor changes their acceptance gates.

## Current consumers and retirement gates

Search results are discovery evidence; named live source files were read again
before this mapping. Historical evidence records retain their original source
SHAs and receive successor links rather than rewritten history.

| Consumer | Existing reference | Required successor work |
| --- | --- | --- |
| pelican-bench | `src/pelicanbench/publication.py` requires a local clone of arxiv-paper-template; `validation.py`, ecosystem registry and publication docs name it | Receive a focused consumer PR pointing preparation to the published central `publishing/arxiv` component and exercise the actual generated command/validation contract |
| voiage | `roadmap.md` describes the old template architecture and old TeX matrix | Update the maintained successor guidance while retaining historical provenance |
| closer-to-whom | `ecosystem/github-repositories.yaml`, `ecosystem/pipelines.yaml`, generated ecosystem docs/audit name arxiv-latex-template and the website fork | Receive successor catalogue mappings; preserve source identity as provenance and regenerate owned derived views where appropriate |
| Existing tutorial/VOI project pages | Footer and README attribution names the public upstream Academic Project Page Template/Nerfies | Preserve upstream attribution; this is not a dependency on the donor fork and should not be redirected to central standards |
| repository-standards historical registry and provider receipts | Original repository identity, classification and source PR links | Root integrator records successor/current status without claiming historical source observations changed |

Source freeze is complete. Receiving CI, consumer successor PRs, backlog
reconciliation and verified retirement settings are separate remaining gates.
No visibility change, archive action, deletion or publication is part of this
source receipt.

## Receiving security refinements

[Refinements](publication-receiving-refinements.json) record removal of two
obsolete donor Dependabot configurations and disabled credential persistence in
three legacy workflow examples. Original source hashes and the complete website
patch remain unchanged. The receiving security gate applies to these retained
examples as well as active workflows. No alert was dismissed.
