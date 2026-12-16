# Codecov rollout readiness — 17 December 2026

Current work package for [issue #3](https://github.com/edithatogo/repository-standards/issues/3).
The [machine-readable record](codecov-rollout-readiness.json) records scoped
observations. F01 and issue #3 remain in progress; old dated receipts remain history.

## Verified account and visibility

The authenticated [Plan page](https://app.codecov.io/plan/gh/edithatogo) shows
**Developer**, **Current plan**, **Free**, up to one user, unlimited public/private
repositories and **0 of 250 uploads in the last 30 days**. Pro is offered
separately with a start-trial button. No trial, upgrade, credential or permission
was changed. [Published limits](https://about.codecov.io/pricing/) distinguish
unlimited public uploads from the bounded private allowance. Private advanced
features and future consumption still need qualification.

All 283 rows in the fully expanded authenticated Codecov repository table match
GitHub names and visibility, including all 106 eligible public and 87 eligible
private repositories. Account settings confirm a configured GitHub App.
The [GitHub installation page](https://github.com/settings/installations/78482648)
was subsequently accessible and directly confirmed **All repositories**, covering
all current and future owned repositories. It already has read/write access to
checks, commit statuses and pull requests. No setting was changed.

| Observed scope | Public | Private | Total |
| --- | ---: | ---: | ---: |
| Credential-visible owned repositories | 167 | 116 | 283 |
| Active originals, excluding archived/disabled | 106 | 87 | 193 |
| Active forks, excluded | 61 | 0 | 61 |
| Archived repositories, excluded | 0 | 29 | 29 |

The baseline 183-row registry matches 182 observations, including 165 eligible
repositories. There are 28 eligible unmatched repositories: one public and
27 private. One existing registry entry was unavailable. This accessible-scope
observation does not verify the earlier F01 attestation or establish that
unobservable owned scope is empty. The sole unmatched public repository,
`edithatogo/digitalequity`, is now admitted after direct identity, complete-tree
and Rust source review at `f77e725ae0511f369282e6427771610b54a4ec67`.
Its provider states remain unverified and lifecycle classifications remain
`review_required`. The candidate registry has 184 rows, 166 eligible matches
and 27 still-unregistered eligible private repositories. Private identities
remain outside new public artifacts.

## Ingestion and applicability

Qualification binds exact source SHA and event, passing tests, a nonempty report
measuring executable source, artifact/upload identity, actual provider processing
with nonzero totals, and provider-issued commit/check status. PR and receiving-main
receipts and language/flag scope remain separate.

Codecov [status checks](https://docs.codecov.com/docs/commit-status) can succeed
without a head report under `if_not_found: success`; informational checks can
always pass. [Commit detail](https://docs.codecov.com/reference/repos_commits_retrieve)
and [upload list](https://docs.codecov.com/reference/repos_commits_uploads_list)
processing evidence must therefore accompany a successful provider check.

Current complete trees and source determine applicability. Missing tests do not
justify N/A. Policy tools, adapters and package-install scripts are executable.
Documentary, declarative, empty and code-free starter trees need specific
source-bound reasons.

Node starter `15aa8c1093f8c825de0c1481ffa73569f49f64d2` contains only a smoke
assertion and no application source. Its [provider commit](https://app.codecov.io/gh/edithatogo/template-solo-node/commit/15aa8c1093f8c825de0c1481ffa73569f49f64d2)
has one unusable errored upload and no status. The list displays “Deactivated”,
but General offers “Deactivate repo”; the list label alone does not establish
the actual activation toggle.

Python starter `fb5a5efaf9436637060f8f378a622710ee47179d` contains a placeholder
docstring and an `assert True` smoke test. Its provider report measures only
two lines in `tests/test_smoke.py`. That is bootstrap coverage, not executable
application coverage. Data and Rust have actual scaffold behavior, whose limited
scope must remain explicit. Do not manufacture source or empty uploads to
make a repository appear covered.

## Public source and receiving-main reconciliation

The [public evidence record](codecov-public-evidence-20261217.json) contains
31 complete-tree applicability reviews and 20 exact observed default-branch
receipts. Eighteen of the 31 repositories contain executable code: twelve stale
N/A classifications are corrected and six missing classifications are supplied.
Thirteen retain individual source-bound N/A reasons. Node and Python starters
are additionally classified as bootstrap-only until executable application
source is introduced.

The review of 20 coverage candidates found 17 complete nonempty provider reports.
Fourteen also have inspected real test generation, OIDC, a merged upload bound to
the exact observed default-branch revision, and a provider-issued GitHub status.
These are measured-scope receiving-main observations; PR qualification and later
revisions require their own receipts. Registry entries carry the source SHA,
scope and observation date. Existing prior assessment links are retained.

| Repository | Observed revision | Processed lines | Processed coverage | Result |
| --- | --- | ---: | ---: | --- |
| Iatonoesis | [`87443c83`](https://github.com/edithatogo/Iatonoesis/commit/87443c83434504ecb9d38a7065a3d037685aaff5) | 15,043 | 92.18% | Qualified measured scope |
| aegisworkbench | [`a3663789`](https://github.com/edithatogo/aegisworkbench/commit/a36637890c2af36031c5a86f3dfdcee68c853216) | 4,043 | 77.29% | Provider GitHub status missing |
| archive-govt-nz | [`219da187`](https://github.com/edithatogo/archive-govt-nz/commit/219da1879b4c16943e718ce2d88d57980c8ad1f4) | 42,688 | 95.06% | Qualified measured scope |
| authentext | [`1bbd67a1`](https://github.com/edithatogo/authentext/commit/1bbd67a17b6127558cfebc9bfba5965f990b17f5) | 6,266 | 91.55% | Qualified measured scope |
| fyi-cli | [`cf766d78`](https://github.com/edithatogo/fyi-cli/commit/cf766d7874fd234c8aaf5a3f4e54ac0780c4c173) | 24,990 | 91.45% | Qualified measured scope |
| global-medicines-atlas | [`889402aa`](https://github.com/edithatogo/global-medicines-atlas/commit/889402aac321ee280bbd3bc2d777ae62deeb6223) | 45,493 | 96.27% | Qualified measured scope |
| innovate | [`85370e33`](https://github.com/edithatogo/innovate/commit/85370e33895e7d3f0581c44e14be913a82816992) | 23,473 | 89.50% | Qualified measured scope |
| legislation | [`ce5ed968`](https://github.com/edithatogo/legislation/commit/ce5ed968f6beab9b82be96a8c9df4cac671b66fb) | 1,239 | 59.07% | Processed; token upload, OIDC pending |
| microcosting_healthworkforce | [`287fb7ed`](https://github.com/edithatogo/microcosting_healthworkforce/commit/287fb7ed7481bb654d96ec6493b9b9aa0e2aeffb) | 11,477 | 90.75% | Qualified measured scope |
| new-drug-reimbursement-game | [`1174d14b`](https://github.com/edithatogo/new-drug-reimbursement-game/commit/1174d14bc3ee9f0804e7c3e6e880f3098a2efb0c) | 3,007 | 92.55% | Qualified measured scope |
| nztaxmicrosim | [`1ed80dea`](https://github.com/edithatogo/nztaxmicrosim/commit/1ed80deae27456a11298d1623cfa3368868a0d22) | — | — | CI failed before coverage |
| pelican-bench | [`94c948fb`](https://github.com/edithatogo/pelican-bench/commit/94c948fbd886afc16483ec0dd7f6cb1e7281ea30) | 15,043 | 90.22% | Qualified measured scope |
| rare-venomics | [`667667dc`](https://github.com/edithatogo/rare-venomics/commit/667667dccb4d8f0466f816364540aaa9dd173aba) | 45,746 | 98.29% | Qualified measured scope |
| searchright | [`444c5199`](https://github.com/edithatogo/searchright/commit/444c5199c0887c0259fe47c3d2545b5c6b877d6d) | — | — | Historical coverage only |
| standards_check | [`fbb2f2f5`](https://github.com/edithatogo/standards_check/commit/fbb2f2f59370bb7d7191dcb107f8d19bb850ab7b) | 14,038 | 90.92% | Qualified measured scope |
| template-solo-data | [`768895ac`](https://github.com/edithatogo/template-solo-data/commit/768895acfef8c4bb950942dfffd1dfbeb09c8693) | 34 | 82.35% | Qualified measured scope |
| template-solo-node | [`15aa8c10`](https://github.com/edithatogo/template-solo-node/commit/15aa8c1093f8c825de0c1481ffa73569f49f64d2) | 0 | 0.00% | Error; no application source |
| template-solo-python | [`fb5a5efa`](https://github.com/edithatogo/template-solo-python/commit/fb5a5efaf9436637060f8f378a622710ee47179d) | 2 | 100.00% | Only placeholder test measured |
| template-solo-rust | [`25cee710`](https://github.com/edithatogo/template-solo-rust/commit/25cee71067a183adb3513ea44ddc7add2419cd1d) | 6 | 100.00% | Qualified measured scope |
| voiage | [`2bcf9e6d`](https://github.com/edithatogo/voiage/commit/2bcf9e6d27b5cabff2679f552dd10038d3df5a97) | 24,198 | 94.22% | Qualified measured scope |

The Data starter's 82.35% includes test code; its actual logging module is 15 of
21 lines covered (71.42%). Rust's six-line result covers a minimal scaffold.
Aegis Workbench measures only the Aegis Archive CLI/MCP modules. Legislation's
real Vitest/V8 report uses a masked token through action v4; supported OIDC still
needs implementation. NZ tax microsimulation fails before tests while requesting
Python 3.9 through setup-python v4 on Ubuntu 26.04. Searchright's successful
historical report is not evidence for its current observed source revision.

Four inactive registry entries now have qualified evidence: archive-govt-nz,
authentext, innovate and voiage. Sixty already-registered eligible private rows
receive visibility-only observations. No private ingestion, new private enrollment or private source classification
is inferred from the visibility observation. The separate installation read
confirms all-repository selection. Two already
registered repositories had stale public visibility; current authenticated private
visibility is now recorded, with historical Codecov classifications retained
separately and current private ingestion unverified.

## Implementation and remaining gates

The issue integrator owns registry/F01 readiness. The central contributor owns
policy coverage and report validation; a separate consumer contributor owns
OncoReg-NLP's synthetic Rust coverage. Reviews are read-only. Producer and
consumer reception boundaries preserve existing privacy and scientific gates.

The central implementation measures the existing canonical policy suite and
transfers only a normalized, nonempty Python source report to an isolated OIDC
job. Every measured source file must match a regular-file blob in the tested
Git commit tree. The receipt preserves the actual tested SHA, including PR
merge-ref versus PR-head distinctions. Rust and other unmeasured scopes remain
separate from this Python-policy increment.

The 21 focused tests pass under Python 3.15.3, and independent review passed
after adding Git tree/blob source binding. The full one-worker run executed
3,303 tests across 261 modules: 257 modules passed, four failed, with seven
failures, one error and 70 optional skips; no crashes or timeouts. Its original
registry line-ending failure is repaired. The other failures reproduce without
coverage and arise from restricted Unix sockets and tests that relocate uv's
Python binary away from its standard library. They are not waived or counted as
passes. The changed-only preflight now passes under the qualified virtual
environment, as do five schema-acceptance tests and the Conductor context check.
Protected hosted validation and actual Codecov processing remain required before
merge acceptance.

OncoReg-NLP main `c481de8e6b400d9723c0bb1e48b98c8e4134e3e5` has a successful
[native job](https://github.com/edithatogo/oncoreg-nlp/actions/runs/49400848870/job/152049914421)
with 25 authored synthetic tests under Rust 1.99.1. Its nine workflows contain
no coverage generation/upload; the exact head has no Codecov provider check.
T03/issue #1 and T17/issue #6 retain ownership. Its pinned local pre-transfer
privacy guard must pass before source publication.

Remaining acceptance:

- Complete applicability and public coverage repairs, then verify exact PR and
  receiving-main provider receipts across the eligible executable scope.
- Apply private source/data controls, execution eligibility and the bounded
  upload allowance before any new private upload. Structural observations found
  64 executable-path candidates, 48 with test paths, 20 needing content review
  and three unknowns; these establish no execution or ingestion.
- Resolve unmatched/unavailable entries through existing F01 enrollment and
  private operator storage. Keep private identifiers out of public artifacts.
- Keep issue #3 open until full acceptance. Retain independent F01 attestation,
  lifecycle and conformance conditions separately.

Workspace connection loss and storage exhaustion interrupted preparation.
No unexecuted local or hosted check is counted as passed.
