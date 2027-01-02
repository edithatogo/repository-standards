# Sequenced Delivery Plan — Mini-SWE-Agent Consolidation

The [1 January audit and acceptance contracts](autonomous-maintenance-qualification-20270101.md)
reconcile source delivery with execution, receiving and estate evidence. The
[library decisions](library-replacement-assessment-20270101.md) define bounded
replacement candidates. Track readiness is authoritative in `metadata.json`;
plan checkboxes identify the scope of individual delivery and acceptance tasks.

## Phase 0 — Transpiler & 39 YOLO Workflows (Complete)
- [x] Build `scripts/compile_aw.py` + `tests/test_compile_aw.py` (`#855`, `473e8ecf`).
- [x] Enable full-write mode (`dry_run: false`, `workflow_call`, scoped live triggers, repo-label filtering, `check-diff`) (`#858`, `5b1c5a46`).
- [x] Add YOLO `--write-pr` mode + deterministic-first `merge-conflict-helper` resolver + `documentation-checker` canary (`#859`, `933ca199`).
- [x] Roll out Batches 1–5 across 38 remaining Tier 1 + Tier 2 templates (`#861`–`#865`). Defer 17 Tier 3 community/digest templates.
- [x] Cancel 38 wedged `pending` runs on legacy `merge-conflict-reconcile.yml` and dismiss stale code-scanning alerts `#124` and `#125`.

## Phase 1 — Open SWE Hook Cherry-Picks (Prereq: Phase 0)
- [x] Pre-turn-1 hydration hook in `scripts/compile_aw.py`: embed budgeted `AGENTS.md` excerpt + PR/issue `comments` (and PR `reviews`) in `$RUNNER_TEMP/context.json`.
- [x] `ToolErrorMiddleware`-style compact recovery nudge in generated `config/mini-swe-agent/*.yaml`.
- [x] Deterministic `THREAD_ID` marker comment-update hook and `open_pr_if_needed` branch-reuse hook (`agent/<slug>-pr-<N>`) in `_build_publish_script`.
- [x] Regenerate affected `agent-*.yml` workflows and verify with `unittest`, `zizmor`, `actionlint`, and `policy-gate`.

## Phase 2 — Deep Agents Hook Cherry-Picks (Prereq: Phase 1)
- [x] `FilesystemMiddleware`-style tool-output spill hook (`$RUNNER_TEMP/tool_outputs/`) for outputs >8k chars so full logs remain searchable via `rg`/`sed`.
- [x] Progressive `.agents/skills/*/SKILL.md` frontmatter index hook in `$RUNNER_TEMP/context.json`.
- [x] Verify token budgets and step completion across representative 4B and 9B workflows (live dry-runs `53114777347` 4B and `53114779917` 9B both succeeded end-to-end after `#880`).

## Phase 3 — Layer B State-Machine Consolidation (Prereq: Phases 1–2 live-validated + SHA-pin renewal plan)
- [x] Inventory all SHA-pinned `scripts/merge_conflict_*.py`, `scripts/issue_lifecycle*.py`, `scripts/maintenance_*.py`, and `scripts/conductor_*.py` entries in `profiles/opengrep-frozen-admissions.json`.
- [ ] Retire superseded claim-journal/canary/qualification scaffolding replaced by Layer A YOLO workflows (Wave 1 deleted 4 dead script/test pairs in `#879`, `-888` net LOC; remaining active/pinned scripts gated on coordinated `profiles/opengrep-frozen-admissions.json` SHA-pin renewal — see `layer-b-retirement-audit.md` and `upstream-oss-wave4-6-audit.md`).
- [ ] Qualify a shared checkpoint/resume interface for surviving multi-run state (`conductor_cycle.py`, `issue_lifecycle_coordinator.py`, `maintenance_state.py`). Reuse `agent_checkpoint_store.py` where appropriate, after integrity-on-read, transition, concurrency and restart tests. Preserve witnessed private-ref and source-bound ledger guarantees; local SQLite alone does not replace remote durability or authorization. Caller migration requires AM-WP4 evidence and coordinated frozen-pin renewal.

