# Repository standards

[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/edithatogo/repository-standards/badge)](https://securityscorecards.dev/viewer/?uri=github.com/edithatogo/repository-standards)

Executable CI/CD, security, dependency-management, coverage, release, research-governance, and solo-maintainer standards for the `edithatogo` repository estate.

## Agentic development

The default development model is one maintainer working primarily through coding agents.
Use the [agentic development workflow](docs/agentic-development.md), the
[pinned Conductor installation](tooling/conductor-lock.json) and the
[template consolidation track](conductor/tracks/template_consolidation_20261212/index.md).
Material changes carry executable acceptance evidence and receive through automated
checks and independent agent review, with zero mandatory human approvals.

The [agent skill dependency standard](docs/agent-skill-dependencies.md) covers
Renovate updates, coherent Conductor release locks and the native APM pilot for
owned skills and Ponytail.

The [issue lifecycle](docs/issue-lifecycle.md) adds selected issue assessment,
bounded Conductor implementation/review and native-evidence closure to F03.
Its read-only observer is available through the existing estate workflow;
unattended execution remains subject to the recorded runtime and writer gates.

The [native security alert observer](docs/native-security-alerts.md) collects
complete, bounded Dependabot, code-scanning and secret-scanning observations,
prepares source-bound handoffs and checks native closure without creating a
second writer. The [security and community increment](conductor/tracks/frontier_03_managed_remediation_20261113/security-community-20261216.md)
records its receiving and operational evidence alongside the accessibility
community gate and native CodeQL coverage correction.

The [Conductor execution cycle](docs/conductor-cycle.md) adds opt-in phase/track
implementation, fresh read-only review and bounded repair on one candidate branch.
It reuses existing work-package ownership and retains receiving-main acceptance
as a separate gate. The [consumer example](examples/conductor-cycle/config.json)
is disabled until its actual repository, runner and model runtime are configured.

## Operating model

- [`registry/repositories.json`](registry/repositories.json) declares each active, non-fork, non-archived repository's archetype, risk profile, lifecycle status, exceptions, and sole-developer contract.
- [`profiles/archetype-profiles.json`](profiles/archetype-profiles.json) defines inherited controls for software, data, documentation, typesetting, research and infrastructure profiles.
- [`managed-files/manifest.json`](managed-files/manifest.json) separates centrally managed material from repository-owned context.
- [`scripts/audit_estate_conformance.py`](scripts/audit_estate_conformance.py) measures live conformance and reconciles the bounded status section of the central issue.
- [`schemas/verification-receipt.schema.json`](schemas/verification-receipt.schema.json) defines evidence from a one-command validation harness.

The posture is deliberately compatible with one maintainer: zero mandatory human approvals, no CODEOWNERS dependency, automated low-risk dependency updates only after stable checks, and protection against deletion and non-fast-forward changes where supported.

## Safe rollout

The scanner reports drift before managed-file synchronisation or ruleset activation. Lifecycle, licence, publication and canonicalisation decisions stay `review_required` until evidence supports them. See [`docs/continuous-conformance-standard.md`](docs/continuous-conformance-standard.md).

## Research experiment evidence

The [research experiment evidence standard](docs/research-experiment-evidence-standard.md) binds versioned inputs, pipeline, attempts, outputs and editable BPMN/Mermaid/ER sources. F04 owns central qualification; consumers adopt by reviewed revision-pinned PRs, not blanket rollout.

## Modular reasoning

The [Rust-first reasoning standard](docs/neurosymbolic-standard.md) defines
shared evidence boundaries, backend selection and consumer qualification.
[evidence-gate](crates/evidence-gate) reuses rcagent's existing DM02 disposition
semantics. Archived repositories are excluded from rollout.

## Scientific/native ecosystem

The [scientific/native profile](docs/scientific-native.md) coordinates ownership,
frontier dependency qualification and resource evidence without replacing local
numerical gates. Delivery is tracked in [Conductor](conductor/index.md).

## Merge conflict preparation

The [merge conflict workflow](docs/merge-conflict-workflow.md) provides native
Git previews and bounded structural JSON proposals from one central tooling
installation. Its [batch command](docs/merge-conflict-workflow.md#central-batch-preparation)
processes up to four explicit isolated repositories per run, preserves separate
private receipts and reports partial results as incomplete. Consumer clones do
not need copies of the tooling. Candidate preparation does not activate a remote
writer, enroll repositories or admit a model for inference.

## Automatic PR branch updates

[Auto-Update PR Branches](.github/workflows/auto-update-prs.yml) runs every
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

Offline regression tests exercise the workflow with a simulated GitHub CLI:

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

### Configure `GH_PAT` only for separately approved access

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

### Maintenance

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

## Optional FAIR research software assessment

The [FAIR research software standard](docs/fair-research-software-standard.md) defines an **opt-in advisory** profile for active public scientific libraries and reusable research methods. The [policy](profiles/fair-research-software.json) and optional `fair_software.enabled` registry field preserve disabled-by-default semantics; an automated howfairis assessment is not a certification, release gate or substitute for separate ARDC and reproducibility evidence.

## Privacy and secret scanning

The [privacy and secrets standard](docs/privacy-secrets-standard.md) defines a
shared pinned Gitleaks/Presidio action, isolated scanner dependencies and
value-free findings. It supplements existing repository controls and distinguishes
configured workflows, executed scans and unsupported content. The
[local commands](privacy/local-hooks.md) support checks before commit or push;
hooks require installation in each working clone.

The [rollout track](conductor/tracks/privacy_secrets_rollout_20261110/index.md)
records implementation and aggregate deployment evidence. Its inventory includes
active forks as well as owned projects; archived repositories remain separately
accounted for. Private repository details are not published here.

## Grype dependency and release scanning

The [Grype rollout](docs/grype-rollout.md) supplies checksum-pinned vulnerability
scanning for resolved SBOMs and immutable image candidates, with advisory PR
findings, critical release gates and retained tool/database evidence. Consumer
publication and existing qualification gates remain separate.

## Community and repository bootstrap

The [community/bootstrap standard](docs/community-bootstrap-standard.md) defines
versioned applicability, inherited account defaults, local overrides and starter
requirements. Its [policy](profiles/community-bootstrap.json),
[applicability schema](schemas/community-bootstrap-declaration.schema.json) and
[offline auditor](scripts/audit_community_bootstrap.py) are maintained here.
Shared forms and community policies live in
[edithatogo/.github](https://github.com/edithatogo/.github); language-specific
setup and working directories live in the [seven consolidated starters](templates/README.md).

This increment has a [separate delivery track](conductor/tracks/community_bootstrap_20261115/index.md).
A valid file or successful snapshot audit does not establish a hosted run,
active provider, enabled setting or estate-wide rollout.

The [Community Standards file gate](docs/community-bootstrap-standard.md#continuous-community-file-gate)
provides a small consumer CI check using the same auditor. It checks effective
community file bodies and templates, plus a nonempty local licence file, through
the [shared action](.github/actions/community-standards/action.yml). The full
17-control bootstrap policy remains unchanged.

## Installation and development

The [interface and build index](docs/delivered-interfaces-and-builds.md) connects
the source commands, reusable workflows and exchange schemas to their
contracts, and identifies optional image and unqualified adapter boundaries.

Use the repository's qualified **Python 3.15.2** runtime. The commands below use
a POSIX shell; on Windows use the corresponding `.venv/Scripts/python.exe`
interpreter and set `PYYAML_FORCE_LIBYAML` in the shell environment.

```sh
python3.15 -c 'import sys; assert sys.version_info[:3] == (3, 15, 2), sys.version'
python3.15 -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check --only-binary=:all: --require-hashes \
  -r tooling/estate-evidence-requirements.txt \
  -r tooling/community-bootstrap-build-requirements.txt
PYYAML_FORCE_LIBYAML=0 .venv/bin/python -m pip install --disable-pip-version-check \
  --no-build-isolation --no-deps --no-binary=pyyaml --require-hashes \
  -r tooling/community-bootstrap-requirements.txt
.venv/bin/python -m pip install --disable-pip-version-check --no-index --no-deps --no-build-isolation \
  'models-lang-decisions @ git+https://github.com/edithatogo/models_lang.git@ae72bcc2c39e2ea91319af5b11e29d69547ec987'
```

The parser is built from a hash-verified source distribution with its native
extension disabled; its build tools are pinned separately. It changes policy
tooling only. Consumer language/runtime pins remain repository-owned.
The last command installs the reviewed first-party, standard-library-only native
decision contract from its immutable source revision. It adds no model runtime
or model assets; the existing wheel/source dependency pins remain unchanged.

Run the one-command policy test suite from the repository root:

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
```

The suite reports optional Presidio/Gitleaks capability skips when those isolated
tools are not installed. Such skips are not executed scanner evidence. See
[CONTRIBUTING.md](CONTRIBUTING.md) for the additional schema, privacy and hosted
checks applicable to a change.

## Usage: audit a repository snapshot

Supply a checkout of the consumer, an independently captured public account
defaults checkout, and JSON metadata describing observed GitHub settings:

```sh
.venv/bin/python scripts/audit_community_bootstrap.py \
  --repository-dir /path/to/consumer \
  --defaults-dir /path/to/account-defaults \
  --metadata /path/to/observed-settings.json \
  --policy profiles/community-bootstrap.json \
  --output /path/outside-checkouts/community-report.json
```

The [standard](docs/community-bootstrap-standard.md#snapshot-audit-and-evidence)
documents the metadata and result states. The auditor reads local snapshots,
does not fetch repositories or change GitHub settings, and keeps unavailable
evidence explicit. Keep reports concerning private repositories private.

## Security, support and rights

Report vulnerabilities through the affected repository's private route described
in [SECURITY.md](SECURITY.md). For help and contribution questions, see
[SUPPORT.md](SUPPORT.md), [CONTRIBUTING.md](CONTRIBUTING.md) and the
[Code of Conduct](CODE_OF_CONDUCT.md).

Central standards tooling uses the existing [Apache-2.0 licence](LICENSE).
Imported starters retain their [scoped MIT licences](templates/README.md#licences);
publication imports retain the rights notices in each `publishing/` directory.
Use [CITATION.cff](CITATION.cff) for citation metadata. These statements do not
assign a licence or supported-version promise to other repositories.
