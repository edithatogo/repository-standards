# Automatic PR branch updates

[Auto-Update PR Branches](../.github/workflows/auto-update-prs.yml) runs every
30 minutes (at minutes 7 and 37). Without `GH_PAT` and with commissioning
unset, each scheduled run checks **only this repository**, using the job's
read-only GitHub token. It lists PRs and evaluates update eligibility but cannot
write. Both the warning and summary identify the limited scope. A green run
in this mode does not establish estate coverage, private visibility or readiness
to write. An explicit manual dry-run for `edithatogo/repository-standards` can
use the same path. Unscoped manual requests, other repositories, requested writes
and nonempty commissioning modes still require `GH_PAT`; they never fall back.

With `GH_PAT`, the updater enumerates **all open, non-draft PRs in all owned
repositories visible to that credential**, including private repositories and
owned forks. It uses
[`gh api --paginate`](https://cli.github.com/manual/gh_api) for both the
authenticated account's repository list and each repository's PR list.
`per_page=100` is a page size, not a total limit; there is no fixed repository
or PR count cap and no Search API result ceiling. Each repository's full PR list
is collected before updating branches so this workflow's own auto-merges cannot
shift the remaining pagination offsets.

Manual runs can select one owned `repository` and optionally one `pull_request`
number. A PR number always requires its repository. The workflow finishes listing
that repository before selecting the exact PR; it never substitutes an eligible
neighbor when the selected PR is missing, closed or draft. Duplicate appearances
of the selected URL are processed once. An optional `expected_head` must be a
40-character lowercase commit SHA paired with that repository and PR.

The workflow rechecks that each PR is open and not a draft, with auto-merge
already enabled, `MERGEABLE` mergeability and `BEHIND` merge state. Check runs
must be `COMPLETED`; legacy statuses must be `SUCCESS`, `FAILURE` or `ERROR`.
Active, waiting, expected, missing and unknown check states are skipped. An
empty check list is allowed. Completed failing checks do not prevent a branch
update; existing repository protections still determine merge eligibility.

- **Dependabot:** posts `@dependabot rebase`; skips the request when the latest
  comment is already exactly that command. Dependabot performs the later rebase.
- **Renovate:** runs `gh pr update-branch --rebase` to preserve linear history.
- **Other authors:** uses the native GitHub REST branch-update endpoint with the
  observed expected head SHA to reject stale-head writes (equivalent to the
  normal merge-based `gh pr update-branch` operation).

Runs cannot overlap, stop after ten minutes, and log each update method or skip
reason. Jobs run only in this repository on the default branch. Native API
calls have a 45-second timeout, a 50-request quota preflight and stop on explicit
rate-limit responses; ambiguous writes are never automatically retried. Malformed metadata and individual inspection, comment or update failures
warn and continue with the next PR, then fail the run after the sweep while
retaining completed updates. Enumeration can be complete even when inspections
or updates failed. Accepted updates still awaiting confirmation remain pending
and do not by themselves fail the run. Missing credentials for the selected scope or a failed repository
inventory fail the run. A failed PR-list page discards that repository's partial list,
continues with other repositories, and marks the sweep incomplete with a failed
run. No matching PRs is a successful no-op.

The Actions summary separates attempted and successful inspections, eligible PRs,
accepted update requests, confirmed base ancestry, pending confirmation,
Dependabot requests, skips and failures. A successful command alone is not
confirmation. Confirmed means a changed head containing the previously observed
base, not proof of causality or CI success. Enumeration completion and inspection
coverage are reported separately. A timed-out or cancelled sweep is incomplete.
Repository order rotates using the native Actions run number to reduce repeated
starvation. This is not a persistent resume cursor; approved private inventory
storage and shared-controller integration remain separate F01/F03/F07 work.

Public PRs are logged by URL; private or unverified repository identities use a
stable redacted PR identifier (the first 12 characters of the PR URL's SHA-256).
Raw CLI output is suppressed so public logs do not disclose private PR details.
Dispatch selectors are read from `GITHUB_EVENT_PATH` rather than placed in the
step's rendered environment preamble; private repository names and expected
head values are not printed by the workflow.

From the [repository root](../README.md#installation-and-development),
offline regression tests exercise the workflow with a simulated GitHub CLI:

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -p test_auto_update_prs_workflow.py -v
```

**Commissioning defaults to dry-run.** Scheduled and manual runs do not mutate
PRs unless explicitly enabled. First qualify a read-only run and check complete
coverage, failures and private check visibility. Use the optional `repository`
input for one owned repository, or pair it with `pull_request` for a single-PR
dry-run. For an otherwise eligible PR, supplying `expected_head` also checks that
the observed PR head matches the selected commit; a mismatch fails without a
mutation.

Once the applicable credential and scoped native-write qualification is
approved, set the repository Actions variable `PR_BRANCH_UPDATE_MODE` to
`canary`. A manual canary write requires all four inputs: `repository`,
`pull_request`, `expected_head` and `apply=true`. The selected PR must still pass
every existing eligibility and check-state gate. Canary writes use only the
native merge-based update route, whose `expected_head_sha` rejects a moved head
atomically. Dependabot comment and Renovate CLI-rebase routes remain held in
canary mode because those existing commands cannot bind the operator's expected
head in the same way. A failed or ambiguous request is not retried.
A canary apply run fails unless exactly one native update is accepted and its
changed head is observed to contain the inspected base. An ineligible target,
zero operation or accepted update still awaiting ancestry confirmation does not
qualify commissioning. The counts remain visible; no second write is attempted.

| Commissioning mode | Scheduled run | Manual run with `apply=true` |
| --- | --- | --- |
| Variable absent or unrecognized | Dry-run | Refused |
| `canary` | Dry-run | One selected PR and expected head; native update route only |
| `apply` | Estate apply | Owned repository required; optional single-PR selector |

Using reviewed values in `TARGET_REPOSITORY`, `PR_NUMBER` and
`EXPECTED_HEAD_SHA`, request the bounded canary with:

```sh
gh workflow run auto-update-prs.yml --repo edithatogo/repository-standards \
  -f repository="$TARGET_REPOSITORY" \
  -f pull_request="$PR_NUMBER" \
  -f expected_head="$EXPECTED_HEAD_SHA" \
  -f apply=true
```

Set the variable to `apply` only after rollout acceptance to enable scheduled
estate updates, including the established bot routes. Remove it to return to
dry-run. A canary source test or accepted native update is not general rollout,
CI success, auto-merge enrollment or custom conflict-repair authorization.
Existing protections prevail; keep the PAT restricted to trusted workflow
execution. Source qualification does not configure the missing `GH_PAT` secret
or perform a live write.

Once the workflow is on the default branch, trigger a read-only run through
**Actions → Auto-Update PR Branches → Run workflow**, or run:

```sh
gh workflow run auto-update-prs.yml --repo edithatogo/repository-standards \
  -f repository=edithatogo/repository-standards
```

## Configure `GH_PAT` only for separately approved access

Create a [fine-grained personal access token](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens#creating-a-fine-grained-personal-access-token)
only after separate approval. Select your account as **Resource owner** and
only the repositories in scope. These permissions are for the write routes,
not prerequisites for the home-only dry-run:

| Permission | Access | Purpose |
| --- | --- | --- |
| Contents | Read and write | Update PR branches. |
| Pull requests | Read and write | Inspect PRs and post Dependabot commands. |
| Workflows | Read and write | Update Renovate or human PRs that modify `.github/workflows/` files. |

Save it in this repository under **Settings → Secrets and variables → Actions →
New repository secret**, named **`GH_PAT`**. The workflow passes it to `gh` as
`GH_TOKEN`. The job's own `GITHUB_TOKEN` has read access only to contents,
pull requests, checks and statuses; the updater does not use the estate audit App.

**Private-repository compatibility:** GitHub currently documents a
[fine-grained PAT limitation for the Checks API](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens#fine-grained-personal-access-tokens-limitations).
The CLI maintainers also document that this can prevent
[`statusCheckRollup` access on private PRs](https://github.com/cli/cli/pull/12653).
Those inspection failures are skipped safely; the permissions above do not
guarantee coverage of private PRs with checks. Verify token access before relying
on private-repository coverage.

## Maintenance

- Use an expiring fine-grained PAT and rotate `GH_PAT` before expiration.
  [Expiring lifetimes are at most one year](https://docs.github.com/en/organizations/managing-programmatic-access-to-your-organization/github-credential-types);
  GitHub also permits no-expiration tokens where policy allows.
- In **public** repositories, GitHub [disables scheduled workflows after 60 days
  without repository activity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).
  Re-enable this workflow from the Actions tab if the repository goes quiet.
- Keep `7,37 * * * *` to reduce private-repository usage and monitor the account's
  included minutes or compute budget; cadence alone does not guarantee staying
  within the free allowance. For public repositories, the standard
  `ubuntu-latest` runner has [free, unlimited execution minutes](https://docs.github.com/en/billing/concepts/product-billing/github-actions),
  so the cron can be changed to `7,22,37,52 * * * *`. CI triggered in target private
  repositories still counts against their applicable allowance.