## Phase 4 — Upstream-OSS Custom-Code Deletion Waves (Prereq: Phase 0; incremental, lowest-risk / highest-LOC first)
- [x] Wave 1: Add ~35-line `push: main` sequential PR merge-train workflow (using `secrets.GH_PAT` + `gh pr merge --auto`); simplify `auto-update-prs.yml` / `pr_automerge_guard.py`.
- [x] Wave 2: Add SHA-verified `suzuki-shunsuke/pinact` v5.0.2 check scoped to `agent-*.yml` and `pinact-verify.yml` (`#881`, `7f5747dd`, zero legacy false positives).
- [x] Wave 3: Confirmed `actions/stale@v9.1.0`, `actions/labeler@v7.0.0`, and `delete_branch_on_merge=true` live; deleted redundant `stale-items-audit` trio (`-578` LOC, `#883`, `b5f041e0`). Retained `stale_branch_audit.py` and `issue_label_triage.py` until Layer B callers migrate (see `upstream-oss-wave4-6-audit.md`).
- [x] Wave 4: Confirmed `scripts/fleet_rollout.py` (`lindell/multi-gitter`) + `renovate.json` live; documented why pinned/wired rollout scripts stay intact pending Phase 3 SHA-pin renewal (see `upstream-oss-wave4-6-audit.md`).
- [x] Wave 5: Confirmed `anchore/syft`, `anchore/grype`, `actions/attest-build-provenance`, `google/osv-scanner`, and `gitleaks` live; documented why estate/policy scripts (`build_dependency_graph.py`, `release_supply_chain.py`, `secrets_scan.py`) remain intact (see `upstream-oss-wave4-6-audit.md`).
- [x] Wave 6: Evaluated `copier-org/copier` (new scaffolds only) and OpenTofu `integrations/terraform-provider-github` (recommended follow-on `infra/github-settings/` track) vs `github/safe-settings` and `f02_enforcement_policy.py` (`#883`, see `upstream-oss-wave4-6-audit.md`).
- [x] Activated live triggers and reachable idempotent write invocations across all `agent-*.yml` workflows (`#884`, `d662ffd9`).

