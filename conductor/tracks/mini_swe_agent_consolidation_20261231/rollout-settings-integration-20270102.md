# LIB06 / LIB07 — existing rollout and settings integration

Owner instruction, 2 January 2027 (Australia/Brisbane): complete the existing
rollout and settings integrations. This increment continues AM-WP3 and AM-WP4;
it does not create another rollout controller or replace F02/F03 acceptance.

## Source and ownership

The implementation starts from received producer
`55da846222eedb2142f3a7ac6c3e2cc33cd69701`. LIB01, the bounded LIB02 canary,
LIB03's static runtime, and received LIB04/LIB05 are preserved. PyYAML remains
the workflow serializer. Renovate remains the dependency-update owner.

| Integration | Delivered behavior | Acceptance boundary |
| --- | --- | --- |
| LIB06 multi-gitter wrapper | Explicit public targets, bounded native traversal, collision preflight, per-target outcomes, independent repository/PR/head/tree observations and read-only receipt refresh | Native transport observations grant no receiving or rollback authority; unknown and partial results stay unsuccessful |
| LIB03 consumer assets | Separate consumer and immutable producer checkouts; native called-workflow identity; producer action/runtime/config/lock/registry delivery; policy/runtime comparison before run/publication | The public caller and actual execution are independently observed; successful bounded completion and correct-repair receiving remain open |
| Consumer interface | Exact caller/callee permissions and declared inputs/secrets; opt-in managed-file registration; allowlisted execution artifacts | Native consumer validation and correct repair/receiving are separate from process completion |
| LIB07 settings | Exact existing resource imports, live ruleset identity and strict checks, pinned native provider/CLI, native policy tests and scheduled read-only inspection | No live settings apply, durable backend, writer handoff or restore qualification is inferred |
| Estate intake repair | PR read permission plus numeric completeness diagnostics | Fresh 23-target intake and 110-repository collection receipts are retained; full conformance and aggregate publication have separate outcomes |

## Rollout observations

The wrapper continues to use multi-gitter for traversal and publication. It
reuses the existing GitHub client, pagination, identity predicates and bounded
subprocess cleanup. It records independently observed PR number, head, base,
tree, merge and rollback baseline. A successful native process does not conceal
per-repository failures. A missing response does not cause an automatic repeat
of writes. Receipt refresh remains read-only and keeps the bound candidate
identity through observation outages.

Native `--conflict-strategy skip` can still create a PR if another writer creates
the branch after preflight. Such an observation remains a branch conflict and
does not earn publication credit. Existing F03 reservation, protected receiving,
rollback and wave promotion remain authoritative. Interrupted wrapper execution
does not become a new resumable writer: the initial private incomplete receipt
and existing ownership/evidence path remain the recovery boundary.

The first consumer candidate is `edithatogo/physiology-medallion`, public numeric
repository `1517958168`. Its existing conflict observer, Python 3.12 environment,
hash-locked dependencies, native census/software checks, scientific readiness
register and concurrent FAIR/dependency work are preserved. The initial caller
qualification is a manual preview. No private/unfunded consumers or estate-wide
automatic writes are enabled by this source change.

## Settings ownership and import

The scaffold is bound to repository `1318044577` and existing main ruleset
`29688322` (`f02-default-branch-protection`). It preserves strict status checks
for `policy-gate`, `Analyze (actions)` and `Analyze (python)`, each bound to
GitHub Actions app `15368`, squash-only merging, zero required approvals and no
bypass actors. Release-tag ruleset `29690331` is outside this module's ownership.

OpenTofu `1.13.0` and GitHub provider `6.13.0` are pinned with the native signed
provider lockfile. The existing OpenTofu workflow validates the actual import
configuration, runs mocked policy tests against the same resources without
import blocks (a 1.13 compatibility requirement), and performs read-only live
inspection after received main changes, manual invocation and a weekly schedule.
Inspection uses disposable local state, imports only the fixed identities and
retains only an allowlisted summary. Native state, saved plans, credentials and
raw logs are not uploaded. Plan exit `2` remains drift and fails the job; access
failures remain unknown. No settings apply is invoked.

