# Renewable read-only estate audit credential

The existing **Estate conformance** workflow can run its collector with a fresh,
explicitly scoped GitHub App installation token on each invocation. This is
optional: the existing `ESTATE_AUDIT_TOKEN` mode remains available. Source
qualification does not establish that an App is installed, that credentials have
been configured, or that live F01 acceptance has passed.

The central security observer reuses this credential path through the fixed
`security-observe` mode. It requests only the current repository and its separate
alert-read permission map; it does not inherit the estate collector's broader
repository allowlist or Administration access.

## App configuration

Use the reviewed [registration configuration](../config/estate-audit-app.json)
for a dedicated private GitHub App owned by `edithatogo`. This JSON describes the
GitHub settings form; it is not an OAuth manifest exchange or a credential.
Disable webhooks and request no events, callback authorization, organization
permissions, user permissions or write permissions. GitHub supplies Metadata
read implicitly. The remaining repository grants are:

| GitHub setting | Access | Collector purpose |
| --- | --- | --- |
| Actions | Read-only | Workflow and scheduled-run history |
| Administration | Read-only | Branch protection |
| Checks | Read-only | Current commit check runs |
| Contents | Read-only | Default-branch commit identity |
| Commit statuses | Read-only | Current commit statuses |

Install the App on **Only select repositories**, explicitly selecting the
authorized owned public repositories to audit. Do not add private repositories
for this rollout. The wrapper rejects an
installation whose selection differs from the explicit expected setting, an App or installation with
unapproved permissions, a different owner, a mismatched App/installation ID, and a suspended
installation. Use a separate App from any PR writer.

After explicit owner approval, an installation may instead cover **All
repositories**. Set `ESTATE_AUDIT_INSTALLATION_SELECTION=all` to declare that
approved installation setting. The default remains `selected`; an unexpected
scope change fails before token creation. An all-repository installation includes
future repositories at the App boundary, but each workflow token still requests
only the separately configured numeric ID allowlist and its fixed read-only
permissions. The issued token must report `selected` scope with exactly those
IDs, and is revoked if scope or permissions differ. There is no automatic
installation-wide token fallback.

### Public collection and failed requests

The scheduled and manual central collection uses `--public-owner-only`.
Before signing, the wrapper intersects the operator's explicit ID allowlist
with a verified public owner inventory. Deleted or no-longer-public IDs cannot
be requested. Discovery never adds IDs to the grant. Empty or incomplete
intersections stop before signing. Issuance must match the narrowed set and
each returned repository must be public. The collector independently checks
the installation scope before probing controls. Revocation remains mandatory.

On an HTTP failure the public error code records the stage and numeric status.
For example, `audit_app_http_failure_token_issue_422` identifies the token
request. Check the selected IDs and read permissions against the installation.
For an identity failure check the App registration and installation identity.
For a revocation failure follow the operator's credential incident procedure.
Never log response bodies, installation IDs, selected IDs or credentials.
An App error does not select another credential. Keep the prior published
receipt until a new, complete public inventory is verified and attested.

### Optional native security observation

For the existing central security observer, add the following **read-only**
repository permissions to the same dedicated App, then approve the changed
permissions on its existing selected-repository installation:

| GitHub setting | API permission | Reader purpose |
| --- | --- | --- |
| Code scanning alerts | `security_events` | Native alert inventory and analysis reads |
| Dependabot alerts | `vulnerability_alerts` | Native dependency vulnerability and malware alert inventory |
| Secret scanning alerts | `secret_scanning_alerts` | Native secret alert inventory with literal values hidden |

The wrapper accepts exactly the base permission set above or the base set plus
all three security reads. Partial, additional or write grants are refused. The
base registration JSON remains suitable for F01-only use. F01 tokens retain
their original permission map even when the App has the optional security
grants. Security tokens contain only Contents, Metadata and the three alert
reads, and only the current workflow repository's stable numeric ID. That ID
must already be in the private allowlist; the wrapper cannot enroll a repository.

An App permission change is an administrative access change, separate from
source reception. Do not enable the scheduled security observer until its
manual run has complete native observations for all three alert families.

Record the App ID from its settings and the installation ID from its installation
settings. Record the selected repositories' stable numeric IDs in a private JSON
array. Do not infer these IDs from names or put private names/IDs in the public
repository. The token request supports **1–500 unique positive repository IDs**.
An empty, duplicate, malformed or larger list is rejected before signing or API
access; it is never truncated. More than 500 repositories requires a separately
reviewed extension, not an installation-wide fallback.

## Configure repository Actions settings

After source review and normal integration, configure these in
`edithatogo/repository-standards` → **Settings → Secrets and variables → Actions**.

