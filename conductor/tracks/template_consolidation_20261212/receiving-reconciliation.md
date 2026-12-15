# Receiving reconciliation

Observed 15 December 2026 (Australia/Brisbane). This record supersedes readiness
statements based only on the historical candidate runs. It does not change the
historical receipts or grant repository-retirement authority.

## Exact central reception

| Identity | Git evidence |
| --- | --- |
| Receiving PR | [#437](https://github.com/edithatogo/repository-standards/pull/437) |
| Exact PR head | `8ccfb46f131ba29084d2fd4e1a95ac1fec89baf4` |
| Received commit | `c8ca38b069c7388303863fdc2d80080303dca2f9` |
| Identical PR and received tree | `ce2ff5f17b9b4e0ba9556a81b091049c928813dd` |
| Main observed before this correction | `a4622dbe7995f3762ef1573d931e2a77c554a96f` |
| Main received during final verification | `43f65dc7ea0b574d1cce18ea2a7f2e4f42e8786d` |
| Main observed on the sequential-integration continuation | `ef561c63f00dbe8eeefda721c3784fa8ba7fd2b2` |
| Main verified through the existing GitHub connection | `51500990198d49a83181624d4d840aa002ca9136` |
| Concurrent F02/F05 and maintenance source preserved during integration | `18f079381a0420eebdbd0f43f9d8a3ff2e4fa306` |

The received commit is an ancestor of that main. No second integration of #437
is needed. The old remote consolidation branch was not advertised. This
continuation keeps the existing local work-package branch. The owner has now
authorized completing code integration one by one using Ponytail; package,
release, documentation-site and manuscript publication and repository-settings changes remain out
of scope. Normal local merges preserve the later #475 through #478 changes,
including the latest policy workflow bytes. No second integrator is introduced.

The Conductor gitlink was already repaired by
[#449](https://github.com/edithatogo/repository-standards/pull/449), received at
`18cb345a12664b9564e7c86f9b6e08ab31f8c234`. Both the gitlink and lock name official
release 0.4.1 at `7a5c560a4fdf5297be58594cc37527eb12790272`. Installation and
context checks pass on this local continuation with that unchanged gitlink and
lock. This correction adds a narrow
Renovate rule preventing independent Conductor gitlink automerge; a release
update still requires the matching lock and runtime qualification. It retains
the shared Renovate provider and adds no mandatory human reviewer.

## Security and provider evidence

The actual immutable policy selector passes on `a4622dbe7995f3762ef1573d931e2a77c554a96f`
and exports policy `572a25d70d3cd8533caac0c2d0f6236a20f15829`. This proves
ancestor and source-byte agreement for that observed head. The later main
`43f65dc7ea0b574d1cce18ea2a7f2e4f42e8786d` changes the read-only conflict-observer
workflow and its tests while retaining the earlier policy pin. Source selection
there correctly fails because the newer source is not yet bound. The saved
failure remains historical evidence for that head. The subsequent observed
`ef561c63f00dbe8eeefda721c3784fa8ba7fd2b2` changes the Workbench policy and
self-reference again. The subsequent [#478](https://github.com/edithatogo/repository-standards/pull/478)
binds the received `ef561c63` source and lands at `51500990198d49a83181624d4d840aa002ca9136`.
Fresh provider readback confirms both `image-controls` and `dapane-image-controls`
passed on its exact PR head `d5b18f0605bbee974a7a0718aaccaff58ab8839b` in
[run 49512915845](https://github.com/edithatogo/repository-standards/actions/runs/49512915845).
Those checks qualify that source/pin sequence; the older local failure and
preview pass are not substituted for them or for this continuation's next gate.

The workflow contains `image-controls` and `dapane-image-controls`; it is
path-filtered on pull requests and also supports explicit dispatch. The policy
workflow contains `policy-gate` and `community-standards`. Other receiving lanes
cover the seven starters, Conductor, shared Typst and publication tools. Legacy
package provenance is a separate main-only attestation after its required gate.
The existing GitHub connection now exposes the protected branch's enforced
contexts: `policy-gate`, `Analyze (actions)` and `Analyze (python)`, all from
GitHub Actions. No additional rulesets were returned. The detailed classic
protection endpoint returns 403, so no unobserved protection option is inferred.
The cloud `gh` session remains unauthenticated; no new credential was created.

Fresh provider readback also verifies the original receiving commit
`c8ca38b069c7388303863fdc2d80080303dca2f9`: all seven native starters passed in
[run 49056040245](https://github.com/edithatogo/repository-standards/actions/runs/49056040245),
all seven publication jobs and the main-only legacy package attestation passed
in [run 49056040231](https://github.com/edithatogo/repository-standards/actions/runs/49056040231),
and Conductor passed in
[run 49056040284](https://github.com/edithatogo/repository-standards/actions/runs/49056040284).
These are actual receiving-main results, separate from historical candidate
`539f273`. All seven starter jobs also passed on the current baseline `5150099`
in [run 49514804350](https://github.com/edithatogo/repository-standards/actions/runs/49514804350).
The new continuation still requires its own exact-head protected checks.

The [existing provision contract](../../../security/offline-ai/provision/README.md)
requires a separate pin-only follow-up after any new source reception, binding
the actual received source commit and rerunning image qualification. A local
source/pin preview may exercise the unchanged selector, but cannot qualify a
future squash commit or replace actual image, model, scanner, vulnerability,
runner and release gates. No gate has been relaxed.

Current policy integration already has owners in [#485](https://github.com/edithatogo/repository-standards/pull/485)
and [#487](https://github.com/edithatogo/repository-standards/pull/487).
The former owns the Workbench source-digest repair; the latter proposes a new
workflow-identity binding. They overlap in the reusable workflow. This template
continuation must not create a competing pin integrator or treat either proposal
as received. Final binding and both real image jobs follow whichever contract
actually lands. Image-build success alone does not prove a newly proposed
reusable-workflow identity guard has executed in a real caller.

## Successors and consumer cutover

Seven public code starters and the three publication components are received
under `templates/` and `publishing/`. The original admitted identities remain in
their provenance records. Six code donors later changed only the reusable CI
workflow commit in `.github/workflows/ci.yml`; that is maintenance of the old
donor entrypoint, not new application code. Their original admitted identities
must not be silently replaced.

The later paper dependency update
[#39](https://github.com/edithatogo/arxiv-paper-template/pull/39) was repaired on
its existing branch before reception: the explicit input and generated lock now
both select PyYAML 6.0.5, and the existing standard-library suite checks their
agreement. All seven applicable checks passed at exact head
`fd736b0ae97722837cacb2c180aa7eca588750ed`, including the native 2024/2026 and
source/PDF/HTML jobs in
[run 49522539711](https://github.com/edithatogo/arxiv-paper-template/actions/runs/49522539711).
It was then received at `7a657c3a861c5f5e1dad69e322b665be05f8bf59`, tree
`40bc60845f16ac34bd2258a88f5ec49799084731`. This continuation imports only the
three received files below without adaptations; the original source manifest
and its `0334455` archive identity remain historical evidence.

| Receiving path under `publishing/arxiv/` | Received source blob |
| --- | --- |
| `requirements-arxiv.in` | `c7e8a6e605a1f741439ac406f9f6676d88fe1b12` |
| `requirements-arxiv.txt` | `867b7120e0e2625fb7c34437c098f2b93ad1cc5e` |
| `tests/test_readiness.py` | `8112383f917f190ce73e4b09956356685072e5db` |

Python 3.15.3 with uv 0.13.15 installed the hash-locked environment; package
compatibility and all nine readiness tests passed. The donor's unchanged
`make quality` also passed after restoring a task-local format/font map from
installed TeX resources. Its optional local lint/PDF-audit tools were absent;
the exact hosted checks above provide that native assurance. The receiving
publication workflow must still qualify these changed files on this candidate.

Active starter ownership guidance in `AGENTS.md`, the community/bootstrap
standard and the managed-file source pointer now identifies this repository's
seven `templates/` profiles. Historical donor provenance and canary identities
are preserved. The existing canary registry already uses generated central
profiles; the separate live-consumer/F04 rollout remains gated. The recorded
Python/data test-acceleration backlog and docs profile's four low-severity KaTeX
advisory paths stay with their maintained successors, without claiming those
items have been implemented or resolved.

Pelican's original consumer PR
[#197](https://github.com/edithatogo/pelican-bench/pull/197) was received through
[#200](https://github.com/edithatogo/pelican-bench/pull/200) at
`d50dc36700206052453a5c357b493dc5d467e3bb`, an ancestor of observed main
`79e258124f34c3d98b6677dc2c9a9f736e2e3d80`. Its active workflow uses central
provider `18cb345a12664b9564e7c86f9b6e08ab31f8c234`, without a donor runtime clone.
Fresh Actions readback and the actual log confirm the successful preparation
[job 152253900502](https://github.com/edithatogo/pelican-bench/actions/runs/49459846361/job/152253900502):
eight internal tests, a real two-page PDF, embedded-font audit and qpdf pass on
TeX Live 2023, with `submission_performed=false`. These are eight tests in one
job, not eight CI jobs. That exact canary belongs to
`53efee37b0d33df01c1c3d449c1e0a56d392b67b`; no fresh whole-main canary or
TeX Live 2024/2026 result is inferred for Pelican. Its existing owner retains
follow-up.

[Voiage #1453](https://github.com/edithatogo/voiage/pull/1453) now carries the
received-provider pointer and explicit manual Pages guard at
`4f4838bcc405fe91f83655739ee53ec16946cff5`. All 37 applicable hosted checks
passed; two event-conditioned jobs skipped. The repository's separate full
`tox run-parallel -p 2` requirement remains open. Its focused harness and version
checks passed on the same tree. This is optional architecture/discovery
metadata, not a new scientific or runtime dependency.

[Closer-to-whom #256](https://github.com/edithatogo/closer-to-whom/pull/256)
remains the existing draft, now at
`94587735867b573fdf4dae86feed076617c4dd46`. Native Python 3.14.11 with the locked
PyYAML 6.0.3 regenerated its successor views and passed workflow/hygiene checks.
It preserves all 165 registry identities and the project's fork classification.
Existing #253 owns dependency-audit and test-count repairs; missing frozen
national-demand/routing/stratifier inputs and full native checks remain held.
The new consumer head still requires its own hosted acceptance. Both consumer
continuations require explicit confirmed main-branch dispatch before Pages
deployment; ordinary build and security checks remain active. No publication
dispatch was performed.

The canonical thesis receiver's
[#44](https://github.com/edithatogo/unimelb-thesis-template-typst/pull/44) is now
received at `173e178cf6b01c06fde78ed8d8cc3497826edb28`, after all 19 applicable
candidate checks passed on `6681254d70a8465ebf851b82b2d63d55fe8c9f83`.
The received tree is identical:
`1dd5351614ab5256730f977f3ff4164ec89feb7e`.
All 17 applicable receiving-main checks passed, including all native engines
and standalone CodeQL. Both donors' captured histories passed independent
restoration. Current release inventory confirms only the preserved LaTeX v1.2.0
PDF; v1.2.1 is a Git tag without a release object, and Quarto has no releases.
The thesis owner track records source receipt separately from the unchanged
offline-security and whole-programme thesis-acceptance boundaries.

## Retirement and remaining work

The latest local Python 3.15.2 policy run at `e9933a67dfe37f679d0e5b44b5db25fd1b5f1ac6`
executed 2,393 tests: 2,324 passed, 66
capability checks skipped, and three Unix-socket cases failed (two assertion
failures and one error). An independent standard-library probe reproduces
`EPERM` when creating an `AF_UNIX` stream socket. The overall suite remains
failed; none of those cases has been suppressed. Missing Presidio, Gitleaks,
OpenGrep and typos checks retain their own qualified execution requirements.

The earlier generated Python and data projects pass Conductor checks and `make verify`,
including locked tests, coverage and wheel/source-distribution builds, on
available Python 3.15.2 with uv 0.13.15. Both lockfiles remain unchanged. This is
compatibility evidence; their selected native workflow uses Python 3.15.3.
The canonical paper's unchanged `make quality` also builds a real PDF using
installed offline TeX resources. Its absent local linters/PDF audit tools and
the separate TeX Live 2024/2026 jobs were not established by that local run;
the exact receiving-main hosted results above qualify the original import.
The legacy LaTeX component's
unchanged `make required-gate` passes locally, including its five-page PDF,
source packaging, privacy audit, preparation checks and 30 tests. That build
uses the available TeX installation, including a locally generated bitmap font;
it is not qualification of the selected hosted toolchain or a publication
decision. These observations do not replace exact receiving CI.

The private donors remain outside this public import while their own source
reception, billing-constrained checks and preservation are unqualified here.
Unavailable private CI is not a local pass. The
[offline handoff](offline-security-handoff.md) remains open after the expressly
superseded donor drafts; supersession is not a security deployment.

The owner will handle any eligible retirement separately on the Mac. None is
performed here. Keep both canonical receivers and preserve the project-page
donor's [public fork relationship](fork-retirement.md). A captured Git restore
does not establish complete release-asset or GitHub-metadata preservation.

Local verification and preserved restoration evidence are recorded in the
continuation handoff. This track remains in progress until exact receiving CI,
the remaining consumer and policy qualification gates are satisfied. Thesis
source reception and its preservation are now complete; private source and
operational security qualification remain distinct unresolved boundaries.