## Phase 5 — Operational Hardening, Live Write Verification & Estate Rollout (Prereq: Phase 4)
- [x] Phase 5a (Immediate P0/P1 Unblockers (`#886`, `a67b01d8`, 32 live `agent:*` labels seeded) — `G1`, `G2`, `G3`, `G7`): Switch PR-creating publish steps to `GH_TOKEN: ${{ secrets.GH_PAT || github.token }}` + declare `workflow_call.secrets.GH_PAT`; set `fetch-depth: 0` on 5 history-dependent workflows; delete redundant `agent-stale-issue-closer`; add pure-Python `scripts/compile_aw.py --list-labels` and seed missing `agent:*` labels on `edithatogo/repository-standards`.
- [ ] Phase 5b (Live E2E Write Verification — `G4`, AM-WP1/3): Retain failed runs `53140494764` (`agent-cve-tracker`, 12/12 steps) and `53140497597` (`agent-setup-validator`, 6/6 steps), both `LimitsExceeded` with publication skipped. Obtain fresh source-bound comment+label and edit+PR canaries (`dry_run: false`), independently validate the candidate, observe required checks and protected receiving. The old failed attempts do not satisfy this gate.
- [x] Phase 5c source increment (`G5`, octopus-merged from `#887`): Add pinned `managed-files/templates/agent-fleet-caller.yml`. This checkbox records template delivery only.
- [ ] Phase 5c consumer acceptance (AM-WP3, continued in Phase 6d): Qualify producer assets and isolated consumer checkout, receive one public consumer, retain per-target execution/receiving receipts and then expand via existing multi-gitter rollout.
- [x] Phase 5d (Action-to-Name Fidelity & CI-Failure Fixer — `G6`, `G8`, octopus-merged from `#889`, `agent:ci-failure-fixer` seeded): Add deterministic post-step mutations for `auto-assign-reviewer` (`--add-reviewer`), `milestone-assigner` (`--milestone`), `duplicate-detector` / `security-review-requester` labels, and add `agent-ci-failure-fixer` (`mini-swe-agent` 9B edit+PR).
- [x] Phase 5e source increment (`G8`, octopus-merged from `#888` & `#889`): Add OpenTofu `infra/github-settings/`, align F02 branch-deletion policy/caller, and add the optional signing branch. This records source delivery only.
- [ ] Phase 5e commissioning (AM-WP4): Reconcile desired/live ruleset identity and strict checks, qualify state placement/import/drift/rollback, and obtain a functional signed-commit receipt with the intended identity. Correct or replace the generated signing branch before relying on it.
- [x] Phase 5f (Bidirectional Deterministic <-> Agentic Pairing): Added `config/workflow-pairing-registry.json`, `.github/workflows/deterministic-agent-escalation.yml` (`workflow_run` router capped at 40 active workflows and `<12` active runs), uniform `steps.prepare.outputs.needs_agent != 'false'` pre-gate + `preceding_deterministic_workflow` hydration across all 39 `agent-*.yml` workflows, and `tests/test_workflow_pairing.py`.
- [x] Phase 5g (Tier 1/2 Deterministic Maximization): Added native `.github/CODEOWNERS`, `.github/workflows/deterministic-health-suite.yml` (`reusable-vulture` + `reusable-osv-scanner`), `.github/workflows/opentofu-validate.yml` (`opentofu/setup-opentofu`), and `.github/workflows/changelog-preview.yml` (`orhun/git-cliff-action`), all registered in `config/workflow-pairing-registry.json` (`107` deterministic <-> `39` agentic).

## Phase 6 — Operational Polish, Pre-Scan Context, Docs Sync & Estate Rollout (Prereq: Phase 5)
- [x] Phase 6a (`#892` / `e68d680a`): Add deterministic `deterministic_scan` pre-hydration for repo-wide CVE/dependency/setup agents, harden `upsert_comment()` with `jq -r --arg marker "$MARKER"`, and extend `pinact-verify.yml` to cover `deterministic-agent-escalation.yml`, `deterministic-health-suite.yml`, `opentofu-validate.yml`, and `changelog-preview.yml`.
- [x] Phase 6b (`#892` / `e68d680a`): Sync `README.md`, `docs/agent-workflows-standard.md` (moved out of OpenGrep SHA-pinned `docs/local-agentic-maintenance-standard.md`), and `docs/interface-reference.md` with the 4-layer architecture map, `config/workflow-pairing-registry.json` (`107` ↔ `39`), `agent-fleet-caller.yml`, `agent-ci-failure-fixer.yml`, and `infra/github-settings/`.
- [x] Phase 6c (code merged `#893`; live canary re-verification pending post-merge): Remediate empty `if/fi` pre-gate in repo-context `agent-*.yml`, restore OpenGrep-pinned `docs/local-agentic-maintenance-standard.md` bytes, and scope `deterministic-agent-escalation.yml` to `branches: [main]` with 40 priority core workflows.
- [ ] Phase 6c live acceptance (AM-WP1/3): Re-run bounded 4B/9B read+write cases on the final reviewed source and retain publication, native-check and receiving evidence. Preserve the historical shell-failure attempts `53146151696` and `53146154436`; source parsing alone does not close this task.
- [ ] Phase 6d: Downstream estate rollout via `scripts/fleet_rollout.py` (`multi-gitter`) deploying pinned `agent-fleet-caller.yml`, `pr-merge-chain.yml`, `.github/CODEOWNERS`, and `agent:*` labels + OpenTofu remote backend and `tofu import`.
- [ ] Phase 6e: Consolidate `*-privacy-qualification` / `*-canary` workflow sprawl, retire wedged `merge-conflict-reconcile.yml` alongside Phase 3 OpenGrep `1.33.1` SHA-pin renewal, and triage completed/superseded tracks in `conductor/tracks.md`.

