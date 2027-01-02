# Library replacement decisions for autonomous maintenance

Assessed 1 January 2027 against
`cfc230326350d48b10c40c628dcfc8adede6af64`. The 2 January LIB01-LIB05 records
distinguish implemented source, bounded canaries and their remaining receiving
or rollout gates. LIB06/LIB07 source integration is recorded separately from commissioning; LIB08-LIB11 remain scoped evaluation decisions.
They implement the owner's
request to reduce custom code and increase demonstrated effectiveness using
Ponytail. The [qualification record](autonomous-maintenance-qualification-20270101.md)
defines AM-WP1–AM-WP4, ownership, receiving and comparative acceptance. Track
readiness remains in [metadata.json](metadata.json).

## Decision rule

First question whether the behavior is needed; then reuse existing code, stdlib,
native platform and approved dependencies before introducing a new component.
For every replacement, identify the actual function/callers being removed and
the contracts retained. Compare deleted custom source with added adapters,
configuration, tests, dependency closure and service operation. Count generated
copies separately from generator source. Measure after implementation; the older
40–55k-line catalogue is a historical inventory, not a deletion commitment.

Do not delete policy, provenance, completeness, privacy or receiving validation
because an upstream tool performs transport, parsing or scanning. A transitive
package in an isolated lock is not an approved direct dependency for every lane.
Retain runtime compatibility, licenses, immutable pins, offline fixtures and
ordinary protected reception. This assessment introduces no paid review, model
or service entitlement.

## Ranked replacement backlog

| ID | Decision | Concrete replacement boundary | Package |
| --- | --- | --- | --- |
| LIB01 | Implemented and independently qualified; protected receiving tracked below | Replaced the 83-line normalizer with pinned Python `json5==0.18.0` and a 23-line policy adapter. The graph lane is Python-only. | AM-WP1/4 |
| LIB02 | Bounded canary qualified; production migration gated | SHA-pinned `peter-evans/create-pull-request` passed signed create/update/replay, exact tree readback, protected receiving and post-receiving no-change. Zero ordinary publishers replaced; retain admission and receiving outside the action. | AM-WP3 |
| LIB03 | Static runtime received in #907 | Keep PyYAML, use tested static Python/shell helpers and deterministic generation; consumer delivery remains under AM-WP3. | AM-WP1/2 |
| LIB04 | One implemented and hosted-qualified observation boundary | SHA-pinned `github-script`/Octokit observes repository activity and paginated open PRs. Python API and publisher paths retain their existing implementations. [Source and receiving](api-schema-standardization-20270102.md). | AM-WP2/3 |
| LIB05 | Eleven production callers standardized | The shared existing `fastjsonschema` compiler enforces an explicit compatible subset; semantic/provenance checks and distinct full-dialect lanes remain. [Source and receiving](api-schema-standardization-20270102.md). | AM-WP2/3 |
| LIB06 | Source integrated; public consumer acceptance pending | Reuse multi-gitter and Renovate for generic repository traversal and dependency updates; retain receiving-policy modules and add per-target outcomes. | AM-WP3 |
| LIB07 | Source integrated; durable commissioning pending | Use OpenTofu/GitHub provider for imported settings CRUD and drift; retain F02 policy evaluation, exceptions and applicability. | AM-WP4 |
| LIB08 | Qualify existing state/evaluation primitives | Shared checkpoint interface over appropriate existing stores; reuse maintenance metrics and F04/F06 evaluation/admission. Existing promptfoo may supply trusted offline provider/assertion plumbing. | AM-WP2/4 |
| LIB09 | Bounded test-only canary | Hypothesis stateful tests for recovery, lease, deduplication and transition sequences; preserve a small independent reference model and replayable fixtures. | AM-WP2/4 |
| LIB10 | Optional narrow parser canary | `packageurl-python` for PURL syntax/normalization shared by graph and SBOM adapters, if fixtures demonstrate net improvement. | AM-WP4 |
| LIB11 | Conditional service decision | DBOS only after demonstrated cross-process recovery need and an owned persistent database; Temporal only if an existing service/distributed requirement justifies its workers and control service. | AM-WP4 |

## Measurements and obligations

### LIB01 — JSON5 parsing

The handwritten normalizer is 83 function lines and its parse adapter 9 lines at
the assessed source. A read-only functional probe found that a valid JSON5 string
containing a comma followed by a closing brace loses that comma during trailing-
comma normalization. This establishes a parser-preservation defect, not evidence
that an estate configuration has already been corrupted.

