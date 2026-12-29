# Local semantic maintenance services — 28 December 2026

Parent: F03/#192; F04 verification, F06 decision/model assurance, F07 outcome
evidence. Related: #76 duplicate issue trees, #40 community documentation,
#10 product metadata. Owner: existing F03 local maintenance integrator.
Baseline main: `9f64b67a0dac99a7fe7976b23d3e0094b7183b05`. The typed outcome,
saved-response reranking and twice-daily cadence increment was received through
[PR #732](https://github.com/edithatogo/repository-standards/pull/732) at
`4a53491afab50b1664d81b63141ae9478b2e5a10`. Native issue-contract integration and
reranker asset preparation were received through
[PR #736](https://github.com/edithatogo/repository-standards/pull/736) at
`3f7abd1236011d8e7ee66c5be79cb77c525055f9`. Liquid's bounded functional run and
the exact native 0.2.0 consumer replay are recorded in received
[PR #746](https://github.com/edithatogo/repository-standards/pull/746).
The current SM03/SM08 increment adds the existing Qwen candidate's
[authored CPU scorer canary](../../../docs/qwen-reranker-cpu-canary.md).
Its [source and execution record](../frontier_06_agent_assurance_20261113/qwen-cpu-acquisition-20261229.md)
retains both failed acquisition runs and the subsequent three-score native
observation. That later worker completed and its saved response replays exactly,
but the overall run failed its final process-inventory observation. Complete
functional qualification therefore remains open alongside the separately
received D03 offline collection boundary and bundle preparation.
Task-quality qualification and routine service admission remain open.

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
  The separate Qwen CPU condition collects three native candidate scores on
  an explicitly authored decision fixture, with full runtime/resource receipts.
  It preserves the existing preparation manifest and Liquid condition. Its
  receiving PR retains exact source evidence and any subsequent actual execution
  receipt; independently labelled quality and the separate ten-request D03
  collection remain open.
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

### Historical candidate verification checkpoint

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

### Native adapter source checkpoint (#736)

PR #732 received on 28 December at 22:09:51 Australia/Brisbane. Its final head
`0ddfa285c544cf6e9632f64e39f69f006f7f9d96` passed the hosted policy gate,
required CodeQL analyses, privacy, source quality, workflow syntax, Conductor
and local maintenance checks. The receiving main now contains the twice-daily
cron, and the central workflow is active. Observations from both actual schedule
slots remain open; a PR-event check is not a scheduled-run receipt.

Continue under the existing F03/F06/F04/F07 owners from received main
`367159d31d912fcb034ee1bd8387b00f7dee035a`, incorporating the separately
received security-stack source without overlapping its owned files.
This bounded increment adapts the
unchanged synthetic issue questions to the pinned shared native decision
contract, retains actual native usage and primitive values, connects that
saved-response route to reranking, and prepares the existing Qwen candidate's
asset/runtime manifest. Reuse the existing issue-disposition policy, catalogue,
maintenance CLI and runtime owner. No new scheduler, model registry or model
admission is introduced.

Acceptance requires unchanged question/policy semantics, exact request and
checkpoint/runtime binding, stale and malformed input holds, preserved native
usage, and native-to-reranker replay with no transport. Asset metadata and local
byte verification must remain distinct. Missing weights, runtime, tokenization,
independent labels or actual execution evidence retain their explicit holds.
Owned changes remain in the issue adapter/reranker, their focused tests, the
existing maintenance CLI, the candidate asset manifest, and these linked docs.
The separate security-stack package retains its own paths and acceptance.

The source candidate implements the native saved-response adapter and cascade
through the existing maintenance CLI. The complete focused integration set
passed 123 tests on Python 3.15.1. Independent review reproduced a native `noul`
complement rounding difference at three existing policy thresholds; the
assigned author repaired it. Decimal policy projection preserves those outcomes
while leaving the original native observation and usage intact. The reviewer
reported no remaining material source finding; final full/hosted receiving
checks remain separate.

The [Qwen source manifest](../../../profiles/qwen-reranker-06b-manifest.json)
has canonical SHA-256
`630ecccfcbe78c28e0bb066821187d1b27060fe0f9e0c4aa31760b56c635b71e`.
All five selected metadata/tokenizer files, totalling 11,434,042 bytes, were
downloaded from the pinned public source and independently checked with the
implemented local verifier. Model weight bytes were not downloaded. Their
1,191,588,280-byte size and SHA-256 remain publisher LFS metadata. The retained
inspection reports `metadata_bytes_verified: true`, `model_bytes_verified:
false`, `runtime_identity: unknown`, and `admission_status: not_admitted`.
The manifest fixes the explicit reranker prompt strategy and yes/no token IDs;
actual tokenization, resource measurement and native task execution remain open.

### Current consumer profile acceptance

The producer's [PR #54](https://github.com/edithatogo/models_lang/pull/54)
received at `195c374eb6cdc585dcfae538a4bd41f3bc308fe8` after independent source
review and six successful hosted checks, with native execution intentionally
skipped. Its receiving tree is
`409d6754d6d7b9431671f04d5b8a5fe2bc8ffa62`; the canonical installed package
SHA-256 is
`e330ed4b9a75084535cdc317c3ce2389402475df15eb2f65376fd563f206bcea`.
This consumer candidate updates the three existing installation workflows,
their integrity assertions and the development command to that received pin.
The producer's historical evidence and its held eight-request, 100-answer
Liquid canary remain separate from consumer task qualification.

The native identity may explicitly add `score_semantics`. That five-field
identity requires saved-envelope version 2, including when the caller selects
the expectation profile. The legacy four-field identity and version-1 behavior
remain unchanged. The Liquid median profile is restricted to the existing
pinned Liquid identity. It preserves the emitted median, distribution and
confidence and records the separately derived expectation; provider output
cannot select a profile or change the existing policy projection.

The existing native-to-reranker bridge binds the complete extended identity and
saved envelope. A changed profile therefore invalidates previous reranker
evidence without introducing another API or replacing the original decision.
Functional regressions cover genuine median/mean disagreement, explicit
expectation, version/profile mismatches, wrong-model profiles, and preserved
advice on reranker agreement, disagreement or failure. They use authored
synthetic saved responses, not model observations.

The received shared package also retains a distinct Nemotron CPU admission
condition; that is not Liquid admission. Its generic live path refuses explicit
response profiles. Current Liquid workload execution still needs actual mounted
asset/runtime identities, complete input token counts, resource fit, external
supervision and cleanup evidence. Independent issue labels, grouped holdout,
reranker benefit, routine inference and F03 write authority remain open. SM03,
SM08 and the remaining operational units are not completed by this source
integration. The twice-daily schedule is unchanged and still requires actual
observations of both slots.

### 29 December — native saved-response benchmark candidate

The existing F03/F06 SM03/SM08 work package extends the
[D03 grouped issue benchmark](../frontier_06_agent_assurance_20261113/systemone-issue-benchmark-20261206.md)
through `requests_for_native(identity)` and
`evaluate_native(records, rerank_records, identity=...)`. It reuses the received
native adapter, decision-to-reranker bridge and paired maintenance evaluator.
The frozen 14 authored cases, ten residuals, four deterministic controls,
fixture digest and legacy comparison remain unchanged. This is a separate
offline benchmark workload; it does not alter, execute or consume the
producer's frozen eight-request/100-answer functional canary condition.

Native saved envelopes retain exact identity, score semantics, original values,
usage and advisory decisions. Missing records remain missing; explicit invalid,
unavailable and refused observations remain distinct. Reranker eligibility is
recomputed from duplicate-review decisions. Nonduplicate cases need no second
model; missing reranker observations do not become completed cascade results.
Explicit reranker failures retain the original advisory disposition in the
paired diagnostic, with their failure counts reported separately. Optional
native token counters retain unknown totals and observed/eligible coverage.
Ranking diagnostics and eligible-case denominators remain separate from
advisory-disposition comparisons.

The cohort has one duplicate case with one candidate, so a valid rank remains
`single_candidate_unqualified`. Equal dispositions reflect the existing policy,
not measured reranker benefit or absence of benefit. Focused tests use authored
saved bytes only. Independent labels, calibration and grouped holdout, actual
runtime/asset/tokenizer qualification, native observations, reranker benefit,
receiving checks and operational admission remain open. No model, workflow,
asset, provider, cadence or F03 writer authority changes in this candidate.

Candidate verification used Python 3.15.1 and the exact installed native 0.2.0
contract from `195c374eb6cdc585dcfae538a4bd41f3bc308fe8`, with canonical package
SHA-256 `e330ed4b9a75084535cdc317c3ce2389402475df15eb2f65376fd563f206bcea`.
Focused integration passed 74 tests; independent review separately passed all
14 benchmark tests. Changed-path preflight passed its isolated tests, integrity, Conductor
and compile/diff checks. The reviewed benchmark source SHA-256 is
`69bde1ab1f31c53dbc3137f5925a890da5887dbfff7b8158a6268b03720ec13a`; test SHA-256
is `5b961c566be51b6cdd675724dd21f6434ce09a791fda77a18d85068e38d96c03`.

Full offline discovery ran 4,434 tests in 224.401 seconds: two failures, one
error and 125 explicit capability skips. All three unsuccessful cases are in
the unchanged DLP Unix-socket contract: this local host rejects socket creation
with `EPERM`, also preventing the intended bind/chmod failure checks. Both the
test and broker blobs match receiving base `78471f88bd2aeba105cda200ef7a388800dadc28`.
No socket permission, test or source gate was weakened. Hosted CI must establish
a green full suite before receiving; this local limitation is not a waiver or
an accepted runtime/quality result.


### 29 December — received benchmark and verified Liquid consumer replay

[Benchmark #744](https://github.com/edithatogo/repository-standards/pull/744)
was received through the existing protected checks at
`d351a76c1964af2f12f6fb899951c5ebd890611e`, matching reviewed tree
`c30201d11835737ffcc2e7cf1104052beb93cffd`. Both the receiving and
[post-merge policy run](https://github.com/edithatogo/repository-standards/actions/runs/52434434887)
completed 4,452 tests with 125 explicit skips and no failures or errors. All ten
post-merge push workflows passed. This supersedes the earlier candidate/hosted-
receiving hold for the benchmark software; its quality boundaries remain.

The producer's [cleanup repair #61](https://github.com/edithatogo/models_lang/pull/61)
was received at `960c5b3d8d21398532200169c6c5bc6f0944687e`, with 92 hosted
Liquid tests and six applicable checks passing. Its first-attempt manual
[run 52437603316](https://github.com/edithatogo/models_lang/actions/runs/52437603316)
then passed the frozen eight requests and 100 answers, including successful
worker exit, verified terminal-memory proof and confirmed owned cleanup.
Native work took 156.946 seconds; the longest request took 27.875 seconds;
verified kernel memory peaked at 1,202,970,624 bytes under the unchanged 6 GiB cap.
The model/runtime assets, complete token counts and native admission were
observed in that bounded run. The producer's functional receipt documentation was received in
[#62](https://github.com/edithatogo/models_lang/pull/62) at
`a6f78d1036f90c1989f360de05d5a9d4964be041`; its
[immutable functional record](https://github.com/edithatogo/models_lang/blob/a6f78d1036f90c1989f360de05d5a9d4964be041/conductor/tracks/local-model-qualification_20261108/liquid-cpu-functional-receipt-20261229.md)
binds the original archive, all manifest entries, timings and final accounting.

A separate independent review reproduced the exact saved-response replay using
this consumer's Python 3.15.1 and received native 0.2.0 package. All eight rows
and 100 answers retained their original request/snapshot/policy bindings and
native values. The original four-field fixture identity remains separately
recorded from the explicit five-field Liquid median projection. This required
no package change or further model inference.

All eight actual decisions were `maintainer_review` with
`uncertain_or_sensitive_category`; all eight reranker preparations returned
`not_applicable` with `decision_not_duplicate`. There were zero eligible rows,
zero prepared reranker requests and zero actual reranker observations. The
replay report is bound by
`sha256:79cbe7ab2909e3049c88fabf915751a29f3bb68019356dd507cf0a9566e0bfbe`.
This is exact-canary compatibility evidence, not D03's separate ten-request
residual collection. The earlier failed canary remains failed, and the separate
[#60 raw-evidence import](https://github.com/edithatogo/models_lang/pull/60)
remains unreceived with its privacy finding retained. The original ZIPs and
consumer replay package are preserved unchanged in the owner's saved files.

SM03/SM08 therefore advance to the existing Qwen candidate's pinned native
scorer and bounded receipt collection: complete weight-byte verification,
runtime identity, actual tokenization and resource/cleanup qualification.
Actual paired D03 observations require their own frozen collection; benefit
requires independently adjudicated multi-candidate data, grouped development,
calibration and locked evaluation splits, and retrieval-recall measurement.
The current single-candidate diagnostic cannot establish ranking benefit.
Task quality, routine inference and F03 issue-write authority remain open.

At 3:02:35 pm Brisbane on 29 December, the maintenance workflow was active with unchanged
`43 0,12 * * *` (10:43 am and 10:43 pm daily). The latest observed natural
[run 52404089585](https://github.com/edithatogo/repository-standards/actions/runs/52404089585)
was created at 8:59:54 am Brisbane and completed successfully. The cadence reached main through #732 at
10:09:51 pm on 28 December; two slots have since fallen due, at 10:43 pm on
28 December and 10:43 am on 29 December. The run metadata does not identify
which slot produced that receipt. The complete bounded collection returned
all 40 repository schedule records since 28 December 00:00 UTC and no later
matching maintenance receipt. The next configured slot is 10:43 pm on
29 December. No configuration defect was found, but sustained twice-daily
execution remains unverified. This receiving
record changes no workflow, cadence, model condition, admission or authority.


### Prompt-panel follow-through (29 December)

The [F06 D03 prompt-panel programme](../frontier_06_agent_assurance_20261113/d03-prompt-panels-20261229.md) now owns the next SM03/SM08 diagnostic increment, following the successful separate D03 native execution and exact replay. Prepare matched synthetic prompt variants and model-role controls before separate calibration and locked evaluation. Neither conditional reranker eligibility nor the existing thresholds or workflow changes. Runtime execution and task-local admission remain gated.
