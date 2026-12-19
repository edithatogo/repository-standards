# Offline reference-fork lifecycle admission proposal — 6 December 2026

Refs #22, #16, #24, #192; existing F01/F02/F03/F06 owners remain in place.
Scope: synthetic advisory only. No estate changes, production routing,
new writer, security exemption, provider activation, or model access.

A retained fork detached from its upstream may report fork=false without
any product development. Neither this flag nor visibility establishes
the maintenance role. Preserve observed numeric identity and original
lineage independently of repository names; require a separately verified
owner disposition, evidence reference, review deadline and recent matching
provider observation. A change in fork status, visibility or upstream
identity requires review. Unknown, stale, malformed or contradictory input
holds. The proposed one-day observation window is a fixture default, not
an accepted operational freshness SLA.

Active owned products and active development forks can be eligible for
further review only. Reference-only, retirement-candidate and retired
dispositions restrict routine maintenance proposals; the advisory cannot
disable required protection, exempt security checks, authorize a model
call, grant a write, or authorize a destructive operation. Existing
admission, deterministic-first recovery, check and writer gates remain.
Any eventual integration must keep passive observation and security
obligations visible and must not disrupt in-flight work.

The helper is intentionally not connected to estate scanning, registry
mutation, workflow dispatch or remediation. A boolean approval and
non-empty evidence reference are synthetic inputs, not authentication or
proof of actual receipt integrity. Before receiving an operational
implementation, qualify authenticated owner approval, immutable lineage,
private receipt binding and freshness, duplicate/conflict handling,
advisory integration and zero model calls on holds, with security and
writer gates unchanged. Private inventory and actual repository decisions
must not be published in this public repository.

Retirement remains a separate human-authorized transaction. Preserve
verified Git history, tags, releases, PR/issue discussion, wiki and Pages
content where relevant, and reconcile consumer pins, workspaces,
automation, rights and rollback before a visibility or removal action.
A branch inventory is not a complete backup. Private retention is not
deletion. Incomplete administrative transactions must hold further writes.

## Bounded source qualification

Tests were written first; isolated Python 3.13.5 discovery reported the
expected missing-module error. With the proposed module, eight unittest
methods passed, including malformed input, identity/lineage conflicts,
stale evidence, and restriction/eligibility cases. Every tested result
denies write, model and exemption authority.

This is a focused local result, not Python 3.15.2/full-suite or hosted
qualification. The receiving PR must satisfy existing validation and
review; do not mark F02 complete or change the live policy on this basis.

## Follow-up source review and receiving-head qualification

The initial draft head `64463d09510161b7b1b262cb4327caf50f4acdcc`
passed the hosted [policy gate](https://github.com/edithatogo/repository-standards/actions/runs/47625813177):
1,773 tests, 1,734 passed, 39 existing capability skips; all eight lifecycle
tests executed successfully. [Privacy](https://github.com/edithatogo/repository-standards/actions/runs/47625813233)
and [Actions security lint](https://github.com/edithatogo/repository-standards/actions/runs/47625813239)
also passed. These runs qualify only the initial tested source, not later
changes or the receiving tree.

Source review found that omitted upstream identity could be interpreted as an
explicit null. Added a negative control first: isolated discovery on Python
3.13.5 ran nine tests with one expected failure (restriction instead of hold
for an omitted observation field). Require the upstream identity key in both
records, with explicit null where appropriate. After the fix, all nine focused
tests passed; no capability skips. The test also checks missing lineage for an
active owned product and missing approval-side lineage. The helper remains
advisory-only. Refresh against the receiving main revision
`f6c55a31cfdd2db34861739d6a9d510ae3832726`; require fresh hosted qualification
and review before receiving. This does not authenticate lifecycle evidence
or activate any production policy.