The durable backend identifier is not configured. Its locking, backup/restore,
exact-plan adoption and the handoff from `f02_apply_settings.py` therefore remain
commissioning gates. The F02 generic desired payload also requests two extra
checks and an administrator bypass; it is not the same as the received live
policy. An import-only no-change plan must not silently apply that different
payload or claim full F02 compliance. Permission-filtered security fields remain
unassessed in this inspection.

## Qualification and receiving

Behavioral tests cover per-target failure, collisions, ambiguous publication,
readback identity, observation outages, consumer/producer separation, preserved
publisher policy, receipt privacy and OpenTofu scope/drift handling. Generated
workflows must match all 39 pinned generation inputs. Native lint and the full
repository policy suite remain receiving gates.

Local signed-provider initialization passed. Provider-based validation and live
planning could not execute in the local environment because the provider's Unix
socket bind was denied before handshake. Hosted validation is required; that
local attempt produced no saved plan, imported state or provider API call.

Track metadata and the linked implementation PR record source qualification,
hosted checks, received producer identity and consumer observations separately.
AM-WP1's fresh bounded write cases, independent repair acceptance, dedicated App
commissioning and measured frontier comparisons remain open. No effectiveness,
code-reduction or estate-completion claim follows from these integrations alone.

## Received producer and first hosted observations

