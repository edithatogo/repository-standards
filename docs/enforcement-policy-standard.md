# Risk-tiered enforcement policy standard (F02)

This standard defines the central fail-closed enforcement contract, external-blocker and exception/rollback audit rules, and offline simulation and conflict-free batch planning semantics implemented in `scripts/f02_enforcement_policy.py` and validated by `schemas/enforcement-policy.schema.json`.

## Solo-maintainer and fail-closed invariants

All risk tiers and repository archetypes enforce the following non-negotiable invariants:

1. **Zero mandatory human approvals (`required_human_approvals == 0`) and no CODEOWNERS review (`require_code_owner_review == false`)**: Solo-maintainer repositories never require a second human approver or CODEOWNERS review. Any ruleset or repository entry requiring human approvals or CODEOWNERS is rejected fail-closed.
2. **Force-push and branch-deletion protection**: Both `non_fast_forward` and `deletion` protections are mandatory on the default branch across every tier.
3. **Strict status checks and stale-SHA rejection**: `strict_required_status_checks_policy` is mandatory. Required checks must match the exact 40-hex lowercase PR `head_sha` (and `expected_head_sha` when supplied), and the PR branch must be up to date with the base branch.
4. **No bypass on non-passing check states**: Missing checks, non-completed checks (`queued`, `in_progress`, `pending`, `waiting`, `not_started`, `requested`), and non-success conclusions (`skipped`, `cancelled`, `neutral`, `failure`, `timed_out`, `action_required`, `stale`) always deny merge.
5. **Preserve repository-local stronger controls**: Central policy rendering never weakens repository-local stronger controls (`required_status_checks`, `require_signed_commits`, `require_linear_history`, `protect_release_tags`, `require_signed_tags`).
6. **Scoped audited owner recovery**: Emergency bypass is restricted to explicitly listed repository admin actors and requires both a non-empty audit rationale and ticket reference, producing a structured bypass audit record.
7. **Immutable evidence binding**: Rendered policies, enforcement contracts, external blocker records, exception/action audit records, rollback plans, and simulation batch plans carry deterministic SHA-256 content digests (`*_sha256`) verified fail-closed before evaluation.

## Risk tiers and archetype mapping

Risk tiers follow the canonical repository supply-chain vocabulary in `profiles/archetype-profiles.json` and escalate monotonically across profile defaults, `supply_chain_profile`, and explicit `risk` labels:

| Risk tier | Activation eligible | Baseline required checks | Release tag protection (`refs/tags/v*`) | Signed release tags |
| --- | --- | --- | --- | --- |
| `unclassified` | No (held pending classification) | None (held) | No | No |
| `baseline` | Yes | Profile workflow, `privacy-secrets`, `dependency-review` | No | No |
| `published` | Yes | Profile workflow, `privacy-secrets`, `dependency-review` | Yes | No |
| `high_risk` | Yes | Profile workflow, `privacy-secrets`, `dependency-review`, `codeql` | Yes | Yes |

### From logical checks to exact GitHub job names

The table lists logical requirements. In [the profiles](../profiles/archetype-profiles.json),
`required_check_contexts` maps a lowercase repository slug to its reviewed job
names. A mapping only translates that repository's baseline. Unmapped controls
keep their names; observed and extra local checks are added literally. Unknown
controls and collisions are errors. A required context needs exactly one
completed, successful observation on the requested head. Do not pick a rerun
by array order or trim check names to turn a mismatch into a pass.

This repository binds configuration validation to `policy-gate`, privacy to
`privacy-and-secrets`, and [dependency review](../.github/workflows/source-quality.yml)
compares PR or merge-group base and head with read-only permissions. A skipped
dependency audit is not a substitute. The example below replays captured
checks, rather than deriving successful jobs from the policy under test:

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest -v \
  tests.test_f02_enforcement_policy.MergeGateCanarySimulationTests.test_public_pr_check_inventories_against_current_registry
