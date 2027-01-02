# Tracks

## Hybrid Estate Harness, Hugging Face & Medallion Integration (2 January 2027)

- [ ] **Hybrid deterministic + local-agentic estate harness, Hugging Face Hub governance and Medallion/Unity/CKAN integration** —
  [Track](tracks/hybrid_estate_harness_20270102/index.md). Builds on
  [estate standards recipes](tracks/estate_standards_recipes_20270102/index.md)
  with Astral `ty` `1.5.0` Python typing standardization, Action-pinning/OIDC &
  provenance gates, API/CLI docs-sync, bi-directional Hugging Face Hub
  governance & synthetic benchmarks, Bronze/Silver/Gold Medallion tables in
  Unity Catalog + CKAN, and closed-loop F03/Conductor self-maintenance.

## Declarative Estate Standards Recipes (2 January 2027)

- [~] **Declarative central standards recipe engine and 8-capability rollout** —
  [Track](tracks/estate_standards_recipes_20270102/index.md) ·
  [#928](https://github.com/edithatogo/repository-standards/issues/928).
  Consumer `.github/standards.json` manifest + central `profiles/standards-recipes.json`
  catalog + single-job `.github/workflows/reusable-standards-recipe.yml` dispatcher
  cross-referenced to `#2`, `#10`–`#13`, `#15`–`#18`, `#20`–`#25`, `#61`, `#63`–`#65`, `#167`.

## Mini-SWE-Agent Workflows & Custom-Code Consolidation (31 December 2026)

- [~] **Mini-SWE-Agent YOLO workflow fleet and custom-code consolidation** —
  [Track](tracks/mini_swe_agent_consolidation_20261231/index.md). 39 Tier 1+2
  workflows compiled via `scripts/compile_aw.py`, zero-dependency Open SWE /
  Deep Agents / LangGraph hook cherry-picks, Layer B state consolidation, and
  upstream-OSS replacements of bespoke maintenance scripts.

## Security stack alignment (28 December 2026)

- [~] **Deterministic security coverage and phased adoption** —
  [Track](tracks/security_stack_alignment_20261228/index.md). Source-bound audit,
  ownership boundaries and three-phase plan; implementation, hosted reception
  and consumer rollout remain separately gated under existing capability owners.

## Deterministic GitHub maintenance (28 December 2026)

- [~] **Deterministic GitHub maintenance gap remediation** —
  [Track](tracks/deterministic_maintenance_gap_remediation_20261228/index.md).
  Remediate workflow hygiene, SHA/tag pin coherence, formatting/AST checks,
  dead-code/unused-dependency audits, license compliance, settings drift, and
  PR/issue lifecycle automation identified in the 28 December 2026 audit.

## Research data discovery (26 December 2026)

- [x] **Dataset catalogue, Unity Catalog and CKAN** —
  [Track](tracks/dataset_catalogue_20261226/index.md). The public registry,
  hosted pilot and [unattended owner refresh](tracks/dataset_catalogue_20261226/qualification.md#unattended-owner-refresh)
  passed verification.

## Continuous publication (26 December 2026)

- [~] **Evidence-linked documentation and academic publishing** —
  [Track](tracks/continuous_publication_20261226/index.md). Preserve Astro
  Polyglot, use Typst for applicable academic outputs and qualify incremental
  builds and receipts before consumer adoption.

## Agent skill dependency updates (16 December 2026)

- [x] **Versioned agent skill updates** — [Track](tracks/skill_dependency_updates_20261216/index.md).
  Shared Renovate rules, coherent Conductor release/adaptation updates and a
  native APM pilot; consumer reception is distinct from whole-estate rollout.

## Conductor execution cycle (16 December 2026)

- [~] **Bounded implementation, independent review and repair by phase or track** —
  [Track](tracks/conductor_cycle_20261216/index.md). Reuses existing work-package
  ownership and the pinned Conductor protocols. Source and hosted reception
  passed in #505; the candidate-integrity repair was received in #509. Actual
  model and consumer-runner qualification remain open. The
  [17 December commissioning follow-through](tracks/conductor_cycle_20261216/commissioning-plan-20261217.md)
  distinguishes hosted prerequisite reporting from private controller execution.

## Frontier control-plane programme (13 November 2026)

[Estate automation delivery sequence](tracks/frontier_03_managed_remediation_20261113/estate-autonomy-20261231.md) — active F03/F06
increment: shared intake, native recipes, narrow residuals and measured rollout.

The [16 December issue-lifecycle increment](tracks/frontier_03_managed_remediation_20261113/issue-lifecycle-20261216.md)
has received its source through #506 under F03/#192, with F04 verification,
F06 agent review and F07 outcome evidence. Operational commissioning and the
automatic issue-to-phase handoff remain open.

[Programme roadmap](frontier-roadmap-20261113.md). F01, F02, F03, F04, F06 and F07 have received source increments; F02 and F05
retain open track-specific canaries. Current F01 coverage and remaining acceptance
are in the [17 December scope checkpoint](tracks/frontier_01_evidence_inventory_20261113/scope-readiness-20261217.md):
283 credential-visible owned repositories, with original expiry and unknown
unobservable scope retained. Earlier two-repository and unavailable-credential
checkpoints below are historical. See the [Post-integration reconciliation (30 November 2026)](merge-reconciliation-20261130.md) for that historical receiving state. Merged source changes are not completed estate
deployments. See the [2026-11-14 reconciliation](merge-reconciliation-20261114.md)
for exact-head evidence, superseded PRs and open gates.

- [~] **P0 Fresh inventory and evidence-grade conformance** — [Track](tracks/frontier_01_evidence_inventory_20261113/index.md).
- [~] **P0 Risk-tiered enforcement and privacy rollout** — [Track](tracks/frontier_02_enforcement_20261113/index.md) · [28 December PR and check results](tracks/frontier_02_enforcement_20261113/merge-reconciliation-20261228.md) · [Shared maintenance defaults](tracks/frontier_02_enforcement_20261113/workflow-defaults-20261229.md) · depends on `frontier_01_evidence_inventory_20261113`, `privacy_secrets_rollout_20261110`.
- [~] **P0 Bounded GitHub App remediation control plane** — [Track](tracks/frontier_03_managed_remediation_20261113/index.md); depends on `frontier_01_evidence_inventory_20261113`, `frontier_02_enforcement_20261113`.
- [~] **P1 Archetype-based verification and scientific reproducibility** — [Track](tracks/frontier_04_verification_harness_20261113/index.md); depends on `frontier_01_evidence_inventory_20261113`, `bounded_execution_merkle_lineage_20261110`.
- [~] **P1 Reproducible release and supply-chain evidence** — [Track](tracks/frontier_05_release_supplychain_20261113/index.md); depends on `frontier_03_managed_remediation_20261113`, `frontier_04_verification_harness_20261113`.
- [~] **P1 Agent harness, context and change safety** — [Track](tracks/frontier_06_agent_assurance_20261113/index.md); depends on `frontier_03_managed_remediation_20261113`, `frontier_04_verification_harness_20261113`.
- [~] **P1 Continuous assurance scorecard and frontier certification** — [Track](tracks/frontier_07_observability_certification_20261113/index.md); depends on `frontier_01_evidence_inventory_20261113`, `frontier_02_enforcement_20261113`, `frontier_03_managed_remediation_20261113`, `frontier_04_verification_harness_20261113`, `frontier_05_release_supplychain_20261113`, `frontier_06_agent_assurance_20261113`.

### Receiving checkpoint — 6 December 2026

The protected main revision `89cb8e7e00fafede9ef55008a2bca8dcfa6f874b`
contained the corrected [#323 local operator view](tracks/frontier_03_managed_remediation_20261113/local-reconciler-reception-20261206.md)
and the [#349 actual read-only issue inventory canary](tracks/frontier_06_agent_assurance_20261113/systemone-issue-inventory-20261206.md).
At this observation there were zero open PRs and 58 open issues. This is
not completion of the estate programme. Keep the track statuses and their
existing acceptance dependencies open. Current ordered outstanding gates:

| Owner | Remaining acceptance | Existing issue |
| --- | --- | --- |
| F01/F02 | Authorized private/estate inventory; risk and provider permission/protection canaries; immutable lifecycle identity and approval binding | #24, #16, #17, #22 |
| F03/F04 | Isolated consumer verification and lockfile regeneration; durable pre-dispatch reservation; scoped writer and rollback | #192, #24 |
| F01/F03/F06 | Independent duplicate retrieval adjudication, privacy-cleared issue projection, preflight integration and auditable disposition | #76, #192 |
| F06 | Exact d1.3-ultra provider/version, rights/retention, restricted credentials, enforceable spend, actual capability trial and paired evaluation | #192 |
| F07/F03 | Independent protected anchor/storage, authenticated operational evidence and longitudinal outcome measurement | #69, #192 |
| F03/F06/F07 | Admitted shadow routing, reversible action qualification, then opt-in consumer deployment | #192, #283 |

Source-complete, hosted-test-passed, actual canary, and operational authority
are distinct states. The native issue canary establishes only its declared
public read-only scope. No whole-issue closure, model admission, production
executor or writer activation is claimed. The 30 November checkpoint above
remains historical evidence.

### Further receiving checkpoint — 6 December 2026, 11:48 UTC

Observed main `ab5991e616a2a1245c477c6be016e5134ee148ac`; 53 open
issues and four open PRs (#353, #355, #358, #362) at this observation.
The earlier 58-issue checkpoint remains historical. Do not infer
operational acceptance from the backlog count.

| Owner | Received evidence | Remaining gate |
| --- | --- | --- |
| F01/F02 | [#356](https://github.com/edithatogo/repository-standards/pull/356) lifecycle preview and [#360](https://github.com/edithatogo/repository-standards/pull/360) bounded private lineage observer | Authenticated live estate collection (latest scheduled [47585555759](https://github.com/edithatogo/repository-standards/actions/runs/47585555759) failed at credential boundary), actual private lineage and owner approval/permission canaries |
| F03/F04 | [#351](https://github.com/edithatogo/repository-standards/pull/351) fixed offline npm fixture and [#361](https://github.com/edithatogo/repository-standards/pull/361) consume-once recovery ledger reservation | #355 uv receiving qualification; actual isolated consumer execution, independent closure, protected writer and stale-OID refusal. #358 source-closure scoping is not a writer pass |
| F05 | Existing supply-chain owners retained | Native release and consumer canaries |
| F06 | Existing decision qualification and shadow owners retained | Provider/version, rights/retention, hard spend, native capability and paired evaluation; no admission |
| F07 | [#352](https://github.com/edithatogo/repository-standards/pull/352), [#354](https://github.com/edithatogo/repository-standards/pull/354), [#357](https://github.com/edithatogo/repository-standards/pull/357), [#359](https://github.com/edithatogo/repository-standards/pull/359) received; actual coverage [47644533275](https://github.com/edithatogo/repository-standards/actions/runs/47644533275) listed all 15 target artifacts in the completed slot | #362 coverage provenance candidate; independent native signature verification, conflict-preserving history, private durable retention, scheduled recurrence and actual outcomes |
| Privacy / offline security | #353 earlier exact head passed scanner and offline image gates | Current-base qualification and actual Typst receiving CI; no scanner or runner-wide acceptance |

F07's two independently checksum-verified coverage archives for the same
interval disagree (15 available versus 5 available/10 unavailable).
Actual-input replay against the receiving #357 assessor retains conflict,
two unique receipts and an exact repeat without double counting.
See [#69](https://github.com/edithatogo/repository-standards/issues/69#issuecomment-7456817172)
and the [signed inventory provenance track note](tracks/frontier_07_observability_certification_20261113/signed-inventory-provenance.md).
Source qualification is not actual native receipt signing or private
persistence. The six underway frontier tracks and all seven operational
acceptance gates remain open. No credential, production writer, model,
automatic backfill or publication expansion is authorized.

### Serial receiving checkpoint — 6 December 2026

Main `e6b2826a102e85d261967fe75f661f087eacfa6f` receives #362, #358
and #355 in that order. All three were independently reviewed on
their exact tested receiving bases. Existing historical checkpoints
remain valid for their own revisions.

| Owner | Receiving advance | Acceptance still open |
| --- | --- | --- |
| F03 | [#358](https://github.com/edithatogo/repository-standards/pull/358) exact source-closure trigger; actual boundary and read-token denial tests passed, but receiving remote repeat-apply classification failed with owned cleanup verified | Native stale expected-OID proof, subsequent compensation, production App and writer scope (#24/#192) |
| F04 | [#355](https://github.com/edithatogo/repository-standards/pull/355) fixed native uv regeneration on receiving main; all nine task and thirteen isolation controls passed | Actual isolated consumer qualification, independently bound outcome, general execution and release authority |
| F07 | [#362](https://github.com/edithatogo/repository-standards/pull/362) received; native coverage and isolated signing jobs passed on run 47646827269; exact independently verified archive selected in #363 | Independent native certificate/run verification, durable private historical storage, scheduled recurrence, actual outcomes |
| Privacy | [#353](https://github.com/edithatogo/repository-standards/pull/353) merged at `d74b16bf4572bfd4e2bed7d81bb304e2a2ad813d` after 13 exact-head checks and independent review; eight offline runtime controls passed | Downstream Typst pin and actual CI (#6); 200 vulnerability matches (59 high, zero critical) remain unreviewed, so scanner release/runner acceptance is not inferred |

F01/F02 authenticated estate credential and protection/lifecycle gates,
F05 release gate and F06 model admission gates remain unchanged.
No phase is marked operationally accepted by this receiving checkpoint.
No live writer, paid service, arbitrary execution or automatic dispatch
is activated. See the [F03 receiving note](tracks/frontier_03_managed_remediation_20261113/remote-transaction-canary-20261203.md),
[F04 uv receipt](tracks/frontier_04_verification_harness_20261113/uv-lockfile-canary-20261206.md)
and [F07 provenance record](tracks/frontier_07_observability_certification_20261113/signed-inventory-provenance.md).

### Native verification and consumer integration — 6 December 2026

[#353](https://github.com/edithatogo/repository-standards/pull/353) and
[#363](https://github.com/edithatogo/repository-standards/pull/363) have
received in order; observed central main
`e2bdb1f63b84ede5b1c8049d7b9bbc4ce008a84d`.
All six receiving push workflows passed. The first independently
authenticated [coverage receipt](https://github.com/edithatogo/repository-standards/actions/runs/47649096073)
retains the artifact hold, not complete archive coverage. The F07
[provenance record](tracks/frontier_07_observability_certification_20261113/signed-inventory-provenance.md)
now distinguishes observed native signature verification from durable
private history, recurrence and measured impact.

The standalone shared privacy action was adopted in
[Typst #42](https://github.com/edithatogo/unimelb-thesis-template-typst/pull/42)
at `0f134304e93a3d11b28d61dd8f4eeddeef990543`. Full-history
PR scan passed with zero blocking, 28 advisories, one reviewed
nonidentifier, 416/633 scanned and 217 skipped, coverage incomplete.
All applicable PR checks and independent review passed. Actual
receiving-main quality, privacy and coverage workflows all passed;
11 successful checks and two event-dependent skips. LaTeX current-main
all 12 observed checks succeeded, including scheduled privacy.
[#6 closed as completed](https://github.com/edithatogo/repository-standards/issues/6#issuecomment-7457436871)
for the bounded workflow acceptance only; selected-scope privacy
coverage and wider document/runner acceptance remain open. The shared offline image remains
unqualified for release (59 high matches require review).

No whole-estate gate, writer, model admission, persistent storage or
release promotion is accepted. F01 credential, F03 remote stale
rejection, F04 actual consumer dispatch, F05 release, F06 provider/model
and remaining F07 outcome/retention gates stay open.

### Native retention and dependency receiving checkpoint — 6 December 2026

Central main `ee21698627c4d138fc5aad7032a15cc9a09d12fa` receives
[#365](https://github.com/edithatogo/repository-standards/pull/365),
Renovate [#366](https://github.com/edithatogo/repository-standards/pull/366)
and [#367](https://github.com/edithatogo/repository-standards/pull/367).
52 issues remain open. The [actual F07 retention rehearsal](https://github.com/edithatogo/repository-standards/actions/runs/47654624692)
passed exact receipt authentication, pre-upgrade backup/migration,
verified insertion, reopen, backup and restoration of the upgraded
store in one disposable runner. All six receiving push workflows
passed. See the [F07 provenance and operator boundary](tracks/frontier_07_observability_certification_20261113/signed-inventory-provenance.md).
Durable private placement, independently protected anchors, off-host
recovery, scheduled recurrence and actual outcomes remain open.
The observed interval retains its artifact hold.

Renovate #366's fuzz-builder digest was received; its native receipt
boundary fuzzing passed. One observer run was cancelled; no failure
or success inferred from that cancellation. The unrelated
[#368](https://github.com/edithatogo/repository-standards/pull/368)
Go module proposal remains held because the reviewed-lock/catalog
and immutable image checks failed, and its green candidate actually
rebuilt the old module version. See the
[offline security track](tracks/offline_ai_security_rollout_20261111/index.md).
Do not count a generic candidate success as qualification of the
proposed dependency. No release promotion or new bot policy.

F01 private estate credentials, F02 native protection/lifecycle,
F03 remote stale-OID proof, F04 actual consumer execution, F05 release
and F06 model/provider qualification remain held as previously
recorded. All seven operational frontier gates remain open.

### Metadata and plan reconciliation checkpoint — 15 December 2026

Reconciled Conductor track metadata and plans against observed repository and
hosted evidence at base `a4622db` without archiving any track or marking any
unpassed external or hosted gate complete:

| Track | Reconciled state (2026-12-15) | Remaining open gates |
| --- | --- | --- |
| F01 | Scheduled `estate-conformance.yml` run [49238933169](https://github.com/edithatogo/repository-standards/actions/runs/49238933169) (`2026-12-14T07:52:20Z`, `6faa4ea62a`) passed all 3 jobs (`151480458649`, `151481591957`, `151482590317`; artifact `estate-evidence-49238933169-1` id `16727834019`), updating [#16](https://github.com/edithatogo/repository-standards/issues/16) to 2 observed owned repositories (`protection: 2 pass`, `current_ci: 0 pass / 1 fail / 1 unknown`); `estate_credential_unavailable` is superseded by this live 2-repo credential | Full-estate owned-repository credential scope, independent attestation verification, `lifecycle_lineage_native_canary_verified` (`false`), and track completion |
| F02 | Reconciled PR `#356` (`c7b12a8`) alongside PR `#343` (`3302b98`) in `metadata.json` and added explicit deliverable/acceptance checkboxes to `plan.md` (Deliverable 6 offline source only) | Deliverables 1–5 unbuilt; live lifecycle admission, canary enforcement, and write-authority gates open |
| F03 / F04 | Reconciled stale `2026-11-30` `metadata.json` timestamps with merged source increments (`F03` through `e5575a1` / PR `#441` on `2026-12-13`; `F04` through `c691926` / PR `#425` on `2026-12-12`) | Hosted continuation qualification, remote stale-OID proof, writer activation (`F03`), and consumer/artifact acceptance (`F04`) remain open |
| F06 | Added explicit unchecked track-level gates to `plan.md` alongside the 9 completed 15 December `#458`/`#451` sub-increment checkboxes (`metadata.json` remains `implementation_complete: false`) | Open [#460](https://github.com/edithatogo/repository-standards/issues/460), 14/14 model roles on `hold_missing_admission`, deliverables 1–5, and System One D02–D10 gates |
| Privacy & secrets | Reconciled `metadata.json` to Python `3.15.2`, release tag `privacy-secrets/v2026.12.12-py3152` (`1b455b4`), and PR `#463` (`1de3e2d`; 290 reviewed secret / 225 reviewed privacy findings) while preserving the `2026-11-10` 303-repo baseline required by `estate_evidence.py::baselines` | Estate-wide consumer deployment, default-branch pin verification, and execution verification remain open |
| Bounded execution & Merkle lineage | Reconciled `metadata.json` status from `new` to `in_progress` to align with `- [~]` below and merged PR `#202` (`b99a2cd`) synthetic source candidates (0/5 `plan.md` items complete) | All 5 `plan.md` deliverables (`B01`–`B03`), central policy completion, and consumer runtime acceptance remain open |

## Existing tracks (retained)

- [~] **Scientific ecosystem alignment: ownership, dependencies and build qualification**
  [Track](tracks/scientific_ecosystem_alignment_20261029/index.md)

- [~] **Innovation/native ownership, Polars and application capability promotion**
  [Track](tracks/innovation_native_boundaries_20261107/index.md)
  Central policy/tests recorded; consumer runtime migrations and acceptance remain open.

- [~] **Bounded process-group execution, two-tier Merkle lineage and metamorphic property gates**
  [Track](tracks/bounded_execution_merkle_lineage_20261110/index.md)
  Estate-wide standard for PGID-scoped macOS RSS guards, non-circular two-tier Merkle provenance manifests and deterministic metamorphic property suites (`tobac` F00/H2 co-design).

- [~] **Privacy and secret scanning across owned repositories**
  [Track](tracks/privacy_secrets_rollout_20261110/index.md)
  Shared pinned Presidio/Gitleaks tooling; inventory complete, implementation in
  progress, consumer deployment and execution pending. Public evidence is aggregate-only.

## Public fuzz and property rollout (20 November 2026)

- [~] **Bounded consumer campaigns and revision-bound execution receipts**
  [Track](tracks/fuzz_property_rollout_20261120/spec.md) ·
  [Execution ledger](tracks/fuzz_property_rollout_20261120/ledger.md).
  Public source candidates and targeted receipts are recorded separately from
  full repository gates, integration and release/scientific acceptance.

## Community and repository bootstrap (15 November 2026)

- [~] **Inherited community guidance, bounded validation and starter setup**
  [Track](tracks/community_bootstrap_20261115/index.md).
  Source prepared across central standards, public defaults and seven starters;
  final qualification and integration remain in progress. Whole-estate rollout
  and existing F01/F03 gates are separate.

## Offline security and dependency scanners

- [~] **Offline AI security** — [Track](tracks/offline_ai_security_rollout_20261111/index.md); central source and bounded image execution received, vulnerability disposition and runner/consumer qualification open.
- [~] **OpenGrep SAST** — [Track](tracks/opengrep_sast_20261120/index.md); pinned supplement received and benign target controls passed; consumer rollout and parser/coverage qualification remain open.
- [~] **Grype** — [Track](tracks/grype_rollout_20261120/index.md); source/receipts received, consumer release qualification separate.
## Work-package delivery increment

- [~] **Work-package delivery and deterministic context** — [Track](tracks/work-packages-20261210/index.md).

The [work-package context contract](tracks/work-packages-20261210/index.md)
groups policy, deterministic validation, scoped context and the rare-venomics
consumer pilot under one acceptance boundary. Its plan records executed checks
and outstanding receiving outcomes; it does not replace other track statuses.

## Template consolidation

- [~] **Agentic templates and publication consolidation** — [Track](tracks/template_consolidation_20261212/index.md). Source PR reception precedes import; obsolete donor security drafts transfer their open requirements under the owner’s explicit authorization.

- [~] **Consolidated starter maintenance** — [Track](tracks/template_maintenance_20261213/index.md). Inherited measured local-test acceleration and supported dependency follow-ups remain open after source migration.

## Deterministic maintenance hardening and local Hermes variation (28 December 2026)

- [x] **Track: Deterministic GitHub maintenance hardening & local Hermes Agent variation on `pleiadesnas`** *Link: [tracks/deterministic_maintenance_hardening_20261228/index.md](tracks/deterministic_maintenance_hardening_20261228/index.md)*
