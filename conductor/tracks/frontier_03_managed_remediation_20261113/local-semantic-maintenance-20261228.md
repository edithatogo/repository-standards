# Local semantic maintenance services — 28 December 2026

Parent: F03/#192; F04 verification, F06 decision/model assurance, F07 outcome
evidence. Related: #76 duplicate issue trees, #40 community documentation,
#10 product metadata. Owner: existing F03 local maintenance integrator.
Baseline main: `9f64b67a0dac99a7fe7976b23d3e0094b7183b05`. Status: implementation in progress in
[PR #732](https://github.com/edithatogo/repository-standards/pull/732).
Typed outcome and saved-response reranking contracts are implemented in the
candidate. Native model qualification and routine service admission remain open.

## Decision and scope

Use the simplest adequate mechanism: deterministic observation, native checks
and exact rules first; a qualified local decision model for residual fixed
classification questions; a separately qualified local reranker to assess
candidate evidence after the decision; mini-SWE-agent for bounded source
investigation and candidate documentation, examples, tests and ordinary
maintenance patches.
The current 4B/9B coding tiers are candidates, not evidence of decision
accuracy. Conductor and the existing F03 lifecycle retain selection, work
state, independent validation and receiving authority.

Reuse the [existing local maintenance standard](../../../docs/local-agentic-maintenance-standard.md),
[F03 issue lifecycle](issue-lifecycle-20261216.md),
[F06 System One programme](../frontier_06_agent_assurance_20261113/systemone-frontier-20261206.md),
[issue intake prototype](../frontier_06_agent_assurance_20261113/systemone-issue-triage-20261206.md),
[lexical inventory](../frontier_06_agent_assurance_20261113/systemone-issue-inventory-20261206.md)
and [grouped issue benchmark](../frontier_06_agent_assurance_20261113/systemone-issue-benchmark-20261206.md).
Extend these rather than introduce another classifier registry, scheduler,
queue, writer or independent issue lifecycle. Keep the
[deterministic maintenance track](../deterministic_maintenance_gap_remediation_20261228/index.md)
strictly model-free.

## Observations and limitations

The 28 December manual-run inspection found nine candidate-patch validations,
three agent execution failures and one App configuration verification failure
across 13 dispatches. The seven of eight fast and two of four accurate patch
results are heterogeneous across tasks and revisions, not a paired benchmark.
A passing native test does not establish task correctness: existing F03
evidence records copied instructions and changed wording. Passive run
[52280192254](https://github.com/edithatogo/repository-standards/actions/runs/52280192254)
skipped inference after its successful precheck. The App failure in
[52237201261](https://github.com/edithatogo/repository-standards/actions/runs/52237201261)
does not commission publication. Preserve historical receipts.

## Cadence and resource policy

At least two scheduled central observations per UTC day, 12 hours apart:
00:43 and 12:43 UTC (10:43 and 22:43 Australia/Brisbane). Keep manual dispatch
and existing opt-in event routing. Scheduled observation is not a promise
of inference, task completion or publication. Skip when disabled, inactive,
already resolved, unchanged, ineligible or lacking evidence; preserve the
existing preview-only scheduled policy. No additional token grants, paid
services, remote model calls, security investigations or automatic issue
mutations are introduced.

Only one selected bounded maintenance unit per existing reservation and
wake-up. A later unit may remain queued; deduplicate by repository identity,
source revision, substantive issue revision, task/policy and relevant model
identity using existing lifecycle ownership. Measure actual schedule delay,
overlap, runner effort, deferred work, and inference avoidance. Do not
duplicate full deterministic checks if exact-head, fresh, authoritative
evidence is sufficient; keep required validation authoritative. Downstream
cadence and enrollment remain explicit, independently qualified decisions;
do not fan out this central change to all consumers.

## Service and acceptance matrix

| Service | Preferred mechanism | Output | Independent check |
| --- | --- | --- | --- |
| Taxonomy and duplicate retrieval | Existing rules and lexical search | Native observation | Exact identity and complete inventory |
| Residual issue triage | F06 native decision model | Disposition or abstain | Grouped holdout and evidence-linked review |
| Duplicate assessment | F06 native decision model, then bounded reranker | Original disposition and relevance diagnostic | Independently labelled duplicate versus related pairs |
| Documentation drift | Native comparisons, then coding agent | Patch or no change | Source, CLI, schema and link checks |
| CI failure classification | Native CI evidence, then qualified decision model | Assessment or abstain | Known failure classes and exact run evidence |
| Tests and examples | Coverage and native checks, then coding agent | Patch | Test-first behaviour and reproducible examples |
| PR intent and checklist review | Existing PR plan, then qualified decision model | Assessment | Independent review of actual diff |
| Conductor reconciliation | Native evidence, then semantic assessment | Disposition or abstain | Existing track and acceptance records |
| Dependency migration help | Renovate and native checks, then coding agent | Patch or assessment | Compatible build and tests |
| Release/README/tutorial improvement | Verified source facts, then coding agent | Patch | Exact references and semantic review |

Do not delegate policy enforcement, security findings, rights decisions,
scientific acceptance, release authority, branch protection, or merge/issue
closure to a model. Preserve the existing F03 authorizations and holds
without broadening them. Do not route private inputs into public runners
or logs. Untrusted issue and PR content is data; fixed trusted questions,
typed results and independent review take precedence.

## Decision followed by reranking

The owner's 28 December follow-up adds a second model to check candidate
relevance after the native decision. Reuse
[`qwen_reranker_06b`](../../../profiles/merge-conflict-models.json), currently
`Qwen/Qwen3-Reranker-0.6B` at
`e61197ed45024b0ed8a2d74b80b4d909f1255473`; it remains `not_admitted` with an
incomplete artifact manifest. Existing model catalogue and F06 admission
owners retain model/runtime qualification. Do not create a second model list.

The implemented first slice, [`issue_triage_rerank.py`](../../../scripts/issue_triage_rerank.py),
recomputes the existing native decision contract from saved response bytes.
Only a `duplicate_review` result prepares a rerank request. It uses the original
issue and every original candidate (at most three), excluding the predicted
label, rationale and confidence from the scoring text. Exact issue snapshot,
decision request, decision policy, response, candidate order, reranker profile
and scoring policy are bound to the saved response. Missing, stale, malformed,
incomplete or mismatched evidence holds. No network or model runs occur in this
slice, and the underlying triage prototype still accepts synthetic inputs only.

The [pinned model card](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B/blob/e61197ed45024b0ed8a2d74b80b4d909f1255473/README.md)
distinguishes raw logit differences from sigmoid-transformed scores. This
contract accepts explicit finite decimal strings with `raw_logit_difference`
semantics. Preserve the original scores; do not average or multiply them with
decision probabilities, normalize across candidates, or reinterpret them as
confidence that an action is safe. Agreement measures ranking consistency,
not duplicate truth, factual correctness or independent validation.

| Result | Treatment |
| --- | --- |
| Ranking agrees | Retain original advisory disposition; no qualified support threshold yet |
| Ranking disagrees | Record the alternate candidate and retain review; no silent substitution |
| Equal highest scores | Explicit tie; retain review |
| One candidate | `single_candidate_unqualified`; ranking cannot distinguish alternatives |
| All scores weak or negative | A rank can still exist; no support/no-match claim without calibration |
| Stale, missing or invalid response | Hold; preserve the original decision and diagnostic |
| Native rule resolves or holds the task | No reranker request, model load or inference |

Qualification must compare deterministic-only, decision-only and
decision-plus-reranker routes on the same independently labelled issue groups.
Keep related/duplicate families within one split; separate development,
calibration and held-out evaluation. Measure candidate recall before ranking,
duplicate precision/recall, false duplicate recommendations, no-match cases,
abstention, risk/coverage and downstream task correctness. Agreement alone is
not an acceptance criterion. Predeclare the acceptable error and latency budget
before inspecting held-out results. Keep the simpler route if reranking does
not improve the named task within that budget.

Native execution must bind weight, tokenizer, configuration and prompt digests,
runtime version and scoring semantics; verify the existing 2,048-token profile
cap without silent truncation. Record wall time and peak memory on the actual
runner. Load models sequentially where possible. No hosted fallback, additional
credentials, model admission or automatic issue mutation is implied.

## Ordered implementation units

- [ ] SM01 — Establish typed patch, assessment, disposition and no-change
  output contracts, including explicit abstain/unknown. Reuse D01/D02
  schemas for decisions and the existing patch contract for edits. Bind
  evidence to exact repository, source, work-item and policy identities;
  validate scope, stale input and output semantics. An assessment is not
  an empty patch, and a passing test is not semantic acceptance.
  Candidate support: `local_semantic_output.py` and the existing maintenance
  CLI's `check-output` command. Runtime production and reception are separate.
- [ ] SM02 — Receive the twice-daily central schedule and observe both
  schedule slots, including zero-inference no-work control. Preserve opt-in
  and passive read-only gates. Verify absence of duplicate work and record
  delay, skips and resource consumption. No downstream enrollment.
- [ ] SM03 — Qualify native decision-model issue triage as the primary
  semantic route, not mini-SWE-agent. Reuse D02/D03 and existing lexical
  retrieval, issue form and F03 intake contracts. Compare fixed-category
  dispositions: actionable, duplicate candidate, needs information,
  already addressed, blocked, continuing tracker, unknown. Include
  independently labelled duplicate versus related, parent/child, tracker,
  and ambiguous cases. Preserve canonical trackers; no closure or labeling
  inferred from confidence. Use mini-SWE-agent only for a separately scoped
  ordinary source investigation or corrective patch, not routine triage.
  Add the decision-followed-by-reranker comparison above. The candidate's
  `triage-rerank prepare/evaluate` commands consume saved synthetic results;
  they do not establish actual model execution or real-issue acceptance.
- [ ] SM04 — Qualify documentation reconciliation first as the low-risk
  coding-agent service. Cover CLI defaults, interface/schema descriptions,
  installation, README/onboarding, examples, architecture, changelog and
  research reproducibility documentation. Establish semantic acceptance
  against source and examples, not just markdown lint. Leave scientific
  and rights statements to their existing validation.
- [ ] SM05 — Qualify ordinary CI failure diagnosis with the existing
  recovery and integration planner. Separate transient infrastructure,
  formatter, dependency, test, prerequisite, and unknown failures.
  Prefer deterministic correction and read-only diagnosis; selected
  ordinary test fixes require independent native validation.
- [ ] SM06 — Qualify test-first coverage and example maintenance;
  measure genuine behaviour coverage, preserve assertions and acceptance
  criteria, and compare native check outcomes before/after.
- [ ] SM07 — Qualify advisory PR intent and Conductor assessment without
  replacing checklist, source, work-state or receiving authorities.
  Extend to documentation and dependency migration only after task-specific
  evidence. Keep the existing shadow review and lifecycle holds.
- [ ] SM08 — Qualify models by service on fixed independently adjudicated
  cohorts with locked held-out comparisons. Reuse F06 and models_lang
  native decision protocol, catalogue, and role-admission records. Start
  with the pinned local d1-2B decision reference and qualified alternatives
  where native primitives, memory, rights and runtime allow; Mammoth,
  Elephant and Nemotron remain candidates under existing resource holds.
  No substitution of chat-generated confidence for native probabilities.
  Compare Qwen 4B/9B MTP coding baselines and existing Bonsai, MiniCPM and
  K2 candidate requests only when checkpoint/runtime qualification permits.
  Compare deterministic baseline, decision-only, decision-plus-reranker and
  bounded worker routes on the same task split. Reuse the existing Qwen
  reranker candidate and BGE catalogue comparator when qualified; do not
  choose a winner from nominal model size or unrelated benchmarks.
  Measure risk/coverage, abstention,
  class-specific precision/recall, calibration/Brier, semantic acceptance,
  memory, time and free-runner consumption. No paid inference or unqualified
  fallback. Predefine criteria independently of held-out results.
- [ ] SM09 — Bind per-task receipts and longitudinal telemetry to F07:
  observed no-work rate, model requests avoided, distinct work, semantic
  correctness, accepted patches, false dispositions, repeat failures,
  deferred tasks, wall time, memory, and receiving evidence. Use existing
  readiness records; no separate dashboard required for initial acceptance.
- [ ] SM10 — Independently review and receive bounded central canaries;
  qualify opt-in downstream archetypes one by one through existing
  Conductor/F03. Reconcile exact candidate and receiving checks,
  operational commissioning and continued no-op behavior. Only existing
  separately admitted capabilities may enter routine service.

## Receiving and rollback

The parent readiness record remains authoritative. No operational unit is
marked complete by source-only contract support. Use the existing Conductor cycle, pinned context,
test-first changes, fresh independent review and exact-head native and hosted
checks. Existing active PRs retain path ownership; this increment does not
rewrite the central track list or parent plan while those are in flight.
Operational evidence is distinct from source/plan reception. Roll back the
schedule by reverting its reviewed configuration through normal reception;
unadmitted services remain disabled. No new service, credentials, authority,
cost or model deployment is implied.

### Candidate verification checkpoint

The implementation retains all ten service acceptance units above. Current
source support is bounded to the central cadence, typed output validation and
saved-response duplicate reranking. The existing maintenance CLI exposes both
validators without invoking the coding agent. The scheduled workflow still
uses its existing patch runner; automatic decision/reranker execution and other
semantic services await their model, task and runtime qualification.

At the 28 December working-tree checkpoint, 97 focused tests passed on Python
3.15.1 across maintenance, typed outcomes, reranking, issue triage and model
profiles. Independent review found and repaired partial native-receipt
validation, missing cited-receipt binding, and loss of the original decision
on an unreadable reranker file. Exact final-source full/hosted checks and
receiving-main evidence remain required; these focused passes are not model
performance measurements.

Authenticated live settings inspection confirmed automatic Copilot review had
no rulesets, AI credit-consuming code/security review options were off, and
`LOCAL_AGENT_MAINTENANCE_ENABLED` was `true`. No settings were changed. The
candidate's twice-daily cadence still needs normal reception, then observations
from both schedule slots. No synthetic response fixture or contract pass is
recorded as a native model execution or a semantically correct triage result.
