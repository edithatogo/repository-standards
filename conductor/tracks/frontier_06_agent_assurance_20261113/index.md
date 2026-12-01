# Agent harness, context and change safety

Status: **Containment correction and synthetic model planning received; model execution and admission held** · Priority: **P1** · Created: 2026-11-13 · Updated: 2026-12-02

- [Specification](spec.md)
- [Execution plan](plan.md)
- [Track metadata](metadata.json)
- [Synthetic runtime preflight](synthetic-runtime-preflight.md)
- [Merge conflict implementation increment](../frontier_03_managed_remediation_20261113/merge-conflict-workflow-20261202.md)
- [Central installation and multimodal context refinement](../frontier_03_managed_remediation_20261113/multimodal-context-refinement-20261202.md)
- [Runtime scope and central installation](../../../docs/merge-conflict-workflow.md#scope-and-central-installation)
- [Programme roadmap](../../frontier-roadmap-20261113.md)

Dependencies: `frontier_03_managed_remediation_20261113`, `frontier_04_verification_harness_20261113`.

Existing related tracks remain independently open. Completion requires observed test and deployment receipts, not just merged documentation.

## Current receiving checkpoint — PR #260

[PR #260](https://github.com/edithatogo/repository-standards/pull/260) received the
prepared containment correction at main
`5b80bd331764d1cdfee3830ab80caeb63f6ac69f`. The model job has a literal
unconditional hold. Native timeout tests preserve the original deadlines and
descendant-cleanup assertions, and both the tests and held invocation require a
verified GNU timeout provider. This supersedes the earlier summary that the
correction had not been received; #195 remains closed as superseded.

At exact PR head `2d60bbc35b3ad90a8e7dc727199dda3d534caf19`, the
[validation-only job](https://github.com/edithatogo/repository-standards/actions/runs/46673941366/job/142736463598)
passed all 23 benchmark-stub, timeout/provider and hold tests on Ubuntu 24.04
with GNU coreutils 9.4. The
[CPU benchmark job](https://github.com/edithatogo/repository-standards/actions/runs/46673941366/job/142736466782)
was skipped. The [policy](https://github.com/edithatogo/repository-standards/actions/runs/46673940956/job/142736463143)
and [estate](https://github.com/edithatogo/repository-standards/actions/runs/46673940719/job/142736459187)
full suites each reported 1,128 tests: 1,089 passed and 39 capability skips,
using `/usr/bin/gnutimeout` from GNU coreutils 9.7 on Ubuntu 26.04.

The received model shortlist and budget planner prepare independent review; they
do not acquire assets, execute inference or admit a champion. Rights, complete
asset/runtime/security evidence, measured resource limits and independent
held-out evaluation remain open for model admission. Shared tooling or a future
shared asset cache does not extend a repository's authority. F03 apply mode and
the F01/F02 prerequisites to [#24](https://github.com/edithatogo/repository-standards/issues/24)
remain held; consumer rollout is still explicit and opt-in.

[Historical 30 November programme reconciliation](../../merge-reconciliation-20261130.md).
