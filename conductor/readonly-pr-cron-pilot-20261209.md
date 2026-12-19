# Read-only PR cron pilot

Extends the existing pull-request integration planner through a separate,
advisory canary. It does not change the F07 workflow, receipts, or any live
integration or remediation owner. At minutes 03, 13, 23, 33, 43, and 53 UTC
after integration, GitHub-hosted Actions observes the owning public repository.
A same-repository PR run qualifies the candidate before the cron is active.
The Mac CLI can also observe two fixed external public canaries. Initial hosted
run 48159230141 verified the owning repository but could not complete the other
two with the built-in token. The hosted mode makes no estate-coverage claim.
Cross-repository hosted reads remain a separate qualification gate.

Inventory caps, changed metadata, unresolved reviews, unknown provider evidence
and unsupported repositories are not treated as readiness. Exact observations
are still not permission to merge or refresh a branch. The public artifact has
only repository names, PR numbers, SHA values and fixed dispositions; it includes
no checkout of consumer code, secrets, prose, patches, or private repository data.

## Acceptance and handoff

- [ ] Qualify the Mac run, guardrail tests and workflow lint on the candidate.
- [ ] Verify an exact hosted PR run and public-only receipt with no write token.
- [ ] After integration, verify actual scheduled receipts and review their
  decisions against accepted maintenance outcomes. Existing integration owners
  and scheduled sweep remain unchanged meanwhile.
- [ ] Consider a separate explicit rollout for write credentials and exact-head
  merge or branch-refresh operations only after the pilot qualifies. This pilot
  has no write option, credential bootstrap, publications outside Actions
  receipts, branch deletion, or automated resolution.

Rollback is the normal revert of these additive pilot files; no consumer
repository or maintenance setting needs reverting.

## 11 December 2026 — optional settings correction

The current-base candidate `95fa60e9f6cc032e7222a67afc1bd7fd0b6c8a57`
passed its 17 focused hosted checks, but the [live observer](https://github.com/edithatogo/repository-standards/actions/runs/48757676125/job/149889210131)
reported one incomplete repository. A public metadata read omitted
`delete_branch_on_merge` and `allow_squash_merge`; the previous direct indexing
reproduced a `KeyError` when an otherwise eligible PR reached that guard.
Missing settings now retain the repository observation and mark the affected
PR `branch_preservation_or_squash_unverified`. Unknown settings still cannot
qualify a candidate, and no additional token permission or write path is added.

The new regression failed before the correction. All 18 focused pilot and
planner tests passed on Python 3.15.2, covering either or both optional settings
being absent for clean and behind PRs. The exact changed head still requires
full policy and hosted observer qualification before acceptance.

## 11 December 2026 — qualify a fixed GraphQL settings read

After automatic branch deletion was disabled, [manual run 48776417768](https://github.com/edithatogo/repository-standards/actions/runs/48776417768)
still observed PR #405 as `branch_preservation_or_squash_unverified` on
`42b4ca47f8d8517c978ff1c6cfa823dccb50dbac`. The connector observed the required
settings, but that does not establish what the workflow token can read.

For missing REST settings, try one fixed, read-only GraphQL repository query per
eligible repository. Bind the returned name/public/archive identity and require
`deleteBranchOnMerge` to be exactly false and `squashMergeAllowed` exactly true.
Preserve known unsafe REST settings; missing, null, malformed, partial/error or
unavailable GraphQL responses retain the existing unverified disposition and
the original PR observation. The five-PR inspection budget, public canary scope,
workflow/token permissions and zero-write behavior remain unchanged. Query and
variable arguments are fixed so appended queries or host overrides are refused.

GitHub documents both settings as non-null booleans in the [Repository schema](https://docs.github.com/en/graphql/reference/repos)
and distinguishes [queries from mutations](https://docs.github.com/en/graphql/guides/forming-calls-with-graphql).
It also requires [testing GraphQL App permissions](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app#choosing-permissions-for-graphql-api-access).
These contracts justify the bounded read attempt; they do not prove that the
built-in workflow token can read these fields. The existing same-repository PR
workflow and its exact-source artifact must establish that live acceptance.
