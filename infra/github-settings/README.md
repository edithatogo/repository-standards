# GitHub settings and rulesets (OpenTofu)

This module adopts the existing `edithatogo/repository-standards` settings with
zero intended live settings change. It owns exactly these existing resources:

| Resource address | Import identity | Observed numeric identity |
| --- | --- | --- |
| `github_repository.repository_standards` | `repository-standards` | `1318044577` |
| `github_repository_ruleset.main` | `repository-standards:29688322` | `29688322` |

The default-branch ruleset is named `f02-default-branch-protection`. Its three
required checks (`policy-gate`, `Analyze (actions)`, and `Analyze (python)`) stay
strict and bound to GitHub Actions app `15368`. Squash-only merges, resolved
review threads, zero mandatory human approvals and no bypass actors are
preserved. The separate release-tag ruleset `29690331` is outside this module's
ownership. Numeric postconditions and `prevent_destroy` reject identity drift
and destructive plans; they do not replace fresh live observation.

## Source validation

The existing `OpenTofu Validate` workflow uses OpenTofu `1.13.0`, GitHub provider
`6.13.0`, the checked-in provider lockfile and these native commands:

```bash
tofu fmt -check -recursive infra/github-settings
tofu -chdir=infra/github-settings init -backend=false -lockfile=readonly
tofu -chdir=infra/github-settings validate
test_dir="$(mktemp -d)"
trap 'rm -rf "$test_dir"' EXIT
cp infra/github-settings/{main.tf,versions.tf,.terraform.lock.hcl} "$test_dir/"
cp -R infra/github-settings/tests "$test_dir/tests"
tofu -chdir="$test_dir" init -backend=false -lockfile=readonly
tofu -chdir="$test_dir" test
```

The native tests use a mocked provider and plan-only runs to check the received
policy and reject incorrect resource identities. OpenTofu 1.13 cannot mock import
blocks, so these tests use a temporary copy of the same resource configuration
without `imports.tf`; full validation and live inspection use the actual import
blocks. Tests need the real provider schema but no GitHub token. They establish
configuration behavior, not live
import, backend durability, lock effectiveness or observed zero drift.

