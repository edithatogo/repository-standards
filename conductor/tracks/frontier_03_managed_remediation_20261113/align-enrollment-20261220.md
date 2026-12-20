# Align enrollment source candidate — 20 December 2026

Owning work item: [repository-standards #565](https://github.com/edithatogo/repository-standards/issues/565),
within F03. Align's A00/A18/A22 receiving boundaries remain separate. The
coordinating integrator owns producer reception before consumer publication.
This candidate changes central configuration and generation only. It does not
activate a controller, retry a run, update protection settings or grant release,
data-publication or scientific authority.

## Source observations

The public GitHub API identified `edithatogo/align` as repository `1501778668`,
public and active, with default branch `main`. The observed source is the
received deterministic core at
[`4ab26f80a05d21df46787f27cf74ebd2e4ede407`](https://github.com/edithatogo/align/commit/4ab26f80a05d21df46787f27cf74ebd2e4ede407).
The repository contains executable Rust and Python assurance tooling. Its
toolchain pins Rust 1.100.1 and its package is unpublished; its fixtures are synthetic, while
unreviewed source rights and the owner's distribution license remain distinct.

| Workflow | API ID | Reviewed path | Git blob |
| --- | ---: | --- | --- |
| CI | 459009293 | `.github/workflows/ci.yml` | `5e1b01e5b99318a5878c3f0397191e32d62236d6` |
| Conductor plan | 459038048 | `.github/workflows/conductor-plan.yml` | `6b3d3dd2cc21dd1a0c0460bf590f3edb0b913083` |

Both workflows were active when read. Their
[CI](https://api.github.com/repos/edithatogo/align/actions/workflows/ci.yml) and
[plan](https://api.github.com/repos/edithatogo/align/actions/workflows/conductor-plan.yml)
identities are consumer-specific. A changed workflow blob requires fresh review;
the IDs and source observations are not receiving-run evidence. The separate
privacy workflow was observed as active ID `459009735`; it is not added to the
startup retry target list by this increment.

The existing #565 handoff records earlier native and provider evidence. The
new registry entry leaves current Codecov verification unassessed by this
enrollment run. It does not reinterpret those historical receipts as evidence
for a new generated caller or a later source tree.

## Preserve existing assurance ownership

Align's `scripts/verify.py` imports the existing pinned Digital Equity collector.
It is not a relocated copy of `tools/verify.py`. Running the generic producer's
literal mutation cases against that adapter would measure the wrong source.
Its CI already measures Rust and Python coverage and submits each measured
artifact through an isolated Codecov job. New generated copies would duplicate
those builds and split receipt ownership.

The reviewed `external_jobs` declaration therefore keeps coverage, Codecov,
mutation/test effectiveness and Conductor plan in the consumer workflows above.
The renderer omits those complete generated jobs and reconciles the aggregate's
actual dependency list. All generated managed jobs still report their own
success, failure and event-specific skips. The aggregate explicitly reports
`all_passed_scope: managed_jobs_only`, `external_assurance_complete: false`, and
`not_observed` for every external scope. Configuration never supplies an external
passing result.

Align does not have a Conductor gitlink or reviewed local alias in this observed
tree. Its native plan validates a separately checked-out immutable standards
source through `conductor/standards-lock.json`. The profile preserves that
boundary, checks the declared local contract's presence, and supplies no invented
gitlink/alias to universal health. It omits the generated Conductor execution job.
`startup_retry_qualified` remains false. The generic mutation runner is unchanged.

The OpenGrep Python source directory is `scripts`; Rust native linting remains
in Align CI. ALint keeps its existing repository-wide instruction scope.
The generated automation interpreter remains the producer's qualified Python
3.15.1. Align's separate assurance Python 3.15.3 and privacy Python 3.15.1 are
consumer-owned. No model invocation, new credentials or paid service is added.

## Qualification and remaining gates

The implementation must preserve Digital Equity's exact generated caller bytes
and existing receipt goldens. Focused tests cover Align's observed binding,
valid generated YAML, external inventory, all five event scopes, missing and
failed job evidence, and rejection of unknown scopes, unreviewed IDs, traversal
paths, ambiguous Conductor ownership and injected external success claims.

Canonical local validation uses the isolated CPython 3.15.1 interpreter and the
existing hash-locked fastjsonschema and pure-Python PyYAML requirements. Test
results and source identities belong in the integrator's actual qualification
record; this source note does not assert future hosted results.

Receive the producer through its ordinary review and native checks before
generating consumer callers at that immutable received pin. Then reconcile
Align's manifest and local controls, re-observe any changed workflow blobs, and
run exact-head and receiving-main checks. The generated files are reviewable
candidates; drift checking does not qualify the external assurance scopes.
Runtime commissioning, eligible startup retry, natural scheduled observations,
protection readback, restore/rollback, release and scientific acceptance retain
their own requirements. No task or issue is closed by enrollment metadata.

## Same-PR reconciliation with received Digital Equity changes

The bounded repair continues [PR #622](https://github.com/edithatogo/repository-standards/pull/622)
from candidate `07bafe9c111c22434d9a2ddac77e6b1b25f0d16c`, receiving the
central main changes through `cde1264b18dcac210b2325ede9e5531349e01285`.
The privacy changes from [#620](https://github.com/edithatogo/repository-standards/pull/620)
and the Digital Equity selection from [#621](https://github.com/edithatogo/repository-standards/pull/621)
remain intact. The renderer keeps Digital Equity's explicit boolean and fixed
path, including its exact generated bytes and receipt goldens. Align keeps its
validated literal JSON path. A profile containing both selectors is rejected,
including an explicit false boolean, rather than silently choosing one.

The previous candidate's [policy job](https://github.com/edithatogo/repository-standards/actions/runs/50580637906/job/156072795608)
ran 3,715 tests with three failures, zero errors and 88 skips. All three failures
were stale CodeQL pin subtests. The two exact expected action constants now
match the [owned 4.39.7 update](align-codeql-dependency-20261220.md); its workflow
pins, assertions, scope and permissions are preserved. That earlier failed run
does not qualify this repaired source.

Before the repair, the new dual-selector refusal test failed in all eight
subcases and the existing CodeQL test reproduced its three pin failures.
The repaired source then passed all 40 focused CodeQL, maintenance-profile,
Align-profile and OpenGrep-input tests on CPython 3.15.1 with warnings treated as
errors. Direct comparisons against the two parents above preserved both
generated files and all five event receipts for each consumer: Digital Equity
against received main, and Align against its existing candidate. This is local
compatibility evidence. Fresh review, full policy qualification, hosted checks
and producer reception remain required before consumer delivery.
Both consumers' startup retry qualification remains false; external assurance,
runtime and issue #565 acceptance remain separate.

### Hosted policy qualification — 20 December 2026

The repaired candidate `c19161e627daeefd30888425d9deaae01e71faa0`, tree
`a884509e0d9d56c862c77161c72fcb19f0ca3900`, passed the
[native policy job](https://github.com/edithatogo/repository-standards/actions/runs/50595503763/job/156118516668)
on CPython 3.15.1: **301/301 modules, 3,736 tests, zero failures/errors,
90 skips and zero crashes/timeouts**. Its separate
[policy-coverage job](https://github.com/edithatogo/repository-standards/actions/runs/50595503763/job/156126513134)
also passed. These are hosted results for the identified candidate; the earlier
failed local and hosted runs retain their own source and environment scope.

The [managed CodeQL setup](https://github.com/edithatogo/repository-standards/actions/runs/50595381147)
completed after this candidate was published. Required language analyses were
still absent for this head when checked on 20 December. One close/reopen cycle
preserved the reviewed commit and restarted ordinary PR checks without creating
a managed CodeQL run at that observation. This receipt update remains in the
existing PR and requires fresh native checks, independent review and ordinary
protected reception. It does not substitute policy tests for required CodeQL,
change scanner settings or accept any consumer or operational gate.
