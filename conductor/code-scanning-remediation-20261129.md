# Code-scanning remediation — 29 November 2026

Current follow-through is recorded in the [16 December ledger](code-scanning-remediation-20261216.md).
The dated observations below remain historical evidence.

Scope: the owner's request to address the open alerts in
[repository-standards code scanning](https://github.com/edithatogo/repository-standards/security/code-scanning),
one by one. The initial authenticated view showed 18 open alerts on main.
The inspected source was 041a5063c6f2f6c69a7ab0ad850a33c9ef2929e6.

[PR #233](https://github.com/edithatogo/repository-standards/pull/233) owns this
bounded workflow remediation. Separate commits retain each credential finding
and each workflow's command boundary. It does not own the offline-security,
model-runtime, F01 activation, F03 writer or existing fuzz-rollout documentation
lanes.

## Alert ledger

All source changes below remain candidates until fresh hosted checks,
independent review, protected integration and the receiving scanner result.
A commit or a green job alone is not a claim that GitHub closed an alert.

| Alert | Finding | Candidate or disposition |
|---|---|---|
| #20 | Owner-wide App repository scope | Remove token minting from the plan-only audit; use the existing explicit F01 audit credential |
| #21 | Inherited installation permissions | Same shared enforcement boundary as #20; no App private key consumed in this workflow |
| #11 | Data checkout credentials | persist-credentials: false; commit bc6af463be9c133c384d02fe6fd93fd2296987cc |
| #14 | Documentation checkout credentials | persist-credentials: false; commit f42409609225df693c5fbfc57f729c3333fc8ed0 |
| #22 | Node checkout credentials | persist-credentials: false; commit a80c057cf57a470f140e447a0952f1e9718827af |
| #24 | Python checkout credentials | persist-credentials: false; commit 7f27ab1f8f054d7470c319351572d15be60a1e49 |
| #27 | Rust checkout credentials | persist-credentials: false; commit cfa923c9663ecb1ff16b9c1995c8434600606e55 |
| #29 | Rust action commit provenance | Pin the independently resolved upstream stable commit 39008827e6b4319a349e9a42dfc90579dd25f1ca |
| #30 | Rust pin/comment mismatch | The verified commit and stable comment now agree; same pin increment as #29 |
| #25 | Python installation expression | Explicit trusted Bash input in a contents-read job; separate OIDC report uploader |
| #26 | Python test expression | Same execution boundary; shell quoting and compound commands retained |
| #12 | Data installation expression | Explicit trusted Bash input in a contents-read job; separate OIDC report uploader |
| #13 | Data test expression | Same execution boundary; shell quoting and compound commands retained |
| #23 | Node test expression | Explicit trusted Bash input in a contents-read job; separate OIDC report uploader |
| #58 | Inventory workflow_run trigger | Dismissed as Mitigated in GitHub after independent source review; existing compensating controls and reopening condition recorded |
| #4 | Scorecard Fuzzing | Actual repository-local coverage-guided campaign being qualified in a separate bounded increment |
| #7 | Scorecard Code-Review | Open diagnostic under the explicit solo-maintainer policy; no fabricated or self-submitted human approval |
| #9 | Scorecard CII-Best-Practices | Open: actual programme registration and evidence-backed questionnaire remain outstanding |

The initial App-token fix is
[0fa3568f61563e810d6d5acd7becaa7203135cd5](https://github.com/edithatogo/repository-standards/commit/0fa3568f61563e810d6d5acd7becaa7203135cd5).
The repaired action pin is
[2fd47317f9fdb99a4da229514a24c7bf60ecceba](https://github.com/edithatogo/repository-standards/commit/2fd47317f9fdb99a4da229514a24c7bf60ecceba).
Command-boundary increments are Python
[8b048b30c974f03378f0f0e684a873efc544667c](https://github.com/edithatogo/repository-standards/commit/8b048b30c974f03378f0f0e684a873efc544667c),
data
[0dff13e2522179e183a39d09ac57bc74b748c3e6](https://github.com/edithatogo/repository-standards/commit/0dff13e2522179e183a39d09ac57bc74b748c3e6),
and Node
[a7b78c091cdd3e14f564555f2cbda868c66233dc](https://github.com/edithatogo/repository-standards/commit/a7b78c091cdd3e14f564555f2cbda868c66233dc).

## Trust and compatibility decisions

The [reusable CI contract](../docs/reusable-ci-security.md) is authoritative for
the repaired command inputs. They remain trusted caller-authored shell code,
not sanitised untrusted strings. Existing literal consumers use compound Bash,
cd, and quoted globs; a whitespace-splitting change would break those callers.
The read-only execution job and separate fresh coverage uploader enforce the
authority boundary. OIDC is not available to caller installation or tests.

The audit workflow follows the existing F01 explicit-read-credential pattern.
It no longer mints a broadly scoped token. Provisioning, actual credential
scope and live estate coverage remain F01 operational gates. An absent credential
fails through the existing auditor; no default-token fallback was added.
Apply mode still fails before any credential use, and only the aggregate
remediation summary is uploaded.

## Alert #58: mitigated disposition

The existing inventory consumer executes trusted default-branch verifier code,
not the producer's head revision or a pull-request checkout. Its effective
permissions are only contents/read, actions/read and attestations/read. It
references no secret, App private key or OIDC capability.

The selected producer must independently match the repository, reviewed workflow,
allowed main-branch event, completed successful run, source blob pins and exact
run attempt. Archive size, member layout, digest, schema and payload identities
are checked before native signature verification. The signature is bound to
the expected workflow, source revision, issuer, hosted runner, subject and exact
run/attempt. Mutable metadata is reread before local insertion. Downloaded
content is parsed as data and never executed.

A workflow_call inside the producer would conflict with the requirement that
the entire producer run has completed. The generic trigger finding does not
demonstrate a surviving exploit through this already enforced boundary.
Independent read-only review found no such path. Preserve the boundary tests;
reopen the disposition if checkout source, permissions, artifact handling or
identity verification changes. GitHub now records this alert as Dismissed / Mitigated, with the reviewed source
revisions, compensating controls and a condition to reopen if the boundaries
change. The live alert page was reread to verify the saved decision. No workflow
source or blanket scanner suppression was changed.

## Verification receipts and limits

The local runtime was Python 3.15.2. Policy dependencies were installed from the
repository's hash-verified locks, including the pure-Python PyYAML build.

1. The two new App-credential regressions failed on the original source:
   installation-wide minting was still present and the audit used the generated
   App token rather than the explicit credential.
2. After that increment, 12 focused tests passed:
   test_workflow_alert_boundaries, test_plan_managed_remediation and
   test_auditor_token_environment.
3. zizmor 1.33.1 offline scanning reproduced all five checkout-persistence
   findings. Each was removed in its own source increment and rescanned;
   no artipacked finding remained in the affected workflow.
4. Upstream GitHub metadata independently resolved rust-toolchain stable to
   39008827e6b4319a349e9a42dfc90579dd25f1ca and returned its action definition.
   Offline scanning cannot establish upstream commit membership.
5. The eight new reusable-CI test methods were written before the command
   implementation. The separate RED checkpoint e3b78af6354688f926f7c87d49f418d353a59e9a
   queued in Actions but was cancelled by the next head before running; it is
   not an observed failing test run. The earlier scanner run reproduced the
   five expression findings. Fresh hosted execution is still required for the
   new behavioural and authority tests.
6. A supplementary independent inventory review ran 37 tests on Python 3.12.14:
   35 passed; two receipt-binding cases errored because fastjsonschema was absent
   in that interpreter. All seven workflow-boundary and 14 signed-ingestion tests
   passed. This is not qualified Python 3.15.2 or native signature evidence.
7. The local filesystem filled and then its execution environment became
   unavailable. The remaining source was reconstructed through GitHub's Git-data
   API. Historical local results do not qualify these different source bytes.
   Full policy, privacy and CodeQL checks, current scanner processing and
   independent source review must be recorded on the final candidate.

Required documented command:

~~~sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
~~~

The observed main branch requires policy-gate, Analyze (actions) and
Analyze (python), all from GitHub Actions app 15368. Do not bypass them.
Record source SHA, current base, tested integration revision, actual job URLs,
test totals, skips and scanner state in the PR before receiving it.

## Scorecard dispositions

[Upstream Scorecard](https://github.com/ossf/scorecard/blob/main/docs/checks.md)
defines Code-Review as human review and explicitly excludes AI/bot reviews.
The repository's automated independent review is valuable but does not satisfy
that definition. Preserve the [solo-maintainer policy](../AGENTS.md); no extra
maintainer, mandatory human review, retrospective approval or score manipulation
is introduced for #7.

Best-Practices uses the external programme's repository record and questionnaire.
The existing [assurance policy](../docs/assurance-scorecards.md) requires supported
claims before displaying a badge. Source files alone cannot attest maintainer
knowledge, reporting response history or programme enrolment. #9 remains
explicitly outstanding.

For #4, a source configuration alone is insufficient. Require a packaged
known-valid seed, negative oracle controls, actual coverage-guided execution,
retained tool/runtime identities, protected integration and a receiving scan.

## Independent review and source limits

An independent reviewer examined all nine executable/test changes through
[a7b78c091cdd3e14f564555f2cbda868c66233dc](https://github.com/edithatogo/repository-standards/commit/a7b78c091cdd3e14f564555f2cbda868c66233dc)
and the relevant upstream artifact/Codecov implementations. No introduced
reportable security or compatibility issue was found in that scope. Subsequent
changes add this documentation and incorporate main's packaging26.4 hash lock;
the reviewed workflow and test blobs remain identical. This source review is
not executed acceptance or a GitHub human approval.

Two existing limits remain explicit: Rust's Cargo job still inherits OIDC
permission, outside the three repaired command-input workflows; and the pinned
Codecov wrapper downloads its CLI using its pre-existing latest-version setting.
No estate-wide or completely immutable toolchain claim is made. The separate
Rust authority boundary is a recorded follow-up, not a regression introduced here.

## Coordination and remaining gates

Preserve overlapping Renovate #231 action updates when incorporating current
main. The older command-input PRs #82/#98/#100/#86 require reconciliation with
this explicit contract; this lane does not change or close their branches.
Keep the held offline-security and model/runtime candidates under their owners.

No consumer workflow pin, live credential, repository protection, existing
privacy gate, F03 apply permission, model promotion or estate rollout is
activated by these changes.
