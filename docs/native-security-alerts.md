# Native security alert observation and completion

`scripts/security_alerts.py` extends F03 with selected native GitHub alert reads.
It reuses the existing bounded HTTPS transport and work-package resolver. The
existing estate workflow calls its observer; no scheduler, queue, database,
model provider, remote writer or alert-dismissal endpoint is added. The bounded
Hermes hygiene report remains an advisory overview, not this complete reader.

## Observation

```sh
python3.15 scripts/security_alerts.py observe --repository owner/repository
```

The existing scoped read credential is supplied through `GH_TOKEN`. This command
does not provision credentials or change GitHub security settings. Missing
permissions, disabled features, unclassified or changing data remain unknown.
Exit `0` means the requested inventories were read completely and consistently;
it does not mean zero findings. Incomplete observations return `2`.

The default output is an aggregate containing numeric repository identity,
source revision, digests, per-category counts and completeness. Individual
records require `--include-records` and belong in existing private coordinator
state, not public issues or artifacts. `--kind` selects `dependabot`,
`code-scanning` or `secret-scanning`; the default reads all three. `--limit`
defaults to, and cannot exceed, 1,000 alerts per category.

Every list follows validated native `Link` pagination, including Dependabot's
opaque cursors. A continuation cannot change API origin, endpoint, query scope
or `hide_secret=true`. Duplicate identities, repeated pages, exceeded bounds,
malformed responses and provider failures cannot produce a complete inventory.
Two complete projected inventories must agree and the default-branch source
must remain unchanged. These are bounded observations, not an atomic GitHub
snapshot; re-observe before acting.

Scope is all returned states on the selected repository's default branch for
code scanning, all returned Dependabot states, and the secret API's default
pattern set. GitHub requires explicit type filters for some generic secret
patterns; this reader does not claim those additional patterns are covered.
Closed history counts toward the inventory cap. Reaching that cap with a next
page holds completeness; it does not certify a complete open-alert queue.
Archived/disabled repositories and missing default refs remain held. Native
secret-scanning and push-protection enablement are separate setting evidence.

Secret list and single-alert requests always send `hide_secret=true`. Only
allowlisted identities, enumerated states/severities, timestamps and metadata
digests survive projection. Secret values, source locations, descriptions,
comments, snippets and raw provider bodies are neither output nor included in
fingerprints. Raw responses are transient memory only. Errors are fixed codes.
Known HTTP failures retain only a fixed `provider_http_STATUS` code so operators
can distinguish an API refusal from malformed observations without exposing its
body. A 403 alone does not distinguish access denial from rate limiting; a 404
can conceal unavailable access. Neither is proof that a feature is disabled.
The shared transport retains its request, byte and elapsed-time bounds.

Dependabot classification is `general`, `malware` or `unknown`. Native alert
classification is retained when supplied. Selected handoffs also consult the
exact native advisory type when classification is absent. Summary wording and
severity do not establish malware. Aggregate classification counts retain
unknowns; zero observed malware with unknown classification is not a clean
malware inventory. This is known-advisory intake, not behavioral malware detection.

### Hosted observation

Dispatch the existing `estate-merge-conflicts.yml` workflow on `main` with mode
`security_observe`. Its `security-observe` job reads only the central repository,
using the existing [estate audit credential wrapper](estate-audit-app-setup.md).
The fixed `security-observe` wrapper mode selects the configured authentication
mode; it never falls back to the workflow token. With `ESTATE_AUDIT_AUTH_MODE=app`,
the native `GITHUB_REPOSITORY` and `GITHUB_REPOSITORY_ID` must match the configured
owner and existing private repository-ID allowlist. The wrapper requests a token
for that one repository with Contents, Metadata, Code scanning alerts,
Dependabot alerts and Secret scanning alerts read access. It verifies the issued
scope and revokes the token after the observer exits. The existing F01 collector
continues requesting its original permission map and selected repository scope.

The dedicated App and installed grants must include the documented security
reads before this mode can run. Legacy App configuration remains valid for F01;
missing security grants fail closed before minting. Token mode still requires
an explicitly configured `ESTATE_AUDIT_TOKEN` with the corresponding native
alert read access and the same private repository-ID allowlist membership.
Its actual token grants are not inferred from configuration. Credential
configuration does not prove a complete live read.

