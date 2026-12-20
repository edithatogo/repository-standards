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