## Phase 7 — OpenSSF Scorecard Maximization & Repository Standards Harness (Prereq: Phase 6c)
- [x] Phase 7a: (`#894` / `c2cbc6ff`) Add `.alint.yml` + reusable `.github/workflows/repo-standards-harness.yml` (`zeropier/alint`, SHA-verified `spbuilds/repohealth` v0.5.3 with threshold `70`, `editorconfig-checker`, and OpenSSF `security-insights.yml` v2.2.0 check).
- [x] Phase 7b: (`#894` / `c2cbc6ff`) Add `.github/workflows/release-provenance.yml` (deterministic tarball + `SHA256SUMS`, `actions/attest-build-provenance`, `softprops/action-gh-release`), run fast CodeQL `Analyze (actions)` on PRs/merge_group for 30/30 SAST coverage, and enable `dismiss_stale_reviews_on_push: true` across OpenTofu, F02, and live ruleset `29688322`.
- [x] Phase 7c: (`#894` / `c2cbc6ff`) Pair `repo-standards-harness.yml` and `release-provenance.yml` in `config/workflow-pairing-registry.json` and cover them in `pinact-verify.yml`.
- [x] Phase 7d (`#896` / `v2027.01.02` / Scorecard `53150733546`): Published SLSA-attested release `v2027.01.02` with `dist/provenance.intoto.jsonl` asset (`Signed-Releases: 10/10`, overall OpenSSF Scorecard `8.3 / 10`), verified live `repo-standards-harness.yml` (`alint`, `repohealth`, `editorconfig`, `security-insights`, `typos` clean via `_typos.toml`).

## Autonomous maintenance qualification packages — 1 January audit

