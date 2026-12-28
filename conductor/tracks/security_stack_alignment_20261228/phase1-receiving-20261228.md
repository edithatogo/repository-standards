# Phase 1 integration and receiving — 28 December 2026

## Current boundary

Continue the existing security-stack package under the owner's instruction to
proceed. The source and local-qualification history remains in
[the implementation record](phase1-implementation.md); this record adds current
integration and provider observations. The producer is received through
[PR #734](https://github.com/edithatogo/repository-standards/pull/734) at
`367159d31d912fcb034ee1bd8387b00f7dee035a`. The actual consumer and managed/starter
delivery have their own qualification and receiving boundaries below.

Repository identity is `edithatogo/repository-standards`, numeric ID **1318044577**,
public, active and non-fork, default branch `main`. The published candidate was
`bc2b299a3b3d41026397b3043e5b8a2fa159872b` on
`codex/security-stack-conductor-20261228`. Main advanced to
`7cdbc4c4f70373f30a456c1395487bf3a6c62e47` through received
[PR #730](https://github.com/edithatogo/repository-standards/pull/730) and
[PR #731](https://github.com/edithatogo/repository-standards/pull/731).

Native merge commit `fd1ce7479f2fd9e751cbf45ef2493e36c7b96ad7` integrates both
parents. Only `conductor/index.md` conflicted; both independent track links were
retained. The received maintenance changes supply root hook pins, Ruff scope,
managed zizmor delivery and the legacy reusable OpenGrep path. No existing
privacy or legacy scanner gate was repinned or replaced. Concurrent #732 and
#733 have no Phase 1 changed-file overlap in the observed snapshots.

## Required CodeQL checks are already produced

The [dynamic CodeQL workflow](https://api.github.com/repos/edithatogo/repository-standards/actions/workflows/324808694),
ID **324808694**, path `dynamic/github-code-scanning/codeql`, is **active**.
Authenticated Advanced Security settings show **Default setup**. The advanced
workflow, ID **456482806**, path `.github/workflows/codeql.yml`, is
`disabled_manually` and remains so to avoid duplicate analysis.

[Ruleset 29688322](https://github.com/edithatogo/repository-standards/rules/29688322)
retains `policy-gate`, `Analyze (actions)` and `Analyze (python)`, all with
integration ID **15368**. All three passed on received #730 head
`0e6095dd1c2686a9bdb0fb7dc3bf15b6cc69c1c2`:

- [policy-gate](https://github.com/edithatogo/repository-standards/actions/runs/52286349063/job/161698685524)
- [Analyze (actions)](https://github.com/edithatogo/repository-standards/actions/runs/52286342949/job/161698672207)
- [Analyze (python)](https://github.com/edithatogo/repository-standards/actions/runs/52286342949/job/161698672222)

These historical runs establish the provider and context identity. The Phase 1
candidate subsequently passed its own required contexts as recorded below.
No required check, permission, ruleset or provider setting was altered.

## Automatic-review cost observation

Authenticated read-only inspection of
[Copilot code review settings](https://github.com/edithatogo/repository-standards/settings/copilot/code_review)
and [Advanced Security settings](https://github.com/edithatogo/repository-standards/settings/security_analysis)
found:

| Setting | Observed state |
| --- | --- |
| Automatic Copilot code review | No rulesets |
| Review secret-protection AI scan | Off |
| Review license-compliance AI scan | Off |
| Review dependency-vulnerability AI scan | Off |
| AI Scan for repositories | Off |
| AI Scan for pull requests | Off |
| Scan for AI applications | Off |
| Copilot Autofix | Off |
| Agentic autofix | Off |
| Allow Copilot to approve pull requests | Off |

The complete repository ruleset collection also contains no automatic Copilot
review rule. Observed check apps on #730 are GitHub Actions and GitHub Advanced
Security. Public Actions eligibility alone was not used as a cost assertion.
The new scanner workflows use only local executables and do not call a model
or a paid review provider. No settings were changed and no review was requested.
This is a dated configuration observation, not a promise about future settings
or manually requested services.

## Validation and receiving order

The integrated source passes pinned Ruff and actionlint checks and the locked
Conductor context check. The Conductor view audit reports 26 tracks, zero
malformed metadata and zero registry drift. The
[integrated local receipt](phase1-receiving-local-qualification-20261228.json)
binds merge commit `fd1ce7479f2fd9e751cbf45ef2493e36c7b96ad7` and tree
`56568cb5d2c1f3b01858895be4d0f824a930109c`:

- The canonical gate ran **4,331 tests**: 4,203 passed, 125 skipped, two failed
  and one errored. All static checks and 338 of 339 test modules passed. The
  test wall time was 76.01 seconds. The sole failing module is the unchanged
  six-test local-socket contract; the full local gate is **not passed**.
- Workflow evaluation scanned **133/133** files with each engine: 17 advisory
  zizmor findings and zero ast-grep policy findings. Python scanned **654/654**
  files with 161 advisory findings. No files were skipped.
- Both profiles ran twice with only the loopback interface and no IPv4 routes.
  Normalized JSON and SARIF were byte-identical, and private temporary state
  was removed after each invocation. Warm workflow time was 0.793–0.929 seconds;
  Python was 15.599–16.039 seconds. The largest single-child RSS was 287,816 KiB;
  sampled Python temporary allocation was 257,187,840 bytes. These retain the
  original resource-measurement limitations and are not cold acquisition or
  aggregate runner memory measurements.

The local AF_UNIX restriction is independently confirmed before repository
imports: unbound native socket creation fails with `EPERM`; anonymous socket
pairs work. This does not justify modifying the six socket contract tests.
The existing hosted policy-gate job uses the qualified Python 3.15.1 runtime
and must execute those unchanged tests before acceptance.

The producer subsequently passed those unchanged socket tests on GitHub Actions.
Its receiving revision and one actual consumer are now verified; managed/starter
reception remains the next boundary. Generated starter
qualification establishes component behavior only. Keep
`SECURITY_STATIC_SARIF` unset until alert categories and rule ownership are
qualified; retained sanitized artifacts and the local policy gate remain the
initial receiving route.

## Hosted producer qualification and reception

The reviewed remote head was
`84ac058b6ca8a66063b42d060e9d023717441bb4`, tree
`85e4df80d287f48803f9e4473d40dd99ad203316`. GitHub tested PR merge commit
`f64d3d25372c306ababfcaddf382f91579e5cae1` with the same tree. Required checks
passed before ordinary squash reception at 22:19:53 Australia/Brisbane on
28 December 2026. The received tree is
`3aeb99121dff61cb3f1ce66e938109aac4153a22`; all 31 reviewed changed files are
byte-identical. The intervening #732 and #733 changed none of those paths.

| Evidence | Observed result |
| --- | --- |
| [Required policy gate](https://github.com/edithatogo/repository-standards/actions/runs/52290936972/job/161714071540) | 4,331 tests: 4,206 passed, 125 skipped, zero failures/errors; all 339 modules and all six socket-contract cases passed |
| [Required CodeQL checks](https://github.com/edithatogo/repository-standards/actions/runs/52290929566) | Default setup's Actions and Python checks passed; JavaScript/TypeScript and Rust also passed |
| [Workflow profile](https://github.com/edithatogo/repository-standards/actions/runs/52290937041) | 133/133 targets per engine; 17 advisory zizmor findings, zero ast-grep findings, zero skips; 17-second job |
| [Python profile](https://github.com/edithatogo/repository-standards/actions/runs/52290937078) | 654/654 targets; 161 advisory findings, zero skips; 33-second job |
| Downloaded normalized reports | Exact archive digests, tested source and producer identity verified; shared validate/gate passed; one combined SARIF with three tool runs and 178 results |

The [hosted receipt](phase1-hosted-qualification-20261228.json) binds artifact
IDs/digests, tool identities, source inventories, metrics and reception. The
same production CLI validated the downloaded reports. Fresh connected tool
preparation took approximately 1.20 seconds for workflow tools and 0.97 seconds
for Python; fresh Python runtime setup took about seven seconds in each job.
These hosted runs do not claim kernel-denied networking. The separate local
repeat receipts provide that evidence.

The PR's final check inventory was 32 successes, ten skips and one cancellation.
The non-required `policy-coverage` job was cancelled without a runner or steps
after reception; its cause is not established. The required policy job and
coverage-artifact production passed, but this run does not verify external
coverage publication. The maintenance prechecks also passed and explicitly
skipped model startup. No failed or cancelled observation is rewritten as a pass.

On received main, the workflow and Python profiles passed again with the exact
received commit in their reports: 133/133 workflow and 658/658 Python targets,
zero skips, and the same advisory finding totals. The extra four Python targets
belong to the received combined tree. The
[existing privacy job](https://github.com/edithatogo/repository-standards/actions/runs/52293610603/job/161722941189)
passed with zero
Gitleaks findings and 31/31 Presidio targets, zero blocking and three advisory
findings. Optional static SARIF publisher jobs remained skipped.

The [received-main policy gate](https://github.com/edithatogo/repository-standards/actions/runs/52293610510/job/161722937959)
then ran **4,364 tests: 4,239 passed, 125 skipped, zero failures/errors**. All
341 modules and the six unchanged socket-contract cases passed. Its downloaded
policy artifact matches the recorded digest; the independently downloaded
coverage validator binds `367159d31d912fcb034ee1bd8387b00f7dee035a` and confirms
the tested commit tree. Main's policy-coverage job, default CodeQL, both static
profiles, privacy controls and native starter catalogue also passed. The final
main check inventory contained 36 successes and 16 skips. A separate historical
merge-reconciliation workflow cancellation is retained in the receipt; its
successor check passed. These main results do not erase the PR's ancillary
cancellation or the local socket failures.

## Actual consumer qualification and reception

[Community PR #21](https://github.com/edithatogo/.github/pull/21) adds only
`.github/workflows/zizmor.yml` and `.github/workflows/security-python.yml` to
`edithatogo/.github`, numeric repository ID **1292286862**. Both use received
producer `367159d31d912fcb034ee1bd8387b00f7dee035a`, `ubuntu-24.04`, a ten-minute
job timeout, `contents: read`, nonpersistent checkout credentials and
`public-paths: 'false'`. They retain sanitized artifacts for seven days and
enforce the composite's exit result. No new secret, OIDC permission, model call
or SARIF publisher is introduced. Existing privacy and legacy controls remain.

The qualified head was `c357521e6c7326242ac960cb3f202bbbebb3585a`; Actions checked
out merge commit `33acddf85e57976148402368df42debca4317f9f`. Both have reviewed
tree `4030b6a487c768c9eb691c26073152065998e215`. All five checks passed:

- [Workflow security](https://github.com/edithatogo/.github/actions/runs/52294290773/job/161725192117):
  7/7 targets per engine, two advisory zizmor occurrences aggregated into one
  record, zero ast-grep policy findings, zero skips; 23-second job.
- [Python security](https://github.com/edithatogo/.github/actions/runs/52294290772/job/161725192587):
  1/1 target, one advisory occurrence, zero skips; 22-second job.
- [Privacy and secrets](https://github.com/edithatogo/.github/actions/runs/52294290641/job/161725191669)
  and [CodeQL Actions](https://github.com/edithatogo/.github/actions/runs/52294285360/job/161725181115),
  including the separate successful CodeQL result check.

Both downloaded report archives match their metadata sizes and digests, bind
the tested merge commit and expected producer configuration, and pass the
common report validator and policy gate. JSON and SARIF contain aggregates
without source locations. Local execution on the same reviewed tree also ran
twice with network access unavailable, identical normalized output and cleaned
temporary state. The hosted and local receipts remain separate.

Normal reviewed squash reception completed at 22:32:55 Australia/Brisbane on
28 December 2026, creating `99483b2f0b115efd4159716118772520dcda62c5`. Its tree is
exactly the reviewed tree, and both new files are byte-identical. This consumer
has no rulesets and an unprotected main branch; this is not a claim of protected
receiving. No settings were changed. Post-merge push checks are separate from
the successful exact-tree PR evidence.

Read-only provider inspection before publication found no automatic Copilot
review rulesets and all displayed credit-consuming review/AI Scan/agentic
autofix features Off. Existing Copilot Autofix remained On; it was neither
enabled nor invoked by these workflows. GitHub's
[Autofix documentation](https://docs.github.com/en/code-security/concepts/code-scanning/autofix-for-code-scanning)
states that suggested Autofix fixes do not consume AI credits. The five actual
PR checks came from GitHub Actions and GitHub Advanced Security. Nineteen other
installed-app suite placeholders had zero check runs; empty suites are not
treated as execution or billing evidence. No model review was requested.

## Managed and seven-starter delivery

All 16 managed/starter caller references point to received producer
`367159d31d912fcb034ee1bd8387b00f7dee035a`. The existing managed zizmor path keeps
its repository-infrastructure enrollment. The new managed Python path has an
empty profile list for explicit adoption. Existing privacy pins, legacy gates,
local consumer controls and required checks are preserved.

The final component qualification freezes generation commit
`344c39e1d61ebe02af2f672ee82fac492618f3d2`, tree
`5b09fac356833cd8edc5272ce5493c4658266296`, separately from received producer
execution. All 413 selected action/scanner/rule/configuration files match that
producer. Seven generated projects completed both profiles twice: **28/28**
passing evaluations, complete coverage, zero skips, unchanged generated source,
clean worktrees, deleted temporary state and identical normalized JSON/SARIF.

| Starter | Tracked files | Workflow targets per engine | Python targets | OpenGrep advisory occurrences |
| --- | ---: | ---: | ---: | ---: |
| Python | 41 | 4 | 3 | 2 |
| Rust | 41 | 4 | 1 | 1 |
| Node | 84 | 4 | 5 | 5 |
| Data | 45 | 5 | 5 | 5 |
| Docs | 84 | 4 | 5 | 5 |
| LaTeX | 37 | 5 | 1 | 1 |
| Typst | 37 | 4 | 1 | 1 |

All starter workflow scans had zero findings. The 20 OpenGrep advisory
occurrences include copied helpers and are not 20 distinct established defects
or completed dispositions. This demonstrates tracked Python and shared-helper
coverage; it does not establish SAST coverage for other product languages.

Evaluation ran with only loopback and no IPv4 routes, with preverified tools
and no acquisition. Warm workflow time was 0.286–0.471 seconds and Python time
5.761–7.314 seconds. Maximum single-child RSS was 272,528 KiB; maximum sampled
native temporary storage was 256,068,859 bytes. Tool storage was 144,572,632
bytes. The [component receipt](phase1-starter-qualification-20261228.json)
retains the source identities, per-starter report hashes and sampling limits.
No product dependencies were installed or generated project code executed.

The canonical local gate on that starter source ran 4,364 tests: 4,236 passed,
125 skipped, two failed and one errored, solely in the unchanged local AF_UNIX
contract. All static checks and 340/341 modules passed; test wall time was
73.53 seconds. This is a retained local failure, not hosted starter acceptance.
Required hosted checks and native catalogue checks must qualify the final
delivery candidate before reception.

## Remaining alignment and adoption gates

SEC-11 retains legacy `p/python` replacement and finding disposition. The
received frozen Python supplement is advisory and does not assert parity.
The existing pilot profile explicitly marks the registry input nonimmutable;
the Qodana legacy-sweep receipt records historical registry parity as unavailable.
The OpenGrep owner must first determine whether exact resolved legacy rule bytes
and execution records are recoverable, then review their provenance, reuse
rights, complete rule/parser/target comparison and source-bound dispositions.
A newly captured registry pack can establish a prospective baseline only.
SEC-12's artifact/local report route can complete after actual consumer and
starter reception. Optional code-scanning publication remains off pending
category migration and rule ownership review. Estate rollout, Phase 2 supply
chain qualification and Phase 3 specialized profiles remain separate work.