```

The [public fixture](../tests/fixtures/f02-github-checks.json) records completed
GitHub Actions check names by conclusion, plus protection inputs for rendering.
Refresh from `GET /repos/{owner}/{repo}/rules/branches/main` and the paginated
`commits/{head_sha}/check-runs?filter=all&per_page=100` response. Check the
total and unique check-run IDs before filtering to app ID 15368. Verify the
head SHA and completion before grouping. Preserve duplicate names, including
reruns; the default `latest` filter can hide them. Review the producing workflow,
not just its label. These are historical checks against a later protection
snapshot, not live merge decisions. Other event fields are synthetic. The
offline model does not authenticate app identity or authorize applying its
payload; keep GitHub's app restrictions and re-read current protections.

- [Central #563](https://github.com/edithatogo/repository-standards/pull/563):
  with the three protected checks retained, only `dependency-review` was absent.
- [Typst #50](https://github.com/edithatogo/unimelb-thesis-template-typst/pull/50)
  passes all 13 protected names plus `Dependency review`;
  [#45](https://github.com/edithatogo/unimelb-thesis-template-typst/pull/45)
  fails `Verify template and properties` and `Python validation coverage`.

**Source rollback rehearsal.** At `303df9f`, #45 changed only the Conductor
gitlink to `6e8f9a8`, while [the lock](https://github.com/edithatogo/unimelb-thesis-template-typst/blob/303df9f166c947702b16cb7bdc889c5e8025a540/tooling/conductor-lock.json)
still selected `7a5c560`. [The pinned-context step failed](https://github.com/edithatogo/unimelb-thesis-template-typst/actions/runs/50177684670/job/154742031408).
Using only public Git tree metadata in an empty local repository, rebuilding
`.repo-tools` and the root with `git mktree --missing` reproduced the head
tree. Restoring the locked gitlink reproduced [the parent's tree](https://github.com/edithatogo/unimelb-thesis-template-typst/commit/aa9d3ee46570af9f33c8f3fa2f86aee01dbe43d3)
`d2bd187d5fe36b8042410be8e079a75acf36c87e`. This undoes the update;
a forward fix needs a qualified lock and gitlink together and fresh checks.
No consumer code ran or changed. This is not a live ruleset rollback.

**Consumer hold (18 December 2026).** The public Typst repository is classified
`published`. The proposed branch policy overlaps active ruleset 27266891 and
conflicts with its bypass actors. Do not stack them. The offline rollback plan
selects restoration of the prior snapshot; restoration has not been exercised.
Before expansion, reconcile the existing rule in place under separate authority,
check tag protection, demonstrate rejection, remediation and rollback with
readback, then verify immutable release provenance and a downstream build.
[Release v0.2.1](https://github.com/edithatogo/unimelb-thesis-template-typst/releases/tag/v0.2.1)
was mutable with no uploaded assets. A passing PR does not close those gates.

## Live branch checks before merge

The [isolated owner canary](https://github.com/edithatogo/maintenance-enforcement-canary/pull/1)
showed two limits on 19 December 2026:

- A skipped required job did **not** block the PR. Only its failing verdict
  blocked it. Require a job that runs with `always()` and accepts only
  explicit success for every in-scope dependency. A job name or a green
  workflow alone is not proof. Missing and cancelled work must also block.
- After another PR merged, both checks on the old base still showed success.
  GitHub refused the stale PR under strict protection. Its `baseRefOid`
  lagged the live `baseRef.target.oid`.

The [central guard](../scripts/pr_automerge_guard.py) checks both live branch
names and tips against the PR snapshot. Before each action it re-reads the
individual PR and repository settings. A change of head, base, identity or
eligibility holds the action. Both enabling squash auto-merge and requesting
a clean squash use `expectedHeadOid`. A clean-status error is not merge
permission: the new read must actually be clean. The managed upgrade path
still requires its independent review, checks and post-intent verification.

These reads do not lock the base or guarantee eventual merge. Keep strict
native protection. The separate legacy estate caller supplies the same ref
fields and binds requests to the observed head; it is not the hosted upgrade
path. No permissions, rules or consumer enrollment change here.

## Admins-only blockers, entitlement gaps, exceptions, and rollback audit

- **Manual external blockers**: HTTP 401/403 administration read/write denials, missing protection observations, blocked privacy installations, and plan/account entitlement gaps (including GitHub User-owned repository Merge Queue or org-only features) must be recorded as dated, owned `manual_external_blocker_record` artifacts with `status: "blocked_external"`, `applied: false`, and `write_authorized: false`. Claiming `applied`, `success`, `enforced`, or `verified` when authority or entitlement is absent fails closed.
- **Exceptions**: A `ruleset` exception is honored only when it has a non-empty `owner`, non-empty `reason` (rationale), and a valid ISO-8601 `review_after` expiry date on or after `as_of`. Expired, unowned, or unrationalized exceptions are rejected and logged as `exception_reject` audit records.
- **Rollback plans**: Every eligible planned update emits a `rollback_plan_record` naming the recovery owner, pre-change snapshot digest (or removal action when previously absent), proposed policy digest, concrete readback verification steps, and `write_authorized: false`.

## Offline ruleset simulation and conflict-free batch planning

The offline simulator (`scripts/f02_enforcement_policy.py simulate`) evaluates allow/deny outcomes across the canary scenario battery, detects overlapping branch/tag ruleset conflicts (including wildcard and `~DEFAULT_BRANCH`/`~ALL` intersections), routes entitlement-blocked and admins-only repositories to explicit manual external blockers, holds conflicting or unclassified repositories, and partitions remaining eligible repositories into bounded, tier-homogeneous, conflict-free batches ordered `high_risk -> published -> baseline`.

## Claim boundary

Central offline contracts, validators, and simulation batch plans remain strictly non-mutating (`write_authorized: false`, `live_enforcement_verified: false`, `hosted_canary_verified: false`, `estate_rollout_verified: false`). Live GitHub ruleset activation, hosted canary execution, and consumer privacy rollout acceptance require separate credentialed verification.
