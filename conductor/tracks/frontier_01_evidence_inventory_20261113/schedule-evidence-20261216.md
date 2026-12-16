# F01 schedule evidence correction — 16 December 2026

## Acceptance boundary

This increment corrects schedule classification and freshness in the read-only
estate evidence collector. It does not close F01, change credential scope,
activate a writer, or establish that workflow jobs performed useful mutations.
Full-estate live inventory, independent attestation verification and the native
lifecycle lineage canary retain their separate receiving gates.

The previous collector queried scheduled-run history for every active workflow,
including PR-only workflows, and used the same eight-day run age for all
cadences. Consequently a repository containing a PR-only workflow could stay
unknown indefinitely, while a stopped hourly schedule could remain green for
days. A source-validation success did not expose either distinction.

## Source change

The collector now reads each enumerated workflow at the captured default-branch
SHA, witnesses its regular file mode and blob through bounded nonrecursive Git
trees, verifies its bounded bytes against that blob, and parses only data through
the existing hash-locked YAML dependency. Definitions without
cron are N/A; missing or unsupported source and scheduled workflows with no run
remain unknown; configured schedules disabled in GitHub are fail. A run at an
older commit must have identical workflow bytes to support the current
definition. A moving head revokes the current configuration claim.

Successful schedule evidence ends at the next configured UTC opportunity after
the run's creation plus a one-hour observation allowance, capped at eight days.
Recent completion or rerunning an old run cannot reset that deadline. The
snapshot/public receipt expiry cannot outlive a passing schedule's deadline.
This is bounded freshness evidence, not an inferred count of missed invocations
or a GitHub scheduler service guarantee. Unsupported cron forms remain unknown.

The daily `18:17 UTC` collection schedule remains unchanged. An hourly workflow
can shorten the aggregate's lifetime to roughly one or two hours, leaving an
expired receipt between audits. This gap remains visible; it is not remedied by
extending the evidence lifetime. More frequent full-estate collection or a
lighter independent schedule monitor requires its own operational decision.

Private evidence retains the definition/run source, regular file mode and blob identities, cron
expressions and deadline. Public output keeps the existing aggregate schema and
does not expose per-repository details. The live collection job installs the
same locked PyYAML source/build dependencies already used by its validation job.
The collection permissions and explicit audit credential boundary are unchanged.
The validation job also receives the pinned native decision contract through the
shared hash-verified installer from #544. This fixes its missing-module failure
without executing a package build or adding a second installer.

See [the evidence semantics](../../../docs/estate-evidence-standard.md) and
`tests/test_estate_evidence_schedule.py` for the supported calendar and negative
controls.

## Source qualification

- Focused schedule, existing collector and schema/pipeline qualification use
  Python 3.15.2 and the repository's hash-locked PyYAML/fastjsonschema tooling.
- Local qualification: 96 focused F01 tests and five explicit schema/pipeline
  tests passed. Independent review reran all six tree-witness cases successfully
  and found no remaining material collector/cadence/schema issue.
- Fixtures cover PR-only N/A, mixed scheduled/PR workflows, disabled schedules,
  missing/malformed/ambiguous source, creation-time freshness, delayed/queued
  runs, changed definition bytes, stale successes and forged expiry envelopes.
  They also reject symlink/tree/blob mismatches, verify bounded cached tree reads
  and require the private regular-file witness during semantic validation.
- The ordinary repository suite and changed-path preflight are required before
  proposing receipt. Record their actual outcome in the integration receipt.
  The isolated worktree's preflight passed its test, blob, workflow and
  compile/diff checks, but its Conductor installation check remained blocked by
  an uninitialized submodule. The integrator retains the canonical full-suite
  and initialized Conductor gates; this local result does not waive either.

## Live receiving gate

The 16 December administrative configuration selected installation-wide access
with a separately constrained 283-repository token allowlist, including 116
private and 29 archived repositories. These are configuration observations, not
a completed inventory. `ESTATE_AUDIT_INSTALLATION_SELECTION` is forwarded to the
separately reviewed credential compatibility increment; no fallback widens a
token's repository scope.

The initial manual [run 49806086855](https://github.com/edithatogo/repository-standards/actions/runs/49806086855)
at source `256e21f` failed in [validation job 153450474523](https://github.com/edithatogo/repository-standards/actions/runs/49806086855/job/153450474523)
because `models_lang_decisions` was missing (one error and one failure in 3,092
tests). It did not reach credential verification or collection. The old
selected-only installation guard is a separate source compatibility boundary;
neither problem is evidence that the new scope was successfully collected.

After normal source review and receiving checks, execute the main-branch F01
collector with the explicitly configured read-only scope. Inspect the actual
aggregate artifact, its shortened expiry and attestation, and verify bounded
issue publication. Source fixtures do not establish a live schedule-health
result or account-wide inventory completeness. No live acceptance is claimed in
this source-only note.