[Implementation PR #919](https://github.com/edithatogo/repository-standards/pull/919)
was received as `2b9f58832fdabc7f410259fba491d1ca44498788`. Its tree
`47eec92075a4736591ddcb1b7208069af3cddda4` equals the reviewed candidate tree.
The concurrent FAIR changes in #913/#915 were preserved. Hosted policy run
`53238132711` passed 5,531 tests in 419 modules, with zero failures/errors and
179 explicit skips. Native OpenGrep reviewed 781/781 Python files with the
unchanged received catalogue and no new finding fingerprints. The local full
suite's unchanged Unix-socket contract failure remains recorded separately.

Hosted OpenTofu run `53238132703` passed actual configuration validation and
three mocked policy cases. Received-main inspection `53238661282` imported
both fixed resources and observed native tool versions. The main ruleset was
`no-op`; the repository resource proposed an `update`, so plan exit `2` and the
job failure correctly retained drift. No settings apply occurred. Artifact
`18441795954` has SHA-256
`d8bcf462d11ed79c7c72d8c12347ba80fc842fba768774c6e3d9ee44c65645d5`.
Repository drift must be resolved before a no-change baseline is claimed.

The pinned first-consumer caller is tracked by
[physiology-medallion PR #6](https://github.com/edithatogo/physiology-medallion/pull/6).
Its isolated local environment passed 92 native software tests and preserves the
consumer's original Python 3.12.16 lock. The consumer was received as `ebf93b828680e5c49974e779b31fb1ed09e63467`;
its tree `9d38e0c37e4f02ecf0928a89cee079010c645b92` equals the reviewed
candidate. Hosted Census contracts and Software contracts passed. The BIDMC
research failure matches the original timestamp-integrity failure on the
unchanged baseline; all 13 frozen research inputs remained identical. CORA120
source intake succeeded while scientific/publication acceptance stayed held.

Manual dry-run preview `53239502065` is bound to that consumer commit and the
received producer `2b9f58832fdabc7f410259fba491d1ca44498788`. Consumer receiving
and actual execution are recorded separately from independent repair acceptance.
The preview used all 12 configured steps and returned `LimitsExceeded`; publication
was skipped. The cleanup and allowlisted execution-summary steps succeeded.
Artifact `18441319459` has SHA-256
`ea3060e22b3293e672c102c551e687320633b8f478359e74e9bace372e346bc4` and
binds both source revisions, the fixed consumer ID, `dry_run: true` and the
unsuccessful outcome. This verifies delivery, execution and failure evidence;
it does not qualify successful maintenance or authorize estate expansion.

Received-main estate run `53238661240`, inventory job `164868541463`, succeeded.
Its intake receipt bound producer `2b9f58832fdabc7f410259fba491d1ca44498788`
and observed all 23 public targets with zero unknown outcomes, inventory skips
or failures. Both write and model authority remained false. Artifact
`18441935781` has SHA-256
`11dd916ec7450baa44222ff7a5bbe24a25be93cbe8df8ec721c3bd456930f947`.
The previous failed run and its incomplete observations remain historical
evidence; this fresh run verifies the repaired intake path.

The same run's later `reconcile-estate` job `164870642008` stopped at
`audit_public_scope_unavailable` before App token issuance or estate policy
evaluation. That credential-broker source was unchanged and passed in the
preceding run. The exact provider cause is unobserved. Aggregate publication
was skipped, so the successful intake receipt does not establish a fresh
estate-wide conformance aggregate.

## Completing native transport and settings observation

The existing estate workflow now includes an explicit, default-off
`native_rollout_preview` manual mode. It runs the full multi-gitter wrapper
against only the public physiology-medallion consumer, with concurrency one,
a 900-second native limit, a run-specific branch and read-only contents/PR
permissions. The checksummed native release executes a fixed disposable-clone
fixture that refuses non-dry-run execution. Ordinary estate collectors and
publishers are skipped only in this mode. A real `previewed` receipt and
independent readback are required; release version/help output is insufficient.

[Native preview run `53242701072`](https://github.com/edithatogo/repository-standards/actions/runs/53242701072)
passed at received source `f87f341aa1d62cfd14ebc3949790e60186d86964`,
job `164888836189`. It executed pinned multi-gitter `0.64.0` through the full
existing wrapper and returned `previewed`, exit `0`, `apply: false` and
`authority: observation_only`. Artifact `18443934018` has SHA-256
`5d697067a6e119701eef7836fa6fa309aa8f781caa63e8b70250a419dda6d77e`.
Independent before/after reads confirmed consumer main
`9a95fac689cef41a9e26df40d9f85a8ca5f8aea6`, its tree, all nine branches
and the two existing open PRs were unchanged. The run-specific branch remained
absent and no preview PR existed in any state. The normal collectors and
publisher were skipped. This qualifies the fixed public dry-run; publication,
rollback and correct-repair receiving were not exercised. The workflow, wrapper
and fixture bytes are unchanged at received settings revision `500f5b5`.

The preceding ordinary estate run `53242548784` completed collection for all
110 repositories in its declared public scope. Its aggregate remains
`not_certified`, retaining failures and unknowns. Artifact `18442633690` has
SHA-256 `d06d2eefcebfe48ed59c6fe185b9fb186481cd729104f82e73df06cc9b38d0d0`.
The separate publisher job `164884335546` failed with
`aggregate_issue_reconciliation_unavailable`. The exact first failing operation
is unconfirmed; the receipt had also expired before that publisher step. This
fresh collection result does not erase the earlier unavailable collection or
claim a successful aggregate publication.

The read-permission App experiment was received in
[PR #920](https://github.com/edithatogo/repository-standards/pull/920) at
`f87f341aa1d62cfd14ebc3949790e60186d86964`. Received-main settings run
`53242548909` imported both fixed identities but could not observe any of the
ten merge-setting fields. The native plan proposed eight public setting changes
and one unassessed change; repository action `update`, ruleset action `no-op`
and exit `2` remain recorded. App issuance and revocation succeeded. Artifact
`18441809696` has SHA-256
`4d60e208bd419db749a4fee3e46ccce635e698766a45ef392f4379e8203f0a54`.

The [pinned provider documentation](https://github.com/integrations/terraform-provider-github/blob/v6.13.0/docs/resources/repository.md)
requires `contents: write` for GitHub App reads of merge settings. Inspection
therefore uses the repository's short-lived job `GITHUB_TOKEN` with that sole
declared permission. This credential can write repository content; the fixed
helper performs only read, import and plan operations and does not apply settings.
It requires no PAT or new App grant. The unsuccessful `settings-inspect` broker
extension is removed; existing audit/security behavior and signing are preserved.

The same token must observe all ten merge-setting fields with valid basic types.
Missing, invalid or unavailable fields keep observation incomplete even when
the native plan reports no changes. Native drift/actions remain recorded. Public
diagnostics expose only fixed setting names and counts. GitHub also
[conditions ruleset bypass visibility on write access](https://docs.github.com/en/rest/repos/rules#get-a-repository-ruleset).
A fresh independent read through the existing authenticated connection observed
`bypass_actors: []` for ruleset `29688322`; that observation does not establish
workflow-token visibility and must not populate native provider state. Complete
settings commissioning requires explicit visibility evidence, the durable
backend and writer handoff.

PR #920 preserved concurrent dynamic-versioning PR #918 and passed the combined
hosted policy gate `53242112282`: 5,559 tests in 420 modules, zero failures/errors/
timeouts and 179 explicit skips. Artifact `18443256103` has SHA-256
`1fa919bc9fa409f61c76b320971f878036186c2b3a672d32c32330e7dd92d3ff`.
Received tree `f0f510c24634a19275ac7c9887c404f4dafe241d` equals the reviewed
candidate. OpenTofu validation, native Python security and required CodeQL checks
also passed before normal protected receiving.

The producer's documentation-checker run `53238595886` also emitted a valid
execution-only artifact. It returned `TimeExceeded` after five of six steps
and skipped publication. Its native workflow and initial checkout revision are
PR merge ref `be83c348e72f189b46e12ea69ef761f3ae2818c3`. Artifact
`18441963102` SHA-256 is
`dfff6a1232eb270061ca7e68a34e1a3c5b42a451c67afe38a041472171a1e548`.
Deterministic policy success does not turn either bounded agent failure into
maintenance acceptance. These remain AM-WP1/AM-WP3 qualification inputs.

## Supported settings observation received

[PR #922](https://github.com/edithatogo/repository-standards/pull/922) was received
through normal protected squash as `500f5b51ffce9da289f39ff3d3a0517871247270`.
Received tree `25b7c9c87fa7b6c80b9dee64f070275ea5bd9497` matches the reviewed
candidate and tested merge tree. The full policy run `53244338717` passed 5,555
tests in 420 modules with zero failures/errors/crashes/timeouts and 179 skips.
Artifact `18444071406` has verified SHA-256
`e285f2b468733c393347e1a9bcf2df05b9569417494b1733d8e12d2f4f3d02be`.
Required CodeQL, native OpenTofu validation and Python security also passed.

Received-main [settings run `53245146051`](https://github.com/edithatogo/repository-standards/actions/runs/53245146051)
passed native validation, three policy cases and 20 inspector tests. The actual
job token observed all ten merge fields with zero missing or invalid fields.
OpenTofu `1.13.0` and GitHub provider `6.13.0` imported both exact resources and
planned two no-ops, native exit `0`, no changed public attributes and zero
unassessed changes. Artifact `18443787645` contains only `inspection.json`;
its verified SHA-256 is
`df9ed43f959cff8eefd22e4e73cb2f8ff9562d604f806a9f929e7baf08810150`.

The overall inspection still failed with exit `1` and
`incomplete_ruleset_observation`: GitHub omitted `bypass_actors` from this job
token's response. Its value remains unknown under that credential. The separate
authenticated empty-list observation is retained without supplying state to the
provider. The earlier permission-filtered merge drift is resolved; complete
ruleset observation remains a commissioning gate.

The signed-in repository Actions variables page contains eleven variables and
reports no environment variables; none identifies a durable settings backend.
The checked-in backend remains local bootstrap state, and no local backend
override or settings backend configuration is present. This does not rule out an
operator-owned backend elsewhere. Its type and non-secret identifier are needed
before persistence, locking, backup/restore and settings-writer handoff can be
qualified. No settings apply, new App grant or paid provider call was performed.

The concurrent local-first gh-aw evaluation, introduced by #916, failed on PR922
in run `53244338753`. Local model health and MTP checks passed; the safeoutputs
MCP gateway initialization returned HTTP `404` before candidate evaluation began.
The affected workflow, engine, setup and action-lock files are unchanged by
PR922. No separate base execution was requested, so the underlying authentication
or protocol cause remains unproven. The failed attempt is retained for the
existing evaluation lane's repair and qualification; it does not supply a code
review or change the deterministic receiving results.