| Setting | Kind | Value |
| --- | --- | --- |
| `ESTATE_AUDIT_APP_ID` | Repository variable | Dedicated App's numeric ID |
| `ESTATE_AUDIT_INSTALLATION_ID` | Repository variable | The authorized installation's numeric ID |
| `ESTATE_AUDIT_INSTALLATION_SELECTION` | Repository variable | `selected` by default; `all` only after explicit approval of the installation scope |
| `ESTATE_AUDIT_APP_PRIVATE_KEY` | Repository secret | Entire App-generated PEM private key |
| `ESTATE_AUDIT_REPOSITORY_IDS` | Repository secret | Private JSON array of the selected stable numeric repository IDs |
| `ESTATE_AUDIT_AUTH_MODE` | Repository variable | `app`, set last to select this mode |

The expected owner is bound to the workflow repository owner. The private key and
repository-ID allowlist are entered directly in GitHub's secret settings, never
in chat, source, issue comments or public run inputs. Generate and store the key
through the owner's secure setup; this repository contains no generated keys.

Leaving `ESTATE_AUDIT_AUTH_MODE` unset, empty or `token` selects the existing
`ESTATE_AUDIT_TOKEN` secret. An invalid App configuration never falls back to that
token, `GH_PAT` or the job's default `GITHUB_TOKEN`. To return to the existing
mode, select `token` and supply a separately scoped audit token. Fine-grained PATs
still have GitHub's documented private Checks limitation; additional writes do
not resolve that capability gap.
The fixed security mode also requires the native current repository ID in
`ESTATE_AUDIT_REPOSITORY_IDS` when using an explicit token. The wrapper cannot
introspect that token's complete grants; this mode does not claim that the token
itself is restricted to the observer's read-only behavior.

## Execution and secret handling

Only main-branch push, schedule or manual workflow events can use the App path.
The wrapper first verifies the App and installation identities and their read
permissions. It always supplies both the exact `repository_ids` list and the
fixed read-only permission map for the selected purpose in the token request. It verifies the issued
token's repository IDs, owners, permissions, selected scope and bounded expiry
before invoking the existing collector. It neither discovers installations nor
derives authorization from the mutable registry.

The wrapper uses the hosted Ubuntu OpenSSL executable for RS256 signing. The
private key is passed through a Linux memory-backed descriptor, never a named
key file, shell command, child environment or Actions output. JWTs, tokens, raw
remote errors and repository identities are not logged. No new Python package
or unpinned package installation is introduced. The existing hash-verified schema
tooling remains unchanged.

The collector runs in its own Python process, receives only the selected
audit token, and retains the existing private/public evidence boundary. F01
retains Python isolated mode. The fixed security child ignores Python environment
configuration and the user site while resolving its trusted sibling modules;
it accepts no caller-selected executable or extra command-line options. The
wrapper revokes a newly issued token on success, collector failure, scope refusal
or a handled termination signal. Collection is bounded to 40 minutes inside the
existing 45-minute job; security observation is bounded to eight minutes inside
its ten-minute job. Revocation failure fails the job and prevents acceptance.
Forced process termination or an unavailable revocation endpoint can prevent
immediate cleanup; the installation token still has GitHub's one-hour expiry.
Each subsequent run creates a new token. Rotate the App private key separately
using GitHub's App settings and repository secret settings.

## Live acceptance

Run **Estate conformance** from `main` after configuration. Verify the actual
credential-visible repository denominator, complete two-pass enumeration,
private-repository Checks access, unavailable/unknown observations, signed public
aggregate and bounded existing-issue publication. Inventory completeness is
limited to the explicitly selected credential-visible scope; it cannot prove
that the account has no inaccessible repositories or that every control passed.
New repositories always require an explicit token allowlist update. A
selected-repository installation also requires the corresponding App selection.

Retain the F01 acceptance gates until those live receipts exist. A successful
mock test, mint, collection or source merge alone does not close the full track.
The App does not update PRs, merge, remediate, change repository settings, or
activate F03/F06 production authority.

## Primary API contract

- [Installation identity and scoped token endpoint](https://docs.github.com/en/rest/apps/apps#create-an-installation-access-token-for-an-app): explicit repository IDs, permission reduction, maximum 500 IDs and one-hour expiry.
- [Installation token revocation](https://docs.github.com/en/rest/apps/installations#revoke-an-installation-access-token).
- [App JWT signing](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app).
- [Private check-run token support](https://docs.github.com/en/rest/checks/runs#list-check-runs-for-a-git-reference).

The rejected automatic installation-wide, inherited-permission fallback remains
removed. This explicit path must pass the existing source, security and hosted
gates independently; it adds no scanner suppression or acceptance waiver.
