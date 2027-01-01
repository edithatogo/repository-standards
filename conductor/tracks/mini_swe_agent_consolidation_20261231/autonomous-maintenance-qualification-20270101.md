# Autonomous maintenance: audit reconciliation and acceptance contracts

Date: 1 January 2027 (Australia/Brisbane). Audit source:
`e68d680ad5cde425ff2ac26dd69a50ec04249cea`; reconciled source:
`cfc230326350d48b10c40c628dcfc8adede6af64`, received in
[PR #893](https://github.com/edithatogo/repository-standards/pull/893).

This record incorporates the owner's autonomous self-maintenance audit into the
existing mini-SWE consolidation track. The [plan](plan.md) sequences the work;
[metadata](metadata.json) remains the sole mutable track-readiness record and
`scripts/sync_conductor_views.py` audits readiness and can render the registry. This document defines
scope and acceptance, not a second scheduler, ownership registry or status store.
The [library assessment](library-replacement-assessment-20270101.md) applies
Ponytail's existing-code, stdlib and native-platform preference to these contracts.

## Baseline and retained evidence

At the reconciled source, 39 generated agents contain 195 Bash steps. A parse-only
`bash -n` pass found zero syntax failures, crediting #893's repair of the seven
broken repository pre-gates. Parsing does not establish successful inference,
publication, receiving or consumer execution.

The pairing registry has 107 workflow mappings: 79 have standalone triggers and
28 are reusable-only. The escalation router subscribes to 40 standalone workflow
names on `main`. Its new set includes the core policy, source-quality and security
gates. The remaining 39 standalone workflows need explicit dispositions; deliberate
legacy exclusions must retain their own recovery owner. A mapping is not proof of
event delivery, and these source counts are not a semantic count of purely
deterministic capabilities. Recount after workflow additions such as the separately
owned Phase 7 harness work.

Integration update: [PR #894](https://github.com/edithatogo/repository-standards/pull/894)
received at `c2cbc6ff1388597ecf799cc0994315f6cf22ed29`. Its two new mappings
(`repo-standards-harness.yml`, `release-provenance.yml`) bring the census to 109:
81 standalone, 28 reusable-only, 40 subscribed and 41 unsubscribed standalone
workflows. The `main` filter and all 39 agents/195 syntactically valid Bash steps
are unchanged. Phase 7 source and its separate live/release acceptance are preserved.
The integration was subsequently rebased onto received
[PR #895](https://github.com/edithatogo/repository-standards/pull/895),
`567df106a99d8f07d9ab5609ca7e51ae82c48409`, preserving its Wave 3 additions,
Phase 7 source credits and existing track closure. Pinact source delivery is
separated from the remaining estate/template and external Renovate coverage task.

| Evidence | Source and observed outcome | What it establishes |
| --- | --- | --- |
| [4B dry-run 53114777347](https://github.com/edithatogo/repository-standards/actions/runs/53114777347), [9B dry-run 53114779917](https://github.com/edithatogo/repository-standards/actions/runs/53114779917) | Earlier representative dry-run successes retained by Phase 2 | Bounded dry-run execution only |
| [CVE write attempt 53140494764](https://github.com/edithatogo/repository-standards/actions/runs/53140494764) | `a67b01d886204cc0570c0cba54be935fc624dcee`; `LimitsExceeded`, 12/12 steps; publication skipped | Failed attempt, not a comment/label receipt |
| [Setup write attempt 53140497597](https://github.com/edithatogo/repository-standards/actions/runs/53140497597) | Same source; `LimitsExceeded`, 6/6 steps; publication skipped | Failed attempt, not an agent-created PR or merge receipt |
| [CVE 53146151696](https://github.com/edithatogo/repository-standards/actions/runs/53146151696), [setup 53146154436](https://github.com/edithatogo/repository-standards/actions/runs/53146154436) | `e68d680ad5cde425ff2ac26dd69a50ec04249cea`; preparation failed with shell exit 2 before inference/publication | Historical compiler regression, source-repaired by #893 |
| [PR #893](https://github.com/edithatogo/repository-standards/pull/893) | Compiler/generated files repaired, frozen OpenGrep prerequisite restored, priority router scoped to `main` | Source reception; fresh live acceptance remains separate |

Keep failed and successful attempts linked. Phase 5b cannot be accepted using the
two failed write attempts. Phase 5c's caller template and Phase 5e's settings/signing
source are implementation increments, not evidence of estate commissioning.

## Reconciled audit coverage

`G01`–`G12` below identify the **1 January audit**. The older `G1`–`G8` table in
[the specification](spec.md) describes the previous Phase 5 baseline and remains
historical evidence.

| Audit ID | Current source finding | Acceptance owner |
| --- | --- | --- |
| G01 | Seven malformed pre-gates source-fixed in #893; all 195 Bash steps parse. Real 4B/9B write and receiving evidence remains open. | AM-WP1 |
| G02 | The failed write runs had been cited as completed E2E acceptance; template/configuration delivery was conflated with commissioning. | AM-WP1 and AM-WP3 |
| G03 | Router covers a selected 40-workflow, default-branch subset. PR, reusable-caller and intentionally excluded paths need explicit dispositions. | AM-WP2 |
| G04 | At 12 active runs the router exits without persisting deferred work. Its bounded run query/error fallback and dispatch concurrency do not prove reliable delivery. | AM-WP2 |
| G05 | Dispatch lacks a complete source run/attempt/job/head and target contract; the fixer must check out the intended source rather than infer it from a PR diff. | AM-WP2 |
| G06 | Model submission and a diff gate do not establish independent native validation, required-check triggering, merge eligibility or accepted repair. | AM-WP3 |
| G07 | Some observation errors collapse to empty results; bounded alert/manifest inventories lack completeness evidence. Unknown must remain distinct from clean. | AM-WP2 |
| G08 | Advisory findings can occur in green runs; failure-only routing does not account for timeouts, startup failure, missing starts or cancellation. | AM-WP2 |
| G09 | All 39 agents write a temporary receipt, but the audited generated workflows have no artifact-upload step. Outcome/metrics/checkpoint integration remains unqualified. | AM-WP2 and AM-WP3 |
| G10 | A reusable caller exists, but producer assets, consumer worktree isolation, managed rollout and received consumer evidence are not established by that template. | AM-WP3 |
| G11 | OpenTofu validation is not live drift reconciliation; signing must be exercised with the intended identity and receiving policy. | AM-WP4 |
| G12 | Producer repair, storage migration and retirement need their own qualified paths. Existing frozen contracts and legacy recovery evidence must be preserved. | AM-WP4 |

Source anchors are `scripts/compile_aw.py`, generated `.github/workflows/agent-*.yml`,
`.github/workflows/deterministic-agent-escalation.yml`,
`config/workflow-pairing-registry.json`, `managed-files/templates/agent-fleet-caller.yml`,
`infra/github-settings/`, and `scripts/agent_checkpoint_store.py`. These are future
implementation surfaces; this integration changes Conductor documents only.

## Ownership and sequence

Each package has one integrator and one candidate branch. Inspect live overlapping
PRs before assigning the named paths; an active or held package does not release
its ownership. Parallel investigation and review are read-only. Shared compiler,
publisher, state or generated-file edits are sequential. Related tracks supply
specific acceptance evidence rather than blocking this work on their entire
programmes.

| Package | Existing phase and related owner | Prerequisite | Intended owned implementation surfaces |
| --- | --- | --- | --- |
| AM-WP1 — executable source and truthful acceptance | Phases 5b/6c; deterministic hardening | Current main and failed-run reconciliation | `scripts/compile_aw.py`, generated fleet/configs, compiler tests; this track's plan/metadata |
| AM-WP2 — complete observation, delivery and recovery | Phases 5f/6e/3; F03 intake, F07 accounting | AM-WP1 source checks; scoped controller compatibility | Router, pairing registry, compiler handoff/concurrency, existing state/metrics adapters and their tests |
| AM-WP3 — independently verified repair and consumer receiving | Phases 5b/5c/6d; F03 receiving, F04/F06 verification, template consolidation | AM-WP2 source-bound dispatch and retained outcomes | Publisher/compiler, fleet caller/rollout bundle, receiving adapter and consumer tests |
| AM-WP4 — commissioning, measured improvement and retirement | Phases 3/5e/6d/6e; F02 settings, F06 evaluation, F07 recovery | Earlier package evidence for each path being replaced | Settings backend/import plan, checkpoint migration, dedicated producer-repair lane, qualified deletions and pin renewal |

### AM-WP1 acceptance

- Retain the failed originals above, reopen unsupported completion flags and credit
  #893's source repair. A source pass and a live pass are separately recorded.
- Compile from canonical inputs without unexplained generated drift. Parse every
  generated Bash step and run the existing compiler, workflow, actionlint and
  zizmor checks appropriate to changed bytes. Add a regression only where it
  tests a consequential missing invariant.
- Run one bounded 4B comment/label case and one bounded 9B edit/PR case on the
  final reviewed source. A deterministic no-op can be valid but cannot qualify
  the write path. Missing output or exhausted budget must produce an explicit
  non-success outcome.
- Capture actual target identity, source SHA, model/runtime pins, run/attempt,
  validation result and observed remote effect. AM-WP3 supplies receiving proof;
  a successful model exit alone does not close Phase 5b.

### AM-WP2 acceptance

- Enumerate workflow **and job** coverage: trigger, branch, event/caller path,
  deterministic detector, advisory findings, eligibility, disposition, recovery
  owner and actual receipt. Every omitted path has a reason and next observation
  boundary. Do not indiscriminately subscribe all workflows or undo intentional
  legacy exclusions.
- Bind each operation to repository numeric identity, source run/attempt/job,
  source head, workflow identity, target PR/issue where applicable and policy
  version. Resolve and verify the target checkout before execution. Distinguish
  default-branch failure, PR failure and reusable-caller failure.
- Preserve delivery at capacity through an existing durable controller/store
  adapter with deduplication, leases, bounded retries and reconciliation. Include
  source/target identity in concurrency keys so independent targets do not cancel
  one another. Paginate observations or report bounded/incomplete inventory.
- Represent observation failure, incomplete inventory, absent output, deferred,
  intentionally skipped, failed and verified outcomes separately. Green advisory
  findings enter a bounded review/remediation queue without making all advisory
  checks mandatory gates.
- Retain a small, redacted, versioned receipt on success, failure, timeout,
  cancellation where the runner can upload, and deferred/no-op paths. Reconcile
  runs that cannot upload. Reuse maintenance metrics and F07 collection; do not
  duplicate raw model transcripts or publish sensitive diagnostics.
- Demonstrate duplicate events, a full queue, transport failure, stale source,
  independent targets, expired lease, interruption and lost mutation response.
  Every eligible event has a terminal disposition or an explicit recoverable
  outstanding record; no silent loss or duplicate publication is acceptable.

### AM-WP3 acceptance

- Reuse the stronger existing native-validation and protected-receiving contracts.
  Run independently selected tests against the exact candidate tree after model
  execution; preserve diff/path restrictions and reject absent or stale receipts.
- Exercise the actual publication identity, verify that required PR checks start,
  and explicitly enroll eligible candidates in the existing merge path. Preserve
  zero mandatory human approvals and all required automated checks. Never infer
  merge eligibility from a label, model submission or `gh pr create` success.
- Receive one ordinary, correct candidate through current protections; confirm its
  receiving main and intended effect. Independently reject a trusted deliberately
  incorrect fixture. Keep rollback/revert and recurrence observations tied to the
  accepted repair. Do not weaken the oracle to obtain a green run.
- Demonstrate one public consumer end to end: immutable producer checkout and
  assets, separate consumer worktree, compatible inputs, required labels and
  permissions, native validation, protected PR reception, retained outcomes and
  idempotent rerun. Only then expand the managed-files/multi-gitter rollout.
- Record declared, installed, triggered, attempted, proposed, verified, received
  and effective as evidence stages. A template or process exit is not deployment.
  Private repositories without an authorized funded runtime remain an explicit
  scope boundary, not silently counted as covered.

### AM-WP4 acceptance

- Reconcile OpenTofu desired state with the live ruleset before import/plan/apply.
  At audit the live rule required strict status checks while source set strictness
  false, and rule names differed. Preserve the stronger live policy and existing
  zero-review requirement. Validate durable state placement, locking, backup,
  read-only scheduled drift observation and a reviewed no-unintended-change plan.
- Qualify signing with the intended supported identity and verified commit result.
  The optional generated GraphQL branch's shell interpolation needs functional
  correction or replacement before it can supply a signature receipt.
- Specify a shared checkpoint interface while preserving backend-specific
  guarantees. The existing SQLite helper stores a digest but does not verify it
  on read; qualify integrity, schema/transitions, source binding, concurrent
  updates, restart and intended cross-run persistence before migrating callers.
  The witnessed private Git-ref journal and Conductor ledger carry authorization,
  readback and ambiguous-write behavior that local SQLite alone does not replace.
- Keep the general fixer restricted from workflow/action edits. Qualify a separate
  generator-owned repair path with immutable producer inputs, generated diff
  review, native workflow checks and protected receiving. It must also report
  failures of its own detector, scheduler and credential/observation path.
- Retire old code only after every live/test/policy/evidence caller is inventoried,
  replacement contracts pass, rollback is demonstrated and frozen admission pins
  are renewed together. Preserve historical receipts. Report measured source
  deletion and the replacement's adapters, tests and operating burden separately.
- Apply the comparative qualification below before claiming improved performance
  or promoting a routing/model/orchestration change.

## Comparative qualification and the frontier claim

Use the existing F03/F04/F06/F07 interfaces and
`paired_maintenance_evaluation.py`, `model_candidate_review.py`,
`model_role_admission.py` and `maintenance_metrics.py`. The paired evaluator is
explicitly synthetic and does not verify provenance or authorize promotion;
connect native evidence to the existing admission/receiving process. The
name-based hints in `model_evaluator.py` are not routing authority.

Freeze three comparison arms: deterministic-only handling, the pinned current
mini-SWE lane, and one changed component. Keep model, prompt, runtime and storage
changes separable. Split development, calibration and held-out defects by lineage,
and by repository/time where needed. Use independent outcome labels and source
snapshots. Synthetic and historical/live observations remain separately labelled.

The primary measure is **independently verified accepted repairs per eligible
defect**, paired with runner minutes and cost per accepted repair. Report false
acceptance, incorrect closure, duplicate/stale actions, abstention, unresolved and
unobserved outcomes; per-task yield; p50/p95 latency; measured tokens/cost; reverts,
recurrence and time to recovery. Count failures and missing observations in the
denominator. PR creation and model submission are intermediate outcomes. Missing
token, cost or runner-time observations remain unknown, never imputed as zero.
Efficiency claims report observation coverage and use a prespecified comparable
cohort; selectively dropping expensive or failed attempts cannot establish a gain.

Before measurement, freeze cohort size, resource limits, practical improvement,
per-task non-regression margins and paired uncertainty method. Promotion needs
complete source/runtime/oracle/receipt binding, no observed unauthorized or false
acceptance/duplicate/incorrect-closure event in the qualification cohort, no hidden
critical-task regression, and a prespecified yield/resource improvement supported
by its uncertainty interval. An underpowered result is inconclusive. Demonstrate
rollback and retain the regression fixtures. Zero observed failures is not a
universal guarantee.

“Beyond frontier” requires surpassing a **named, pinned best-known baseline** on
this benchmark and subsequent independent held-out cohorts. A new library,
larger model, passing API call or repository-health score cannot establish that
claim. Benchmarking new paid providers or operating services needs its existing
cost authority; this document introduces none.

## Existing ownership links

- [Deterministic maintenance gaps](../deterministic_maintenance_gap_remediation_20261228/index.md)
  and [hardening](../deterministic_maintenance_hardening_20261228/index.md) own model-free hygiene.
- [F03 estate autonomy](../frontier_03_managed_remediation_20261113/estate-autonomy-20261231.md)
  and its issue #192 retain the older controller's commissioning state.
- [F04](../frontier_04_verification_harness_20261113/index.md) and
  [F06](../frontier_06_agent_assurance_20261113/index.md) own verification and task-specific admission.
- [F07](../frontier_07_observability_certification_20261113/index.md) owns outcome,
  retention and recovery evidence. Its existing scheduled collectors and reopen
  observations remain valid for their scope; they do not qualify this fleet.
- [Conductor cycle](../conductor_cycle_20261216/index.md) and
  [template consolidation](../template_consolidation_20261212/index.md) retain their runtime/consumer contracts.

The newer owner-approved fleet's write lane remains authorized. Older F03
scheduled-preview holds and issue #24's atomic qualification do not become a
blanket prohibition on ordinary reviewed candidate publication. Frozen
`docs/local-agentic-maintenance-standard.md` stays untouched; current fleet
documentation belongs in `docs/agent-workflows-standard.md`.
