# Phase 1 integration and receiving — 28 December 2026

## Current boundary

Continue the existing security-stack package under the owner's instruction to
proceed. The source and local-qualification history remains in
[the implementation record](phase1-implementation.md); this record adds current
integration and provider observations. Protected producer reception and actual
consumer qualification are still pending at this revision.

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

These runs establish the provider and context identity, not acceptance of the
security candidate. Its own exact revision still needs successful checks.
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

Receive the producer through normal protected checks, verify its receiving
revision, and then qualify one actual downstream consumer using that full SHA.
Generated starter qualification can establish component behavior only. Keep
`SECURITY_STATIC_SARIF` unset until alert categories and rule ownership are
qualified; retained sanitized artifacts and the local policy gate remain the
initial receiving route.
