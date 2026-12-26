# Estate maintenance streams

Use the maintained entrypoint for the selected task. These five streams share
the existing standards and receiving requirements; this page adds no workflow,
credential, scheduler or writer.

| Stream | Maintained entrypoint | Scope and controls |
| --- | --- | --- |
| Branch cleanup | [Stale branch audit](../.github/workflows/stale-branch-audit.yml) and [its CLI](../scripts/stale_branch_audit.py) | The central workflow audits and safely prunes weekly on `main` for eligible merged (including exact-SHA squash-merged) branches or stale branches under the configured `automation/conflict-canary/` prefix, with age, default-branch, allowlist, protection, open-PR and live-head checks. Stale unmerged branches stay review-only unless `--include-unmerged` is explicitly invoked. |
| Security alerts | [Estate workflow](../.github/workflows/estate-merge-conflicts.yml), mode `security_observe`; [native security contract](native-security-alerts.md) | The hosted observer reads this repository with the existing scoped audit credential. It uses bounded complete inventories, retains unknown results and excludes secret values. The scheduled opt-in is `SECURITY_ALERT_OBSERVATION_ENABLED`. |
| Repository drift | [Estate conformance](../.github/workflows/estate-conformance.yml) and [evidence collector](../scripts/estate_evidence.py) | The existing read-only inventory evaluates protection, current CI, schedules and recorded exceptions. Unreadable or incomplete evidence remains unknown; collection does not change repository settings. |
| Issue maintenance | [Deterministic label triage](../.github/workflows/issue-label-triage.yml) and [issue lifecycle](issue-lifecycle.md) | Additive labels use the existing taxonomy. Implementation and closure use an explicitly enrolled issue, the existing Conductor path, durable state and native completion verifier. |
| Release notes | [Native GitHub release-note configuration](../.github/release.yml) and [release supply-chain contract](release-supply-chain-standard.md) | Generate notes for the intended release using the existing categories. Review the actual tag, changes and release evidence; note generation does not authorize publication or replacement of an unrelated draft. |

## Use and acceptance

The [cumulative preview](cumulative-maintenance.md) extends the repository
drift stream. The scheduled public rotation reconciles identity and governance;
unknown IDs, donors and incomplete inventories do not enroll consumers.
Use the managed-remediation dispatch for one read-only preview. This does
not change the additive audit or qualify a cross-repository writer.

Branch auditing preserves default and allowlisted branches and holds active PRs.
Its `--prune` option is an explicit write operation. Merge revalidation applies
to ordinary candidates; the configured ephemeral prefix does not require a
merged tip. `--include-unmerged` additionally admits other confirmed stale
unmerged branches and is outside the default cleanup path. Keep live revalidation
immediately before deletion. Those checks are not an atomic compare-and-delete
guarantee. Use
[stack-retention evidence](../scripts/pr_stack_lifecycle.py) when dependent PRs
need a merged branch.

Security observation uses [the existing credential wrapper](estate-audit-app-setup.md).
Complete collection does not mean zero alerts. A failed API request must not
become a clean count, and a dependency update is not a malware exposure assessment.
A genuine-secret finding needs owning-service revocation or rotation evidence
alongside native resolution. Follow its completion contract before claiming a fix.

The [estate evidence contract](estate-evidence-standard.md) separates configuration,
execution and enforcement. An enabled cron and a successful manual run do not
prove natural recurrence. Preserve each scheduled run's event, source, relevant
job outcome and observation scope. Expired evidence must be refreshed rather than
relabeled current.

The issue lifecycle's execution and closure policy is enabled for its declared
scope. Deployment still requires a qualified runtime, private durable coordinator,
existing writer and receiving contract. A merged PR's description or closing
keyword is not a replacement for whole-issue acceptance. Security holds and
overlapping work remain with their existing integrator.

## Consumer rollout

The central workflows above do not silently enroll every repository. Adopt the
applicable pinned component through the consumer's existing Conductor work package,
preserve its instructions and dependency exceptions, and verify receiving checks.
Qualify its credential scope and any write or runtime capability separately.
Standard public GitHub-hosted jobs cover the hosted observations listed here;
the existing issue-execution lane has separate runner and persistence requirements.

[F03's security and community work package](../conductor/tracks/frontier_03_managed_remediation_20261113/security-community-20261216.md)
and [issue #192](https://github.com/edithatogo/repository-standards/issues/192)
retain operational readiness. The separate
[writer qualification issue](https://github.com/edithatogo/repository-standards/issues/24)
and consumer acceptance gates remain independent.

The [cumulative maintenance profile](cumulative-maintenance.md) combines these
streams with Rust verification, drift detection and public workflow inventory.
