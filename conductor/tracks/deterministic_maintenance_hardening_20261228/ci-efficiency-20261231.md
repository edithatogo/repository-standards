# CI efficiency and consumer assurance — 31 December 2026

> **Receiving update.** The [maintenance plan](plan.md#npm-and-privacy-receiving-for-prs-827-and-828) records the subsequent merges and the [starter results](../template_consolidation_20261212/plan.md#npm-distribution-and-generated-starters-after-pr-854). The observations below describe the earlier candidate.

## Work package and ownership

This continuation implements the owner's six requested CI improvements, starting
at `cfa1392c7939bc201b591684a1ce7d2a63f7f770` and integrating receiving main
`aab55d632a2eabe9bb2f4235b5ba31151261b28f`. The existing deterministic maintenance
track owns integration and receiving; the template consolidation compatibility
and advisory qualification requirements remain acceptance gates. Root is the single
receiving integrator on `work/ci-optimisation-20261231`.

Separate worktrees own the estate checker and its tests, the existing CI attempt
measurement module and its tests, the Rust reusable workflow and dedicated cache
tests, and the Python scanner producer-pin repair. Root owns summary production,
workflow integration, profile documentation and this receiving record. Existing
conflict-resolution, prompt-model and dependency-bot branches are not modified.

## Acceptance and evidence

- [ ] Python security uses the already received scanner catalogue and passes on
  the final candidate. Original failed run `52765378348` remains retained.
- [ ] Node and Docs pass frozen installation, ordinary native checks, dependency
  audit and the original-identity tar monitor. A passing harness alone does not
  satisfy this item. Preserve the failed `52763002754` starter run and tar8
  compatibility assessment in the template consolidation track.
- [x] Estate enforcement reports each workflow and runnable job independently;
  unknown callees or dynamic requirements cannot become a passing control.
- [x] A frozen public CI cohort reports queue waits, execution, named setup steps,
  cache evidence, cancellations and occupied runner minutes with missing data
  explicit. No billing or speedup claim is inferred from this descriptive sample.
- [x] Rust dependency/build/tool cache keys bind the compiler, platform and
  dependency lock. Cache writers are trusted; OIDC coverage publication runs in
  a separate job with no restored executable cache. One exact cold/save/warm
  pair is retained below; it does not establish a general performance effect.
- [x] Shared job summaries identify the actual checkout, named checks, explicit
  skips, separate check/test counts, raw cache observations and retained receipts.
- [x] Deep checkout remains justified where ancestry/history is required.
- [x] Container optimisation is conditional on a named consumer, publication
  destination and supported architectures. No image publication or architecture
  support is inferred from adding policy text.
- [ ] Independent source review, focused verification, full policy validation,
  applicable hosted checks and ordinary protected receiving are recorded against
  the final source. Failed attempts are retained, never overwritten by reruns.

## Initial observations

The Python workflow still selected the older scanner producer after the corrected
catalogue was received in PR #817. The narrow repair adopts that received commit.
The Node/Docs audit separately reports vulnerable minimatch and newly unreviewed
tar records. Updating minimatch does not close the tar monitor's hold.

## Integrated source verification

The estate checker now parses individual workflow/job configuration, recursively
resolves immutable reusable workflow bounds, and records missing or unsupported
evidence as unknown. Finite YAML aliases are accepted only through its explicit
bounded parser opt-in; community intake keeps its strict default. The integrated
Rust, concurrency, parser and consumer control suite passes 134 tests. This is
configuration assurance, not proof of estate execution or merge enforcement.

The independently reviewed summary producer is published at
`77d314db4b489f0416680890aebcc72514046a18`. Language workflows, policy validation
and the starter catalogue call that immutable producer. Summary/test-count and
caller-isolation fixtures pass. Ten actual hosted summary receipts were verified
for each of the two source-specific attempts recorded below.

Rust dependency, build-output and exact `cargo-llvm-cov` tool caches have isolated
paths and keys bound to the actual compiler, lock and configuration. PR jobs have
provider-enforced read-only cache access. Only successful trusted default-branch
builds can save. Multiple projects in one caller have distinct cancellation
groups. The fresh coverage uploader restores only the declared report artifact.
Cold/save/warm receipts are still required before claiming hosted cache benefit.

The initial admitted scan completed all 743 selected Python files but retained
one unreviewed finding. Its exact cause was the existing URL review for
`tooling/npm-cli/rebuild_distributions.py`: the changed npm manifest no longer
matched a prerequisite. The estate checker had no corresponding URL admission.
The rebuilt manifest must receive its own exact-context review; old evidence
cannot authorise changed bytes. The assembled workflow scan completed all 155
selected files successfully under the existing advisory policy.

The first full local policy run executed 5,192 tests across 391 modules. Only the
offline DLP socket-contract module failed because this execution host denies the
Unix-socket operation; two assertions failed and one errored. Preserve that run
as intermediate evidence, retain the tests unchanged, and require native hosted
validation for the final candidate. A passing local preflight does not replace it.

The runtime minimatch graph from PR #802 and build-tools graph from PR #810 now
pass their native audits. Reconstructing with the new build lock reproduced the
new tar archive exactly and left all 246 compiled members byte-identical; only
the embedded provenance changed. The old archive and receipts remain retained.
Frozen installation, 16 ordinary npm checks and both 18-case stream matrices
pass. These repairs do not supply the missing upstream tar corrections: the
original-identity monitor still refuses 11 unreviewed records. The immutable
manifest is bound by `ff36e130866f48912e9e28ee4849c47cc3eee54618887d0cb3a95f014d580037`.

The exact-context scanner catalogue renewal is a separate producer prerequisite.
The first consumer selected the received PR #817 producer. The documented
automatic receiving guard requires the complete check rollup to succeed; a
passing three-context GitHub ruleset alone does not waive Node/Docs failures.
Both receiving and trusted default-branch cache population remain held until
their actual prerequisites pass.

The baseline measurement includes all 13 observed public push attempts on
`ed43062e03f87d1dfbbdd1e438d08a4a352d4350`: nine successful, two failed and two
cancelled. Its 42 job records contain 1,459 observed runner seconds (24.3167
minutes). One cancelled attempt has no job records, so total resource measurement
is incomplete. Queue-wait sums overlap and are not wall-clock workflow latency.
Original provider responses and failed local tests are retained in the receiving
evidence bundle; none of these observations claims estate-wide qualification.

## First hosted candidate and uploader repair

PR #827 head `61a8ddcb6804f1cbf0a3d5f6b37d7b379092f2c9` was tested at merge
`bff3bd0396f78ff0829f075d9c33c6a5e1b90c6b`. Policy run `52776882721` passed
all 5,236 tests across 393 passing modules, with 154 skips, no failures/errors
and eleven passing static checks. The shared Rust test passed on a read-only
cache job with both caches missing, one passing Rust test and retained coverage.
Ten job-summary receipts were uploaded. Node/Docs native checks and both npm
audits passed; their original tar monitor remained failed with eleven records.

The Rust uploader downloaded the exact report, then failed because Codecov's
default executable path `./codecov` collided with the tracked `codecov/`
directory. The pinned action supports `cleanup: true`, which downloads its
verified CLI into a temporary directory while preserving the current directory,
validation and normal upload operation. All four isolated language uploaders now
select that mode. No caller code, extra run step, binary override or validation
skip is introduced. Preserve the original failure and require fresh hosted
verification for this repair.

## Verified uploader and subsequent save isolation

Head `e5590e9296d1076c84ec8f501899952a8d4b0b35` was tested at actual merge
`febd35c4b39a34aaf9afcb3adab4ec446cfda2f7`, whose first parent is received
`a7ae05f69be87f20512536073cd023bfe6f8671f`. Policy run `52781267474` passed
5,239 tests across 393 passing modules, with 154 skips, no failures/errors or
timeouts, eleven passing static checks and successful coverage upload.
Starter run `52781267408` passed the shared Rust test and its repaired uploader.
The uploader used a verified temporary CLI, received the exact report by artifact
ID and queued a successful storage upload; completed Codecov backend processing
is not inferred. Ten summary receipts bind to the actual tested merge.

The cold Rust test occupied 91 runner seconds after 32 seconds of queue wait.
Installing `cargo-llvm-cov` occupied 53 seconds. Its isolated uploader occupied
nine runner seconds after 145 seconds of queue wait. Both restores were misses,
and neither save ran in the read-only job. These two jobs total 100 observed
runner seconds; they do not establish warm-cache savings or billing.

The complete check rollup separately exposed two actionlint errors because the
read-only job still contained conditional cache-save actions. The correction
places those actions only in `trusted-test`. Individual YAML aliases preserve
all 15 common steps and the trusted job's complete prior sequence. Independent
review found no change to permissions, conditions, commands, keys or uploader
isolation. The same pinned actionlint 1.17.1 reproduced the original failure and
then passed all 104 workflows; all twelve existing focused Rust tests passed.
Fresh hosted qualification is still required for the changed source.

PR #822 is now received. The consumer adopts the exact two-file pin repair
already published by the existing #821 owner at
`9e79d6f274c666138279c3d4969b59a7fba28c6a`: received producer
`a7ae05f69be87f20512536073cd023bfe6f8671f` in the workflow and contract test.
The npm-specific prerequisite renewal remains separately proposed in #828.
No unreceived producer pin is selected. The original enrolled failures retain
their original producer identities.

## Actual configuration sample

The candidate checker examined immutable `repository-standards@e5590e9` and
`glkvm-8021x@daec04a`: all 127 root workflows and eight additional immutable
callee sources were verified against Git blob IDs and regular-file modes.
All 127 roots pass explicit permissions and concurrency. Repository Standards
has 103 passing workflow timeout controls and one unknown; all 23 glkvm roots
pass. The unknown is the explicitly configured expression in
`reusable-ai-sec-pipeline.yml`, not a missing timeout. Four historical callee
sources at `17dd98be` lack their own concurrency declaration, and those results
remain visible separately. Root controls and recursive job bounds have distinct
aggregation scopes. No source was unavailable, and no workflow content executed.

This is a two-snapshot configuration observation, not estate-wide execution,
least-privilege suitability or live branch-enforcement qualification. Its full
source inventories and observations are retained separately from the later
save-isolation source; they are not relabelled as current-head results.

## Maintained tar7 source and final distribution

The original eleven-record monitor hold now has a coordinated implementation
candidate. An isolated writer produced three production patches for eight of
the thirty tar7 source files. Independent review identified a reader/append
stopping-boundary inconsistency in the first version. The corrected r02 source
passed the final review, which binds all eleven maintained corrections, all
thirty candidate sources, forty-one official source observations and the
inspected existing safeguards. The source-review receipt is
`dc557a014d16bf8ab69a66c9dbd2cd73ef3bd4a8fbbdb1fcff01c84ec7eec189`.

The new private distribution is `7.5.24-debian.2.2`, while original advisory
identity remains `tar@7.5.24`. Its archive SHA-256 is
`781c0ca63f87e8aa5c0a9d03a8eed6fa78f70694f9cdb13c41505015039bad07`.
A fresh production rebuild matches all thirty sources, all 246 compiled files
and the complete archive bytes. The installed distribution matches all 256
archive files. Native npm changes only the root tar reference and tar lock entry;
the other 144 lock entries and all 416 npm source files remain unchanged.
Both native dependency audits report zero findings. The package receipt is
`efcbdaa043782fca8f073bf07581d6a5d72d40c901e7725746ef6723cdf7b75f`.

Both source and installed-package phases pass eighty ordinary case executions:
fourteen metadata/command and eighteen stream cases per module format, plus the
unchanged sixteen-check npm harness. This is Node 26.15.0/Linux x64 evidence.
No native Windows, exhaustive security execution or whole-program equivalence
is claimed. Historical 85 security cases and 21,271 assertions remain bound to
their previous exact source bytes. The initial runtime-layout failure and the
pack-result receipt-parser failure remain retained with their successful
continuations; neither was a reason to alter a production guard.

The final manifest binds the new distribution, fifty-seven evidence files and
all thirty-three complete registry records. The twenty-two prior record hashes
are unchanged. Each of the eleven additional records has an explicit maintained
fix, independent source review and current package evidence. The monitor and
reconstruction verifier are byte-identical to the previous implementation.
Unknown or changed records and altered installed/evidence bytes still fail.
The complete archive/admission review passed for this exact manifest; its
receipt is `00ef62498109ecbc0e73e82e7c7cd2d4f0ed57052e14a755f1ca8664de14f0f0`.
Root and freshly generated Node/Docs consumers each pass the unchanged original-
identity monitor against all 33 live records. Node passes its inherited one-test
smoke scaffold; Docs checks 18 Markdown files with zero issues. Conductor
initialization and context checks pass. All project/runtime/build audits report
zero findings. Initial Git CA-selection failures remain retained; process-scoped
selection of the environment-provided CA bundle enabled fresh complete runs
without disabling certificate verification. Consumer evidence is indexed by
`753509e0049e9c4e6437a74530d72a91807ea9d64a51388b5e04db0796feb41d`.
The paired URL-review prerequisite renewal and protected receiving remain open.

The npm workflow now exercises both module formats, retains ordinary/advisory
JSON evidence for thirty days and uses the same pinned summary producer as the
language workflows. It reports actual check outcomes and leaves unavailable
individual test counts unknown. Independent workflow review and the six
existing summary tests pass. Hosted evidence must bind the published source.

## Historical privacy ownership handoff

The current native privacy failure reports an unchanged public Git identifier
in the merge-copy commit `61a8ddcb6804f1cbf0a3d5f6b37d7b379092f2c9`,
`pending-isolation.json` line 79. Exact scanner coordinates, matched-value hash
and complete source blob were independently verified. A one-entry proposal
for existing PR #826 preserves all 453 current entries and stays within the
unchanged registry limit. It is an unsubmitted ownership handoff until the
receiving integrator is designated. No scanner rule, registry limit, source
history or failed native result is changed to avoid this finding.

## Reconciliation with received main

PR #838 received the non-npm CI efficiency changes at
`df3b5b84294ae60b335ee0bc41d8e2fd9e0fe16d` and advanced security/privacy
callers to the already received `ef77d78a2c0b9fd2b9c009972914d49e698fbea3`.
This candidate preserves those received pins, all incoming privacy/catalogue
records and the Power Platform profile. The summary test retains the additional
npm call site (twelve total). The remaining source changes are npm distribution,
workflow receipt integration and this work-package record. No received scanner
or privacy policy is reverted. PR #826 is closed following consolidation; the
earlier unsubmitted handoff above is preserved as an historical observation.

The preceding native candidate `c1e44e81e805dc0f72f505e0e0dd25642d11ad1e`
passed policy (5,239 tests, 154 skips; 393 modules), source quality and both
Rust test/upload jobs. Its Node/Docs/npm monitor failures, one inactive Python
admission and privacy finding remain retained against actual merge commit
`e2b607ede7839ed9882b0fc231086c87a8c0f45f`. Its 24 artifact ZIPs have verified
provider digests, and ten job summaries bind that actual tested merge. These
results do not qualify the newly composed source before hosted execution.

## Native repaired npm and warm Rust results

The repaired candidate `681fea4bc8062c9ea6bb1fa492d1c0e375cbc84f` passed
Starter catalogue run `52798492292` and npm security run `52798492538`.
All eleven executed logs identify actual tested merge
`164ae52b8863c40d701881061e0d0a7c7097194f`, whose tree is byte-identical
to the published head. Node passes its one inherited smoke test and three
audits; Docs checks eighteen Markdown files with zero issues and passes all
three audits. Each monitor accepts all thirty-three exact current records.
The npm job passes all eighty ordinary case executions. The ninety-eight-file
index is `52c35879403e989811ac0ac5e1dd0036d61ad81d21dbf29dd099553850f7cbe9`;
all nineteen retained artifact ZIPs match provider digests. A partial storage-
exhaustion snapshot is preserved beside its separately completed continuation.

Received main `df3b5b84294ae60b335ee0bc41d8e2fd9e0fe16d` ran the trusted
Rust writer in run `52796842846`, job `163424019894`: both cold restores
missed and both exact keys were saved after successful checks. The later PR
test restored those exact Cargo and coverage-tool keys, skipped installation,
verified `cargo-llvm-cov 0.8.7` and the unchanged lock, and passed its test.
It performed no save. The separate OIDC uploader also succeeded. Cold and warm
job durations were respectively eighty and thirty-nine seconds; the cold tool
installation took thirty-nine seconds. This is one pair on different runners.
The warm receipt is `450658a8ee5f8de207b5471abfcd73e5cf8912b7834424164eb4d70a77ece4cc`.
No population speedup, billing reduction or final dashboard ingestion is inferred.

Policy validation for the same tested merge passes 5,339 tests across 401
modules, with 170 skips and zero failures/errors. The received Python catalogue
scans all 755 files but retains one inactive npm prerequisite admission. The
proposed catalogue in PR #828 passes all 755 files locally, with 95 reviewed
occurrences and zero inactive admissions. It is still an unreceived producer.

The existing dependency-review job independently fails for thirty-four
advisory IDs while rendering the already honestly named private distribution
as `tar@7.5.24-debian.2.2`. The thirty-three-record npm monitor and this provider
classification are separate scopes; their outputs cannot be treated as
interchangeable. A capture-only follow-up retains the action outputs and exact
comparison context while preserving its existing failure and criteria. There
is no global advisory allowance, warning-only mode or candidate self-admission.
The additional provider record and any graph correction require their own
evidence. The current privacy gate also retains one finding in the unchanged
public-identifier source; the reconciled data-only handoff remains unsubmitted.
Protected receiving and a subsequent all-applicable-check result remain open.

The receiving-main documentation update
`bdcafc8cb67e79e6d052a546cd4d59d63856537c` is incorporated unchanged in
this capture-only continuation. Its two plan-file edits record earlier Python
verification; they do not replace the source-bound native results above.

The subsequent received conflict-executor change
`aab55d632a2eabe9bb2f4235b5ba31151261b28f` is also preserved unchanged
across its six owned paths. Existing CI/npm inputs remain byte-identical;
new hosted results must identify this final composed source.