The job uploads only the aggregate result, retained for 14 days. Its workflow
token has only Contents read access; neither reader mode writes or dismisses
alerts. It runs no issue or pull-request source. The existing scheduled
cadence also invokes it when `SECURITY_ALERT_OBSERVATION_ENABLED` is `true`;
first qualify a manual observation before enabling that opt-in. Both the source
and selected repository are fixed to the central trusted default-branch run.
Ordinary issue execution and repair/closure commissioning remain independent.

## Existing work-package handoff

```sh
python3.15 scripts/security_alerts.py prepare-handoff \
  --repository owner/repository --kind dependabot --number 123 \
  --source-sha FULL_CURRENT_DEFAULT_BRANCH_SHA --root /private/consumer \
  --manifest /private/consumer/conductor/work-packages.json \
  --dag /private/consumer/conductor/dependencies.json --package WP-01
```

Use the real observed source and existing package, not the placeholder above.
The resolver validates the selected manifest, dependency graph, context and path
ownership. The handoff binds their scope digest, the native alert identity and
version, source SHA and package ID. It contains no finding text or source path.
The existing coordinator must retain the expected handoff digest independently,
re-resolve the scope before dispatch and reconcile overlapping PR ownership.
The local scope is a validated declaration, not proof of remote acceptance.

Every handoff retains `security` and runtime/writer admission holds, with
execution, write and close authority explicitly false. It cannot be imported
as an actionable ordinary issue to bypass the issue lifecycle's security hold.
The existing qualified integrator selects the appropriate specialist task and
uses its current Conductor, independent review and receiving contracts.

## Native closure and separate completion evidence

`verify-closure` takes `--repository`, `--handoff`,
`--expected-handoff-sha256` and the intended receiving `--source-sha`.
For code scanning it also takes the native `--analysis-id`.
It reads native status and checks source ancestry and fresh readback; it never
PATCHes or dismisses an alert. The CLI can observe native closure but retains
incomplete acceptance until the existing qualified verifiers are connected.
There is deliberately no command-line switch for asserting verified evidence.

| Alert | Required native and external evidence |
| --- | --- |
| General dependency vulnerability | Native `fixed` state and timestamp, current source/ancestry and the existing receiving verifier. Dismissed and auto-dismissed are separate dispositions. |
| Code scanning | Native fixed alert, matching default-branch instance, and successful nonempty analysis at the exact receiving source with the same tool/category/environment. Existing receiving checks still apply. |
| Genuine secret | Native `resolved`/`revoked`, no currently active validity result, receiving verification, and independent owning-service revocation or rotation evidence. Source deletion and pattern deletion are insufficient. |
| Malware dependency | Dependency fix evidence plus an independent exposure assessment covering affected execution and required incident response. A version update alone is insufficient. |

The importable `verify_completion` accepts the trusted existing
`verify_evidence(binding, stage)` callback. Stages are `receiving`,
`credential_revocation_or_rotation` and `malware_exposure_assessment` as
applicable. The callback must perform actual native/service verification and
return the unchanged binding, stage, `verified: true` and the SHA-256 identity
of its private receipt. A worker assertion, supplied JSON boolean or receipt
digest by itself is not such a verifier. The binding includes repository,
alert, source, handoff and work-package scope identities; code scans also bind
the actual analysis receipt. False positives and accepted risks remain reviewed
dispositions and are not silently reclassified as fixes.

The function re-reads the native alert, source and applicable analysis after
verification. Reopened alerts, changed sources, missing evidence or inconsistent
bindings hold completion. Even a verified completion result grants no new
execution, writer, merge, dismissal or issue-closure authority. The existing
F03 commissioning and consumer-specific receiving requirements remain in force.

## Verification and API references

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -p test_security_alerts.py -v
```

The tests exercise multi-page reads, unsafe and repeated links, incomplete and
changing observations, values excluded from fingerprints, held scope-bound
handoffs, native state distinctions and evidence/readback failures. They use
synthetic provider responses; successful tests do not establish live access,
runner admission, service revocation or estate deployment.

- [GitHub Dependabot alert API](https://docs.github.com/en/rest/dependabot/alerts)
- [GitHub code-scanning API](https://docs.github.com/en/rest/code-scanning/code-scanning)
- [GitHub secret-scanning API](https://docs.github.com/en/rest/secret-scanning/secret-scanning)
- [GitHub global advisory API](https://docs.github.com/en/rest/security-advisories/global-advisories)
- [Existing work-package contract](work-package-standard.md)
- [Existing issue lifecycle](issue-lifecycle.md)
