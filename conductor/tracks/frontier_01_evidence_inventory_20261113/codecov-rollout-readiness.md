# Codecov rollout readiness — 18 December 2026

Current work package for [issue #3](https://github.com/edithatogo/repository-standards/issues/3).
The [machine record](codecov-rollout-readiness.json) is the current scoped
readiness record; [public evidence](codecov-public-evidence-20261217.json) binds
source and provider observations to exact revisions. Issue #3 and F01 remain
in progress. Central PR #558 and the source increments shown below have been merged;
acceptance is limited to the separately verified receiving records below.

The estate and account observations retain their 17 December capture dates.
This continuation adds exact receiving-main evidence without replacing the
earlier cohort or changing private execution and enrollment boundaries.

## Verified receiving continuation — 18 December 2026

The [public receiving receipts](codecov-public-receiving-20261218.json) now record
**34 qualified public default-branch scopes**: the dated nineteen-scope
cohort plus 15 separately verified receiving commits below. One additional
owner-private default-branch scope is qualified from existing evidence: **35
accepted scopes in total (34 public, one private)**. The recorded
estate still has **122 executable repositories without accepted default-branch
scope evidence** (57 public and 65 private), with **36 justified N/A cases and zero unresolved applicability
cases** at the recorded source snapshots.
These are exact-revision, language-specific receipts; they do not qualify later
heads or whole repositories automatically.

The earlier private applicability unknown is resolved by positive source review
of the unchanged snapshot: it contains design specifications and declarative
configuration without an authored executable implementation. This N/A is limited
to executable line coverage of that snapshot. It does not establish deployment
or exempt an external implementation. Native executable source would reopen the
classification. The 17 December 35-N/A/one-unknown review remains dated below;
the original tree/file counts are not represented as a fresh estate census.
No private source, paths or new private identities are published.

| Current source applicability | Executable | N/A | Unknown |
| --- | ---: | ---: | ---: |
| Public | 91 | 15 | 0 |
| Private | 66 | 21 | 0 |
| Total eligible | 157 | 36 | 0 |

The 60 already-registered eligible private repositories now partition into 41
executable and 19 N/A; the 27 unenrolled private repositories remain 25 executable
and two N/A. Enrollment and actual coverage acceptance remain separate.

| Repository / merged PR | Recorded receiving main | Measured scope | Provider lines | Provider coverage |
| --- | --- | --- | ---: | ---: |
| [arxiv-paper-template #41](https://github.com/edithatogo/arxiv-paper-template/pull/41) | [`439f92ab`](https://github.com/edithatogo/arxiv-paper-template/commit/439f92abe38c031d992a37acc48fe23908e7f941) | Python preparation tools | 338 | 34.31% |
| [ginsim #79](https://github.com/edithatogo/ginsim/pull/79) | [`cf880146`](https://github.com/edithatogo/ginsim/commit/cf880146df98303701e1c3334645da425ed580c4) | Python source | 2,270 | 68.98% |
| [arxiv-latex-template #15](https://github.com/edithatogo/arxiv-latex-template/pull/15) | [`2958b0a9`](https://github.com/edithatogo/arxiv-latex-template/commit/2958b0a9a448b5c511ccbeb79b04a7845ec1ee8d) | Python manuscript and package helpers | 287 | 62.36% |
| [repository-standards #558](https://github.com/edithatogo/repository-standards/pull/558) | [`61cf882e`](https://github.com/edithatogo/repository-standards/commit/61cf882e19787507a5350e15228b15fe96f42808) | Python policy source | 33,758 | 77.77% |
| [oncoreg-nlp #26](https://github.com/edithatogo/oncoreg-nlp/pull/26) | [`bcd57059`](https://github.com/edithatogo/oncoreg-nlp/commit/bcd57059396a9f2dfc9e6378591b5bb38fcdc73b) | Authored synthetic Rust source | 536 | 86.56% |
| [nztaxmicrosim #211](https://github.com/edithatogo/nztaxmicrosim/pull/211) | [`57dc9963`](https://github.com/edithatogo/nztaxmicrosim/commit/57dc996365bbef938151f1e09a230853c81fb31a) | Authored Python source | 1,935 | 95.55% |
| [legislation #151](https://github.com/edithatogo/legislation/pull/151) | [`5b02bbab`](https://github.com/edithatogo/legislation/commit/5b02bbab5d20dcfb9b705f698ffeef5c5cae4769) | Authored TypeScript source | 1,081 | 50.04% |
| [searchright #852](https://github.com/edithatogo/searchright/pull/852), already merged | [`283113b5`](https://github.com/edithatogo/searchright/commit/283113b5cef8a50d51ea027528e5e4eb9c5c2ee1) | Existing Linux Rust LCOV line scope | 31,023 | 89.62% |
| [digitalequity #47](https://github.com/edithatogo/digitalequity/pull/47) | [`3989e7e0`](https://github.com/edithatogo/digitalequity/commit/3989e7e07441adf4c98ae8e098d28bcf691a7389) | Native Rust files, including in-source tests | 28,227 | 32.10% |
| [rac-conformance #197](https://github.com/edithatogo/rac-conformance/pull/197) | [`8dba1c39`](https://github.com/edithatogo/rac-conformance/commit/8dba1c39e10cb725100e802dc74588c304a095be) | Two native Python packages | 1,043 | 82.55% |
| [rcagent #285](https://github.com/edithatogo/rcagent/pull/285) | [`cdf61824`](https://github.com/edithatogo/rcagent/commit/cdf61824ffb6476a45c622a66e485c857fc134ac) | Six configured Python roots, four-lane database union | 25,585 | 93.75% |
| [mars #263](https://github.com/edithatogo/mars/pull/263) | [`0fd311ff`](https://github.com/edithatogo/mars/commit/0fd311ff16d7f8a90eb9a5a09abcf850efd17e36) | Native pymars Python line scope | 2,898 | 90.57% |
| [riopa-infrastructure #818](https://github.com/edithatogo/riopa-infrastructure/pull/818) | [`57a39515`](https://github.com/edithatogo/riopa-infrastructure/commit/57a395157a93ba453b950a441be821141273b4c7) | Native Python package, full/partial line states | 11,016 | 86.75% |
| [atlas-health-policy-anz #37](https://github.com/edithatogo/atlas-health-policy-anz/pull/37) | [`998247a0`](https://github.com/edithatogo/atlas-health-policy-anz/commit/998247a044e1ffee6a18972106f93ae5fe9dbc4e) | Native Python package and branch states | 3,354 | 97.34% |
| [closer-to-whom #259](https://github.com/edithatogo/closer-to-whom/pull/259) | [`15d4f308`](https://github.com/edithatogo/closer-to-whom/commit/15d4f30869be545f03ebd76ca686ac42f3872d0e) | Declared native Python package and branch states | 1,954 | 87.66% |

Each receipt binds actual native test execution, the measured source and retained
report, a nonempty processed merged upload, and a provider-issued result on the
receiving commit. Completed branch cleanup is recorded per receipt; a read-only
qualification does not claim a new implementation or merge. PR-path qualification
remains separate: the paper template,
GINSIM and central first-report PRs retain their observed initial comparison/status
gaps; the LaTeX template and OncoReg-NLP have exact-head successful provider checks.

Central PR #558 passed its protected source gates and was received through the
ordinary merge route. Its actual receiving run
[50243865515](https://github.com/edithatogo/repository-standards/actions/runs/50243865515)
passed **3,328 tests across 262 modules**, with 70 skips and no failures, errors,
crashes or timeouts. All 167 Python source files and the provider's file/line
positions match the retained report. The provider counts **26,255 full hits,
1,997 partial lines and 5,506 misses** out of 33,758 lines, reporting 77.77%.
The producer's 28,252 positive-hit lines include the partials; the two measures
are preserved separately.

The GINSIM and LaTeX uploader repairs separate the empty network-inventory
directory from the validated artifact directory. This fixes actual provider path
discarding without changing the coverage report, source validation or native gates.
GINSIM preserves the newer Python 3.11–3.15 matrix; its measured Python 3.12 run
passed 217 tests with three skips. Three empty Python package files account for
the producer/provider file-count difference and contain no executable lines.

The paper template's provider result similarly preserves its 116 fully covered
and 27 partial lines: 143 positive-hit lines do not mean 143 fully covered lines.
Its 34.31% figure is a truthful measured scope, not a threshold or completeness
claim. The LaTeX template's manuscript, privacy and native tests also passed on
its recorded receiving main.

OncoReg-NLP's actual hosted qualification includes 73 Python checks and 28
Rust tests, fmt, Clippy and synthetic replay. Strict validation rejected the
observed inconsistent LCOV totals; the pinned producer's supported region-fraction
format preserves **464 full hits, six partial lines and 66 misses** across 536
lines. Its 86.56% provider result does not turn the representation-derived
"branches" field into independent Rust branch coverage. The reviewed stdin
harness repair handles only early BrokenPipe and preserves all existing CLI
assertions. No consumer tests, compiler or formatter ran locally under T25.
Broader scientific and track acceptance remain separate.

Legislation #151 passed its unchanged native and strict hosted gates, including
Dependency Review, before ordinary merge and separate receiving-main qualification.
The report measures 19 TypeScript files. Its provider total of 1,081
lines is the union of producer DA and branch-line positions; producer DA counters
and provider full/partial counts remain separate in the receipt. Dependency
repairs preserve supported parent APIs and the existing audit/review thresholds.
The owner's draft-publication exception addressed the local IPC restriction;
it did not waive any receiving check. Rust, deployment, release and legal-data
qualification remain outside this measured scope.

The receiving native, strict-harness and coverage jobs passed. A separate,
unchanged push-only performance job failed during k6 installation because its
apt keyring was rejected; no load test ran. The receipt retains that operational
failure and explicitly records that the complete receiving check set is not
green. The owner separately authorized the one-off written PR-approval exception
for the exact reviewed candidate; no formal GitHub approval is fabricated.

NZTaxMicrosim's additional qualification is a read-only verification of its
existing receiving main after #211 and the runner prerequisite #198. Actual
Python 3.9–3.11 jobs, their reports, source bindings, merged OIDC uploads and the
exact-commit provider result are retained. This continuation neither creates a
second implementation nor triggers a new run; PR-path and scientific/model
acceptance remain separate.

The legacy uploader shares its test job and publishes no GitHub report artifact
or producer-side digest. Qualification binds the actual provider-stored reports
to native producer/upload logs, source Git blobs and the provider-issued result;
it does not claim the new isolated-uploader pattern. Separate scheduled Gemini
triage failures remain open, so this is not an all-workflows-green claim.

Searchright's additional qualification is a read-only verification of its existing
default branch after #852; this work package did not implement, publish or merge
that source. The actual [Coverage run 50263819728](https://github.com/edithatogo/searchright/actions/runs/50263819728)
passed with Rust 1.97.1 and cargo-llvm-cov 0.8.7. Its log contains 89 successful
result blocks and 969 reported passes, with zero failures and one ignored test;
these aggregates are not asserted to be a deduplicated test count. All 80
reported Rust files and 31,023 DA line positions match their exact Git source
and the processed provider states. Six of the 86 tracked `crates/*/src` Rust
files are outside this report, and no branch/method or whole-repository coverage
claim is made. The genuine `codecov/patch` result is successful on this exact SHA.

The native LF/LH summary is **28,617/32,434 (88.23%)** and still uses the existing
61% admission floor. The provider's unique DA file-line scope is
**27,803/31,023 (89.62%)**. The configured 83% patch target and open greater-than-90%
maturity target remain separate. Pinned LLVM derives these two representations
from different aggregations. An actual pinned compiler fixture and independent
supplier-source review disprove the earlier blanket LF/LH-equals-DA assumption;
the original hold and failed validator hypothesis are retained and explicitly
withdrawn. No report counters were rewritten, and the precise internal cause of
each application's summary difference is not claimed.

The retained post-upload GitHub artifact exactly matches the provider-received
LCOV. An original pre-upload digest is unavailable. The existing same-job OIDC
uploader retains automatic search, file fixes and plugins; its payload also
contains 52 byte-verified public source sections. No additional provider file or
line-state contribution is observed, but isolated or minimal upload is not
claimed. A separate [OmicsDI live-qualification job](https://github.com/edithatogo/searchright/actions/runs/50263819772/job/155029711546)
failed on a malformed live pagination response. Overall receiving checks are
therefore not all green, and external-provider, research, clinical and maturity
acceptance remain open. No new workflow run or optional hardening publication
was needed to qualify this observed line scope.

Digital Equity's [receiving run 50278175585](https://github.com/edithatogo/digitalequity/actions/runs/50278175585)
passed 254 native Rust tests with Rust 1.100.1 and cargo-llvm-cov 0.8.7. The
provider-path configuration repair preserves native source, workflow commands
and thresholds. Its sole retained LCOV matches the exact artifact and all 38
reported source blobs: 37 `src/` files plus `build.rs`. In-source tests remain
included, so **9,062/28,227 (32.10%)** is not a production-only percentage.
Native LF/LH **9,176/28,759** uses the distinct LLVM summary contract.
`src/lib.rs` contains unreported module declarations. No branch coverage is
claimed. The earlier path mismatch remains a retained failed observation; the
receiving provider paths now match without analysis-side remapping. Its 33
terminal checks comprise 21 successes and 12 applicable-workflow skips; skipped
jobs are not test passes. Native source, scientific and clinical acceptance
remain separate from this exact line-scope receipt.

RAC's [receiving Quality run 50280076501](https://github.com/edithatogo/rac-conformance/actions/runs/50280076501)
passed the unchanged `make check` with 331 tests. Four separate Linux/macOS,
Python 3.12/3.13 lanes each repeated those same 331 tests; they are not summed
as distinct tests. Each Python 3.13 lane retained 28 warnings. The existing
80% package gates passed at 84.94% and 94.13% native combined coverage.
Only the Quality producer's databases feed the publication artifact; matrix
reports are not merged. All four receiving workflows and ten checks succeeded.

The report covers exactly 18 tracked modules in `contracts/tools/src/pic_contracts`
and `converters/fixtures/src/pic_fixture_converters`. Provider totals preserve
**861 full hits, 67 partials and 115 misses out of 1,043 lines (82.55%)**.
The native 928 positive lines include partials. Its **383/458 branch edges**
are distinct from 229 provider branch positions. The producer validated and
recorded native database digests; the two-file publication artifact retains
only the report and receipt. The provider-stored XML matches those artifact
bytes. A genuine receiving-main `codecov/patch` success does not explain or
erase the earlier PR head/tested-merge status absence. Other packages,
policy correctness, releases and scientific acceptance remain outside this scope.

Both additions have independently reviewed exact source/artifact/provider and
issuer bindings. Their observed isolated OIDC publishers receive one exact
artifact and use empty network inventories. These observations do not upgrade
the explicitly retained legacy uploader limits of other receipts.

RCagent's [receiving Quality run 50282909968](https://github.com/edithatogo/rcagent/actions/runs/50282909968)
passed all four required native lanes. Python 3.11 and 3.15.2 each passed 6,936
tests; macOS passed 6,915 with 21 platform skips, and Windows passed 6,599 with
337 skips. These are repeated executions, not summed unique tests. The required
four-database union passed the unchanged 90% combined gate at 95.35745857929108%.
All 150 configured source modules are Git-bound; three contain no executable
lines, so the provider reports 147 nonempty modules. Its 25,585 lines comprise
23,987 full hits, 707 partials and 891 misses (93.75%). Native positive lines
are 24,694, and 8,745/9,482 branch edges remain distinct from 4,741 provider
branch positions. The sole provider-retained XML matches the isolated OIDC
artifact exactly. Genuine receiving status succeeds; the earlier mixed-report
failure and unexplained PR status absence remain historical. A dedicated
Offline AI job remains queued and supplies no scan, so all-repository checks
remain explicitly non-green. Other languages, clinical/model fitness and
release acceptance remain outside this measurement.

A separate current activation observation preserves a UI/API discrepancy: the
owner repository table displays `Deactivated`, while the public repository API
reports `active=true` and `activated=true`. Its configured branch is `main` with
no default aggregate totals; GitHub's actual default is `master`. The exact
receiving-master report/status remains qualified. Neither a disabled toggle nor
the cause of this display/default mismatch is inferred. Provider default/display
alignment remains a separate follow-up; no settings were changed.

MARS's [receiving CI run 50286551897](https://github.com/edithatogo/mars/actions/runs/50286551897)
passed the unchanged Python 3.14 matrix and 90% line floor. Ubuntu and Windows
each passed 445 tests with three skips and seven xfails; macOS passed 444 with
four skips and seven xfails. The published Ubuntu report covers all 27 tracked
`pymars` files: 2,625 hits and 273 misses among 2,898 lines, with no branch
measurement. Native 90.58% and provider 90.57% display the same exact fraction;
the macOS native lane separately reported 90.30%. All 37 observed receiving
checks and 11 workflows succeeded. One exact report, an empty network inventory,
OIDC and genuine `codecov/patch` success are verified. That status says coverage
is not affected relative to prior main; it does not supply a new numeric patch
percentage. The PR's missing provider status, unchanged zero-job Welcome startup
failure and earlier local AF_UNIX failure remain dated observations. Binding,
model/scientific and other-language acceptance remain separate.

The first qualified private scope comes entirely from existing completed native
execution and actual source/report/OIDC/provider evidence. No new private job,
source publication, account change or paid capacity was needed. Only its
already-listed registry Codecov object receives coarse state and opaque owner
receipt/review digests. The [machine readiness record](codecov-rollout-readiness.json)
keeps the public/private/total counts explicit; detailed private identities,
revisions, source paths, run URLs, raw inputs and legacy uploader limits remain
owner-private. This bounded acceptance does not qualify the other 65 executable
private scopes or remove their source/data, execution and allowance gates.

### Current evidence package and unresolved provider targets

RIOPA #818 adds one independently accepted native-ingestion scope at recorded
main `57a39515`. Its receiving run
[50302631155](https://github.com/edithatogo/riopa-infrastructure/actions/runs/50302631155)
passed 2,059 Python tests, six Rust tests, the existing seven-case Node parity
corpus, deterministic reproduction and the required source checks. All 62
measured Python files and 11,016 line states agree across the retained native
JSON, original XML, normalized XML and processed provider report.

**RIOPA's provider project target remains unmet:** the unchanged native 90%
combined statement-and-branch floor passed at **90.70%**, while Codecov reports
**86.75% fully covered lines**, below its unchanged 90% project target. The
provider retains 9,557 full hits, 693 partial lines and 766 misses. Genuine
`codecov/patch` success is a distinct changed-line decision; no
`codecov/project` decision or project-target satisfaction was observed. No
threshold, source, exclusion or branch data was changed to improve the figure.
Measured-ingestion acceptance does not complete all repository, parent-track
or release gates.

RIOPA uses the repository's existing permitted **public tokenless** route.
Its data-only publisher consumes one exact validated artifact, with no source
checkout, consumer execution or new permission. OIDC is not claimed for this
publisher. The retained provider payload contains the exact XML and no network
inventory or collateral sections. Earlier local failures, PR-status absence,
unreplayed raw database and broader historical privacy findings remain explicit.

Atlas #37 adds the recorded Python package at receiving main `998247a0`.
Its [receiving run 50308189208](https://github.com/edithatogo/atlas-health-policy-anz/actions/runs/50308189208)
passed 624 native tests and a separate 624-test parallel run; repeated runs do
not multiply the unique test count. Native statement-and-edge coverage is
97.80%, above its unchanged 95% floor. All 47 configured Git-bound files and
3,354 native/normalized/provider line states were independently compared.
The provider omits one zero-executable module and reports 46 nonempty files:
3,265 full hits, 40 partial lines and 49 misses, or 97.34% full-line coverage.
Its 390 branch positions remain distinct from 738 of 780 native branch edges.
Actual isolated OIDC publication retained one exact XML and an empty network
inventory. All 25 current receiving check entries passed, including the actual
hosted full-history scan; four superseded conflict observers remain cancelled.
The earlier PR-status gap, local scanner timeout and raw-database replay limit
are retained. No policy corpus, model, clinical/legal, release or complete T07
acceptance is inferred.

Two later receiving receipts refresh already-counted scopes without increasing
the estate count. Central #572 at `e9ad51c0` passed 3,402 tests across 269 modules
with 79 skips and no failures, errors, crashes or timeouts, and has a genuine
processed-report patch result. Its dated 32-scope cohort stays historical; the
later central base is not qualified by that test run. RCagent #287 at `ede7a60b`
passed all ten Quality jobs and its genuine receiving patch result. The
dedicated Offline AI job remains unexecuted in the recorded observation.
Its original Cobertura aliases produce 142 class nodes and 24,638 line nodes;
the Git/database-bound publication preserves all 150 configured modules and
25,585 statements. Root counters agree, but original-XML per-file equality is
not claimed. Provider API activation remains true while the dashboard default
still points to `main` instead of Git's `master`; no setting change or resolved
display claim is made.

Closer #259 adds one independently accepted Python package scope at receiving
main `15d4f308`. Its [actual receiving run 50324837978](https://github.com/edithatogo/closer-to-whom/actions/runs/50324837978)
passed 266 full-lane tests and a separate 249-test matrix execution with one skip;
these are not summed as unique tests. The unchanged native 89% combined floor
passed at 89.579901%. The configured report measures 43 of 44 tracked package
modules, retaining the existing `dashboard/app.py` omission. Two measured
modules have no executable lines; the provider reports 41 nonempty modules.

All 1,954 line states agree across the exact source, original native XML,
normalized publication and processed provider report: **1,713 full hits, 103
partials and 138 misses (87.66%)**. The native 1,816 positive lines include
partials; 359 covered branch edges out of 474 are distinct from the provider's
237 branch positions. Its isolated publisher uses the existing permitted
**public tokenless** route, with one exact retained XML, no collateral sections
and an empty network inventory. No OIDC, new credential, permission or setting
is claimed. All eight observed receiving checks and five workflows succeeded,
and the genuine exact-main patch status says coverage is not affected; it does
not supply a numeric patch percentage or all-provider-target acceptance.

The earlier Bandit B405/B314 failure and reviewed hardened-parser repair remain
recorded. The local `make check` attempt stopped after 266 passing tests at the
unchanged missing `national-demand-cells.parquet` prerequisite. Hosted success
does not turn that local attempt into a complete handover or release pass.
The PR's missing provider statuses and the unreplayed hosted raw database/native
JSON remain explicit limits. Repository metadata has the correct `main` branch
and active flags but null aggregate totals; no rendered dashboard claim is made.
Other scripts, languages, data, scientific/model and F01 acceptance remain open.

Central #578 adds a third **zero-count** receiving observation at `9c04cbb8`.
Its [actual receiving run 50321206374](https://github.com/edithatogo/repository-standards/actions/runs/50321206374)
passed 3,426 tests across 270 modules, with 79 skips and no failures, errors,
crashes or timeouts. All 173 measured Python source files and 34,518 provider
line states are bound to the exact Git tree and retained report. The provider
records 26,899 full hits, 2,012 partials and 5,607 misses (77.92%); the native
28,911 positive lines include partials. Its 10,340 of 13,400 native branch edges
remain distinct from 6,700 provider branch positions. The isolated OIDC payload
contains one exact XML and an empty network inventory, with genuine exact-main
patch success. The dated 37-check snapshot has 28 successes and 9 applicable skips.
Gitleaks reported zero findings; the personal-identifier scan retained 9 advisories and
no blocking findings across the seven changed files. PR577's failed privacy
observation, the later PR-status gap and local socket failures remain historical.

The final seven-path evidence follow-up starts from that accepted main and adds
only the separately accepted Closer scope. All 14 earlier primary objects, both
older follow-ups, all 70 private rows and every unrelated registry field remain
exact. Python 3.15.3 changed-path preflight passed 17 pin/integrity, four
Conductor and four compile/diff checks. The unchanged native Gitleaks 8.30.1
staged wrapper reported zero findings and applied no historical exemptions.
The final status-recorded bytes require separate preflight and staged-scan
rechecks before handoff. Independent review and fresh supported hosted
acceptance remain pending; no prior full-suite pass qualifies the new source.
Its eventual receiving result will stay in owner receipts and issue status
without another source-only reconciliation commit. Issue #3 and F01 remain in progress.

### Historical PR578 preparation

The following preserves the accepted predecessor's preparation markers. Its
subsequent source and receiving acceptance is recorded above; these old pending
statements do not describe the new candidate.

The current seven-path replacement starts from central main `49d8a47c`, preserving
received #572, #574's instructions and schema-test path, and #573. Open #575 and
#576 have no overlap with these seven paths and retain their own writers. All
184 registry identities, non-Codecov fields, private rows and twelve earlier
public receiving objects remain unchanged. [PR #577](https://github.com/edithatogo/repository-standards/pull/577)
and its failed privacy commit-range check remain preserved. This replacement
renames two public provider-observation digest keys; values, receipts, scanner
policy and accepted counts do not change. The replacement seven-path Python
3.15.3 preflight passed 17 pin/integrity, four Conductor and four compile/diff
checks. Final status-recorded bytes are checked again. PR577's earlier
missing-submodule failure and unchanged-pin recovery
remain historical evidence. Independent source review, fresh supported hosted
native checks and ordinary receiving qualification remain pending. Earlier tests
do not qualify changed source bytes.

### Historical PR572 preparation

The following paragraph preserves the earlier package's preparation state. Its
subsequent ordinary reception and independent evidence are recorded above;
its old pending statements are not the current package's status.

The previous central evidence increment #563 was received at `1fea75ce` and its
[actual supported run](https://github.com/edithatogo/repository-standards/actions/runs/50263164504)
passed 3,338 tests across 263 modules, with 70 skips and no failures, errors,
crashes or timeouts. That result remains bound to its own tree. This new
seven-path successor combines Searchright, Digital Equity, RAC, RCagent, MARS
and the coarse owner-private observation from current main `b1fbd86c`. The prior
Searchright-only tree `6b9e52b8`, 29-scope tree `17e07b14` and reviewed 32-scope
tree `77d7b7c6`, their payloads and scoped preflights remain unchanged historical
preparation. A normal conflict-free merge incorporates received PR #555: all
thirteen other incoming paths and its seven rows of non-Codecov registry
fields are preserved. Every reviewed Codecov object remains exact. Open PR #571
owns two separate offline-security paths and does not overlap this work.
Only the one existing private row's Codecov object changes, without new private
identifiers or detailed evidence. This successor passed Python 3.15.3
changed-path preflight: 17 pin/integrity, four Conductor and four compile/diff
checks. The seven final status-recorded paths are checked again. Independent
source review and the actual supported hosted full native suite/required checks
remain necessary before ordinary central reception.

The following dated implementation checkpoints retain their original observations.
The receiving record above supersedes their pending source/merge states only for
the exact qualified scopes. Issue #3 and F01 remain open.

## Account, authorization and observed scope

The authenticated [Plan page](https://app.codecov.io/plan/gh/edithatogo) shows
**Developer / Current plan / Free**, one user, unlimited public/private
repositories, and **0 of 250 uploads in the last 30 days**.
[Published pricing](https://about.codecov.io/pricing/) distinguishes unlimited
public uploads from the bounded private allowance. No trial, upgrade, billing,
credential or permission change was made. Advanced private features and future
consumption are not qualified by this observation.

The fully expanded authenticated [repository table](https://app.codecov.io/gh/edithatogo)
contains all 283 GitHub-matched rows, with no visibility mismatch.
The [GitHub App installation](https://github.com/settings/installations/78482648)
already selects **All repositories**, covering current and future owned
repositories. Existing permissions include read/write checks, commit statuses
and pull requests. All 193 eligible repositories are visible in Codecov.

| Observed scope | Public | Private | Total |
| --- | ---: | ---: | ---: |
| Credential-visible owned repositories | 167 | 116 | 283 |
| Eligible active originals | 106 | 87 | 193 |
| Excluded active forks | 61 | 0 | 61 |
| Excluded archived repositories | 0 | 29 | 29 |

This is complete for the observed credential-visible scope. It does not establish
that unobservable owned scope is empty or complete the independent F01 attestation,
conformance or native lifecycle conditions.

## Historical source applicability reconciliation — 17 December 2026

| Source classification | Public | Private | Total |
| --- | ---: | ---: | ---: |
| Executable behavior; coverage warranted | 91 | 66 | 157 |
| Justified N/A at the recorded source revision | 15 | 20 | 35 |
| Unresolved applicability | 0 | 1 | 1 |
| Reviewed | 106 | 87 | 193 |

The public record combines complete-tree/source inspections with source-bound
executed coverage receipts. Representative semantic review establishes existing
behavior; it does not claim that every file was fully reviewed or covered.
The additional 49 public source reviews passed independent commit/path/blob
review. Custom logic embedded in workflow YAML counts as executable behavior.

The private review examined 87 complete trees and 189 source/configuration files
with verified Git blob binding. Five private repositories have only limited
executable scaffolds. They warrant measurement of that existing behavior without
implying a complete application. The single unknown contains descriptive native
flow assets and pseudocode whose runnability is not established; it receives no
code-free exemption. Private source review does not authorize data transfer,
execute consumer tests or establish provider ingestion.

Missing tests do not justify N/A. Node and Python starter examples are N/A because
their recorded trees contain only bootstrap assertions/placeholders, not authored
application behavior. Node's errored upload is unusable; Python's 100% report
measures two test lines. The Data starter has actual logging behavior: its overall
82.35% includes tests, while the logging module itself covers 15 of 21 lines
(71.42%). The Rust starter's six-line result is limited to its minimal scaffold.

The initial 31 public reviews repaired twelve stale N/A classifications and six
missing classifications. All eligible public identities are now represented.
The sole public admission, `edithatogo/digitalequity`, retains unverified provider
state and `review_required` lifecycle classifications. The candidate registry
contains 184 rows: 166 eligible matches and 27 still-unregistered eligible private
repositories. It updates 165 existing rows and adds one public row. The 60 existing
eligible private rows partition into 41 executable, 18 N/A and one unknown;
the 27 private unenrolled rows partition into 25 executable and two N/A.
No new private identifiers are published. Two stale public visibility values
were corrected to private, and CareOps' stale private value was corrected to public.

## Exact-revision public coverage evidence

Qualification requires inspected real tests, a nonempty report measuring
executable source, actual OIDC where applicable, a processed merged upload bound
to the exact tested revision, and a provider-issued GitHub status or check.
PR and receiving-main receipts remain separate. A GitHub job merely named
Codecov does not establish a provider-issued result.

At the 17 December observation, 23 of 28 reviewed public coverage candidates
had complete nonempty provider reports. Nineteen also satisfy the measured-scope qualification chain. One has an
errored report and four have no report for the recorded head. The remaining
processed cases retain their specific holds. These observations concern the
recorded default-branch revisions and measured flags/languages; later heads and
PR paths require their own evidence.

Codecov [status semantics](https://docs.codecov.com/docs/commit-status) permit
success without a head report in some configurations.
[Commit details](https://docs.codecov.com/reference/repos_commits_retrieve) and
[upload processing](https://docs.codecov.com/reference/repos_commits_uploads_list)
must therefore accompany the provider status.

| Public repository | Observed revision | Processed lines | Processed coverage | Result |
| --- | --- | ---: | ---: | --- |
| aegisworkbench | [`a3663789`](https://github.com/edithatogo/aegisworkbench/commit/a36637890c2af36031c5a86f3dfdcee68c853216) | 4,043 | 77.29% | Provider status missing |
| archive-govt-nz | [`219da187`](https://github.com/edithatogo/archive-govt-nz/commit/219da1879b4c16943e718ce2d88d57980c8ad1f4) | 42,688 | 95.06% | Qualified measured scope |
| authentext | [`1bbd67a1`](https://github.com/edithatogo/authentext/commit/1bbd67a17b6127558cfebc9bfba5965f990b17f5) | 6,266 | 91.55% | Qualified measured scope |
| dapane | [`095ed4cf`](https://github.com/edithatogo/dapane/commit/095ed4cf711073b7e7870370639e06ef06d41dc8) | — | — | Exact-head report absent |
| fyi-archive | [`029a65ab`](https://github.com/edithatogo/fyi-archive/commit/029a65ab66d8f36efa05b93795cb53d5bda3022a) | 5,458 | 91.73% | Qualified measured scope |
| fyi-cli | [`cf766d78`](https://github.com/edithatogo/fyi-cli/commit/cf766d7874fd234c8aaf5a3f4e54ac0780c4c173) | 24,990 | 91.45% | Qualified measured scope |
| ginsim | [`8cf1d3de`](https://github.com/edithatogo/ginsim/commit/8cf1d3deaf279af73b80e3fe5c4037b47cc506fc) | — | — | Exact-head report absent |
| global-family-justice-data | [`b661af84`](https://github.com/edithatogo/global-family-justice-data/commit/b661af849381e6922f479b290959d305d3832b2a) | 14,406 | 87.32% | Retained job log and provider status missing |
| global-medicines-atlas | [`889402aa`](https://github.com/edithatogo/global-medicines-atlas/commit/889402aac321ee280bbd3bc2d777ae62deeb6223) | 45,493 | 96.27% | Qualified measured scope |
| Iatonoesis | [`87443c83`](https://github.com/edithatogo/Iatonoesis/commit/87443c83434504ecb9d38a7065a3d037685aaff5) | 15,043 | 92.18% | Qualified measured scope |
| innovate | [`85370e33`](https://github.com/edithatogo/innovate/commit/85370e33895e7d3f0581c44e14be913a82816992) | 23,473 | 89.50% | Qualified measured scope |
| kairos | [`5562bbfc`](https://github.com/edithatogo/kairos/commit/5562bbfc2da9a0149c94de60ace847809ebc103a) | 43,390 | 88.60% | Qualified measured scope |
| legislation | [`ce5ed968`](https://github.com/edithatogo/legislation/commit/ce5ed968f6beab9b82be96a8c9df4cac671b66fb) | 1,239 | 59.07% | Processed; OIDC still required |
| microcosting_healthworkforce | [`287fb7ed`](https://github.com/edithatogo/microcosting_healthworkforce/commit/287fb7ed7481bb654d96ec6493b9b9aa0e2aeffb) | 11,477 | 90.75% | Qualified measured scope |
| new-drug-reimbursement-game | [`1174d14b`](https://github.com/edithatogo/new-drug-reimbursement-game/commit/1174d14bc3ee9f0804e7c3e6e880f3098a2efb0c) | 3,007 | 92.55% | Qualified measured scope |
| nztaxmicrosim | [`1ed80dea`](https://github.com/edithatogo/nztaxmicrosim/commit/1ed80deae27456a11298d1623cfa3368868a0d22) | — | — | CI failed before coverage |
| pelican-bench | [`94c948fb`](https://github.com/edithatogo/pelican-bench/commit/94c948fbd886afc16483ec0dd7f6cb1e7281ea30) | 15,043 | 90.22% | Qualified measured scope |
| rare-venomics | [`667667dc`](https://github.com/edithatogo/rare-venomics/commit/667667dccb4d8f0466f816364540aaa9dd173aba) | 45,746 | 98.29% | Qualified measured scope |
| rareburden-commons | [`dc8ad0f1`](https://github.com/edithatogo/rareburden-commons/commit/dc8ad0f1db8d1cf9f5e701cb9a6228929f5a8428) | 8,161 | 93.04% | Qualified measured scope |
| searchright | [`444c5199`](https://github.com/edithatogo/searchright/commit/444c5199c0887c0259fe47c3d2545b5c6b877d6d) | — | — | Exact-head report absent |
| standards_check | [`fbb2f2f5`](https://github.com/edithatogo/standards_check/commit/fbb2f2f59370bb7d7191dcb107f8d19bb850ab7b) | 14,038 | 90.92% | Qualified measured scope |
| template-solo-data | [`768895ac`](https://github.com/edithatogo/template-solo-data/commit/768895acfef8c4bb950942dfffd1dfbeb09c8693) | 34 | 82.35% | Qualified measured scope |
| template-solo-node | [`15aa8c10`](https://github.com/edithatogo/template-solo-node/commit/15aa8c1093f8c825de0c1481ffa73569f49f64d2) | 0 | 0.00% | Bootstrap only; unusable upload |
| template-solo-python | [`fb5a5efa`](https://github.com/edithatogo/template-solo-python/commit/fb5a5efaf9436637060f8f378a622710ee47179d) | 2 | 100.00% | Bootstrap test only; N/A |
| template-solo-rust | [`25cee710`](https://github.com/edithatogo/template-solo-rust/commit/25cee71067a183adb3513ea44ddc7add2419cd1d) | 6 | 100.00% | Qualified measured scope |
| unimelb-thesis-template-latex | [`846566ca`](https://github.com/edithatogo/unimelb-thesis-template-latex/commit/846566cac172774d8d5a0168e9ea9fb7120cb84c) | 1,144 | 91.08% | Qualified measured scope |
| unimelb-thesis-template-typst | [`b4f7b155`](https://github.com/edithatogo/unimelb-thesis-template-typst/commit/b4f7b155d25c9cca83cf845a0efc7234d20666f4) | 2,919 | 92.15% | Qualified measured scope |
| voiage | [`2bcf9e6d`](https://github.com/edithatogo/voiage/commit/2bcf9e6d27b5cabff2679f552dd10038d3df5a97) | 24,198 | 94.22% | Qualified measured scope |

Aegis Workbench covers only its Archive CLI/MCP modules and lacks the required
provider status. Legislation's real Vitest/V8 report uses a token upload; its
OIDC increment remains open. NZ tax microsimulation fails before tests while
requesting Python 3.9 through setup-python v4 on Ubuntu 26.04. Searchright, Dapane
and Ginsim lack reports for their recorded heads; old reports are not substitutes.
Global Family Justice Data has a processed report but its producing log returns
410 and its complete status/check collections contain no Codecov provider result.

The five additional qualified scopes are the Typst template's Python validation
tools, the LaTeX template's Python verifier, FYI Archive's combined Python
reports, Kairos' Rust core, and Rareburden Commons' Python source. FYI Archive's
second checkout is the separate capture tool under `rust-client`; it does not
replace the root Python source measured by coverage. Document rendering and the
separate Rust capture tool are outside those Python qualifications.

The workspace has reconnected. The original eight additional receipts now supply
available response SHA-256 values, acquisition timestamps and measured-file samples.
The two 404 responses retain their recorded absence rather than invented hashes.
Independent raw-body review passed with no findings: 12 successful response hashes
and byte counts, 16 source Git blob hashes, nine retained job logs, 30 measured-file
samples, exact head/tree/status bindings and original totals/uploads were checked.
The separate FYI Archive capture-tool checkout is independently resolved. Raw
receipts and full logs remain in operator evidence storage.

## Additional public receiving-main qualification — 18 December

[arxiv-paper-template PR #41](https://github.com/edithatogo/arxiv-paper-template/pull/41)
is merged at `439f92abe38c031d992a37acc48fe23908e7f941`, tree
`60b36c79b3f8641b440fd7d0bcacde73272a74f8`.
[Receiving-main run 50241016538](https://github.com/edithatogo/arxiv-paper-template/actions/runs/50241016538)
passed all six native and coverage jobs, including 37 Python tests. The exact
source report retains all seven authored Python helpers, including zero-hit
files: 338 executable lines, 143 positive-hit lines and 33 of 130 branch outcomes.
The isolated uploader used the pinned Codecov action and CLI through OIDC.

[Codecov's exact-main report](https://app.codecov.io/gh/edithatogo/arxiv-paper-template/commit/439f92abe38c031d992a37acc48fe23908e7f941)
is complete with one merged upload tied to that run. It records 116 full hits,
27 partials and 195 misses across 338 lines, giving 34.31% by provider semantics.
The 143 producer positive-hit lines equal full hits plus partials; they are not
interchangeable with the provider percentage. GitHub records provider-issued
`codecov/patch: success` with description `Coverage not affected` on this exact
main SHA. This qualifies the recorded Python-helper scope, not manuscript
science, TeX engines or external submission.

The [dated receiving record](codecov-public-receiving-20261218.json) adds one to
the 19 previously accepted recorded default-branch scopes: the current recorded
count is **20**, leaving **137** executable repositories without an accepted
scope in this audit. The 17 December cohort and its source revisions are unchanged;
this continuation does not refresh their later heads. The earlier paper PR report
was processed without an observed provider-issued status, so its PR path is not
retroactively qualified by this main receipt.

## Central implementation and actual validation

The central workflow measures the existing canonical Python policy suite,
normalizes a nonempty source report, and uploads the exact artifact through an
isolated OIDC job. Every measured source file must match a regular-file blob in
the tested Git commit tree. Receipts preserve the actual tested SHA, including
the PR merge ref when that is what checkout executed. Rust and other unmeasured
scopes remain separate.

The preceding candidate passed 21 coverage-specific tests and 48 combined focused
regressions under Python 3.15.3, independent source review after the Git tree/blob
binding fix, a startup/fork/crash probe, five schema tests, the Conductor context
check and changed-only preflight. The Cobertura probe used a temporary fixture
and is not a central coverage percentage.

The full local suite executed 3,303 tests in 261 modules: 257 modules passed and
four failed, with seven failures, one error and 70 optional skips. No module
crashed or timed out. The original registry line-ending failure was repaired;
remaining Unix-socket and relocated-Python failures reproduce without coverage.
They are retained as failures. The local environment does not provide a full pass.

The preceding candidate subsequently completed actual hosted execution in
[policy run 49920570919](https://github.com/edithatogo/repository-standards/actions/runs/49920570919):
3,305 tests across all 261 modules passed with no failures, errors, crashes or
timeouts and 70 skips. The four-worker suite took 142.76 seconds. The run tested
merge `0fb6fe1f6b3aa4c7ce792474d574e11ef1400d30` for head `8f4de56b...`.
Coverage combination/XML generation completed, but normalization failed with
`invalid_or_duplicate_executable_line`; no coverage upload occurred. The cause is
coverage.py's logical multiline statement locations differing from CPython
bytecode line locations. The correction passed 23 focused tests after a real
coverage-generated regression reproduced the failure. A fresh producer probe
validated 9/9 lines and 4/4 branches with exact Git source binding. Comparison
against coverage.py's statement parser across 167 scripts found zero false
rejections, down from 43 across 13 scripts. Independent review passed, including
all 23 tests and byte-identical reproduction of the real normalized fixture. Fresh
hosted qualification was pending at that checkpoint; the later outcome is recorded
below. No central coverage percentage is inferred from that temporary fixture.

The 17 December candidate incorporated main
`e5afb46ee5ec3b7b43b48c125b8861d134a794be` through #554, whose two changed paths
did not overlap this package. Its 12-file delta, including recovered original
provider receipts and the normalization correction, passed changed-only
preflight. The cancellation repair expanded that delta to 14 files and also
passed Python 3.15.3 preflight. Hosted checks and processing were pending at that
capture; their subsequently observed outcomes are recorded below.

## Required CodeQL cancellation repair

At the 17 December observation, the obsolete
[CodeQL run 49920570994](https://github.com/edithatogo/repository-standards/actions/runs/49920570994)
had two queued required analysis jobs after its scope job was cancelled and a
manual cancellation was acknowledged. The later
[run 49930555770](https://github.com/edithatogo/repository-standards/actions/runs/49930555770)
was pending. The analysis job used `always()`. GitHub documents that this
condition remains true during cancellation and recommends `!cancelled()` when
failure handling must continue but cancellation must stop execution.

The repair retains the existing scope-failure guard, required check names,
permissions and scan decisions. It changes the job condition to `!cancelled()`
and moves the same one-run-per-ref policy to a new concurrency group generation
so the obsolete nonterminal run does not hold the new candidate. Six focused
regressions first failed twice against the old configuration, then all passed
with the repair. Independent review passed without findings. Actual hosted
checks remain required; no terminal cancellation of the old run is claimed. See
[GitHub cancellation troubleshooting](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows)
and [status functions](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions).

## Earlier 18 December checkpoint — first report and current-base reconciliation

All eight workflows for recorded head
`53af7de0b58c4a5236253123fdcefde186d61a4f` completed successfully, including
[Policy gate](https://github.com/edithatogo/repository-standards/actions/runs/49939161273),
[CodeQL](https://github.com/edithatogo/repository-standards/actions/runs/49939161625),
source quality, privacy and estate policy validation. The canonical hosted suite
ran **3,307 tests in 261 modules**, with **70 skips** and no failures, errors,
crashes or timeouts. Its actual tested merge was
`cf23cb6c2630c4b18f2e15a7e79674de4f51d9ca`, tree
`75d9d4bbc68143e52b4d3f31bbe94a1c1b28b328`. This qualifies that recorded source;
it does not qualify a later reconciliation with newer main.

Normalization and isolated OIDC publication both succeeded. Downloaded artifacts
`17067581579` and `17067262413` match their GitHub SHA-256 digests. The normalized
XML is `514151687215a973ba2acf7e3d2dfbd52923a3bc868ec37a376b171b1335233e`;
all 167 source-file hashes and Git blobs independently match the tested tree.
The producer reports **28,187 of 33,690 lines** and **10,142 of 13,156 branch
outcomes**. This measures Python policy source under `scripts/`; Rust and other
unmeasured scopes remain separate.

Codecov's [exact tested-commit report](https://app.codecov.io/github/edithatogo/repository-standards/commit/cf23cb6c2630c4b18f2e15a7e79674de4f51d9ca)
is complete and contains one merged `python-policy` upload from that workflow.
Its file set and line denominator match the retained artifact. The provider
reports **77.74%**, comprising 26,193 fully covered, 1,994 partially covered and
5,503 missed lines. This differs from the producer's binary line-hit ratio
because Codecov counts partial branch lines separately; the original measurements
are retained without changing parser settings.

Neither the PR head nor its tested merge has an observed provider-issued GitHub
status/check. Codecov's commit page reports a missing base commit, and its PR
page explains that this first report has no comparison until a default-branch
report exists. Effective notification settings still require CI to pass and wait
for CI; project and patch statuses remain enabled. Draft suppression has not been
established as the cause. No provider setting, threshold or required check is
changed, and this processed PR report is not added to the 19 qualified recorded
default-branch scopes.

Receiving main advanced through #556, #559, #560 and #561 to
`eb9b548fa1f286c3c68d1962dfcd64d78dfedb75`. The local reconciliation retains both
providers' F01 sections, all 17 incoming Renovate object updates, every prior
Codecov classification and all unrelated registry fields. It retains 184 rows
and introduces no private identities. An unpublished provider handoff mentioned
in historical narrative is not inferred or applied.

The reconciled source passed changed-only preflight across 22 selected paths:
three isolated test modules, 17 pin-integrity checks, four workflow checks, four
Conductor checks and four compile/diff checks. The documented local full suite
then ran 3,328 tests with 70 skips and failed with two failures and one error.
All three arise from this executor denying Unix-socket creation before the
expected bind/chmod boundaries; an isolated standard-library probe reproduces
`EPERM` without repository code. The full log and failure counts are retained.
No tests are suppressed and no gate is relaxed. A final scoped preflight covers
the additional public receipt; independent review and fresh protected checks,
including the full hosted suite, remain required. Those source gates govern the
first integration;
the initial missing comparison is an integration dependency. After a normal
protected merge, collect the actual receiving-main report and provider-issued
status, keeping any unavailable PR comparison explicitly pending. Issue #3 and
F01 remain open.

## OncoReg-NLP consumer checkpoint — 17 December

Consumer main `c481de8e6b400d9723c0bb1e48b98c8e4134e3e5` has a successful
[native job](https://github.com/edithatogo/oncoreg-nlp/actions/runs/49400848870/job/152049914421)
with 25 authored synthetic tests under Rust 1.99.1. It has no accepted exact-head
coverage/provider receipt.

The installed shared pre-transfer guard, its 87 runtime tests, five real-hook
canaries and independent source/history/destination review passed for the reviewed
candidate. The only complete-history coverage gap is the unchanged, already
admitted Conductor gitlink; no new submodule content is transferred or waived.

[Consumer PR #26](https://github.com/edithatogo/oncoreg-nlp/pull/26) first
published the test-only red checkpoint `3d04a2c137061c06c5b1bb97339b768c302d4e3e`.
Its [Source checks run](https://github.com/edithatogo/oncoreg-nlp/actions/runs/49919951841)
completed with the intended failure: checkout/setup passed, then 43 tests produced
one error because `scripts.coverage_report` does not yet exist in the test-only
checkpoint. The tested merge is `cb880880e7b5219d0e4b90e86208a806fe88611e`.
The reviewed green implementation and T03/T17/T30 references are reconciled to
that actual red receipt at local candidate
`a179e94138b1e8f7e346e6594fd7b3d73cfcb7a5`, tree
`d5597effc32b071c31cd5eaa7ba6bb0386aa1472`. Independent publication review and
the installed privacy gates passed for the exact candidate. T25 requires hosted
consumer development tests. The reviewed implementation is now published at
`d46864ad89a5b8fad26b743367c7430a62a57846`, with the exact reviewed tree
`d5597effc32b071c31cd5eaa7ba6bb0386aa1472`. Its native synthetic job passed, but
[coverage job 153903366433](https://github.com/edithatogo/oncoreg-nlp/actions/runs/49930207614/job/153903366433)
failed in the tool version probe before coverage generation: invoking the binary
directly requires `cargo-llvm-cov llvm-cov --version`. The tool version, checksum
and native test scope are unchanged. The exact argv repair and truthful track
updates passed independent review and the installed pre-push hook immediately
before publication at `b6174f1f38fd6b25e8c50984ca51dc29f77b55b5`, tree
`08ad53296ba3b3ecb2833430251f66b4f84064d5`. Its fresh native run
[49937016029](https://github.com/edithatogo/oncoreg-nlp/actions/runs/49937016029)
and Source checks were queued at the latest observation. Hosted green and
separate receiving-main provider receipts remain pending. No scientific or
production-data acceptance is inferred.

## GINSIM consumer checkpoint — 17 December

[GINSIM PR #79](https://github.com/edithatogo/ginsim/pull/79) preserves the existing
Python 3.11/3.12 test matrix and quality gate, and publishes the real Python 3.12
source report through an isolated OIDC job after both matrix jobs pass. The
report is bound to regular Git source blobs, normalized to validated line records,
and transferred with its exact artifact ID and digest. Unexpected branch data,
source changes, paths, counters and metadata fail validation.

The two-file candidate is `9e941f183074ddced8989cf552c0a2ab155cffd9`, tree
`766dc8c71299d8a97bbc36ce57641aa150a09487`, based on current main `5daf18a8...`.
All six upstream workflow changes were retained. Fifteen boundary probes, Ruff,
format checks and the repository quality gate passed. The full local suite
collected 219 tests but terminated with exit 137 after 19 observed passes; it is
incomplete. Independent source and reconciled-base reviews passed. The actual
[hosted CI run 49936185788](https://github.com/edithatogo/ginsim/actions/runs/49936185788)
is queued. No PR or receiving-main provider result is accepted yet.

## Private execution constraint

The authenticated GitHub Actions billing panel shows the included compute
allowance exhausted, with its reset displayed as 16 days. No new private hosted
execution that could incur charges is started. Existing evidence can still be
inspected read-only, and public standard-runner work can proceed. This is separate
from Codecov's bounded free private upload allowance. No billing, budget, plan,
credential or permission setting was changed.

## Remaining acceptance

- Reassess source applicability when executable implementations change; the
  formerly unknown recorded snapshot now has a positive, bounded N/A review.
- Complete actual generation, repository-permitted upload authentication,
  provider processing and exact-commit status evidence for the 122 executable repositories without accepted measured-scope
  default-branch evidence in this audit. Preserve narrower language/flag limits.
- Qualify outstanding PR paths separately and continue actual native/provider
  acceptance for the remaining consumers. Preserve the completed receiving
  records above and do not infer later-head qualification.
- Apply each private repository's source/data and execution controls and the
  bounded free upload allowance before execution or transfer.
- Resolve 27 private enrollment gaps and the unavailable historical registry
  entry through existing F01 ownership and private operator records.
- Close issue #3 only after its complete eligible-scope acceptance. Keep F01
  attestation, lifecycle and conformance requirements separately owned.

No unexecuted local or hosted check is counted as passed.
