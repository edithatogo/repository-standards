# Code-scanning remediation — 16 December 2026

## Current native checkpoint — 16 December 2026

The continuation refreshed main at
`d4a88d80f40ceb3c9221afc9eb3dbe0e6cf6f430` and found no open receiving PR.
Authenticated code-scanning readback shows **one open alert and 46 closed** on
`main`. The following outcomes supersede the earlier badge observations below;
the remaining sections retain their original implementation and execution history.

| Finding | Current observed state | Receiving evidence |
| --- | --- | --- |
| [#9 — CII-Best-Practices](https://github.com/edithatogo/repository-standards/security/code-scanning/9) | **Fixed** on main; saved public Passing badge at 100% | [PR #524](https://github.com/edithatogo/repository-standards/pull/524), received at `2e326c7de60f722a9e54fc0c8c009f0968097355`; [#30](https://github.com/edithatogo/repository-standards/issues/30) closed completed |
| [#1 — Branch-Protection](https://github.com/edithatogo/repository-standards/security/code-scanning/1) | **Open**, score 4; reviewed under the existing single-maintainer policy | Native alert readback and the measured Scorecard result below; no new exception or dismissal |

The [public assessment](https://www.bestpractices.dev/en/projects/18037/passing)
was already saved when completion was checked. All 67 selected statuses and 66
readable justifications matched the
[reviewed application](tracks/frontier_07_observability_certification_20261113/evidence/best-practices-application-follow-up-20261216.json).
Its 58 Met, three N/A and six explained Unmet answers support all 43 mandatory
criteria; optional suggestions and the explained Git interoperability SHOULD
exception remain Unmet. No duplicate submission or unsupported attestation was
used. The password-storage justification textarea was excluded from this readback
because the browser classified its field name as credential-like; its N/A status
matched and its historical public rationale was unchanged.

[Scorecard run 49794322450](https://github.com/edithatogo/repository-standards/actions/runs/49794322450)
measured `a8c56dd414973c75560bc281a143821990b881c0` at 22:16:54 AEST on
16 December using v5.7.0, scanner commit
`d7552fb3cdc05e9f6426177d3328887304fce554`. CII-Best-Practices is score 5,
Passing. The [verified SARIF artifact](https://github.com/edithatogo/repository-standards/actions/runs/49794322450/artifacts/16997392389)
contains the rule definition and zero findings for it; GitHub completed processing.
The native alert first became Fixed at `47ec5a59817c273b610f44dbd61776cf53350ad4`.
That is the scan-observation commit, while #524 received the implementation.

### Remaining branch-protection finding

The four warnings concern required approving reviewers, last-push approval,
CODEOWNERS approval and stale-review dismissal. The measured scan also confirms
force pushes and deletion disabled, administrator enforcement, required PRs,
up-to-date branches and a required status check. These are observations at the
named scan, not a replacement for current native merge checks.

[AGENTS.md](../AGENTS.md) and the
[Scorecard standard](../docs/openssf-scorecard-standard.md) preserve zero
mandatory human approvals and no CODEOWNERS or second-maintainer dependency.
In the [pinned scoring implementation](https://github.com/ossf/scorecard/blob/d7552fb3cdc05e9f6426177d3328887304fce554/checks/evaluation/branch_protection.go),
required reviewers and last-push approval are in tier 2. Scoring stops at that
incomplete tier; stale dismissal is in tier 5. Enabling stale dismissal alone
therefore leaves the score at 4 and does not resolve the finding.

This assessment preserves the accurate open finding and existing protections.
The earlier Code-Review/Contributors exceptions do not extend to #1. There is no
new risk acceptance, invented expiry, score-threshold change or SARIF suppression.
Retain ordinary Scorecard surveillance and reassess when the operating model,
protection settings or scoring logic changes. [Parent #54](https://github.com/edithatogo/repository-standards/issues/54)
records the central update and remains open for its separate estate work.

### Separate transaction qualification

The [#24 transaction prerequisite](https://github.com/edithatogo/repository-standards/issues/24)
remains held at `repeat_apply_rejected`. The
[response-status increment](tracks/frontier_03_managed_remediation_20261113/remote-transaction-canary-20261203.md#response-bound-http-status--16-december-2026)
retains actual transport evidence separately from semantic error status. It does
not turn a generic provider refusal into proven expected-OID rejection or grant
runtime writer authority. That qualification does not reopen the resolved badge.

## Historical remediation checkpoints

This package continues the [earlier remediation record](code-scanning-remediation-20261129.md)
for the owner's request to address each open alert in
[repository-standards code scanning](https://github.com/edithatogo/repository-standards/security/code-scanning).
The authenticated initial inventory contained four open main-branch alerts at
`7a7eb98f4990025a811124fead870a51d6d165db`. No open PR owned the affected paths.

## Ownership and acceptance

The integration branch is `security/code-scanning-20261216`. One integrator owns
the workflow pin, managed manifest/template, regression expectation, hosted
compatibility-test invocation and this ledger. The dependency writer owns the
two Renovate tooling manifest/lock files, its new compatibility test and the
active assurance-reference reconciliation. The badge writer
owns the delivered-interface index and the dated frontier-07 application/report.
An independent reviewer is read-only. These increments share one receiving PR.

Acceptance requires source-bound independent review, the documented full policy
command, applicable native compatibility tests, current-head hosted checks,
protected reception and live scanner/application readback. Preserve each real
failure or unsupported capability. Source changes alone do not close alerts.

This package does not change repository protection, introduce mandatory human
approval, activate F01/F03 or an offline runner, or suppress scanner categories.
Unresolved upstream vulnerabilities and unsupported attestations remain visible.

## 1. Alert 76 — vulnerable dependencies

The observations below describe received PR #512. The subsequent
[individual Dependabot remediation](../security/dependabot-remediation-20261216.md)
owns the complete dependency follow-through and its current receiving gates;
the earlier measurements below remain historical evidence for this package.

Scorecard reports 28 distinct advisory identities. The authenticated Dependabot
inventory has 50 open findings, all in `tooling/npm-cli/package-lock.json` and
`tooling/renovate-validation/package-lock.json`. The already-received
[PR 508](https://github.com/edithatogo/repository-standards/pull/508) repaired the
KaTeX/CSS-parser paths; these do not need repeating.

Current parent releases remain npm 12.2.3 and Renovate 45.38.0. Qualify compatible
dependency-path repairs against their real callers. Native npm override metadata
does not establish that npm's bundled dependencies changed. The tar 8 migration
must respect removed APIs used by current callers. Keep any surviving findings
open and identify the exact upstream dependency path.

The compatible repair scopes `glob@14.0.8` to Renovate's `cacache` and
`rimraf@5.0.10`, reusing the already-qualified patched glob/minimatch packages.
Native lock generation removes 25 obsolete entries without changing any retained
package identity or integrity. Four regression cases fail against the old
dependency tree; all six security/compatibility tests pass after repair. The
existing four native manager tests, strict Renovate validation, fresh npm install
and dependency-tree checks also pass on Node 24.24.0/npm 11.21.3. The tests are
part of the existing hosted Conductor qualification job.

The [native dependency receipt](evidence/dependency-remediation-20261216.json)
records Renovate's named audit findings changing from seven to six, vulnerable
glob locations from three to one, and vulnerable minimatch locations from two
to zero. These counts are npm audit results, not GitHub alert-closure counts.

Three remaining paths require compatible parent upgrades:

- npm 12.2.3 still ships its vulnerable bundled copies. Even fresh native lock
  generation retained them when overrides were requested; ineffective overrides
  were not promoted. Its 13 named audit findings remain.
- Renovate's Yarn core 4.9.3 still requires tar 7; current pacote also requires
  tar 7. Both extracted a safe local archive with their original dependency, but
  substituting tar 8.1.5 failed through removed Node-stream interfaces.
- `bunyan@1.8.15 -> mv@2.1.1 -> rimraf@2.4.5 -> glob@6.0.4` retains a callback
  interface incompatible with the modern glob override. The override explicitly
  excludes that legacy rimraf version.

Status: compatible source repairs and native qualification complete. Alert 76
remains open for these upstream paths; no advisory is dismissed or suppressed.

## 2. Alert 2 — SAST coverage

The alert reports 27 of 30 commits checked. The [source-bound audit packet](evidence/code-scanning-20261216.json)
records a complete audit of the latest 30 main commits. It found recognized
completed security suites for all 30 corresponding
merged PR heads, before merge: 29 `success`, one permitted `neutral`. All 30
required Actions and Python analyses succeeded before merge. Three security
suites appear outside the first 30 entries in the observed provider response:

| PR | Security suite | Position | CodeQL execution |
| --- | --- | --- | --- |
| [501](https://github.com/edithatogo/repository-standards/pull/501) | 134234126348 | 33/33 | [49656400022](https://github.com/edithatogo/repository-standards/actions/runs/49656400022) |
| [494](https://github.com/edithatogo/repository-standards/pull/494) | 134230633919 | 31/31 | [49655115276](https://github.com/edithatogo/repository-standards/actions/runs/49655115276) |
| [496](https://github.com/edithatogo/repository-standards/pull/496) | 133940709659 | 31/31 | [49549348722](https://github.com/edithatogo/repository-standards/actions/runs/49549348722) |

Pinned Scorecard 5.7.0 requests only 30 check suites per PR head in
[its provider query](https://github.com/ossf/scorecard/blob/d7552fb3cdc05e9f6426177d3328887304fce554/clients/githubrepo/checkruns.go),
using the [30-suite limit](https://github.com/ossf/scorecard/blob/d7552fb3cdc05e9f6426177d3328887304fce554/clients/githubrepo/graphql.go).
The three out-of-window successes exactly explain the reported 27/30. The
original GraphQL response was not retained: the ordering explanation is an
inference from REST observations and upstream code, while the successful
premerge security execution is directly observed.

The separately optional Rust check on PR 446 completed 42 seconds after merge;
the suite was already `neutral` and required language checks had succeeded.
Do not turn the narrower SAST conclusion into an all-language premerge claim.

Status: evidence supports an alert-specific false-positive disposition.
Preserve CodeQL, Scorecard and required checks. Reopen if actual security
execution is absent, failed, incomplete or later than the applicable merge.

## 3. Alert 9 — OpenSSF Best Practices

The live project [18037](https://www.bestpractices.dev/en/projects/18037) remained
empty: 0%, unknown project name, and no saved criterion answers. Its last-update
time equalled its creation on 12 December. The editor's automatic suggestions
were not the reviewed application and were not a saved outcome.

The [reconciled application](tracks/frontier_07_observability_certification_20261113/best-practices-20261216.md)
preserves all 67 criteria and the historical application. Five answers now have
supported evidence: the observed static-analysis execution, capability and
frequency, cryptographic random generators, and the absence of an external-user
password store in the documented project-owned product. The new proposal has
45 Met, one N/A, 18 unknown and three considered SUGGESTED Unmet answers. Twelve
mandatory criteria still require the documented evidence; optional Unmet answers
are not themselves passing blockers.

The review corrects the historical interpretation of FLOSS analysis tools and
separates the actual dynamic-finding repair criterion from unrelated local
qualification requirements. It also documents current Rust, issue-lifecycle and
starter interfaces. Owner attestations retain their original dates.

Status: corrected source application prepared. Save the reviewed answers and
verify persistence when the authenticated browser is available. Alert 9 stays
open until a passing badge is actually supported and received; no unsupported
answer or dismissal is proposed.

## 4. Alert 104 — action commit provenance

The old pin `61bb1a8d74bf58400111444bc1eb70162d83ee24` is an unreceived side-branch
commit. Its received squash equivalent from [PR 437](https://github.com/edithatogo/repository-standards/pull/437)
is `c8ca38b069c7388303863fdc2d80080303dca2f9`, an ancestor of current main.

The full scanner closure is byte-identical between those commits: the composite
action, all privacy files and the five scanner/build/install scripts (19 files).
The privacy directory tree is `38ee60b053a25bdeac48b8c1f1a854d107a3092e`; the action
directory tree is `4f4e3386901dcffbe121272a2ff04cd99a49962e` at both revisions.
This corrects provenance without altering scanner behavior or finding dispositions.

Update the central workflow, managed workflow template, manifest upstream pin,
active assurance reference and existing coherence test together. Preserve the
historical executed qualification and link current source-equivalence evidence
separately. The selected received scanner had successful
[privacy tests](https://github.com/edithatogo/repository-standards/actions/runs/49056040312)
and [privacy scanning](https://github.com/edithatogo/repository-standards/actions/runs/49056040420).
Those historical results support the unchanged scanner bytes; current candidate
and receiving checks remain required.

Status: coordinated pin and assurance-reference updates implemented; all seven
focused privacy runtime tests passed on Python 3.15.2. Hosted and receiving
verification remain pending until the actual candidate is published and checked.

## Validation and reception

The documented full policy command ran on Python 3.15.2 with the hash-verified
tooling dependencies: **2,754 tests in 473.641 seconds, 68 skips, seven failures
and one error**. Its preserved log has SHA-256
`0ac1571e18d8ab0978d8ff51cc0307a24cdc8f3f5bfe5b63d4a6acebee61bebc`.

- One failure identified the active assurance registry's old scanner pin. The
  source correction reconciles that reference with the managed manifest and
  preserves the historical executed receipt. All eight registry-integrity tests
  then passed; independent review accepted both updated metadata and the new
  explicitly scoped qualification link.
- Four failures came from the portable interpreter's standard-library location
  when the existing fixtures invoked it through another symlink. All three
  trusted-wrapper tests pass with the actual qualified runtime root supplied;
  all 12 receipt-environment tests pass when run directly with that same
  Python 3.15.2 installation. No test or runtime implementation was weakened.
- Three socket tests cannot bind Unix sockets in this executor and still report
  `Operation not permitted`. They remain visible; the fresh hosted full policy
  gate must pass before reception.

The independent read-only review accepted the dependency changes, compatibility
tests, action pin equivalence and all 67 badge answers. Its one badge wording
finding was repaired and rechecked: the Docker lifecycle name and deterministic
SBOM serial are now explicitly distinguished from security-relevant random
nonces. The application retains 36 verified source identities and the exact five
supported answer changes.

Record the actual final candidate, current hosted checks, protected reception,
scanner readback and any saved application receipt in the receiving PR. This
source record intentionally does not claim later external actions. No historical
green run qualifies changed source, and no alert is closed merely by this ledger.