The Renovate validation lock contains JavaScript `json5` 2.2.3 transitively;
promote or expose it through an explicit qualified boundary before direct use.
The [JSON5 reference implementation](https://json5.org/) supports the actual
grammar. The [Python implementation](https://github.com/dpranke/pyjson5) offers
duplicate-key rejection but adds a dependency and needs bounded timing/depth
qualification. Choose the existing Node boundary only where its runtime is
already appropriate; do not add Node to every Python-only job for this helper.

Acceptance: preserve literal strings, escapes and Unicode; cover comment markers,
trailing commas, duplicate keys, nonfinite numbers, truncated input and size/depth
limits. Define strict duplicate/nonfinite policy separately from syntax support.
Keep `audit_community_bootstrap.py`'s unsupported-JSON5 result unknown until the
parser and callers are qualified. A parser change must not silently broaden the
accepted privileged configuration contract.

### LIB01 implementation — 2 January 2027

The owner selected LIB01 first. The receiving base is
`1f4a2d766ebe606ac191fb8dc6d0993a50caa627`; one integrator owns the graph parser,
its tests, central tooling lock, graph workflow, preflight dependency allowlists,
graph documentation and these Conductor records. Independent reviewers are
read-only. Scope includes the exact preflight finding admission and its producer
receiving prerequisite; it does not activate other replacement candidates.

Selected `json5==0.18.0` from `dpranke/pyjson5`: Apache-2.0, a pure-Python wheel
with no runtime dependencies. Its wheel SHA-256 is
`7f79a2e2a37c4745dda5441f3b5fdee4eab6b127535a77878948921717c594ce`.
The graph workflow is Python-only; a Node bridge would add a runtime and couple
it to the isolated Renovate installation. The direct pin belongs in the existing
`tooling/estate-evidence-requirements.txt`, already installed by full-suite lanes,
with a hash-verified install added to the graph workflow.

Acceptance preserves literal content and structured preset extraction. Both
JSON and JSON5 reject duplicate keys and nonfinite values, including overflow.
Supported inputs are complete objects up to 64 KiB UTF-8 and 32 containers deep.
Oversize, recursion, syntax and unsupported-input outcomes remain explicit
`renovate_parse_error` observations; absent text is not a clean result. The
library has no per-call timeout; the existing workflow timeout remains the
wall-clock boundary. Bootstrap JSON5 remains unknown.

The exact comma-preservation regression failed twice against the base before
implementation. Candidate, native review and receiving evidence are recorded
as they complete in `metadata.json`; the broader AM-WP1–AM-WP4 gates stay open.
Rollback restores the previously received parser, lock and caller setup through
ordinary protected reception, retaining the historical failure evidence.

### LIB02–LIB04 — publisher and workflow generation

At the original assessment, `compile_aw.py` had 1,328 source lines: `_build_publish_script` spanned 226 and the
precheck builder 192. Those scopes overlap the proposals; they are not additive
deletion estimates. The publisher also owns comments, issues, labels, reviewers
and milestones, so only part belongs to a PR action.

LIB03 implements the owner's decision to retain PyYAML and extract executable
logic. The [2 January implementation record](static-workflow-runtime-20270102.md)
compares the actual post-LIB02 baseline (1,431 compiler lines) with the static
runtime and all 39 regenerated workflows. It preserves committed dependency
scan hydration, corrects literal GraphQL payload handling and records source
continuity, behavior tests and the remaining consumer-delivery gate. It adds no
dependency or workflow DSL and leaves LIB02's historical evidence intact.

[create-pull-request](https://github.com/peter-evans/create-pull-request) supports
stable branches, updating an existing PR, selected paths, body files, supported
commit signing, and PR/head/verification outputs. Current GitHub documentation
places `GITHUB_TOKEN`-generated PR runs in an approval-required state; push events
still do not trigger runs. Token identity and actual autonomous required-check
execution must therefore be qualified together. Conflict-resolution
publication needs its own base/head fixtures rather than assumed equivalence.

The owner-authorized [LIB02 canary](pr-publisher-canary-20270102.md) qualified
pinned v8.1.6 in the existing Setup Validator through implementation PR #903,
fixture PR #904 and hosted create/update/replay/no-change receipts. GitHub's
approval-required behavior was observed and the owner explicitly approved the
reviewed fixture's checks. Unattended checks remain unqualified. This does not
yet replace the eight ordinary publishers or qualify the action's force-update
path as compare-and-swap equivalent.

Required canary: repeated delivery updates only the owned target; source/base
movement invalidates stale validation; published head/tree readback matches the
accepted candidate; required checks execute; signing verifies where required;
protected reception succeeds. Preserve allowed paths, independent native tests,
stable operation identity, no duplicate PRs, receipts and existing cost limits.
An action's successful output does not establish repair correctness.

[PyYAML](https://pyyaml.org/wiki/PyYAMLDocumentation) already supplies structured
loading/serialization. The compiler's nested executable strings, rather than its
YAML representation, are the main complexity target. Keep deterministic generation,
trigger/permission/concurrency contracts, action pins and generated Bash parsing.
The current actionlint invocation disables its ShellCheck integration; do not
describe it as comprehensive shell analysis.

[github-script](https://github.com/actions/github-script) exposes Octokit REST,
GraphQL and pagination; retries must be configured explicitly. Pass variable
data through inputs/environment, not executable interpolation. Validate pagination,
bounded retry, unavailable-versus-empty observations, idempotent readback, redacted
errors and runner compatibility. The existing 653-line `_github_api.py` includes
host, timeout, strict-JSON and redaction contracts; an SDK does not replace them.

### LIB05 — schema validation

The [2 January implementation](api-schema-standardization-20270102.md) centralizes
all eleven production compiler callers, rejects unsupported schema features,
preserves local-only references and disables defaults. The security report's
line-requires-path rule now uses supported equivalent keywords. The policy lock
is unchanged. This adds a bounded shared policy adapter; source-line growth and
the new Octokit action dependency are recorded alongside the qualification.

The central evidence requirements already pin `fastjsonschema` 2.22.3 with a
wheel hash. [Upstream documentation](https://horejsek.github.io/python-fastjsonschema/)
describes drafts 04/06/07 and input-changing defaults unless disabled. Preserve
`use_default=False`, bounded strict parsing and local-only references where used.

`schemas/verification-receipt.schema.json` declares 2020-12, while
`verify_receipt.py` relies on supported common keywords. Inventory actual keywords
and enforce the supported subset; do not claim full 2020-12 validation. If required
features exceed that subset, compare a qualified direct `jsonschema` dependency
instead of silently weakening the schema. Identity, freshness, source completeness,
required-check inventory, aggregate consistency and authorization remain semantic
checks outside structural validation. Preserve frozen source contracts.

### LIB06–LIB07 — rollout and settings

The [2 January integration record](rollout-settings-integration-20270102.md) binds
per-target rollout observations, immutable consumer tooling delivery and the
existing OpenTofu import/drift workflow. Metadata separates source receiving,
public consumer execution and durable settings commissioning.

`fleet_rollout.py` is already a 96-line multi-gitter wrapper. Its aggregate exit
receipt does not supply target PR URLs, head SHAs, receiving results or rollback.
[multi-gitter](https://github.com/lindell/multi-gitter) can own generic clone/branch/PR
traversal; keep single-writer branch handling and never switch to replacement
force-push behavior to solve an ownership collision. The
[Renovate Actions manager](https://docs.renovatebot.com/modules/manager/github-actions/)
already owns routine action/workflow digest updates. Preserve immutable reviewed
producer refs, managed rollout inventories and target-specific receiving evidence.

`f02_enforcement_policy.py` is 3,786 lines of substantial policy/simulation logic;
the generic `f02_apply_settings.py` mutator is only 70 lines. OpenTofu does not
replace the former. Its existing scaffold needs
[resource import](https://opentofu.org/docs/cli/import/), backend-specific
[state locking](https://opentofu.org/docs/language/state/locking/), live-policy
reconciliation, backup and a reviewed plan before application. Current branch
deletion policy and `pr_cron_pilot.py` are already aligned to true; older prose
saying the caller requires false must be corrected. Strict-check drift and
ruleset identity need separate reconciliation.

### LIB08–LIB09 — state and evaluation

Current source counts are 290 lines for `agent_checkpoint_store.py`, 374 for
`maintenance_state.py`, 407 for `issue_lifecycle_coordinator.py`, and 1,696 for
`conductor_cycle.py`. A local SQLite interface does not replace the witnessed
private-ref journal or source-bound ledger's remote persistence and authorization.
Qualify digest verification on read, state transitions, concurrency, stale-source
refusal and recovery before migrating any caller or renewing frozen pins.

Reuse `maintenance_metrics.py`, `paired_maintenance_evaluation.py`,
`model_candidate_review.py` and `model_role_admission.py`. Preserve their synthetic
and provenance limitations; only the appropriate receiving/admission process can
promote independently measured results. `security/offline-ai/provision/promptfoo/`
already pins promptfoo 0.125.1; use that existing trusted offline functional harness
where appropriate, without claiming its mock path is real execution or adding
unapproved providers.

[Hypothesis stateful testing](https://hypothesis.readthedocs.io/en/latest/stateful.html)
generates action sequences and reduces failing examples. A bounded test-only
canary should exercise duplicate delivery, interruption, lost external responses,
lease expiry, same/different targets and workflow-version changes. Retain found
examples as ordinary regression fixtures. Follow the existing adoption path in
`docs/language-maintenance-assurance.md`; no second testing programme is needed.

### LIB10–LIB11 — conditional additions

[packageurl-python](https://github.com/package-url/packageurl-python) is a narrow
candidate for ad hoc PURL splitting/encoding in `build_dependency_graph.py`,
`grype_scan.py`, `cargo_lock_sbom.py` and `f05_wheel_inventory.py`. Test scoped
names, namespaces, percent encoding, qualifiers, subpaths and resolved versions
across existing SBOM formats. Preserve completeness and ecosystem exceptions;
do not replace the whole scanners or dependency graph.

[DBOS](https://docs.dbos.dev/architecture) offers durable workflow/queue machinery;
its [Python guide](https://docs.dbos.dev/python/programming-guide) recommends
PostgreSQL for production. [Temporal](https://docs.temporal.io/production-deployment)
requires production workers and a Temporal Service. Evaluate neither as a free
drop-in for ephemeral Actions storage. A concrete need, owned durable placement,
backup/restore, code-version compatibility, operating budget and rollback are
prerequisites. DBOS's similarly named Conductor service is unrelated to this
repository's pinned Gemini Conductor planning extension.

Neither framework makes arbitrary GitHub mutations exactly once. Preserve stable
operation identity, receiver idempotency where available, readback after an
ambiguous response, bounded retries and a hold when the effect cannot be known.
See [DBOS workflow guarantees](https://docs.dbos.dev/python/tutorials/workflow-tutorial)
and [Temporal activity semantics](https://docs.temporal.io/activity-definition).

Defer new agent runtimes, learned model routers and a new OpenTelemetry deployment
until a measured gap exceeds the current mini-SWE/receipt/admission architecture.
The existing Syft, Grype, OSV, pinact, actionlint and privacy integrations remain
useful; their invocation/completeness gaps are integration tasks, not grounds to
discard policy wrappers.

## Decision receipt required for each candidate

Record affected functions and callers, exact old/new pins, license/runtime closure,
retained contracts, fixture and hosted-canary results, source/receiving identities,
rollback, gross source removed and net supported surface. The decision is adopted,
retain existing, or deferred with a concrete revisit condition. Refresh measurements
after intervening PRs. No projected deletion is an achieved benefit.

Use the [paired qualification protocol](autonomous-maintenance-qualification-20270101.md#comparative-qualification-and-the-frontier-claim)
to test capability gains. A benchmark claim needs independently accepted repair
yield and resource/recovery evidence against a named pinned baseline; library
choice and generic repository-health scores cannot establish superiority.

### LIB01 qualification evidence

[Parser PR #901](https://github.com/edithatogo/repository-standards/pull/901)
contains the implementation; [producer PR #902](https://github.com/edithatogo/repository-standards/pull/902)
is its exact-source admission prerequisite. The prior 83-line normalizer and
9-line parse adapter became one 23-line adapter: 69 fewer custom parser lines.
Tests, input policy and the one direct dependency remain maintained surface.

All 33 graph tests passed on Python 3.15.1 and the scheduled graph runtime
3.15.2; 99 focused integration tests and the corrected preflight passed. Two
independent reviews accepted the parser and unchanged preflight helper/caller.
The complete proposed-producer native enforcement passed over 772 selected and
scanned Python files with zero skips and zero unresolved WARNING/ERROR
observations. All 147 observations remain retained, including 53 INFO.

The initial hosted parser policy run
[53209360186](https://github.com/edithatogo/repository-standards/actions/runs/53209360186)
passed. Its earlier local full suite ran 5,437 tests and retained two failures
and one error in the existing Unix-socket contract, where this executor denies
socket creation. The initial preflight YAML-scalar quoting failure was repaired
and its passing rerun retained. The initial hosted enrolled-security failure
[53209360232](https://github.com/edithatogo/repository-standards/actions/runs/53209360232)
is preserved as evidence that the old immutable producer rejected the changed
source. Final producer adoption requires fresh hosted enforcement and ordinary
protected receiving. PR merge records are the authority for received revisions.

The admission producer was received through
[PR #902](https://github.com/edithatogo/repository-standards/pull/902) as
`5fbecb61ddd3ab28bde58043415e6d74619f944e`. Its hosted policy run
[53209804019](https://github.com/edithatogo/repository-standards/actions/runs/53209804019)
passed all 413 modules: 5,431 tests, 179 skips, no failures, errors, crashes or
timeouts. The parser candidate adopts that exact received action revision.
The plan checkbox credits implementation and qualification only; the protected
merge result of PR #901 supplies parser reception and its immutable revision.
