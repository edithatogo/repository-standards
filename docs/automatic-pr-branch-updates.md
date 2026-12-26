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

With `GH_PAT` the updater uses the public owner endpoint and paginates
repositories and open, non-draft PRs. Both scheduled and manual requests
exclude forks, archives, disabled repositories and repositories without pull
requests. Private repositories cannot be enrolled by a variable or manual input.
The updater checks the repository ID, visibility and PR number during inspection,
and reads repository metadata again before each write. Unexpected changes hold
the update. It completes each PR listing before writing to avoid shifting the
remaining page offsets.

The updater compares the public listing with the account's numeric owner ID,
login and public repository count before applying the repository selector or
exclusions. If a page fails, the count changes, or the identity check fails,
the inventory stays incomplete and no PR is inspected. A count match cannot
rule out two simultaneous changes with no net change in the number of
repositories. Each write still needs current repository and PR evidence.

Repository pages, the public count and PR listings permit up to three GET
attempts after a timeout or HTTP 408, 500, 502, 503 or 504. The updater discards
partial output, waits one second and then two seconds between attempts, and
starts at the first page again. Rate limits stop the sweep. Permission
failures, unclassified errors and writes are never retried. A failed PR
listing leaves that repository incomplete. The summary separates inventory
failure from the count of failed PR listings. Logs identify the stage,
attempt and a fixed error category without emitting remote text.

Manual runs can select one owned `repository` and optionally one `pull_request`
number. A PR number always requires its repository. The workflow finishes listing
that repository before selecting the exact PR; it never substitutes an eligible
neighbor when the selected PR is missing, closed or draft. Duplicate appearances
of the selected URL are processed once. An optional `expected_head` must be a
40-character lowercase commit SHA paired with that repository and PR.

The workflow requires an open, same-repository, non-draft PR with auto-merge
already enabled, `MERGEABLE` mergeability and `BEHIND` merge state. Check runs
must be `COMPLETED`; legacy statuses must be `SUCCESS`, `FAILURE` or `ERROR`.
Active, waiting, expected, missing and unknown check states are skipped. An
empty check list is allowed. GraphQL checks must belong to the current
head. Missing, truncated or inconsistent check pages hold the update. Completed failing checks do not prevent a branch
update; existing repository protections still determine merge eligibility.

- **Dependabot:** posts `@dependabot rebase`; skips the request when the latest
  comment is already exactly that command. Dependabot performs the later rebase.
- **Renovate:** runs `gh pr update-branch --rebase` to preserve linear history.
- **Other authors:** uses the native GitHub REST branch-update endpoint with the
  observed expected head SHA to reject stale-head writes (equivalent to the
  normal merge-based `gh pr update-branch` operation).

Runs cannot overlap, stop after thirty minutes, and log each update method or skip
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

Logs identify verified public repositories and PRs. The workflow reads
manual selectors from `GITHUB_EVENT_PATH` and suppresses raw CLI errors.
An unavailable or out-of-scope selection must fail without printing the input.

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

## Maintenance

- Use an expiring fine-grained PAT and rotate `GH_PAT` before expiration.
  [Expiring lifetimes are at most one year](https://docs.github.com/en/organizations/managing-programmatic-access-to-your-organization/github-credential-types);
  GitHub also permits no-expiration tokens where policy allows.
- In **public** repositories, GitHub [disables scheduled workflows after 60 days
  without repository activity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).
  Re-enable this workflow from the Actions tab if the repository goes quiet.
- Keep the standard public GitHub-hosted runner and paced schedule. Inspect
  both the enumeration and per-PR inspection counts before claiming coverage.

## Public merge sweep

[Estate PR Auto-Merge](../.github/workflows/estate-pr-automerge.yml) observes
open PRs every two hours. Schedules always use the read-only job token.
Legacy mode and private-scope variables have no effect. The public JSON
receipt reports exclusions, visited repositories, failures, deferrals and
eligible heads. A limited scope never certifies the full estate. Incomplete
reads fail the job. After a quota or time stop the next schedule starts at
the first deferred repository ID from the preceding scheduled run's artifact
name. This hint only rotates fresh discovery. Removing it resets ordering.

For an exceptional manual merge, dispatch the workflow on `main` with
`apply=true`, the full public `repository`, `pull_request` number and
`expected_head` SHA. The existing write credential is required. The PR must
be an owner-authored same-repository PR targeting the live default branch,
opted in with `automerge`, without a hold or unresolved thread, with a
complete successful rollup including a passing required status. Both live
tips must match on refresh. GitHub enforces protection and receives the
expected head for the single squash mutation. Inspect an ambiguous result
in GitHub before any new dispatch. Replays cannot apply.

The pre-merge refresh also reads GitHub Actions suites on the same head.
A workflow that fails to start can have zero jobs and no rollup entry.
Both guards hold the merge if a suite is incomplete or its conclusion falls
outside `SUCCESS`, `NEUTRAL` and `SKIPPED`. The required checks themselves
must succeed. More than 100 suites or 100 contexts requires manual review.
The suite filter selects GitHub Actions (app ID 15368) because other apps
can leave empty suites queued indefinitely. Their actual checks still
participate in the rollup. Discovery remains read-only and unchanged.

The producer guard also requires that evidence before enabling GitHub
auto-merge on a blocked PR. Pending checks defer enrollment to a later
sweep. If GitHub reports a transition to clean, the guard refreshes the PR
and checks again before a direct merge. Existing auto-merge requests remain
subject to native branch protection. Renovate remains the dependency writer.
Possible duplicate dependency PRs with matching file scope are advisory.
This sweep never approves, closes, rebases or enables auto-merge on PRs.
Leave `apply` false to inspect only. If observation needs to stop, disable
this workflow while retaining the public-only and native-check safeguards.