These refine the existing phases above; they do not start a competing programme.
Phase 7 source received in #894 is preserved, with its live/release acceptance
remaining under that work's owner. The detailed package paths, scoped prerequisites
and acceptance criteria are in the [qualification record](autonomous-maintenance-qualification-20270101.md#ownership-and-sequence).

- [ ] AM-WP1: Finish executable-source and live acceptance (G01/G02). Credit #893's syntax repair and use truthful outcomes. Preserve received LIB01 and qualify LIB03's static-helper extraction independently from the remaining live 4B/9B acceptance.
- [x] LIB01 implementation: Replace the handwritten JSON5 normalizer with pinned `json5`, qualify callers and limits, and renew the preflight source admission through received producer #902. [The implementation record](library-replacement-assessment-20270101.md#lib01-implementation--2-january-2027) binds evidence; protected parser reception is tracked by [PR #901](https://github.com/edithatogo/repository-standards/pull/901).
- [x] LIB03 implementation ([PR #907](https://github.com/edithatogo/repository-standards/pull/907)): Keep PyYAML, extract executable programs into static Bash/Python helpers, preserve reviewed source across checkout/agent edits and regenerate all 39 workflows. Retain explicit capability, context, credential and conflict contracts. [The implementation record](static-workflow-runtime-20270102.md) and metadata bind qualification and receiving separately.
- [x] LIB03 consumer delivery: provide the complete pinned runtime/action/config/lock assets required by reusable callers and receive one public consumer under AM-WP3. Producer [#919](https://github.com/edithatogo/repository-standards/pull/919) and physiology-medallion [#6](https://github.com/edithatogo/physiology-medallion/pull/6) are received; the first live preview passed producer checkout, installation and context preparation. Independent repair acceptance still gates wider rollout.
- [x] LIB03/LIB06 source integration: separate the consumer checkout from authoritative producer tooling, preserve reviewed runtime/policy before publication, retain execution summaries, align reusable permissions and register the caller as opt-in. [Integration and acceptance boundaries](rollout-settings-integration-20270102.md).
- [x] LIB06 source observations: retain bounded per-target native outcomes and independent PR/head/base/tree/merge observations using the existing multi-gitter wrapper and receiving policy. Keep receipt refresh read-only and preserve candidate binding through unavailable observations.
- [x] LIB06 native preview qualification: received-source run `53242701072` executed the full existing wrapper and pinned multi-gitter on the fixed public consumer, returning `previewed`/exit `0`. Independent head/tree/branch/PR readback was unchanged. This qualifies observation-only dry-run transport; publication, rollback and correct-repair acceptance remain separate.
- [x] LIB06 first public consumer receiving: receive the fixed manual dry-run caller in physiology-medallion #6, verify the received tree against the reviewed candidate and pass its native Census and Software contracts. Preserve the pre-existing BIDMC timestamp failure as a separate research outcome.
- [x] LIB06 first correct public-consumer repair: actual 4B documentation run `53253736748` submitted at 6/12 calls, passed native validation and independent review, and received unchanged through physiology-medallion #9. Generated setup runs `53239502065` and `53253521430` remain unsuccessful; native publication, idempotence, rollback and recurrence still gate estate expansion.
- [x] LIB07 source integration: bind the existing repository/ruleset imports, preserve received strict checks and provider bindings, pin native tooling, test policy identities and add scheduled read-only import/drift inspection to the existing workflow.
- [x] LIB07 native validation and read-only imports: validate the actual configuration, pass all three mocked policy cases and import both fixed live identities. Initial drift run `53238661282` is retained; received job-token run `53245146051` observes both resources as no-op with native exit `0` and no apply.
- [x] LIB07 observation diagnostics: all ten merge fields are present and valid under the received `contents: write` job token. Run `53245146051` retains native no-change while failing overall with exit `1` because ruleset bypass visibility is unknown. The unsuccessful read-App run remains historical evidence; no omitted data is synthesized.
- [ ] LIB07 commissioning: complete live field visibility and no-unintended-change qualification, configure the owner's durable backend, qualify locking and backup/restore, then hand off the existing settings writer. Source validation, disposable imports and independent connector reads do not close these gates.
- [x] LIB04/LIB05 source implementation: use Octokit for the read-only maintenance activity boundary and standardize all eleven production schema compilation callers. Qualify semantic checks, dialects, local references, packaging and the owner Bash reconciliation. [Scope and evidence](api-schema-standardization-20270102.md); protected receiving is tracked by implementation [#909](https://github.com/edithatogo/repository-standards/pull/909) after admission producer [#910](https://github.com/edithatogo/repository-standards/pull/910).
- [ ] AM-WP2: Complete workflow/job coverage and durable observation/delivery/recovery (G03/G04/G05/G07/G08/G09). Use explicit unknown/incomplete outcomes, exact source/target bindings, target-specific concurrency, retained receipts and existing state/metrics adapters. Evaluate LIB04/LIB05/LIB08/LIB09 as needed.
- [ ] AM-WP3: Independently validate and receive correct repairs, reject incorrect fixtures, and receive one public consumer before estate expansion (G02/G06/G09/G10). Canary LIB02's maintained PR publisher and finish LIB06's existing rollout evidence.
- [x] LIB02 publisher canary: Received implementation #903 and fixture #904; qualified signed create/update, same-head replay, exact tree readback, explicitly approved checks and normal protected receiving. Post-receiving run 53217918055 returned no-change and skipped both publisher calls. [Contract and evidence](pr-publisher-canary-20270102.md). Ordinary publisher replacement, App commissioning and unattended checks remain separate gates.
- [ ] LIB02 production migration: configure the existing dedicated App identities (check-config run `53256793739` failed `pr_writer_identity_unconfigured`), qualify its unattended required checks, resolve the admitted-head concurrency contract, then migrate the eight ordinary publishers with independent repair fixtures. Preserve the separate conflict path and require one public consumer before estate expansion.
- [ ] AM-WP4: Commission settings/signing, qualify checkpoint migration and the dedicated producer-repair path, renew frozen pins and retire only replaced behavior (G11/G12). Apply LIB07/LIB08; keep LIB10 optional and LIB11 conditional. Run the existing F04/F06 comparative protocol before performance or frontier claims.

### Remaining rollout/settings completion — 2 January 2027

The [completion record](rollout-settings-completion-20270102.md) owns the bounded
runtime repairs, actual hosted follow-through and final successor handoff.

- [x] Receive the bounded context/submission repairs, static review helper, estate publisher diagnostics and settings documentation through #930.
- [ ] Qualify fresh bounded generated setup completion on the received source without increasing budgets; the separate 4B documentation path is qualified.
- [ ] Qualify the received trusted-base review helper's actual model assessment on a bounded follow-up PR; run `53253386439` was held by the native rolling 24-hour AIC guard.
- [x] Qualify a fresh collector/writer run and independent issue readback with original evidence expiry intact (run `53252731567`).
- [x] Receive the updated public consumer pin (#8) and independently validated actual documentation repair (#9), preserving its scientific gates and concurrent FAIR files.
- [ ] Complete LIB07 only after the existing scoped settings credential and durable backend inputs are supplied; retain unknown bypass visibility until the native runner can observe it.
- [x] Reconcile completed receiving evidence and prepare the evidence-linked successor prompt for still-open acceptance gates; this follow-up's own receiving is resolved from #937 and its exact checks/tree readback.

### Successor source qualification — 2 January 2027

- [x] Diagnose the retained setup failure from its actual artifact and native logs; preserve the unknown historical cause. Qualify a setup-only unchanged-tree completion instruction and bounded action/report observations without increasing budgets or changing completion outcomes. The received-source model attempt remains separate.
- [x] Qualify the existing local SQLite checkpoint component for verified state reads, supported transitions, optional expected-step concurrency, process interruption and restart. This does not migrate callers or replace witnessed remote state, source authority or rollback controls.
- [x] Qualify router source that holds on unavailable/incomplete capacity and retains bounded source-bound dispositions, including deferred and unconfirmed dispatch outcomes. Serial capacity reads do not reserve capacity, and an artifact is not a durable retry queue.
- [ ] Receive the reviewed successor source through current protected checks, then qualify a bounded setup attempt and a separate 4B comment/label case. Preserve the accepted documentation repair and original PR-event advisory scope.
- [ ] Complete AM-WP2 durable delivery and recovery. Local fleet/event receipt qualification and the workflow/job source inventory remain bounded source evidence; they do not establish native execution readback, distributed duplicate/stale/lease recovery or delivery at capacity.

The [completion record](rollout-settings-completion-20270102.md#successor-follow-through--2-january-2027)
and `metadata.json` retain the precise source evidence and outstanding external inputs.

The published successor initially used `f2568e8ce55eb9b01260d7a8183e09235b2efc74`.
Benchmark PR #953 was normally received at `c51867feab3673ab2a06bc753615661790ae3f77`,
tree `55244de5af8fcb091921f5c9243144511254e6e7`. Its conflict-free integration was
adopted at equal-tree remote merge `29a258d70b7702e3e76416eb96b88c54019bf309`;
PR #955 remains draft, unmerged and without auto-merge after integrator readback.
The original full local run remains failed: 5,629 tests, three failures, one error
and 179 skips. Three Unix-socket cases encountered executor `PermissionError(1)`;
the other failure retained the existing ten-second worker deadline. Narrow passes
do not replace that failure or establish the phase consuming the timeout.
Original temporary logs/JSON were lost during executor reset. A recovery full-run
attempt then stopped during workspace `ENOSPC`, before any completed summary;
its 98,304-byte partial log cannot establish a test count or conclusion. An
unchanged-code retry using temporary log storage completed with 5,639 tests in
1,159.464 seconds: three failures, one error and 179 skips, exit 1. The same three
socket cases encountered executor `PermissionError(1)`; the other failure was a
preflight smoke check reporting no Git merge base. Independent diagnosis established
shallow-history boundaries; one corrected focused command passed after authentic
history recovery without changing source, tests, base or timeouts. That narrow pass
does not replace the failed full run. The earlier issue-lifecycle deadline case
passed in this run. The completed
full suite remains failed and unqualified. The fresh combined local security gate
passed on bound code tree
`e2243b5652ecf6fcf843a2cc2529c3253e7cee62`: 821/821 Python files, no skips or
analysis errors, and zero unresolved warning/error observations. Required Ruff,
160-workflow actionlint and 23-script ShellCheck passed. The Conductor delta passed
its separate isolated-copy check. Hosted checks and normal protected receiving
remain open.

The source manifest now binds 55 production/test files. Local fleet qualification
preserves pre-execution/candidate receipts and the corrected `source_changed`
interruption hold. Local event qualification preserves private pre-command
evidence and atomic finalization; directory sync can fail after replacement while
an observed-operation report is already visible. No retry or remote durability
claim follows. The independent inventory covered 160 workflows, 267 job definitions
and 1,593 steps. Forty subscriptions cover 92 jobs only through aggregate workflow
conclusions; 47 standalone omission reasons remain unknown. Its original raw files
are unavailable. The initial recovered 16-check projection preserved counts but
omitted 117 declared context fields across 85 workflows/101 jobs. Independent
finding `INVENTORY-COVERAGE-01` is resolved in the corrected extraction: 18 current
builder checks and 23 independent checks now retain all 160 workflow contexts and
267 complete job definitions. The initial projection and negative review remain
preserved. These current 18 checks differ from the lost original 18-group/oracle
artifact. Native delivery, recovery ownership and AM-WP2 acceptance remain open.

The latest retained advisory guard inspected 37/37 runs and held at 5,000 estimated
against 5,000 allowed; the original PR event has not been retried. Consumer guard
head `46a55fdf68f0d6df5d76bb5c2a686c8dba5e3425` passed 92 native software tests in
5.093 seconds, Census and metadata, with both research jobs skipped. Those results
do not qualify another head. A separate local integration preview preserving
received PyArrow 26.0.1 main `8ef84f1e574aec5497b67b452cddcd03111bff75`
passed 92 software tests in 13.394 seconds and the isolated metadata/Census checks
on tree `389c86a67117f029970f02a1decbabe656da131c`; publication, exact-head hosted
checks and protected receiving remain open. The settings
owner did not know the existing credential/backend details; exact inputs and both
writer handoffs (`scripts/f02_apply_settings.py --apply` and
`scripts/estate/enforce_version_rulesets.py --apply`) remain open. No new readiness
authority, wakeup, publisher activation or operational completion follows.

The earlier PR #955 head has a source-bound native policy pass, but its native
privacy range remains failed on two observations independently classified as a
noncredential source-file digest. Evidence schema version 2 represents all 55
unchanged bindings as explicit `path`/`sha256` records. No scanner, registry or pin
changed. A separate clean successor from received main `ec577f316cc3c1d9216b6f71563d9c4db14be4f8`
is prepared locally and unpublished; PR #955 and its failed history are preserved.
The successor still requires a complete actual-range scan with the unchanged
producer, fresh hosted checks and normal protected receiving. No policy waiver or
operational privilege follows.


### Protected receiving and actual native follow-through

The earlier paragraphs retain their original source and failure states. Current
observations are in `metadata.json` and the existing evidence JSON's
`post_receiving_followthrough` section.

Security producer PR #970 received at `facb351e7b3ed05f3f8d22a0e46b62a249e62a04`.
Maintenance PR #959 then received normally at
`940471a887956d4a1ea82f262316c93eef486956`, with reviewed/tested/received tree
`fa34e78635693e61419c2db88df853fafe33833f`. Its native policy passed 5,648 tests
across 429 modules with 179 skips and zero failures/errors/crashes/timeouts;
coverage, CodeQL, enrolled security, privacy and source quality passed. Historical
local failures remain failures. PR #955 is closed unmerged, with history retained.

Consumer PR #13 received the setup-only pin and corrected readiness history at
`ed4a4e1e18b9f133641094ab994995c45e2c4c7f`, with the reviewed tree, 92 native
software tests, Census and metadata checks. Python 3.12.16, locks, research guards
and accepted documentation remain intact. The single new setup run 53293851448
failed when native context compaction requested 16,483 tokens against 16,384.
The missing raw receipt leaves calls, submissions, action counts and report state
unknown. This was not the observed 900-second cooperative or 25-minute hard cap;
the original run 53253521430 non-submission cause remains unknown.

Actual 4B run 53291807537 submitted at 10/12 and published its comment and the
documentation label. Full correctness remains held under FOUR-B-TAXONOMY-01
because the report also recommends two absent labels. Preserve that report and
run unchanged. Bounded receipt/context and taxonomy corrections require their own
independent qualification and native acceptance.

Concurrent PR #972 received at `fabafc4702ea5369a2263cc132356ab0db3df697`; preserve
its seven paths. It closed PR #964 unmerged. The original four privacy files were
received through PR #972; the additional observer and original-archive alternative
remain independently retained. The 52-reference native snapshot and local
full-history replay are distinct: the latter found five additional blocking
observations, requiring source-bound classification without blanket suppression.

Existing broader acceptance checkboxes remain unchanged. The advisory event has
not been rerun; existing App identities, settings credential/backend and durable
runner/state inputs remain unidentified. No automatic wakeup, ordinary publisher,
paid provider/review, scientific execution or operational readiness is enabled.

### Automatic activation containment — 2 January 2027

PR #975's historical head `f13227fbd5d0e090b8593fa7c7f69055e72191f0` passed
5,672 native tests across 430 modules, with 183 skips and zero bad outcomes,
plus source-bound security/privacy/CodeQL and coverage checks. It was not
received. Its ready transition exposed an uncommissioned Documentation Checker
path: run `53301571248` started with `dry_run=false`. The integrator cancelled
it, verified publication was skipped, and restored draft plus `agent:hold`.
Actual counters and report state remain unknown.

The same candidate owns generator-level containment of all 39 generated model
workflows. Original advisory event/accounting stays separate and unchanged.
Preserve the existing setup publisher canary; any 4B comment/label qualification
uses a reviewed, explicit owner-directed manual issue target and a frozen rubric.
Ordinary commissioning, new native setup/4B correctness and operational gates
remain open. The completion record retains the disproved disabled claim. Fresh
source review and current-head native gates precede protected receiving.

The frozen 41-path activation source has passed independent review with zero
blocking findings. The combined 59-path local preview passed 113 tests across
four isolated modules and the remaining preflight groups. Its separate unchanged
security invocation failed before scanning any of 825 selected files; cause
unknown, original failure retained. Fresh hosted current-head gates and normal
protected receiving remain required. No acceptance checkbox or operational gate
is closed by these local observations.


### Concurrent receiving reconciliation — 3 January 2027 Brisbane

PR #975 was externally received at bbf70c6 with the historical f132 tree and
without the activation guard. The hold label remains; merge-time rule evaluation
is unobserved, so no bypass or normal receiving mechanism is inferred. The second
ready event started Documentation Checker 53306690691; the integrator cancelled
it, publication was skipped, and missing agent observations remain unknown.
The 49-path activation successor preserves all reviewed source hashes and all
three concurrent PR #977 paths on main95f0db5. Fresh hosted qualification and
normal protected receiving remain open. The linked completion/evidence records
retain both transitions; all existing acceptance checkboxes remain unchanged.
