# Renovate scope and ordered retirement — 17 December 2026

**Issue #2 remains open.** This continuation records **19 verified receiving changes** and **six ordered Dependabot retirements** in this task. The five templates now join Citeweft as repository-specific replacements. Onboarding and prerequisite receipts are counted separately from retirement; separately received work such as RAC #194 is excluded from this 19-change count.

## Current continuation checkpoint

| Repository / PR | Receiving commit | Bounded result |
| --- | --- | --- |
| [citeweft #43](https://github.com/edithatogo/citeweft/pull/43) | `2270a23f20c1674d33f8f51e2c611186f41ebab0` | ordered retirement |
| [riopa-infrastructure #813](https://github.com/edithatogo/riopa-infrastructure/pull/813) | `94341ffb505d78151026ba8ae6c693d294d14971` | native ci prerequisite |
| [riopa-infrastructure #814](https://github.com/edithatogo/riopa-infrastructure/pull/814) | `b3f119074450a6fc20031331c7eb66051cec9f52` | coverage prerequisite |
| [template-solo-typst #15](https://github.com/edithatogo/template-solo-typst/pull/15) | `48a77d3406ce3ec52977e41ecac7fb2b367f73e3` | coverage prerequisite |
| [template-solo-rust #17](https://github.com/edithatogo/template-solo-rust/pull/17) | `69ed858ef7f9be08fdf8940b170f24e212978167` | coverage prerequisite |
| [arxiv-latex-template #13](https://github.com/edithatogo/arxiv-latex-template/pull/13) | `ab28475289e6da87bbb11e59e1e80fa57c47893b` | coverage prerequisite |
| [template-solo-latex #12](https://github.com/edithatogo/template-solo-latex/pull/12) | `f1f9e9d0ddac0b01251cb23abd97f09b5889284c` | coverage prerequisite |
| [template-solo-node #17](https://github.com/edithatogo/template-solo-node/pull/17) | `c0aff02c4df62abd9589d336e87859abe6032417` | coverage prerequisite |
| [nztaxmicrosim #198](https://github.com/edithatogo/nztaxmicrosim/pull/198) | `360c903f90b0dc5e37ac4fa6914be4433bb58541` | native ci prerequisite |
| [vop_poc_nz #77](https://github.com/edithatogo/vop_poc_nz/pull/77) | `6e9247f59ab486a9c499ea40f123bcee0a53f8b6` | onboarding |
| [nsw-organ-donation-sources #1](https://github.com/edithatogo/nsw-organ-donation-sources/pull/1) | `831ac798b79afed84e1b6e41e3b0da02375b3da2` | onboarding |
| [riopa-infrastructure #815](https://github.com/edithatogo/riopa-infrastructure/pull/815) | `bd7225d14c64d041e8f18d6499738f7d5aa87aea` | qualified dependency update |
| [arxiv-latex-template #14](https://github.com/edithatogo/arxiv-latex-template/pull/14) | `f28b34801ed017cc8e2cc22fc05975a27fdd60ce` | ordered retirement |
| [template-solo-latex #13](https://github.com/edithatogo/template-solo-latex/pull/13) | `a40d669375f93f486ac0ad31d7032b9192a846df` | ordered retirement |
| [template-solo-rust #18](https://github.com/edithatogo/template-solo-rust/pull/18) | `6b3d3c4fd5d3bbf93faab8c64accb01a03a650ed` | ordered retirement |
| [template-solo-typst #16](https://github.com/edithatogo/template-solo-typst/pull/16) | `f976fd815d4b85ec08f2ba7018f606c41446125f` | ordered retirement |
| [template-solo-node #18](https://github.com/edithatogo/template-solo-node/pull/18) | `d77fea1c3d5ac2319a50bd05c8c0a874f869f2ad` | ordered retirement |
| [ecosystem-docs #11](https://github.com/edithatogo/ecosystem-docs/pull/11) | `b6810f44b7a1cf17c1f00d0841b4843f35079ef5` | native ci prerequisite |
| [homebrew-osf #3](https://github.com/edithatogo/homebrew-osf/pull/3) | `0dcde574b8f14091323c2cad3d2270fd582a577c` | onboarding |

The [complete JSON receipt](renovate-rollout-20261217.json) retains the original eight-change source, all subsequent receiving evidence, candidate identities, native checks and explicit unknowns. The dated 283-owned/193-eligible census is unchanged. Private repository identities remain outside public artifacts.

### Five template retirements

Arxiv #14, LaTeX #13, Rust #18, Typst #16 and Node #18 each follow a real qualified Renovate update. Their 21 exact-head native checks passed; the three document artifacts were visually inspected with file digests recorded. Receiving trees match tested candidates, canonical configuration blobs remain unchanged, Dependabot files are absent and the recorded post-receiving PR lists are empty. The immutable [combined receipt](https://api.github.com/repos/edithatogo/repository-standards/git/blobs/5b4a64a495c91f675fc5b6a51ed2d9c907e60b72) binds those observations.

The supported automatic references and external hooks are covered in hosted extraction. Central privacy and paired-observer pins retain their existing explicit manual qualification route. This does not claim every pin updates automatically or that separate GitHub security-update settings were disabled. Arxiv/LaTeX observer startup failures remain operationally unaccepted; actual source-defined receiving gates passed without a settings exception.

### Dependency and onboarding work still in progress

Riopa #815 received the routine Cargo update after all six native checks. The first #816 UV candidate passed 2,014 tests but failed its subsequent WP007 byte-reproduction gate; Ruff also changed Python-fence formatting. The repair preserves the qualified PyArrow 23.0.1 and PyProj 3.7.2 serialization profile, keeps their exact prior lock entries, and leaves other proposed resolutions unchanged. Focused byte/semantic reproduction and 13 spatial tests now pass, together with Ruff, type and offline lock checks. The repair is at `26f68aaca9e1efc839826d04f30138aaec500805`; fresh hosted qualification remains pending. Dependabot stays configured.

VOP #77 has a successful first hosted dashboard and six actual update proposals. A normal rerun cleared the psutil warning. Source-to-extraction review nevertheless found missing version hints on immutable Actions, unversioned requirements and hook additional-dependency coverage. Those repairs and individual dispositions of 13 Dependabot PRs remain required before retirement.

NZ tax #198 fixes the native runner prerequisite; successor onboarding #211 remains subject to its own checks. NSW organ-donation #1 and Homebrew OSF #3 are received configuration onboards, without claims that unobserved hosted processing is accepted. Ecosystem #11 provides the verified source prerequisite for refreshed onboarding #5. EE_TRD #4 and Unisa-TBI #4 contain reviewed bounded configuration repairs; Unisa also fixes one invalid requirement terminator. Native candidate checks remain pending.

Notion and Linear History have actual existing application lint/type/build failures. NHRA's broader prescribed lint failures, GFJD's verified-signature requirement and Process Mappings' explicit deferred independent cutover remain concrete holds. No scientific behavior, security gate or canonical-source decision was invented to clear them. A reviewed exact GFJD signed-successor packet is saved in Library for use with the owner's existing signed checkout.

### Registry and central qualification

This continuation changes eight Renovate objects relative to `c29416d94222fcd015daf31e82dacc59c5fbe072`: five verified template promotions, Citeweft's superseded account hold, and dated Riopa/VOP progress. The complete work package differs in 17 observed-public Renovate objects from its original registry base. All 183 rows, other fields, original generation time, excluded rows and captured totals remain intact. No repository enrollment or private identifier is added.

All eight registry tests and the changed-file preflight pass, and independent review verifies all 19 receiving commits and the preservation invariants. The complete local suite initially hit shared disk exhaustion (31 failures, 258 errors); one scoped retry cleared those failures and retained only two failures and one error from the existing AF_UNIX permission limitation, with 3,284 tests and 70 skips. Both logs are retained. This is not a full local pass; the central candidate still requires its exact-head protected hosted checks. Its earlier successful policy gate is evidence for the earlier tree only. F01 attempt 2 of run 49895769882 completed collection and produced aggregate artifact 17065903075. Its archive and member checksums match; the aggregate records 283 observed repositories and 193 eligible originals. Its own expiry, `2026-12-17T00:41:00Z`, has now elapsed. The aggregate-publication job remains queued at the recorded read; independent provenance verification and lifecycle acceptance remain open. The earlier receipt is retained as expired history.

## Earlier eight-change source checkpoint

The following sections preserve the prior `c29416d94222fcd015daf31e82dacc59c5fbe072` record. Its pending-state wording is historical where the continuation above supplies newer evidence.

**Keep [issue #2](https://github.com/edithatogo/repository-standards/issues/2) open.**
This work package reconciles the authenticated connector-visible population,
records public migration holds and receiving advances. Citeweft's replacement is
verified; all five template prerequisites and Riopa's two prerequisite PRs are received.
It records All repositories authorization, Citeweft's observed Community (Free)
plan and the published Community limits. Estate-wide execution and dependency-update
coverage are not established. The owning F01 track remains open.

The [machine-readable receipt](renovate-rollout-20261217.json) contains the source
Git objects, aggregate methodology, 106 public repository observations, 12 refreshed
historical migration observations and exact pending consumer heads. Private repository
identities and raw private configurations are excluded.

## Scope and evidence time

The census and provider searches are bounded to the authenticated connector-visible
owned repositories. The unobservable owned denominator remains unknown. The public
inventory artifact was compiled at `2026-12-16T21:51:31.384Z`; endpoint capture times
were not uniformly recorded. That compilation time, this document's build time and
later reads are not a new atomic census or provider execution.

| Observation at the recorded capture | Count |
| --- | ---: |
| Owned repositories visible to the connector | 283 |
| Eligible active, non-fork, non-archived, non-disabled repositories | 193 |
| Eligible public / private repositories | 106 / 87 |
| Forks / archived / disabled | 61 / 29 / 0 |
| Existing registry rows | 183 |
| Registry rows currently eligible / excluded / unobserved | 165 / 17 / 1 |
| Eligible repositories absent from the registry | 28: 1 public, 27 private |
| Eligible repositories with a Renovate dashboard | 82 |
| Eligible repositories with open Renovate onboarding | 69 |
| Neither dashboard nor open onboarding | 42 |
| Of those 42, other Renovate PR evidence / no searched evidence | 5 / 37 |
| Dependabot configurations: nonhistorical / historical migration | 54 / 12, total 66 |
| Open Dependabot PRs at search capture | 377 across 53 repositories |

These are source/search counts, not accepted migrations. Onboarding-only PRs are
not actual dependency updates. The later receipt of Riopa #813 does not silently
recompute the captured estate-wide PR total. No registry row is enrolled by this change.

The nonhistorical structural sweep covers 178 eligible repositories: 177 complete,
untruncated recursive trees and one private receipt limited to root and `.github`
after recursive retrieval failed. The historical migration audit separately binds
15 eligible repositories to full trees. A complete tree establishes returned paths;
it does not prove extraction of every dependency or optional manager.

## Account and F01 boundaries

At approximately **2026-12-16 22:41 UTC** (17 December in Brisbane), the integrator
read the authenticated [Renovate installation](https://github.com/settings/installations/115207811)
for `edithatogo`. Renovate was active and **All repositories** was selected,
covering current and future owned repositories; the UI also notes public
read-only access. The Save button was disabled and no settings were changed.
This verifies the installation-selection condition. It does not show that every
repository has completed a successful run or resolved its manager errors.

The logged-in [Citeweft Mend portal](https://developer.mend.io/github/edithatogo/citeweft)
showed **Community (Free)**, **Interactive** mode and reported Renovate version
**45.36.0**. It listed requested jobs `48dcd13b-724f-4c53-86d8-472d3eaabd52`
and `327d2fd0-4eb6-48db-8bc8-610c79952ca5` as **DONE**, with portal timestamps
`22:19:40Z` and `22:16:41Z`, respectively. These are observed provider records
for Citeweft, not a claim that a local validator version is the hosted version.

The installed-app description states that public and private repository use is
free and no paid plan is required. The observed Community (Free) label and the
[official Community terms](https://docs.renovatebot.com/mend-hosted/overview/)
support free use of unlimited public and private repositories. Published limits
are one concurrent job per organization, a four-hour active-repository schedule,
one vCPU, 3 GB RAM, 15 GB disk and a 30-minute job timeout. A later authenticated
[account overview](https://developer.mend.io/github/edithatogo), observed at
approximately `23:07Z`, directly confirmed **Community (Free)**, **Interactive**
as the account default, reported version **45.36.0** and **283 repositories**.
Five pages containing 250 rows were read before a browser renderer failure;
that incomplete pagination is not a new complete estate census.

The [hosted-app configuration documentation](https://docs.renovatebot.com/mend-hosted/hosted-apps-config/)
says an All repositories installation defaults to **Silent** mode
(`dryRun=lookup`), with fork processing disabled. Interactive operation requires
a repository or organization setting. The actual account default is now observed
as Interactive, superseding the earlier unobserved default; Citeweft's actual mode
is also Interactive. Individual repository overrides were not exhaustively
verified. Authorization and published plan terms do not establish private
repository execution or successful operation throughout the estate.
No spending, permissions, settings, global mode or credentials were changed.

The earlier **Confirm access** inspection block is retained in the JSON as dated
history. It was superseded by the successful authenticated reads above and is
not a current blocker or a reason to request user authentication.

| Phase A condition | Current bounded disposition |
| --- | --- |
| Renovate authorization scope | Verified active installation with All repositories selected for the owned account. |
| Actual free-provider use | Community (Free) observed on the account overview and in Citeweft's portal, with official unlimited public/private Community terms recorded. |
| Applicable published plan limits | Recorded resource, concurrency and schedule limits; effective repository or organization overrides were not exhaustively inspected. |
| Repository activation, first runs, managers and errors | The account default is verified as Interactive. Individual repository overrides, successful execution, manager coverage and errors remain repository-specific. |

Earlier immutable receiving receipts retain account holds as they stood at their
capture. The current account observation supersedes only those account components;
it does not refresh their other evidence or accept an estate-wide migration.

The existing [F01 scope receipt](scope-readiness-20261217.md) remains separate.
[Run 49895769882](https://github.com/edithatogo/repository-standards/actions/runs/49895769882)
generated its aggregate at `2026-12-16T20:25:17Z`, with artifact `17045696856`,
and expired at **`2026-12-16T21:27:00Z`**. This later connector reconciliation
does not refresh that immutable deadline or claim a new F01 collection.
Independent attestation verification and the native lifecycle lineage canary remain open.

## Historical migration reconciliation

The current registry contains **19** historical migration rows, rather than the
issue's earlier 18: 15 currently eligible (12 public, three private) and four
archived private repositories excluded from this rollout. Archives remain untouched.

Only the 12 observed-public rows' `renovate` objects change. Citeweft alone advances to `hosted_app_verified`; the other states remain held.
Citeweft's earlier capture is retained as dated history. The original `generated_at`, all other 171 rows, every non-Renovate
field and surrounding registry bytes remain unchanged. Changed object lines use LF to satisfy native whitespace checks; existing line
endings outside those objects, including the three earlier bare-LF lines, remain
byte-identical. Consumer file references in the registry use qualified source
URLs; their original relative paths remain in the separate source-bound receipt.

CareOps has fresh public metadata at stable repository ID `1424087901`.
`renovate.observed_visibility` records that observation; its stale outer visibility
field is deliberately preserved within this bounded ownership. The following holds
are supported by the exact heads, source files, dashboard dates and PR IDs in the JSON.

| Public repository | Recorded disposition |
| --- | --- |
| CareOps | Retain Dependabot: Renovate Actions/requirements managers are disabled; lookup errors and six bot PR dispositions remain. |
| Citeweft | PR #43 received; exact-tree native qualification, subsequent provider extraction and individual PR dispositions verify its ordered migration. |
| FOI-O | Canonical-preset adoption, conda lookup failures, manager qualification and 22 bot PR dispositions remain. |
| global-family-justice-data | Config migration #271, operational coverage and three Dependabot PR dispositions remain. |
| microcosting_healthworkforce | Config is absent; historical successful-run ordering and routine lockfile-only maintenance remain unproven. |
| new-drug-reimbursement-game | Config was reintroduced; config migration, paignia lookup failure, alert configuration and five bot PR dispositions remain. |
| nhra_game | Onboarding #31 only; first successful provider execution, coverage and ten bot PR dispositions remain. |
| nztaxmicrosim | Config is absent; removal preceded the observed dashboard. Canonical-preset adoption and unversioned/optional-manager coverage remain. |
| rac-conformance | Onboarding #190 only; actual execution, coverage and Dependabot #187 disposition remain. |
| riopa-infrastructure | #813 and #814 received; subsequent extraction verifies runtime/history guards. Routine lock-maintenance #815/#816 still require receiving qualification. Dependabot is retained. |
| vop_poc_nz | Onboarding #77 only; actual execution, coverage and 13 bot PR dispositions remain. |
| aegisworkbench | Config sets version-PR limit zero and retains security updates; hash-locked/optional-manager qualification remains. |

Microcosting and nztax receive source-only `dependabot_detected: false` corrections.
Citeweft receives the same value with verified ordered migration evidence.
Microcosting dashboard #44 was created before removal commit
`fa4eda59704cdaa038882772b3f2dea66373f632` on 5 November, but its historical
warning state and a successful actual update before removal were not observed.
Nztax removal `49324cee0c3d0bb18a2a4f8b19bb775958774c71` on 9 August preceded
dashboard #194 on 4 September. Absence does not establish ordered acceptance.
New-drug's StepSecurity #109 reintroduced its configuration in
`4cc227fd3889682ea02d3dc1bab993478194d98e` on 12 December.

Aegisworkbench's `open-pull-requests-limit: 0` disables version PRs while retaining
security updates. It is not a competing version-update writer; its independent
coverage gaps remain visible. The historical observation in its existing object
is retained as history, with the new dated observation supplying the current qualification.

## Received consumer changes and remaining work

[Riopa #813](https://github.com/edithatogo/riopa-infrastructure/pull/813) was received
at `94341ffb505d78151026ba8ae6c693d294d14971` after all six native checks passed
on `f83b473c1671bae26d665b49b01896832cfdb06d`. Its two CodeQL references
advance to immutable 4.39.6 source. This dependency receipt does not retire
Dependabot or accept the repository's entire Renovate configuration.

[Citeweft #43](https://github.com/edithatogo/citeweft/pull/43) received at
`2270a23f20c1674d33f8f51e2c611186f41ebab0` at `2026-12-16T22:15:28Z`.
All five native checks passed on `b94f38b8918d0af56d27b777c5e20a38575d22a6`;
tested and receiving trees match exactly: `8e12b91da11892603dd2982d5bf4b74c98e336ea`.
The complete receiving tree lacks Dependabot configuration. Prior Renovate
#35/#36/#37 updates precede removal; subsequent dashboard observations at
`22:16:34Z` and `22:19:38Z` detect all five managers, including both pre-commit
hooks, without errors. #13/#39/#40 were closed after verified replacement;
Renovate independently closed #41. The JSON retains exact checks, file blobs and
individual closure evidence. Separate receiving-main push checks were queued
at capture and are not claimed passed. Only this repository's replacement is
accepted. Later account inspection verifies installation scope and Citeweft's
free plan with published Community limits; unobserved effective overrides and
the manual privacy-pin boundary remain separate.

[Typst #15](https://github.com/edithatogo/template-solo-typst/pull/15) received
`48a77d3406ce3ec52977e41ecac7fb2b367f73e3` at `22:21:38Z` after all three
candidate checks passed; its identical tree is `555e6bc4045d4af81c6a6d19e3e699af481e9c3b`.
[Rust #17](https://github.com/edithatogo/template-solo-rust/pull/17) received
`69ed858ef7f9be08fdf8940b170f24e212978167` at `22:24:38Z` after all six
candidate checks passed; its identical tree is `ad80998d0d3c14203940c320fa65e73d0f9b8558`.
Both retain Dependabot blob `ca79ca5b4d5245d3dbcf49889b73d7fd0f076132`.
Post-receiving dashboards at `22:25:18Z` (Typst) and `22:26:49Z` (Rust)
detect both external pre-commit hooks. Rust detects both shared workflows as
`main` references and no longer reports the prior lookup warning. Additional
manual run requests at `22:27:41Z` remain pending at the bounded follow-up;
they are distinct from the already observed post-receiving extraction.
Neither template has retired Dependabot.

[Arxiv #13](https://github.com/edithatogo/arxiv-latex-template/pull/13) subsequently
received `ab28475289e6da87bbb11e59e1e80fa57c47893b` at `22:31:36Z`;
[Latex #12](https://github.com/edithatogo/template-solo-latex/pull/12) received
`f1f9e9d0ddac0b01251cb23abd97f09b5889284c` at `22:31:39Z`.
The scoped native candidate checks and required artifact inspection passed. Their
receiving trees match `e885e33e365c158591d2b92a708eb1d5a04dac74` and
`1de2d0590c05657f0931c314d4f8a5719206290e`, respectively. Both retain
the same Dependabot blob as the other templates. The unchanged observer
startup failures below remain separately unaccepted operation; no policy,
required check, observer pin or source control was relaxed. Subsequent
provider extraction remains to be recorded for these two new receptions.

The 19-row historical cohort, 66 configurations and 377-PR total remain the
earlier dated capture; these later receiving deltas are not a new estate sweep.
The two previously pending consumer prerequisites subsequently received:

| Received prerequisite | Tested head / receiving commit | Remaining qualification |
| --- | --- | --- |
| [riopa-infrastructure #814](https://github.com/edithatogo/riopa-infrastructure/pull/814) | `47b92e5e2c7e53a2f06037465c725c6cf4440c28` / `b3f119074450a6fc20031331c7eb66051cec9f52` | Routine lock-maintenance receipt and ordered retirement. |
| [template-solo-node #17](https://github.com/edithatogo/template-solo-node/pull/17) | `c22f2b110e1d510a04afa01589fa0d2128065c36` / `c0aff02c4df62abd9589d336e87859abe6032417` | Remaining retirement qualification; Dependabot remains present. |

Riopa received at `23:02:09Z` after all six native checks passed. Its tested and
received tree is `20a495f37bb14fb7976e4749cec9ef6bd07ef910`; the native test log
records **2,014 Python tests passed, one skipped, 90.71% coverage**, six Rust tests
and seven canonical-parity cases. The dashboard updated at `23:04:51Z` detects
15 live manifests across four managers, omits the historical snapshot and retains
Python `>=3.14,<3.15`. Two specifically requested routine-lock branches produced
[#815](https://github.com/edithatogo/riopa-infrastructure/pull/815) for Cargo and
[#816](https://github.com/edithatogo/riopa-infrastructure/pull/816) for UV; their
new native gates were queued at observation. Major approvals were untouched.

Node received at `23:02:30Z` after all five candidate checks passed, including
the separate PR Codecov OIDC job that completed at `22:58:06Z`. Its identical
tree is `9cd0306d6917638a954da4cf085399389087cdf7`. Dashboard #1 updated at
`23:05:39Z` detects all three external hooks without reported warnings. The
[receiving receipt](https://api.github.com/repos/edithatogo/template-solo-node/git/blobs/f3b6870d40b46f8f92b7f4a92283ba93a013c153)
retains tool versions, native checks, source blobs and the unchanged Dependabot blob.

Riopa #814 preserves Python 3.14, enables reviewed routine lock maintenance and
excludes the immutable historical subtree at extraction while preserving inherited
ignore paths. The revised candidate fixes the independent review's forced-security
override concern and the dashboard count: **16 listed files**, including 12 live
workflows, one historical workflow, Cargo, `.gitmodules` and `pyproject.toml`.
The integrator's native Minimatch cases passed. Native predecessor `a8a76ad`
recorded 2,010 passed, four failed, one skipped and 90.69% coverage; all four
failures and the quality failure arose from stale generated `project/issues.yaml`
after R.19. The existing generator added one issue-body line, blob
`daeb7f7992575e8eac2a0c5f0f858bf2fb2c4cd7`. Those four tests and roadmap
validation now pass locally. Current head `47b92e5e2c7e53a2f06037465c725c6cf4440c28`
contains that correction without a Renovate configuration change. The later
passing native results and post-receiving extraction above supersede that pending
state; routine-lock receiving evidence and ordered retirement remain separate.

The five template prerequisite changes enable external pre-commit hook maintenance with
automatic merging disabled. Latex corrects only an invalid version comment at an
unchanged SHA; Rust retains its SHA and qualifies shared-workflow proposals
without automatic merging. All five prerequisites are received and all five
retain Dependabot. Pending or unstarted
native checks do not count as passes.

### Observed workflow startup holds

The signed-in GitHub run UI identifies the failures in
[arxiv run 49914187302](https://github.com/edithatogo/arxiv-latex-template/actions/runs/49914187302)
and [latex run 49914198438](https://github.com/edithatogo/template-solo-latex/actions/runs/49914198438):
the current GitHub Actions policy restricts `pull_request_target` on public
repositories by default. These unchanged observer callers failed before jobs
started. Their other-event baseline successes do not waive the current failures.
No Actions policy was relaxed. These failures remain unaccepted operational
behavior. Fresh current-main metadata reports no branch protection, required
contexts or rulesets making this observer a receiving prerequisite for the scoped
configuration changes. Actual instruction-defined manuscript/native PDF gates
and the required visual artifact checks remain authoritative.

## Coverage and retirement rules

Scan full dashboard bodies, including standalone `WARNING` blocks: earlier
headings-only screening missed real lookup failures. File-name inclusion alone
is insufficient for unversioned dependencies, hash-locked inputs, optional
pre-commit managers or other supported surfaces.

The bare-SHA privacy action remains a deliberately manual maintenance boundary.
The [central policy](../../../docs/privacy-secrets-standard.md) requires behavioral
tests, checksum/hash-lock review, a canary and explicit consumer-pin updates.
Do not add moving-branch annotations merely to make it appear in a dashboard.
Merge-conflict observer `uses` and `standards_revision` remain paired within their
existing qualified maintenance lane.

Remove Dependabot only after successful replacement coverage and native receiving
gates. Close or supersede each existing dependency PR only after its replacement
is verified on the receiving branch. Do not claim complete automation because a
config file disappeared or a dashboard exists.

## Validation and remaining acceptance

The in-memory candidate checks verify valid JSON, exactly 12 changed Renovate
objects, only Citeweft's verified migration status promoted, no other row/field changes,
original generation time and byte-identical text outside those objects.

The integrator's local full suite reported **3,284 cases, two failures, one error
and 70 skips**, with the failures attributed to an `AF_UNIX` `PermissionError` in
the execution environment. This is not a passing result or a waiver, and does
not qualify the new candidate bytes. After correcting ambiguous external file references and changed-line endings,
all eight focused registry-integrity tests passed at published head
`2e4595a0521fb1023389cfc10882711dda67b7bf`, including schema and local reference
validation. Its changed-file preflight also passed: 17 blob/integrity, four
Conductor-coherence and four compile/diff checks. The later account/receiving
observation bytes require their own applicable qualification. Exact published-head central native and hosted checks
remain required. No new framework or tests are introduced for
these observation records.

The shared validator is pinned to 44.166.0 with a boolean default dashboard form,
while Citeweft's portal reports hosted Renovate 45.36.0. This is compatibility
qualification debt; the version/form difference alone does not establish a
runtime failure.

Complete the remaining repository activation and coverage evidence under the
recorded Community terms, receive the consumer prerequisites, resolve onboarding
and manager gaps, verify all ordered retirements and PR dispositions, and
reconcile the eligible estate before closing #2.
F01 attestation, lifecycle acceptance and evidence expiry retain their own gates.
