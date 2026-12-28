# Automatic PR branch updates

[Auto-Update PR Branches](../.github/workflows/auto-update-prs.yml) runs every
30 minutes (at minutes 7 and 37). Without `GH_PAT` and with commissioning
unset, each scheduled run checks **only this repository**. It uses the job's
GitHub token to list PRs and evaluate eligibility. This mode issues no branch
updates. The warning and summary identify the limited scope. A green run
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

The updater uses the job's GitHub token for discovery, verification and
confirmation when available. In that mode only the guarded native update
uses `GH_PAT`. A read failure never switches clients. A branch update
requires explicit commissioning.

The updater and the [estate merge sweep](../.github/workflows/estate-pr-automerge.yml)
both grant their job tokens `contents: write` and `pull-requests: write`
in this repository, including during dry runs. The code limits which operations
it sends. Verify the permissions and the decision to apply separately.
A successful dry run alone cannot qualify a writer.

The updater compares the public listing with the account's numeric owner ID,
login and public repository count before applying the repository selector or
exclusions. If a page fails, the count changes, or the identity check fails,
the inventory stays incomplete and no PR is inspected. A count match cannot
rule out two simultaneous changes with no net change in the number of
repositories. Each write still needs current repository and PR evidence.

The updater buffers each read independently. A failed page discards all
output from that attempt. A retry starts with the first page again. A failed
PR listing leaves that repository incomplete. The summary separates inventory
failures from the count of failed PR listings. Logs identify the stage,
attempt and a fixed error category without emitting remote text.
Only the first run attempt can update a branch.
Read-only reruns remain available. Check the outcome in GitHub before a
new dispatch, especially if the previous request lost its response.

Manual runs can select one owned `repository` and optionally one `pull_request`
number. A PR number always requires its repository. The workflow finishes listing
that repository before selecting the exact PR; it never substitutes an eligible
neighbor when the selected PR is missing, closed or draft. Duplicate appearances
of the selected URL are processed once. An optional `expected_head` must be a
40-character lowercase commit SHA paired with that repository and PR.

The [branch decision](../scripts/pr_branch_update_guard.py) permits a native
update only when the following evidence agrees.

- The PR is open, non-draft and owned by the repository owner. Both refs
  belong to this repository. The base is its default branch and the live
  tips match the PR. GitHub reports `MERGEABLE` and `BEHIND`.
- Auto-merge is already enabled. The exact `automerge` label is present, no
  hold label applies, the review decision is clear and all review threads
  are resolved. Incomplete label or thread pages hold the update.
- The numbered PR matches the public listing's node ID. The current commit
  has a successful check rollup with at least one passing required check.
  The [shared merge guard](../scripts/pr_automerge_guard.py) also checks
  complete GitHub Actions suites. Missing, failing or pending evidence
  cannot authorize an update.

The workflow verifies the repository again and repeats the PR decision
immediately before updating. A changed head, changed base or lost eligibility
holds the request. The native REST update uses the observed `expected_head_sha`
to reject a head change at the server. It cannot lock the base, settings,
labels or checks after the last read. Verify the resulting head and its
checks separately. Renovate and Dependabot own their respective branch
updates. The updater sends neither rebase comments nor CLI rebase requests.

Runs cannot overlap, stop after thirty minutes, and log each update method or skip
reason. Jobs run only in this repository on the default branch. Native API
calls have a 45-second timeout, a 50-request quota preflight and stop on explicit
rate-limit responses. Read-only calls retry at most twice after a timeout,
a temporary network failure or HTTP 408, 500, 502, 503 or 504. They wait
two seconds before the second attempt and four before the third. Permission
errors, unclassified failures and writes are never retried. Malformed
metadata and individual inspection or update failures
warn and continue with the next PR, then fail the run after the sweep while
retaining completed updates. Enumeration can be complete even when inspections
or updates failed. Accepted updates still awaiting confirmation remain pending
and do not by themselves fail the run. Missing credentials for the selected scope or a failed repository
inventory fail the run. A failed PR-list page discards that repository's partial list,
continues with other repositories, and marks the sweep incomplete with a failed
run. No matching PRs is a successful no-op.

The Actions summary separates attempted and successful inspections, eligible PRs,
accepted update requests, confirmed base ancestry, pending confirmation,
skips and failures. The legacy Dependabot request counter remains zero. A successful command alone is not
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
coverage and failures on the intended public repositories. Use the optional `repository`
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
atomically. Bot branches stay with their dependency owner in all modes.
A failed or ambiguous request is never retried.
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
updates for explicitly opted-in owner PRs. Remove it to return to
dry-run. A canary source test or accepted native update is not general rollout,
CI success, auto-merge enrollment or custom conflict-repair authorization.
Existing protections prevail; keep the PAT restricted to trusted workflow
execution. Source qualification does not configure a repository credential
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
| Pull requests | Read and write | Inspect PRs and request a native branch update. |
| Workflows | Read and write | Update opted-in owner PRs that modify `.github/workflows/` files. |