The same workflow runs a bounded live inspection on received default-branch
pushes, default-branch manual runs and a weekly schedule. The inspection job uses
the same-repository `GITHUB_TOKEN` with only `contents: write`. This is a
content-write-capable credential: the [pinned provider documentation](https://github.com/integrations/terraform-provider-github/blob/v6.13.0/docs/resources/repository.md)
requires that permission even for merge-setting reads. It grants no repository
administration write permission and needs no PAT, separate App credential or
new App grant. The workflow and helper bind the exact repository slug and numeric
ID; the helper also requires a trusted Actions event on `refs/heads/main`.
Checkout does not persist credentials. The fixed helper performs only API reads,
imports into disposable state and native planning.

`inspect_settings.py` copies the four fixed configuration
files to private `RUNNER_TEMP` storage, imports the two existing resources into
disposable local state, and saves a normal native plan. These imports change only
that temporary state; no settings apply command exists in the inspection path.
Only an allowlisted JSON summary is retained. Raw logs, state and plans are
deleted with the temporary directory. Native exit `2` reports drift and fails
the job; inaccessible resources, unexpected identities and incomplete evidence
remain unknown. A successful observation covers only the declared settings;
permission-filtered `security_and_analysis` is explicitly not assessed.

Each resource summary includes `changed_public_attributes`: sorted top-level
setting names from a fixed public allowlist, never their values or nested paths.
`unassessed_change_count` counts other changed top-level attributes, including
unknown or sensitive changes. An empty name list with a nonzero unassessed count
does not mean a clean plan. These diagnostics never change the native plan's
drift result. A restricted API response can omit merge settings that the provider
reads as false or empty; compare complete authorized metadata before treating a
reported mismatch as an intended settings change.

The inspection also makes one bounded read of the fixed repository endpoint
through the existing stdlib GitHub client, using the same job token passed as
`GITHUB_TOKEN` to OpenTofu. `repository_field_presence` contains only fixed
configured merge-field names in `present`, `missing` and `invalid` lists. A present
flag must be a boolean; a present title/message must be a nonempty string. Null,
wrong-type and empty values remain unobserved and appear in `invalid`. This checks
usable observation types, not enum policy. API errors and wrong repository
identities leave all three lists unknown; response bodies, field values and credentials
are never retained. Missing or invalid fields mark `access_outcome` as
`incomplete_repository_observation`. The original native exit `2` and its drift
actions remain recorded; even a native exit `0` cannot pass the job with incomplete
field presence. `drift_scope: native_provider_plan` distinguishes a provider plan
from a confirmed live-policy mismatch. This probe checks presence only and does
not assess hidden security settings or grant any settings-write permission.

One additional bounded GET checks actual `bypass_actors` field visibility on the
fixed ruleset. `ruleset_bypass_observation` reports only `status`
(`observed` or `unknown`), `field_present` and a fixed reason. It never retains
actor identities, counts or values. Missing, malformed or inaccessible fields
remain unknown; an omitted field is not an empty bypass list. GitHub
[documents conditional bypass visibility](https://docs.github.com/en/rest/repos/rules#get-a-repository-ruleset),
so a native ruleset no-op alone cannot establish a complete observation.
Unknown bypass visibility produces `incomplete_ruleset_observation` when the
repository fields are complete. Native plan actions and exit code remain in the
receipt: native exit `2` stays `2`, while native exit `0` with either incomplete
observation returns overall exit `1`. Independent authorized ruleset observations
can provide separate evidence; they are never injected into native state.

This hosted inspection provides actual live plan evidence when provider reads
are authorized. Its disposable state does not commission a durable backend,
qualify backend locking/restore, or transfer settings ownership from F02.

## Credential needed for complete observation

The existing credential paths have different capabilities:

| Existing path | Qualified scope and remaining limit |
| --- | --- |
| Same-repository job token, `contents: write` | [Run 53245146051](https://github.com/edithatogo/repository-standards/actions/runs/53245146051) observed all ten merge fields and a native no-op for both resources. The ruleset omitted `bypass_actors`, so the inspection correctly failed overall. |
| Estate audit App | Its broker requires exact read permissions, including `administration: read` and `contents: read`. [Run 53242548909](https://github.com/edithatogo/repository-standards/actions/runs/53242548909) did not observe the ten merge fields. This App is not a settings administrator. |
| Local PR and maintenance Apps | Their fixed roles grant content, PR, workflow or issue operations; none grants administration write access. |
| Connected GitHub read | A separate authorized observation can expose bypass actors. The connector does not supply a provider credential, and its response must not be substituted into native state. |

GitHub requires [write access to the ruleset](https://docs.github.com/en/rest/repos/rules#get-a-repository-ruleset)
to return bypass actors; its fine-grained ruleset update permission is
`administration: write`. That permission is absent from the built-in
[`GITHUB_TOKEN` permission keys](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idpermissions).
An existing, separately authorized App installation credential selected only for
repository `1318044577`, with `metadata: read`, `contents: write` and
`administration: write`, can satisfy these API capabilities. It remains
administration-write-capable even when this helper performs only reads, imports
and plans. An installation token can only [narrow permissions already granted to
its App](https://docs.github.com/en/rest/apps/apps#create-an-installation-access-token-for-an-app).
Do not expand the audit or PR Apps, add a PAT fallback, or claim that a successful
GET establishes complete field visibility.

The missing credential input is the existing App/installation identity and its
private credential location, with verified selected-repository scope and existing
permissions. Supply credentials only through the execution environment. Keep the
current job-token path until that input is available. Qualify any replacement
with the same token for both metadata probes and OpenTofu, actual bypass-field
presence and a native no-change plan; never inject a separate observation.

## Backend and writer commissioning

The checked-in local backend is a bootstrap boundary. No durable backend,
credentials or commissioned state are supplied by this repository. Do not call
the integration commissioned until the following evidence exists:

1. An existing, operator-owned state destination with a named owner, durable
   retention and restricted state access. A local backend is suitable only for
   one persistent operator host; an ephemeral hosted runner cannot provide that
   durability. For a remote backend, put its backend type in the ignored
   `backend_override.tf` and its non-secret location options in an ignored
   `*.backend.hcl`. Use that backend's documented credential environment, never
   committed tokens or credentials in plans or command arguments.
2. One active writer for these two resources. At commissioning, exclude this
   target's overlapping settings writes from both opt-in paths:
   `scripts/f02_apply_settings.py --apply` and
   `scripts/estate/enforce_version_rulesets.py --apply`; the latter also patches
   repository merge settings. Both default to dry-run. Preserve their read-only
   audits, independent ruleset responsibilities, and the F02 applicability and
   exception evaluation. Scheduled drift plans are read-only. GitHub
   Actions concurrency may serialize jobs, but does not replace backend locking
   or prevent another client from writing GitHub settings directly.
3. Backend-specific evidence that a second client contending for the same state
   cannot acquire a write lock while the first holds it. Keep locking enabled
   and bound waits with `-lock-timeout`; do not automatically force-unlock. Local
   state uses operating-system locks and cannot prove remote backend locking.
4. A protected state backup and a tested restore into a separate state location.
   Check state lineage, serial, exact resource identities and a read-only plan
   after restore. Keep raw state and saved plans private; they can contain
   credentials or other sensitive values. Never upload them as public CI
   artifacts. Use the chosen backend's documented recovery/versioning mechanism
   and native `tofu state pull`/`tofu state push` safeguards where appropriate.

If migrating an already initialized bootstrap state, acquire exclusive ownership,
take a backup, then use native `tofu init -migrate-state`. Do not overwrite an
existing state destination or substitute workflow artifacts for durable state.

## Import and actual drift qualification

`imports.tf` binds the existing identities. A native plan previews their import
without changing GitHub or committing imported state. Run from a private copy of
this directory with the commissioned backend configuration and authorized
provider credentials already available in the execution environment:

```bash
umask 077
mkdir -p private
tofu init -input=false -lockfile=readonly -backend-config="$SETTINGS_BACKEND_CONFIG"
set +e
tofu plan -input=false -lock-timeout=60s -detailed-exitcode -out=private/import.tfplan
plan_status=$?
set -e
case "$plan_status" in
  0|2) tofu show -json private/import.tfplan > private/import.tfplan.json ;;
  *) exit "$plan_status" ;;
esac
```

Exit `1` is an error. Exit `2` means the saved plan contains changes, which can be
the initial imports even when the remote resources have no update planned.
Inspect the native plan before commissioning. It must contain exactly the two
declared resource addresses and import identities, with no unintended creation,
update, deletion or replacement. Compare it to a fresh, complete authenticated
settings observation and record the source commit and lockfile identity. Missing
or permission-filtered fields are unknown, not evidence of disabled settings.
Do not suppress differences with `ignore_changes` or claim a mock test is an
actual drift plan.

For an existing state, save `tofu state pull` to a protected backup before any
state write. For a first import, verify and record that the backend destination
is empty; do not interpret an access error as an empty state. Once the exact saved
plan has passed the existing machine gates, apply that saved plan under the
single-writer boundary. Save a post-import state backup and run another normal
`tofu plan -detailed-exitcode`; require exit `0` before declaring adoption
complete. Compare authenticated live readback to the received policy. Then
schedule read-only plans against the same state and report drift through the
existing F02 evidence and Conductor path. Unexpected drift needs a new reviewed
saved plan; the observation job must not apply it automatically.

## F02 policy comparison

The initial import preserves the received three-check policy. The generic F02
renderer currently asks for two additional checks, `dependency-review` and
`privacy-and-secrets`, and includes an administrator bypass that the live rule
does not have. Keep these as explicit read-only policy differences with the
existing applicability and exception decision. Do not apply the generic payload
over this imported rule or add bypass actors during commissioning. Policy
convergence is a separate change with fresh evidence and a saved plan.

## Native references

- [Configuration-driven imports](https://opentofu.org/docs/language/import/)
- [State locking](https://opentofu.org/docs/language/state/locking/)
- [Backend configuration](https://opentofu.org/docs/language/settings/backends/configuration/)
- [Local backend locking and limits](https://opentofu.org/docs/language/settings/backends/local/)


## Partition 2: every registry repository

Self-maintenance partition 2 extends this module from `repository-standards`
alone to every repository in `registry/repositories.json`. Defaults (merge
settings, ruleset, bypass) are declared in `registry/github-settings.json`.
`repository-standards` keeps its imported singleton resources above; every
other registry repository is managed by the `for_each` resources in
`registry.tf` (imported `github_repository` merge settings plus an additive
`registry-main-protection` ruleset), so coverage is the whole registry.

The registry ruleset is additive: existing per-repository rulesets and
required checks are never removed or relaxed (no gate weakening), and no
required-check contexts are invented for repositories that do not report
them. `repository-standards` keeps its exact strict required checks. The
owner bypass is the built-in admin `RepositoryRole` (actor `5`) with
`bypass_mode = "pull_request"` only, never direct push; this supersedes the
"no bypass actors" note above.

`scheduled_apply.py` is the scheduled entrypoint: it inspects drift for
every registry repository first, then applies only when `GITHUB_APP_TOKEN`
(an app token) is present, inspection is complete, and drift exists.
Otherwise it runs plan/inspect only and never applies with the workflow
`GITHUB_TOKEN`. Incomplete inspection fails closed. Wiring the app-token
secret into the scheduled workflow is outside this partition's file scope
(`infra/github-settings` plus registry files); until then the scheduled run
remains plan/inspect.
