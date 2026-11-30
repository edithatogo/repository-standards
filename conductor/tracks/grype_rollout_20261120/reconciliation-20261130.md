# Grype rollout reconciliation — 30 November 2026

## Snapshot and outcome

This session began at **29 November 2026, 23:47 Australia/Brisbane**. The final PR/default-ref readback was **30 November 2026, 00:06:16 Australia/Brisbane** (29 November 14:06:16 UTC).
There are **seven merged source lanes, including the central implementation, and six consumer drafts**. Voiage's temporary signing PR #1354 is a helper within its lane, not a fourteenth lane.
The smallest eligible change was completed on the existing Innovate #693 draft: move only its Grype plan appendix to clear a conflict with independently appended main history. Fresh checks are queued; the draft and strict base-freshness gate remain.
Source integration, scanner coverage, hosted checks, review and release qualification are separate observations. This ledger does not turn a merged source PR, advisory success, old clean scan or skipped job into current publication acceptance.

## Exact revisions

The base column is the PR API's reported base SHA. The current default column is a separate live-ref observation; Innovate demonstrates why these must not be conflated.
The merge column contains actual integrated commits only. An open PR's synthetic test merge is not a receiving-main commit.

| Lane | State | Final PR head | Reported PR base | Current default ref | Actual merge |
| --- | --- | --- | --- | --- | --- |
| [repository-standards #153](https://github.com/edithatogo/repository-standards/pull/153) | Merged | [06a7bd00074b402fe91b2e3ed7a8af806be945e7](https://github.com/edithatogo/repository-standards/commit/06a7bd00074b402fe91b2e3ed7a8af806be945e7) | [4264e4056c3f7236e136edc05731d6017c28b09a](https://github.com/edithatogo/repository-standards/commit/4264e4056c3f7236e136edc05731d6017c28b09a) | `main` [d034f3b7d1743051af98068cc47fe995bf4c5364](https://github.com/edithatogo/repository-standards/commit/d034f3b7d1743051af98068cc47fe995bf4c5364) | [ba1e77ba5d07d403ffc5b0b952c77dfecbee8bcb](https://github.com/edithatogo/repository-standards/commit/ba1e77ba5d07d403ffc5b0b952c77dfecbee8bcb) |
| [fyi-cli #505](https://github.com/edithatogo/fyi-cli/pull/505) | Merged | [1f762094241fbcdb2255e9cc981d0d6a125f1d5f](https://github.com/edithatogo/fyi-cli/commit/1f762094241fbcdb2255e9cc981d0d6a125f1d5f) | [fa6c6a607adf8f2193cd4bd6fd496661e06dbd18](https://github.com/edithatogo/fyi-cli/commit/fa6c6a607adf8f2193cd4bd6fd496661e06dbd18) | `master` [5c38cc7de477f61ca3a3cb2a23c1a34cdb42b5d6](https://github.com/edithatogo/fyi-cli/commit/5c38cc7de477f61ca3a3cb2a23c1a34cdb42b5d6) | [951e008ae1135042e10582a2ac3cbe4a2cf5d713](https://github.com/edithatogo/fyi-cli/commit/951e008ae1135042e10582a2ac3cbe4a2cf5d713) |
| [sourceright #143](https://github.com/edithatogo/sourceright/pull/143) | Merged | [c96d0d54ee7295d8efe63f34623e042dd5da5c09](https://github.com/edithatogo/sourceright/commit/c96d0d54ee7295d8efe63f34623e042dd5da5c09) | [bd6bc0bf2d1c5066fc093f7c5cd6ad1a2918fd82](https://github.com/edithatogo/sourceright/commit/bd6bc0bf2d1c5066fc093f7c5cd6ad1a2918fd82) | `main` [37ea1af4740feecdaff7fb92fc428fde9f91a324](https://github.com/edithatogo/sourceright/commit/37ea1af4740feecdaff7fb92fc428fde9f91a324) | [1ac1ce0f9533c145219f3f3540cc19f00a7c885c](https://github.com/edithatogo/sourceright/commit/1ac1ce0f9533c145219f3f3540cc19f00a7c885c) |
| [kairos #399](https://github.com/edithatogo/kairos/pull/399) | Merged | [c4ea8e3c3cd5dad243a494cfd6dd86b78b93421f](https://github.com/edithatogo/kairos/commit/c4ea8e3c3cd5dad243a494cfd6dd86b78b93421f) | [a1f6283575ad26918230adc122a99b5c08fc4da3](https://github.com/edithatogo/kairos/commit/a1f6283575ad26918230adc122a99b5c08fc4da3) | `main` [5562bbfc2da9a0149c94de60ace847809ebc103a](https://github.com/edithatogo/kairos/commit/5562bbfc2da9a0149c94de60ace847809ebc103a) | [bac331fca95420a94db240c02ae66c1991b85da7](https://github.com/edithatogo/kairos/commit/bac331fca95420a94db240c02ae66c1991b85da7) |
| [careops-sim #218](https://github.com/edithatogo/careops-sim/pull/218) | Merged | [f7bed795486c6cc640fac18686db465a0861ff9e](https://github.com/edithatogo/careops-sim/commit/f7bed795486c6cc640fac18686db465a0861ff9e) | [7b8b66a6bcfdeecea91dcdb045a8e30c077ab939](https://github.com/edithatogo/careops-sim/commit/7b8b66a6bcfdeecea91dcdb045a8e30c077ab939) | `main` [13e54f0e91e8a38ba10fb258c397f52c3a14f2df](https://github.com/edithatogo/careops-sim/commit/13e54f0e91e8a38ba10fb258c397f52c3a14f2df) | [6810aaaa38229b725a9fe0f99a0a6c1d8693ebd9](https://github.com/edithatogo/careops-sim/commit/6810aaaa38229b725a9fe0f99a0a6c1d8693ebd9) |
| [mchs #419](https://github.com/edithatogo/mchs/pull/419) | Merged | [28462ae0f38330afeb1ab7ec234555c35324dec7](https://github.com/edithatogo/mchs/commit/28462ae0f38330afeb1ab7ec234555c35324dec7) | [7f02e4a97d24cc05fe2b3d5ad78f663be17b6da0](https://github.com/edithatogo/mchs/commit/7f02e4a97d24cc05fe2b3d5ad78f663be17b6da0) | `master` [48e94ccd77bfc847332df0bfbb89d2c59197c6b1](https://github.com/edithatogo/mchs/commit/48e94ccd77bfc847332df0bfbb89d2c59197c6b1) | [90408fd8835ee62eb905a73631be1a3dcf27d6ea](https://github.com/edithatogo/mchs/commit/90408fd8835ee62eb905a73631be1a3dcf27d6ea) |
| [voiage #1353](https://github.com/edithatogo/voiage/pull/1353) | Merged | [e01b3f14d6f51c5839d29196ea40a34bde57eae8](https://github.com/edithatogo/voiage/commit/e01b3f14d6f51c5839d29196ea40a34bde57eae8) | [3fdac2faa762afd24c09d1b0842e47651bf2f057](https://github.com/edithatogo/voiage/commit/3fdac2faa762afd24c09d1b0842e47651bf2f057) | `main` [2832383959d64ec854b1ab2c8b9937bcf96a1b10](https://github.com/edithatogo/voiage/commit/2832383959d64ec854b1ab2c8b9937bcf96a1b10) | [4fb2456aa3e39e2ec3eb16c2d3536d7808f20daa](https://github.com/edithatogo/voiage/commit/4fb2456aa3e39e2ec3eb16c2d3536d7808f20daa) |
| [osf-cli-go #154](https://github.com/edithatogo/osf-cli-go/pull/154) | Draft | [4edcd7952c188dc46a4d11c1d87bb0ed1e1d0494](https://github.com/edithatogo/osf-cli-go/commit/4edcd7952c188dc46a4d11c1d87bb0ed1e1d0494) | [61627dbbc358b99292cf1b1d7a291aa316361c3c](https://github.com/edithatogo/osf-cli-go/commit/61627dbbc358b99292cf1b1d7a291aa316361c3c) | `master` [61627dbbc358b99292cf1b1d7a291aa316361c3c](https://github.com/edithatogo/osf-cli-go/commit/61627dbbc358b99292cf1b1d7a291aa316361c3c) | Unmerged |
| [nlp-policy-nz #369](https://github.com/edithatogo/nlp-policy-nz/pull/369) | Draft | [069010cd14a78298e6da398f4f3f2ac5138eb507](https://github.com/edithatogo/nlp-policy-nz/commit/069010cd14a78298e6da398f4f3f2ac5138eb507) | [c7635be4019f938769a345ec446d2352bc3e37f0](https://github.com/edithatogo/nlp-policy-nz/commit/c7635be4019f938769a345ec446d2352bc3e37f0) | `master` [c7635be4019f938769a345ec446d2352bc3e37f0](https://github.com/edithatogo/nlp-policy-nz/commit/c7635be4019f938769a345ec446d2352bc3e37f0) | Unmerged |
| [searchright #832](https://github.com/edithatogo/searchright/pull/832) | Draft | [056df3e8f3da2a5761e369b10226a462e3a52d6a](https://github.com/edithatogo/searchright/commit/056df3e8f3da2a5761e369b10226a462e3a52d6a) | [444c5199c0887c0259fe47c3d2545b5c6b877d6d](https://github.com/edithatogo/searchright/commit/444c5199c0887c0259fe47c3d2545b5c6b877d6d) | `main` [444c5199c0887c0259fe47c3d2545b5c6b877d6d](https://github.com/edithatogo/searchright/commit/444c5199c0887c0259fe47c3d2545b5c6b877d6d) | Unmerged |
| [healthpoint-rs #112](https://github.com/edithatogo/healthpoint-rs/pull/112) | Draft | [b741186ec45525c67f4cd7b656509c240a7c1de9](https://github.com/edithatogo/healthpoint-rs/commit/b741186ec45525c67f4cd7b656509c240a7c1de9) | [18de17db661cea66904e6a61c2ad6521c3105076](https://github.com/edithatogo/healthpoint-rs/commit/18de17db661cea66904e6a61c2ad6521c3105076) | `main` [18de17db661cea66904e6a61c2ad6521c3105076](https://github.com/edithatogo/healthpoint-rs/commit/18de17db661cea66904e6a61c2ad6521c3105076) | Unmerged |
| [mars #251](https://github.com/edithatogo/mars/pull/251) | Draft | [c3005934566cbc71d5f61c235d08ff2f9c982009](https://github.com/edithatogo/mars/commit/c3005934566cbc71d5f61c235d08ff2f9c982009) | [d68b54a1c9a5eee40e1b7a724e002d5083ff6d8f](https://github.com/edithatogo/mars/commit/d68b54a1c9a5eee40e1b7a724e002d5083ff6d8f) | `main` [d68b54a1c9a5eee40e1b7a724e002d5083ff6d8f](https://github.com/edithatogo/mars/commit/d68b54a1c9a5eee40e1b7a724e002d5083ff6d8f) | Unmerged |
| [innovate #693](https://github.com/edithatogo/innovate/pull/693) | Draft | [be58c66f4f39f9c0f583b636ecc0ec6d3a1e9ec0](https://github.com/edithatogo/innovate/commit/be58c66f4f39f9c0f583b636ecc0ec6d3a1e9ec0) | [fd7e259bb9a685d620f80907c6815d4837da3e53](https://github.com/edithatogo/innovate/commit/fd7e259bb9a685d620f80907c6815d4837da3e53) | `main` [850ae266c049d5f22fbad9198bd8ae31b16db124](https://github.com/edithatogo/innovate/commit/850ae266c049d5f22fbad9198bd8ae31b16db124) | Unmerged |

The five unchanged drafts retain their original heads. Innovate advanced from `b852775fb835876795a211aee56913f97a86b3fe` to the final head above; none of these six drafts has merged.
At readback, OSF, NLP, Searchright and Healthpoint were mergeable with state `blocked`; Mars was `unstable`; Innovate was mergeable with state `behind` after its conflict was cleared.

## Current required contexts

These are exact context names from the current branch summaries and active rulesets, rather than historical PR prose. A context absent on a push is not a passing result.
App bindings vary by repository: FYI, MCHS and Innovate use app 57789 for the separate `CodeQL` context; Sourceright uses GitHub Actions app 15368 for its `CodeQL` context. MCHS `codecov/patch` uses app 254. Other contexts retain their observed bindings; ruleset-only contexts without a binding are not assigned one here.

| Repository | Count | Exact required contexts | Settings evidence |
| --- | ---: | --- | --- |
| repository-standards | 3 | `policy-gate`; `Analyze (actions)`; `Analyze (python)` | [branch](https://api.github.com/repos/edithatogo/repository-standards/branches/main) |
| fyi-cli | 12 | `Rustfmt`; `Clippy Lints`; `Workspace Tests`; `Package Smoke`; `Security Audit`; `Code Coverage`; `Layered Harness Contract`; `Python Tests`; `CodeQL`; `Analyze (python)`; `Analyze (javascript-typescript)`; `Packaging Assets` | [branch](https://api.github.com/repos/edithatogo/fyi-cli/branches/master) |
| sourceright | 7 | `Rust ubuntu-latest`; `Rust macos-latest`; `Rust windows-latest`; `Docs build`; `CodeQL`; `Cargo audit`; `Dependency review` | [branch](https://api.github.com/repos/edithatogo/sourceright/branches/main) |
| kairos | 5 | `Rust core quality`; `CodeQL (javascript)`; `gitleaks`; `Reject CI skip directives`; `code and repository health` | [ruleset 24119475](https://github.com/edithatogo/kairos/rules/24119475) |
| careops-sim | 5 | `Required checks`; `Session guard (ubuntu-24.04)`; `Session guard (macos-15)`; `security / Shared source security`; `Privacy and secrets` | [branch](https://api.github.com/repos/edithatogo/careops-sim/branches/main) |
| mchs | 11 | `Security checks (bandit + dependency audit + secret-prone patterns)`; `Phase 3 Rust checks`; `Cross-platform maturin wheel build + binding smoke test (ubuntu-latest)`; `Cross-platform maturin wheel build + binding smoke test (macos-latest)`; `Cross-platform maturin wheel build + binding smoke test (windows-latest)`; `Analyze`; `CodeQL`; `codecov/patch`; `Phase 1 quality checks (Python 3.15.1)`; `Phase 2 tests (Python 3.15.1)`; `Phase 3 coverage and Codecov (Python 3.15.1)` | [branch](https://api.github.com/repos/edithatogo/mchs/branches/master) |
| voiage | 17 | `Audit GitHub Actions`; `Benchmark Regression Checks`; `Build Documentation`; `CodeQL Analysis (python)`; `Coverage Report`; `Dependency Review`; `E2E Tests (CLI)`; `Frontier Contract Validation`; `Integration Tests`; `Lint & Type Check`; `Performance Benchmarks`; `Repository Harness`; `Rust Profiling Baselines`; `Vale Prose Lint`; `Version Synchronization Validation`; `Reproducible build and SBOM`; `Unit Tests (Python 3.15.2)` | [ruleset 18831614](https://github.com/edithatogo/voiage/rules/18831614) |
| osf-cli-go | 9 | `test`; `golangci`; `govulncheck`; `build`; `Analyze Go`; `CodeQL`; `Scorecard analysis`; `dependency-review`; `codecov/patch` | [ruleset 18803733](https://github.com/edithatogo/osf-cli-go/rules/18803733) |
| nlp-policy-nz | 6 | `fast (ubuntu-latest, 3.12)`; `fast (windows-latest, 3.12 smoke)`; `containerized-ci`; `metamorphic and contract checks`; `review`; `staging` | [ruleset 20678004](https://github.com/edithatogo/nlp-policy-nz/rules/20678004) |
| searchright | 7 | `Static contracts and roadmap evidence`; `Rust (ubuntu-latest)`; `Declared Rust version`; `Rust supply-chain policy`; `CodeQL`; `Workflow policy`; `PR scope and merge policy` | [ruleset 20701733](https://github.com/edithatogo/searchright/rules/20701733) |
| healthpoint-rs | 8 | `Metadata preflight`; `Rust workspace (ubuntu-latest)`; `Rust workspace (macos-latest)`; `Rust workspace (windows-latest)`; `MSRV check`; `Supply-chain policy`; `Gitleaks`; `Synthetic HTTP smoke` | [branch](https://api.github.com/repos/edithatogo/healthpoint-rs/branches/main) |
| mars | 0 | No enforced contexts returned; existing repository/security gates still apply. | [branch](https://api.github.com/repos/edithatogo/mars/branches/main) |
| innovate | 9 | `lint`; `package`; `CodeQL`; `Secret Scan`; `Workflow and policy lint`; `Python quality harness`; `unit-tests-base (3.15.1)`; `Analyze (python)`; `Analyze (rust)` | [branch](https://api.github.com/repos/edithatogo/innovate/branches/main); [strict ruleset](https://github.com/edithatogo/innovate/rules/27532448); [CodeQL rule](https://github.com/edithatogo/innovate/rules/27522878) |

Innovate's strict ruleset repeats `lint` and `unit-tests-base (3.15.1)` and requires current-base qualification. Its separate CodeQL rule requires results with security threshold `high_or_higher` and alert threshold `errors`.
Central main is protected at `non_admins` with the three listed contexts and no active rulesets. OSF/NLP have no classic required contexts in the branch summary but do have the active rulesets listed above; their requirements are not empty.
No settings, review requirement, bypass, severity threshold, ignore policy or publication hold was changed in this reconciliation.

## Observed checks on the listed PR heads

Counts below are raw returned check records, including reruns/duplicate names, rather than unique required-context counts. Except Innovate's new head, these are historical executions still attached to the current head, not freshly rerun scans.
Queued, absent, skipped, neutral and cancelled results are not promoted to success. Existing nonrequired scientific, privacy, native or release gates retain their own force.

| PR | Observed raw check records | Meaning and remaining limit |
| --- | --- | --- |
| [repository-standards #153](https://github.com/edithatogo/repository-standards/pull/153/checks) | 10 success | Required PR contexts and real scanner advisory/enforcement canaries passed at the qualified source head. |
| [fyi-cli #505](https://github.com/edithatogo/fyi-cli/pull/505/checks) | 19 success; 2 cancelled | All 12 required contexts passed; both image scans advisory. Cancelled offline-security records are not passes. |
| [sourceright #143](https://github.com/edithatogo/sourceright/pull/143/checks) | 20 success; 4 skipped | Required contexts passed; candidate build/source scans passed with explicit crate/publication exclusions. |
| [kairos #399](https://github.com/edithatogo/kairos/pull/399/checks) | 43 success; 2 skipped | Required contexts passed. Historical body count 42 is superseded by 45 raw head check records. |
| [careops-sim #218](https://github.com/edithatogo/careops-sim/pull/218/checks) | 17 success; 1 skipped | All five required contexts passed; main-only attestation skipped on PR. |
| [mchs #419](https://github.com/edithatogo/mchs/pull/419/checks) | 19 success; 2 skipped | Required source-candidate checks passed; released-asset scan skipped on PR. |
| [voiage #1353](https://github.com/edithatogo/voiage/pull/1353/checks) | 48 success; 4 skipped | All 17 required signed-head contexts passed; later unresolved P2 remains separate. |
| [osf-cli-go #154](https://github.com/edithatogo/osf-cli-go/pull/154/checks) | 7 success; 2 failure; 2 skipped; 1 neutral | Required test and govulncheck fail; required codecov/patch skipped. Advisory Grype succeeds. |
| [nlp-policy-nz #369](https://github.com/edithatogo/nlp-policy-nz/pull/369/checks) | 10 success; 3 failure | Required Ubuntu fast check and two runtime image jobs fail; five other required contexts succeed. |
| [searchright #832](https://github.com/edithatogo/searchright/pull/832/checks) | 20 success; 1 failure; 6 skipped | Required Rust supply-chain policy fails; source Grype succeeds. |
| [healthpoint-rs #112](https://github.com/edithatogo/healthpoint-rs/pull/112/checks) | 8 success; 1 failure; 1 skipped | Required Supply-chain policy fails; source Grype succeeds. |
| [mars #251](https://github.com/edithatogo/mars/pull/251/checks) | 35 success; 1 failure; 2 skipped | Security pip-audit fails; source candidate Grype succeeds in advisory mode. |
| [innovate #693](https://github.com/edithatogo/innovate/pull/693/checks) | 27 queued; 1 skipped | Fresh exact-head qualification pending; skipped release-lane-checks does not qualify publication. |

## Completed bounded consumer change: Innovate #693

The only new consumer commit is [be58c66f4f39f9c0f583b636ecc0ec6d3a1e9ec0](https://github.com/edithatogo/innovate/commit/be58c66f4f39f9c0f583b636ecc0ec6d3a1e9ec0), fast-forwarded onto the existing `codex/grype-p0-evidence` branch after independent review. The PR body now records the reconciliation.
Its single changed path relative to the original PR head is `conductor/archive/ci_supply_chain_hardening_20261115/plan.md`. It moves the rollout's own appendix; original Grype text and current main's non-Grype history are preserved byte-for-byte in the verified integration.
The final candidate tree is `708c6c5c31f233e28039cb978946122e3b578b72`; plan blob is `900bcdfb37b6104f156f432ef083a8d74723386d`.
GitHub's [synthetic merge 67d228bd878948c83ce0f276e8a1091b0d899988](https://github.com/edithatogo/innovate/commit/67d228bd878948c83ce0f276e8a1091b0d899988) has parents `850ae266c049d5f22fbad9198bd8ae31b16db124` and `be58c66f4f39f9c0f583b636ecc0ec6d3a1e9ec0`.
Its tree `00cd30beed49b90e10ee68d1617b5e80039905b6` equals the locally verified clean integration tree. This is PR mergeability evidence, not a merge into main or receiving-main CI evidence.

Validation covered the single-file diff, whitespace, a successful three-way merge and exact preservation of both histories. Independent read-only review found no blocking issue; the final wording-only correction was checked separately. That review covers this plan repair, not native/scientific acceptance or the entire historic release pipeline.
The updated [PR #693 body](https://github.com/edithatogo/innovate/pull/693) records the scoped result. No GitHub approving review was submitted; the review record is not represented as one.

| Fresh workflow at the new head | Observation at approximately 00:06 Brisbane |
| --- | --- |
| [Source Grype 46270727363 / 141370809313](https://github.com/edithatogo/innovate/actions/runs/46270727363/job/141370809313) | Queued; no fresh scanner result yet |
| [Security 46270727286](https://github.com/edithatogo/innovate/actions/runs/46270727286) | Queued, including RustSec, policy lint, secret scan and quality harness |
| [CI 46270727269](https://github.com/edithatogo/innovate/actions/runs/46270727269) | Queued; native platforms and package qualification outstanding |
| [CodeQL 46270721618](https://github.com/edithatogo/innovate/actions/runs/46270721618) | Both analyses queued; absent aggregate is not a pass |
| [Privacy 46270727364](https://github.com/edithatogo/innovate/actions/runs/46270727364) | Queued |
| [Readiness 46270727274](https://github.com/edithatogo/innovate/actions/runs/46270727274) | Readiness report queued; conditional release-lane-checks skipped |

At current main `850ae266...`, [RustSec succeeds](https://github.com/edithatogo/innovate/actions/runs/45854073576/job/140027711908). The old PR-head Chrono/chrono-tz failures do not prove a current-main dependency failure.
Current main retains a [readiness failure](https://github.com/edithatogo/innovate/actions/runs/45854073854/job/140027712632) and a later [privacy failure](https://github.com/edithatogo/innovate/actions/runs/46013957263/job/140556217415); its raw check records are 39 success, two failure and two skipped.
The original [b852775f source scan](https://github.com/edithatogo/innovate/actions/runs/44609561286) identified three Python and 465 Cargo packages with zero matches. That historical source result is not a fresh result for `be58c66f`, a release wheel or full platform inventory.
Dependency [#716](https://github.com/edithatogo/innovate/pull/716), documentation/policy/scientific [#684](https://github.com/edithatogo/innovate/pull/684), fuzz [#694](https://github.com/edithatogo/innovate/pull/694) and StepSecurity [#690](https://github.com/edithatogo/innovate/pull/690) retain their existing ownership. The recorded 38 historical migration/acceptance obligations are not waived or declared complete.

## Receiving-default evidence for the seven merged lanes

Original merge observations and current-default observations are kept apart. Later schedules can add failures to an unchanged commit; check totals in an old PR body describe that earlier observation only.

| Merged lane | Evidence at the original receiving commit | Evidence at the current default SHA above |
| --- | --- | --- |
| repository-standards | Five immediate checks succeeded: [CodeQL analyses](https://github.com/edithatogo/repository-standards/actions/runs/44612359948), [analysis](https://github.com/edithatogo/repository-standards/actions/runs/44612359873), [zizmor](https://github.com/edithatogo/repository-standards/actions/runs/44612359458), [privacy](https://github.com/edithatogo/repository-standards/actions/runs/44612359464). Later schedules at that SHA add three reconcile-estate failures and three publication skips. | Five checks queued at d034f3b7, including [Analyze](https://github.com/edithatogo/repository-standards/actions/runs/46269446920) and [privacy](https://github.com/edithatogo/repository-standards/actions/runs/46269447655). No fresh receiving-main success claimed. |
| fyi-cli | [Native CI](https://github.com/edithatogo/fyi-cli/actions/runs/44626506968), [Conductor/MSRV](https://github.com/edithatogo/fyi-cli/actions/runs/44626507330), analyses and privacy succeeded. Current query at the original merge returns 17 success, four skipped capture records and one cancelled offline-security record. | 17 success and two skips; [current native CI](https://github.com/edithatogo/fyi-cli/actions/runs/46260856076) succeeds. Eleven of 12 protected contexts have passing check records; the separate `CodeQL` context from app 57789 is absent. This does not establish a newly scanned or promoted production image. |
| sourceright | [Merged source scan](https://github.com/edithatogo/sourceright/actions/runs/44615775158) passed at 1ac1ce0f: 168 components, 166 registry identities, zero matches. One original native timeout is retained; [one retry](https://github.com/edithatogo/sourceright/actions/runs/44615775201/attempts/2) passed. | 41 success, five failure, six skips and one cancellation. [Retained-release acquisition](https://github.com/edithatogo/sourceright/actions/runs/45199722848/job/137779637778) fails; current Cargo audit, privacy and coverage also fail. Old source scan does not scan the current lock anew. |
| kairos | [Merged source scan](https://github.com/edithatogo/kairos/actions/runs/44620522826) passed at bac331fc. The contemporaneous Docs Quality HTTP 503 failure remained in historical records. | 45 success, four skips, one failure. [Current Docs Quality](https://github.com/edithatogo/kairos/actions/runs/45902140278/job/140190214548) passes, superseding the old transient as a current blocker. [Core mutation](https://github.com/edithatogo/kairos/actions/runs/46263199353/job/141347273348) was interrupted by runner shutdown. No Grype run on current SHA was found. |
| careops-sim | [Native candidate workflow](https://github.com/edithatogo/careops-sim/actions/runs/44618201759) passed at 6810aaaa: native build/CLI smoke, critical scan, downloaded-byte verification and provenance/SPDX attestations. | 26 success, one failure; all five required contexts pass. [Current resolved-Cargo scan](https://github.com/edithatogo/careops-sim/actions/runs/45583864554/job/139100356194) succeeds. Separate [nightly Rust candidate](https://github.com/edithatogo/careops-sim/actions/runs/46163875877/job/141037087480) fails. |
| mchs | Qualified PR and merge trees match (`d0320204044445e0de3204356e6f5a8907b70889`). Receiving [CI](https://github.com/edithatogo/mchs/actions/runs/44618773953) and [hardware matrix](https://github.com/edithatogo/mchs/actions/runs/44618773782) succeed; a later privacy run fails at that same merge. Current original-merge query: 15 success, two skips, one failure. | 29 raw records: 18 success, eight failure, three skips; latest per name: 16 success, five failure, three skips. Nine matching required jobs plus codecov status succeed; separate required CodeQL context is absent. [Released-SBOM acquisition](https://github.com/edithatogo/mchs/actions/runs/45216171988/job/137837794804) fails. |
| voiage | [PR #1353 qualification record](https://github.com/edithatogo/voiage/pull/1353) identifies equal accepted/merge tree `1aaf267eef86b9c529b7b36f2b64d3f46ae2b0fe`; 12 ordinary push workflows and 51 checks (47 success/four skips) completed at the recorded observation. | 92 raw records: 86 success/six skips; latest per name: 86 success/five skips. Fifteen of 17 required contexts have passing matching checks; Dependency Review and Reproducible build and SBOM are absent. No new private-draft or released-asset qualification is inferred. |

Central policy-gate and the real Grype canary are PR/manual workflows, so absence from a main push is expected but cannot be recorded as freshly executed scanner proof.
Central qualified-head and squash-merge trees match exactly (`b4ff8880c3ccc8bcc58f1bd9fef48e5c672e2b39`). Current main is 49 commits ahead; comparison found no changed Grype action, helper, test, monitor, track index or adoption document. Unrelated README history changed.

## Review evidence and timing

All timestamps in this table are **19 November 2026 UTC**. A post-merge automated comment is useful evidence about the reviewed source but is not evidence of a pre-merge independent approval.

| Lane | Merge time | Later automated review evidence | Current implication |
| --- | --- | --- | --- |
| Central #153 | 20:48:09 | [No-findings summary](https://github.com/edithatogo/repository-standards/pull/153#issuecomment-7021806131) completed 20:49:54.757526 | Exact-head comment arrived after merge; the old regex thread is resolved/outdated. |
| Sourceright #143 | 21:08:39 | [No-findings summary](https://github.com/edithatogo/sourceright/pull/143#issuecomment-7022281611) completed 21:10:02.669 | No unresolved review thread found; comment is post-merge. |
| CareOps #218 | 21:22:56 | [No-findings summary](https://github.com/edithatogo/careops-sim/pull/218#issuecomment-7022592974) completed 21:24:26.988 | Post-merge comment does not extend scientific or clinical acceptance. |
| MCHS #419 | 21:26:19 | [No-findings summary](https://github.com/edithatogo/mchs/pull/419#issuecomment-7022669671) completed 21:28:31.184657 | No approving review or unresolved thread found. |
| Kairos #399 | 21:36:45 | [No-findings summary](https://github.com/edithatogo/kairos/pull/399#issuecomment-7022894762) completed 21:42:50 | Earlier unnamed-job review thread is resolved; current native quality ownership remains separate. |
| Voiage helper #1354 | 21:56:12 | [P2 thread](https://github.com/edithatogo/voiage/pull/1354#discussion_r4635656394) created 21:57:56 | Unresolved after merge; helper is not a separate completed rollout lane. |
| Voiage #1353 | 22:03:47 | [P2 thread](https://github.com/edithatogo/voiage/pull/1353#discussion_r4635731669) created 22:05:35; [summary](https://github.com/edithatogo/voiage/pull/1353#issuecomment-7023477033) completed 22:05:37.948245 | The pre-merge no-thread snapshot was accurate then and is superseded by this unresolved finding. |
| FYI #505 | 22:13:16 | [No-findings summary](https://github.com/edithatogo/fyi-cli/pull/505#issuecomment-7023674271) completed 22:14:38.058937 | Post-merge review does not establish image promotion or current vulnerability cleanliness. |

Central PR #153's body reports a bounded independent review of release acquisition and image controls, but the inspected body/comments do not link a named independent review artifact. Its only formal review submission is CodeQL `COMMENTED`; do not describe that as a human approval.
The unchanged OSF, NLP, Searchright, Healthpoint and Mars drafts have no formal approving reviews or unresolved inline threads in the inspected data. No absence of a thread is treated as completion of review. Innovate's new bounded review is described above.

### Voiage P2 remains an owned release-automation follow-up

The unresolved finding concerns `.github/workflows/release.yml`: a manual dispatch from main can attest with the workflow's OIDC source SHA while checking out a different release-tag commit. Publication verifies `--source-digest TAG_SHA`, so the retained attestations can be rejected.
The current file is byte-identical to the reviewed source (blob `a782773c506019380d7c1e1f78c4a42eaf14a3ff`), despite 66 intervening main commits. This is a source-level reconciliation; no exploit or private publication test was run.
The repository maintainer/release-automation owner must own a separate producer/consumer identity correction while preserving signed-tag and provenance binding. Existing [Renovate #1431](https://github.com/edithatogo/voiage/pull/1431), [#1432](https://github.com/edithatogo/voiage/pull/1432), [#1433](https://github.com/edithatogo/voiage/pull/1433) and [StepSecurity #1409](https://github.com/edithatogo/voiage/pull/1409) retain their paths.

## Six drafts: blockers and next existing owners

### OSF #154

[Required test](https://github.com/edithatogo/osf-cli-go/actions/runs/44606244946/job/135850581316) rejects stale provider-release evidence in `docs/multi-provider-validation.json`; `tools/checkproviderrelease/main.go` enforces real validation ages. A timestamp-only refresh would not supply missing evidence.
[Required govulncheck](https://github.com/edithatogo/osf-cli-go/actions/runs/44606244828/job/135850580800) reports 16 Go standard-library findings for Go 1.26.5. Existing toolchain [PR #152](https://github.com/edithatogo/osf-cli-go/pull/152), head `8ef7dda44acd483ae06db625167db9aaedfc29c7`, is not this session's dependency lane.
Next owners: the toolchain PR owner for the Go remediation, and the provider/release-validation maintainer for authentic refreshed evidence; the original Grype owner requalifies #154 afterwards. PR #156 mentions the contract but does not establish ownership of a completed refresh.
The toolchain PR's own govulncheck passes while its test still fails. The historical MCP Grype pass is advisory and includes two Critical matches; it is not a clean release decision.

### NLP #369

The [amd64 runtime job](https://github.com/edithatogo/nlp-policy-nz/actions/runs/44609574516/job/135862253951) fails inventory validation: ten of 855 non-file components have unresolved versions; vulnerability matching did not run.
The unknown identities are `cli`, `cli-32`, `cli-64`, `cli-arm64`, `gui`, `gui-32`, `gui-64`, `gui-arm64`, `github.com/wandb/wandb/core` and `gradio-server-app`. Scanner/inventory maintainers and package owners must establish truthful identities; no blanket exclusion is authorized.
The [arm64 runtime job](https://github.com/edithatogo/nlp-policy-nz/actions/runs/44609574516/job/135862254047) fails because the selected py312 environment does not support linux-aarch64. `Dockerfile`, `pixi.toml` and `pixi.lock` already overlap container/platform PRs #363/#366/#368/#338 and Pixi lanes #338/#340/#341.
The [Ubuntu fast check](https://github.com/edithatogo/nlp-policy-nz/actions/runs/44609574886/job/135862253759) also reports dependency vulnerabilities. Existing dependency PR owners retain those fixes; the original Grype owner coordinates and requalifies only its scanner callsites afterwards.
The historical worker/OCR advisory pass includes 14 Critical matches. Neither that result nor success on Windows closes the runtime/platform failures.

### Searchright #832

[Source Grype](https://github.com/edithatogo/searchright/actions/runs/44608534316/job/135858608491) succeeds, while [Rust supply-chain policy](https://github.com/edithatogo/searchright/actions/runs/44608534268/job/135858623518) fails on Chrono 0.4.45 / RUSTSEC-2026-0543.
Next owner is the existing Track 16/security assurance integrator under [issue #831](https://github.com/edithatogo/searchright/issues/831), coordinating [URL PR #846](https://github.com/edithatogo/searchright/pull/846) and [rmcp feasibility PR #849](https://github.com/edithatogo/searchright/pull/849). The owner issue also records URL RUSTSEC-2026-0592.
`Cargo.lock` and manifests are already owned by those lanes. Track 16 is archived maintenance, not a reopened phase; StepSecurity #826 and generated-SBOM lanes retain their workflow/manifest paths. The original Grype owner waits for owner-integrated dependency evidence and then requalifies #832.

### Healthpoint #112

[Source Grype](https://github.com/edithatogo/healthpoint-rs/actions/runs/44608557060/job/135858686844) succeeds. [Supply-chain policy](https://github.com/edithatogo/healthpoint-rs/actions/runs/44608555844/job/135876969061) fails with ten RustSec entries across rustls, webpki, root certificates, Tokio, rmcp and Chrono.
Next owner is the existing dependency maintainer coordinating [rmcp #117](https://github.com/edithatogo/healthpoint-rs/pull/117), #88, grouped #93, Tokio #96 and URL #118. Those Cargo paths are not reassigned to this rollout.
Fuzz/Conductor #113 and release-artifact #86 retain their separate paths. The original Grype owner requalifies its draft after those dependency owners deliver; no advisory waiver or broad update was made.

### Mars #251

[Candidate Grype](https://github.com/edithatogo/mars/actions/runs/44613982275/job/135877617327) passes in advisory mode. The [security job](https://github.com/edithatogo/mars/actions/runs/44613983285/job/135877621383) runs `uv run pip-audit` and reports 107 known vulnerabilities in ten packages in the installed development environment.
Its historical release-runtime inventory differs: 21 Python identities produced 85 raw matches (11 Critical, 50 High, 24 Medium) associated with Pillow 12.3.0; 76 Cargo identities produced zero. Raw aliases are not distinct vulnerabilities.
Next owners are existing [Pillow PR #233](https://github.com/edithatogo/mars/pull/233), [Dependabot #230](https://github.com/edithatogo/mars/pull/230) and other dependency owners. Scientific/native [PR #235](https://github.com/edithatogo/mars/pull/235) also owns `uv.lock` and overlaps `release.yml` / `bindings-publish.yml`.
PR #235's November 28 update was a stale-bot comment, not evidence of a new ownership transfer. The original Grype owner requalifies #251 after those lanes deliver. Current main also retains [security](https://github.com/edithatogo/mars/actions/runs/45111767933/job/137485498282) and [provenance](https://github.com/edithatogo/mars/actions/runs/45177323965/job/137701835601) failures.

### Innovate #693

The original Grype owner completed only the plan conflict repair described above. Fresh exact-head jobs, strict current-base qualification and the existing privacy/readiness/scientific owners remain next.
No dependency, executable, release workflow, deployment file or scientific acceptance record was changed by the new commit. The PR stays draft until those independent conditions are satisfied.

## Remaining gates in merged consumers

- **Sourceright released inventory:** [v0.1.20](https://github.com/edithatogo/sourceright/releases/tag/v0.1.20) lacks `sourceright.dependencies.cdx.json`; its retained-release monitor fails acquisition. The release owner must produce a qualified asset through the existing release path. Missing-asset observation and failed acquisition are separate evidence; no uninspected diagnostic bundle is claimed verified.
- **MCHS released inventory:** [language-interop-v0.1.0](https://github.com/edithatogo/mchs/releases/tag/language-interop-v0.1.0) contains MATLAB/Stata ZIPs and no `sbom.cdx.json`. The release owner retains first-asset/native/scientific acceptance. CI/privacy owners retain current profiling, property, mutation and privacy failures; cargo-deny #423, Julia #425–#431 and scientific #418 retain their own work.
- **Voiage first release:** [v3.1.0](https://github.com/edithatogo/voiage/releases/tag/v3.1.0) predates the rollout and lacks `resolved-grype.sbom.cdx.json`. Its full polyglot SBOM is not substituted for the exact resolved projection. The release owner retains actual reviewed-private-draft and retained-asset qualification alongside the unresolved P2.
- **Sourceright current CI:** [Cargo audit](https://github.com/edithatogo/sourceright/actions/runs/45177333000/job/137701865119) reports URL 2.5.8 / RUSTSEC-2026-0592; [privacy](https://github.com/edithatogo/sourceright/actions/runs/46254982808/job/141321484847) covers 1481/1486 files; [coverage](https://github.com/edithatogo/sourceright/actions/runs/45422935682/job/138547074130) is 84.41% against 85%. Existing dependency, privacy and testing owners retain these gates.
- **Kairos quality:** Track 13 CI/quality and the core owner retain the interrupted mutation run. Missed mutants logged before runner shutdown are not a completed mutation qualification. Track 20 security and Tracks 15/42 release retain their boundaries; the old Docs Quality transient is no longer the current blocker.
- **CareOps canary:** the toolchain-canary owner retains the nightly Rust failure; the available log establishes exit 1 without a proven cause. R11.1's separate Polars owner and scientific/clinical/calibration owners retain their lanes.
- **FYI image release:** repository/container release owners retain Critical-baseline triage, actual candidate promotion and released-image monitoring. The two historical Critical findings per platform were advisory, not waived.

## Central ledger ownership and qualification boundaries

Only this track's existing `index.md` and new `reconciliation-20261130.md` are in the ledger change. The original index is preserved verbatim with one additive dated link.
The current central AGENTS/Conductor instructions and 31 open PR file lists were inspected. No visible open PR touched this track; that is an observed conflict check, not proof about unpushed work or a perpetual exclusive claim.
[Renovate #231](https://github.com/edithatogo/repository-standards/pull/231) owns changes to the Grype action and policy/rescan workflows. [#222](https://github.com/edithatogo/repository-standards/pull/222) and [#137](https://github.com/edithatogo/repository-standards/pull/137) own global `conductor/index.md`; active automation, security, fuzz and other tracks remain separate.
PR #235 advanced to `6ce8fc47b6a1bd8549cf5bf37c4533be298dde1f` (10 files), and #229 advanced to `2e6468075e89bf678f4a3606acac977ac3369a0c` (21 files). Their full file lists were reread; neither overlaps this track. The final live main readback remained `d034f3b7d1743051af98068cc47fe995bf4c5364`.

The ledger's own review, final candidate identity and policy/hosted qualification belong in its PR description. This dated record does not claim a future self-referential commit or a test result that has not completed.
Documentation validation checks the parsed audit sources, 13 lane identities, seven/six state totals, exact revision/context values, links and verbatim index preservation. No synthetic test fixture or production scanner code is introduced.
The repository's required Python 3.15.2 policy target and final required contexts remain the ledger merge gate; a documentation-only source check is not substituted for that gate.

This reconciliation ran no exploit test, workflow dispatch, manual retry, release, deployment or settings change. The Innovate branch update naturally queued its existing PR workflows; queued automation is not reported as execution success.
No private CareOps repository or patch was accessed or uploaded. Existing private-storage qualification, offline-security separation, scientific acceptance and publication holds remain open with their owners.
The track remains open: merged source code and the bounded draft repair are recorded progress; the six drafts, current failures, late review finding and first-release coverage gaps remain explicit.

## Morning follow-up — 30 November 2026

This additive follow-up supersedes the earlier snapshot's current disposition of the six consumer drafts and ledger #236. The seven merged-lane receipts above remain dated historical observations; this follow-up does not requalify those lanes. Reads were performed on 30 November 2026 (Australia/Brisbane). The prior reconciliation is preserved verbatim.

**Outcome:** no consumer draft has acquired the missing owner evidence needed for a safe Grype-owned change. NLP's fresh retained amd64 evidence still contains ten unsupported child versions. OSF's dependency and provider prerequisites remain unmet. The eligible increment is this existing two-file ledger PR, reconciled against current `repository-standards/main`; no consumer branch is changed or made ready by this update.

### Exact open heads and receiving defaults

| Existing PR | Observed head | Separately read live default | Disposition and next owner |
| --- | --- | --- | --- |
| [Ledger #236](https://github.com/edithatogo/repository-standards/pull/236) | `ad5df166742834744eb940f110a788ae6cf24e14` before this follow-up | `main` `586252ddf7e4b2ed46a3e0bf6f0f7796f5e3105a` | Existing Grype ledger integrator owns only this track's index and reconciliation. New candidate identity, review and qualification are recorded in #236. |
| [Innovate #693](https://github.com/edithatogo/innovate/pull/693) | `be58c66f4f39f9c0f583b636ecc0ec6d3a1e9ec0` | `main` `d324dd1def8c172071d6fcdf17d7280302f34357` | Draft held for current-main integration by the existing coordinator, scientific acceptance and offline-security owners. |
| [NLP-Policy-NZ #369](https://github.com/edithatogo/nlp-policy-nz/pull/369) | `007af18f87f0eb85e6ed30f8343237017d8efd20` | `master` `c7635be4019f938769a345ec446d2352bc3e37f0` | Draft held for producer version declarations; existing arm64 and Linux Fast Lane owners retain their separate failures. |
| [OSF CLI Go #154](https://github.com/edithatogo/osf-cli-go/pull/154) | `4edcd7952c188dc46a4d11c1d87bb0ed1e1d0494` | `master` `61627dbbc358b99292cf1b1d7a291aa316361c3c` | Draft held for toolchain #152 and authentic provider validation through the existing #156 handoff. |
| [Searchright #832](https://github.com/edithatogo/searchright/pull/832) | `056df3e8f3da2a5761e369b10226a462e3a52d6a` | `main` `444c5199c0887c0259fe47c3d2545b5c6b877d6d` | Draft held; #846 owns production admission of the released dependency path. |
| [Healthpoint #112](https://github.com/edithatogo/healthpoint-rs/pull/112) | `b741186ec45525c67f4cd7b656509c240a7c1de9` | `main` `18de17db661cea66904e6a61c2ad6521c3105076` | Draft held for the existing dependency owners, including #117 and #118. |
| [Mars #251](https://github.com/edithatogo/mars/pull/251) | `c3005934566cbc71d5f61c235d08ff2f9c982009` | `main` `d68b54a1c9a5eee40e1b7a724e002d5083ff6d8f` | Draft held; #233/#230 retain dependencies and #235 retains native/scientific and shared lock scope. |

All seven observed PRs were open, draft and unmerged, with zero formal review submissions and zero inline review threads. No visible ownership release or transfer was found. Existing recorded independent automated reviews remain scoped to their reviewed bytes; an empty review list is not approval. None of the six consumer drafts has a receiving-default merge for its Grype changes.

### Ledger #236: old qualification and current-base reconstruction

All eight check records on the old ledger head `ad5df166…` have completed successfully. The three required contexts, bound to GitHub Actions app **15368**, are [policy-gate](https://github.com/edithatogo/repository-standards/actions/runs/46271983973/job/141374718372), [Analyze (actions)](https://github.com/edithatogo/repository-standards/actions/runs/46271980495/job/141374715311) and [Analyze (python)](https://github.com/edithatogo/repository-standards/actions/runs/46271980495/job/141374715246).

The old hosted policy log actually checked out synthetic merge `cf7d6447872f7837bf8412ad78802eeeeb839b7a`, with parents `d034f3b7d1743051af98068cc47fe995bf4c5364` and `ad5df166742834744eb940f110a788ae6cf24e14`, and tree `2b45708208cd67f9d0c1a99adf91312b1e986c1a`. It ran `PYTHONPATH=scripts python -m unittest discover -s tests -p 'test_*.py' -v`: **661 discovered, 623 passed, 38 capability skips**. Those results qualify the old candidate and old base only.

Live main advanced seven commits to `586252ddf7e4b2ed46a3e0bf6f0f7796f5e3105a` (tree `6f779bd45c63b8bd6c5935a4039b448753cd4e52`). The old candidate was one ahead/seven behind. Main did not yet contain this reconciliation or its index link. All 24 visible sibling PR file lists and the seven intervening main commits were checked: none touched this owned track. This observation does not claim exclusive ownership over unseen work.

This reconstruction preserves current main and changes only `conductor/tracks/grype_rollout_20261120/index.md` and `conductor/tracks/grype_rollout_20261120/reconciliation-20261130.md`. The required Python **3.15.2** policy suite, independent review of the exact reconstructed tree, fresh required hosted contexts and actual receiving-main evidence remain separate qualifications. The new head, test counts, skips, review receipt and any eventual receiving commit belong in [#236](https://github.com/edithatogo/repository-standards/pull/236), avoiding a self-referential commit claim in this document.

### NLP #369: fresh execution preserves the ten-version hold

The later automatic [amd64 job 141389239427 / run 46276632929](https://github.com/edithatogo/nlp-policy-nz/actions/runs/46276632929/job/141389239427) ran against PR head `007af18f…` and checked out synthetic merge **`9f8f3dde4ac53f1e24721298057e2df19d9aeffa`**, integrating the separately observed master `c7635be4…`. The build, OCI identity binding, Syft catalogue and SBOM binding completed. Inventory preflight then failed with `inventory contains unresolved package versions`. This follow-up retrieved that existing execution; it did not dispatch or rerun a consumer build or scanner.

Both retained artifact archives were downloaded and their SHA-256 values matched GitHub's artifact metadata:

| Retained artifact | Artifact ID | Archive SHA-256 |
| --- | --- | --- |
| `container-input-runtime-amd64` | `15318027831` | `92edf155aad7597a0b31bc9ceb506dabf5549307429356cffa803419272a7726` |
| `grype-pr-runtime-amd64` | `15317918066` | `be7e655869d338364f056171921276cfde0627350d988cd392acf0e7d2bb7f4e` |

The input `sbom.cdx.json` and error evidence's `input.sbom.json` were byte-identical: SHA-256 **`7c2ba821adc655c4d058a0ad2a4a2795e4a838feebd539c687a0727b7e8f6a8f`**. The catalogue contains **855 non-file components, 4,134 file components and 10 unresolved versions**. Syft was **1.57.2**, input type `oci-dir`, platform `linux/amd64`. The exact OCI binding is:

- Build/manifest digest: `sha256:7f27235ddf1301dfdcd7550dbabd509d98dc85970fc40f652c8871e8b0a72280`.
- Index SHA-256: `ccf29fe1a95b7e4d1f7e84c6da4907dce627f218d0c77cd7c6485481ffd7fe56`.
- Configuration digest: `sha256:e68b71deb97ba7908e4854eb0fe3d4fde42fd3ddbdb1f5acd9cbebd1b8975c75`.

All ten unresolved package paths were joined to their file components and compared with the established [amd64 provenance receipt at the exact PR head](https://github.com/edithatogo/nlp-policy-nz/blob/007af18f87f0eb85e6ed30f8343237017d8efd20/docs/container-inventory-amd64-20261130.md), Git blob `9becc938d2610318d912b8a99e9139b00f457707`. **All ten file hashes match those established identities.** The new SBOM has its own digest and build identity; it is not the earlier SBOM. This comparison does not claim a new independent download or qualification of the producer archives.

| Established identities | Still missing | Next owner/gate |
| --- | --- | --- |
| Eight setuptools PE launchers: `cli`, `cli-32`, `cli-64`, `cli-arm64`, `gui`, `gui-32`, `gui-64`, `gui-arm64` | Independent version declarations for these exact child binaries; the established binaries have no usable version resource | Existing package/provenance owner must supply truthful producer evidence; the parent setuptools version cannot be copied into these records. |
| `github.com/wandb/wandb/core` | A release/version binding for the exact `(devel)` binary and evidence of source cleanliness | Existing producer/provenance owner; embedded source identity alone does not establish a child release version. |
| `gradio-server-app` | A producer declaration of the exact unversioned child package's version | Existing producer/provenance owner; the parent Gradio version is not child-version evidence. |

No new producer declaration or ownership transfer appeared in the retained evidence or visible PR/owner records. No version was inferred, no component excluded and no inventory gate weakened. The policy artifact remains `outcome: error`, `mode: advisory`, `severity_cutoff: critical`, with `source_role: build-source`; advisory mode does not convert inventory failure into qualification.

The current active [ruleset 20678004](https://github.com/edithatogo/nlp-policy-nz/rules/20678004) requires six contexts from app **15368**, with strict freshness. Five pass: `fast (windows-latest, 3.12 smoke)`, `containerized-ci`, `metamorphic and contract checks`, `review` and `staging`. Required `fast (ubuntu-latest, 3.12)` fails in [job 141389238958](https://github.com/edithatogo/nlp-policy-nz/actions/runs/46276632935/job/141389238958). The observed 13 check records comprise ten successes and three failures: Linux Fast Lane, amd64 inventory and arm64. The existing arm64 and Fast Lane owners retain those separate scopes. **Leave #369 draft and held.**

### Innovate #693: completed source checks, preserved scientific owners

All nine classic required contexts now pass on `be58c66f…`: `lint`, `package`, `CodeQL`, `Secret Scan`, `Workflow and policy lint`, `Python quality harness`, `unit-tests-base (3.15.1)`, `Analyze (python)` and `Analyze (rust)`. `CodeQL` is bound to app **57789**; the other contexts use **15368**. Active [ruleset 27532448](https://github.com/edithatogo/innovate/rules/27532448) retains strict freshness and [27522878](https://github.com/edithatogo/innovate/rules/27522878) requires CodeQL results. The complete observed check set has **26 successes, two failures, two skips and two queued jobs**.

The [resolved-dependencies job 141370809313](https://github.com/edithatogo/innovate/actions/runs/46270727363/job/141370809313) actually checked out `67d228bd878948c83ce0f276e8a1091b0d899988`, tree `00cd30beed49b90e10ee68d1617b5e80039905b6`, with parents `850ae266c049d5f22fbad9198bd8ae31b16db124` and `be58c66f4f39f9c0f583b636ecc0ec6d3a1e9ec0`. Its log records Python and Cargo policy passes and successful uploads of Python artifact `15314519365`, Cargo artifact `15315411192` and source artifact `15315610260`. The artifacts were not re-downloaded in this follow-up. These results concern the older main integration, not current main `d324dd1…`, release wheels, platform acceptance or scientific readiness. The PR is now three ahead/21 behind, with merge base `fd7e259bb9a685d620f80907c6815d4837da3e53`.

The existing [#624 ownership/acceptance receipt](https://github.com/edithatogo/innovate/issues/624#issuecomment-6892039719) governs the remaining gates:

- Candidate [Rust coverage job 141370809671](https://github.com/edithatogo/innovate/actions/runs/46270727314/job/141370809671) exits 101 before coverage because `-p innovate-demand` does not name a package. **Current main already has successful Rust coverage** in [job 141379443883](https://github.com/edithatogo/innovate/actions/runs/46273501593/job/141379443883). The existing CI-CURRENT coordinator owns reconciliation; creating a new Grype coverage patch would duplicate work.
- Candidate [scientific-readiness job 141370809123](https://github.com/edithatogo/innovate/actions/runs/46270727274/job/141370809123) exits 1 with **38 incomplete obligations**. [Current-main job 141379444617](https://github.com/edithatogo/innovate/actions/runs/46273501603/job/141379444617) lists the same 38 obligations. Scientific owners through **#624/#556**, including open policy/scientific **#684**, retain acceptance.
- Offline-security jobs [141370808369](https://github.com/edithatogo/innovate/actions/runs/46270727201/job/141370808369) and [141370788733](https://github.com/edithatogo/innovate/actions/runs/46270720922/job/141370788733) remain queued. Existing **#590**, preserved by #624, owns runner, asset and scanner qualification. Queued work is not executed security evidence.

Separate dependency **#716** and Python coverage dependency **#741** retain their scopes. No coverage, scientific, offline or dependency owner was replaced. **Leave #693 draft and held** until the coordinator supplies exact resulting-head/current-main qualification and the preserved acceptance gates are met.

### Other existing drafts: prerequisites still fail

**OSF CLI Go #154.** Required [test](https://github.com/edithatogo/osf-cli-go/actions/runs/44606244946/job/135850581316) and [govulncheck](https://github.com/edithatogo/osf-cli-go/actions/runs/44606244828/job/135850580800) fail; `codecov/patch` is skipped. The remaining required contexts pass: `golangci`, `build`, `Analyze Go`, `CodeQL`, `Scorecard analysis` and `dependency-review`. The [advisory Grype pass](https://github.com/edithatogo/osf-cli-go/actions/runs/44606244924/job/135850585411) does not close these gates.

The [provider manifest](https://github.com/edithatogo/osf-cli-go/blob/4edcd7952c188dc46a4d11c1d87bb0ed1e1d0494/docs/multi-provider-validation.json) is the identical Git blob **`04d2e50126d42981caa0e7edb353932c40d99669`** at #154's head, receiving master and [#156](https://github.com/edithatogo/osf-cli-go/pull/156) head `31dcf5ce73890f44043f09b10eb84303f794c6cb`. It still says `generatedAt: 2026-07-14T18:14:28Z`, with all claim dates `2026-07-15`. The [validator](https://github.com/edithatogo/osf-cli-go/blob/4edcd7952c188dc46a4d11c1d87bb0ed1e1d0494/tools/checkproviderrelease/main.go) permits generation age at most 30 days and claim-validation age at most 90 days. Authentic renewed sandbox transfer, publication and cross-provider copy receipts remain the existing provider/release-validation owner's work; changing dates cannot supply them.

Toolchain [#152](https://github.com/edithatogo/osf-cli-go/pull/152) remains open/unmerged at `8ef7dda44acd483ae06db625167db9aaedfc29c7`, changing only `go.mod` from Go 1.26.5 to 1.26.11. Its own [govulncheck passes](https://github.com/edithatogo/osf-cli-go/actions/runs/44078082626/job/134021202654), but [test fails](https://github.com/edithatogo/osf-cli-go/actions/runs/44078082287/job/134021201063), with no receiving-master admission. StepSecurity [#151](https://github.com/edithatogo/osf-cli-go/pull/151), head `b74c17d55bc7c111a9791dc2bdfdc26307ebcb97`, also retains overlapping `release-security.yml` ownership. **Hold #154; do not duplicate #152 or perform provider operations.**

**Searchright #832.** Required [Rust supply-chain policy](https://github.com/edithatogo/searchright/actions/runs/44608534268/job/135858623518) still fails; the other six required contexts pass: `Static contracts and roadmap evidence`, `Rust (ubuntu-latest)`, `Declared Rust version`, `CodeQL`, `Workflow policy` and `PR scope and merge policy`. [Source Grype passes](https://github.com/edithatogo/searchright/actions/runs/44608534316/job/135858608491).

The [28 November receiving note on #831](https://github.com/edithatogo/searchright/issues/831#issuecomment-7229981989) already records a **released rmcp 3.12.0 path** and directs production work to **#846**; [#846's receiving comment](https://github.com/edithatogo/searchright/pull/846#issuecomment-7229998925) repeats that handoff. No subsequent receiving acknowledgement was visible. #846 remains open/draft at `24c47fa1ccdd8f8fa0e7ad841c7d30a2107b7e3f`. #849 remains at `c8917deb9fd9935bebf246479699d260b971c7a7`; its older metadata/compile feasibility is not released-dependency admission. Current/previous-era MCP conformance, dependency bans, generated inventory and Cargo-vet remain with the production owner. **Hold #832; preserve prior-era assertions and Cargo ownership.**

**Healthpoint #112.** Required [Supply-chain policy](https://github.com/edithatogo/healthpoint-rs/actions/runs/44608555844/job/135876969061) fails while [source Grype passes](https://github.com/edithatogo/healthpoint-rs/actions/runs/44608557060/job/135858686844). The other seven required contexts pass: `Metadata preflight`, the three `Rust workspace` contexts for Ubuntu/macOS/Windows, `MSRV check`, `Gitleaks` and `Synthetic HTTP smoke`. Existing rmcp [#117](https://github.com/edithatogo/healthpoint-rs/pull/117) at `ace219a47ad03783f4459999759ea2a6311ca1b3` and URL [#118](https://github.com/edithatogo/healthpoint-rs/pull/118) at `cd0b3f0f3b911c133b6973b3f371efc84b41f1bd` remain open/unmerged. No accepted dependency correction has reached main. **Hold #112 with the existing dependency owners.**

**Mars #251.** The [security audit](https://github.com/edithatogo/mars/actions/runs/44613983285/job/135877621383) fails. The [advisory candidate job](https://github.com/edithatogo/mars/actions/runs/44613982275/job/135877617327) passes, while the earlier retained runtime finding receipt above still contains Critical findings; no new remediation is inferred. The observed branch summary returned no enforced contexts, which does not waive the failed security gate. Pillow [#233](https://github.com/edithatogo/mars/pull/233) at `1465f259767438aa4c28b72254bee358e7734821` and native/scientific [#235](https://github.com/edithatogo/mars/pull/235) at `bbbc87bd248e2b74add8be320146bf44d37a8c95` remain open/unmerged. **Hold #251; preserve #235's shared `uv.lock`, native and scientific scope and the existing dependency owners.**

### Follow-up scope and next gate

Only the existing ledger's two Markdown paths are advanced. Consumer inventories, manifests, lockfiles, workflows, gates and deployment/release settings are unchanged. This follow-up initiated no consumer build/scan, manual retry or dispatch, contacted no outside maintainer, and accessed or uploaded no private CareOps material. It supplies no exploit test and makes no scientific, publication or deployment acceptance claim.

The next local owner remains the Grype ledger integrator for exact reconstructed-head review, required hosted checks and receiving-main evidence. Each consumer's next owner and missing proof are recorded above. The rollout remains incomplete until those independent gates and the historical merged-lane coverage/review gaps are resolved; refreshing the ledger does not mark a held consumer complete.

Receiving-main integration also has a concrete publication boundary: the [current-main Scorecard workflow](https://github.com/edithatogo/repository-standards/blob/586252ddf7e4b2ed46a3e0bf6f0f7796f5e3105a/.github/workflows/scorecard.yml) runs on every push to `main`, with `publish_results: true`. A push to this existing documentation branch does not match that trigger. The current instruction prohibits publication, so this session can update and qualify #236's branch but leaves main integration held. The user retains the publication-scope decision; the existing workflow owner retains any separately authorized workflow work. No workflow change, skip directive, manual dispatch or bypass is introduced to obtain a merge.