Save it in this repository under **Settings → Secrets and variables → Actions →
New repository secret**, named **`GH_PAT`**. The workflow passes it to `gh` as
`GH_TOKEN` for the guarded update. The job's own `GITHUB_TOKEN` can write
contents and pull requests in this repository and read checks and statuses.
The updater does not use the estate audit App.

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

[Estate PR Auto-Merge](../.github/workflows/estate-pr-automerge.yml) inspects
public PRs every two hours. The [single-repository guard](../.github/workflows/pr-automerge-when-clean.yml)
handles this repository hourly. The estate sweep leaves this repository to
that guard. Both schedules use the existing `ESTATE_PR_AUTOMERGE_MODE`
variable. With `apply`, the first attempt on public default `main` can
advance qualifying owner PRs. Any other value selects observation. Clearing
the variable stops scheduled writes in both guards. It does not cancel a
request already accepted by GitHub. The public sweep rejects `INCLUDE_PRIVATE`.

Explicit manual application remains a separate operation. The estate input
is `apply=true` and the single-repository input is `dry_run=false`. Both
require a first attempt on `main` while it is still the default. The single-repository
guard rechecks the default branch, public visibility, active status and fork
status before a mutation. The public sweep enforces
`MAX_ACTIONS_PER_RUN` (10 by default). The separate branch updater retains
its own commissioning variable and policy above.

Both workflows require an owner-authored PR with the exact `automerge` label.
Removing the label stops new actions. A pre-existing auto-merge request
remains governed by GitHub. The guard's `--allow-bot` and `--no-required-label`
flags and alternate labels are for read-only comparisons. Its dry-run
eligibility is preliminary. The producer checks required contexts and
Actions suites only on its write path. The dependency manager retains control
of permitted update types. Neither workflow approves, rebases or closes bot
PRs. Possible duplicates with matching file scope remain advisory.

The public sweep accepts open, same-repository PRs into the live default
branch. It checks repository identity and settings, current base and head,
mergeability, review decision, full label and thread pages, unresolved
threads and existing auto-merge requests. Drafts, incomplete evidence and
hold labels (`agent:hold`, `hold`, `do not merge`, `do-not-merge`, `blocked`)
block action. Discovery alone cannot authorize a write.

A workflow that fails on startup can have zero jobs and no rollup entry.
Both controllers check GitHub Actions suites (app ID 15368) and rollup
contexts on the exact head before a write. More than 100 entries in either
connection requires manual review. A complete successful rollup must include
at least one passing required check. Required checks must succeed. An
optional completed check or Actions suite can also be neutral or skipped.
Pending, expected or absent rollups defer enrollment. Checks from other
providers remain part of the rollup.

A qualified `CLEAN` PR can be squash merged. A qualified `BLOCKED` PR can
be enrolled in native squash auto-merge, subject to branch protection.
Both mutations use `expectedHeadOid`. Refresh the PR and checks again before
a direct merge if the PR becomes clean. Inspect an ambiguous response on
GitHub before considering a new dispatch. A write is never retried.
If the public sweep cannot verify a mutation response, it stops at that
repository, even if GitHub returned a successful HTTP status. It cannot
spend a second action while the first outcome remains unknown.

The public receipt reports exclusions, visits, failures, deferrals, eligible
heads, merges, enrollments and the per-run cap. A limited scope cannot
certify the estate. Incomplete reads fail the job. Check `stage` to see
whether the sweep stopped during configuration, inventory, selection,
cursor recovery or PR inspection.

After a quota, cap or time stop, the next schedule starts at the first
deferred repository ID in a fresh public inventory. A failed run can save
zero before it reaches any repository. In that case the controller checks
up to six completed schedules in total, newest first, for an earlier position.
A successful zero ends the rotation. A missing, expired, malformed or
ambiguous hint resets ordering. The hint comes only from the matching
attempt's artifact name. The controller never reuses a PR decision or treats
a position as proof of coverage.

Leave manual `apply` false for inspection. A separately approved dispatch
can apply to the bounded public scope, one repository, or a single selected
PR with `repository`, `pull_request` and `expected_head` supplied together.
Apply requires the existing write credential. With both clients available,
the workflow token handles reads and the write client handles only the
approved mutation. Both share the same time limit. A failed read cannot
trigger a second attempt through the write client. Read-only runs use the
workflow token. Replays cannot apply.
