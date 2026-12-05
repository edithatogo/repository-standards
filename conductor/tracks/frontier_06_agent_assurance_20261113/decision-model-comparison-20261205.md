# Specialist decisions for estate maintenance — 5 December 2026

**Status:** proposed qualification; no inference, champion, operational
activation or paid spend. Parent #192; F03/F04/F06/F07 and existing #69 telemetry.
Reuse the existing decision role in registry/model-roles.json, role-admission
planner, paired evaluator, model catalogue surveillance, reservations and
signed evidence. Preserve #260 and the four December free-router extension.
CareOps and other consumers receive immutable, independently qualified results
through the existing protected consumer rollout; do not copy the model engine.

## Candidate comparison and source boundaries

Artificial Analysis Decision Index v2.1 reports Liquid d1.3-ultra 76.4, 191 ms,
USD 133 per million benchmark tasks, and Bison 31B 75.9, 154 ms, USD 345 per
million benchmark tasks (observed 5 December). The benchmark is not maintenance
ground truth. Liquid leads document decisions (77.2 vs 73.3); Bison leads
When2Call (98.4 vs 97.0), workplace judgement (93.5 vs 89.7) and symmetry
(89.2 vs 86.2). Record per-task calibration and critical failures, not rankings.
Source: https://artificialanalysis.ai/decision-models/d1-3-ultra ;
https://benchlm.ai/benchmarks/artificial-analysis-decision-index ;
https://www.liquid.ai/models ;
https://huggingface.co/baselabs/bison-1 .

- Liquid d1.3-ultra: hosted candidate; no exact downloadable weights verified.
  Verify current model ID, endpoint, capability, price, retention and version
  identity using official documentation before qualification.
- Base Labs baselabs/bison-1: 31B Gemma 4 derivative, MIT modifications and
  Apache-2.0 base; verify both licence texts, exact revision, weights and
  executable dependency closure. Hosted Baseten advertises
  decision-models/baseten-bison-latest; mutable alias is discovery only, not a
  pinned challenger. Local BF16 weights alone require about 62 GB; do not
  infer free-runner fit from quantisation or an unofficial GGUF. Quantised
  implementations and specialised decision heads require separate parity,
  rights and resource qualification.
- Preserve d1.2-ultra as a hosted successor control, local d1-2B, deterministic
  rules and current free/local baselines. Discover smaller Base Labs candidates
  (e.g. joey-1) or other maintained compact checkpoints only through existing
  catalogue and role qualification. No unverified default replacement.

## Decision placements and independent authority

| Role placement | Model may propose | Independent gate |
| --- | --- | --- |
| Issue and failure triage | Duplicate candidate, failure class, likely owner | Exact issue/run/head identity, known deterministic taxonomy |
| Repair eligibility | Safe eligible repair class, abstain or escalate | Existing scope, preimage, risk, privacy, rights and writer policy |
| Tool routing | One member of caller-supplied allowed set, or no tool | Independent permissions, bounded budget and explicit action contract |
| CI diagnosis | Candidate cause, targeted test suggestion | Real reproduction and dependency-aware mandatory gates |
| Merge conflict | Select a bounded semantic repair strategy, not a patch | Native Git, AST/structural invariants, tests and reviewer |
| Evidence assurance | Sufficiency, contradiction or missing gate | Independently authenticated receipts, mandatory checks and exact-head proof |
| Candidate review | Suggest promote/hold/reject for a role | F04 oracle, F06 admission, F07 verified evidence, protected merge |

Do not give a model shell/write/merge/approval credentials or allow it to
reinterpret model output as policy. Never let a decision bypass a mandatory test,
privacy or security gate, or accept a model's self-certification. A failed,
unknown or contradictory result is a hold or escalation through the existing
queue, not a permission grant. No patient, employee, enterprise operational,
credential, private patch or live PR contents in hosted research.

## Ordered work, existing owners

- [ ] F06: register both identities and capabilities through the existing
  catalogue/role owner; distinguish hosted and local exact tuples, unknown
  prices and mutable aliases. Reuse model-role admission, no second registry.
- [ ] F04: preregister paired text-only frozen synthetic cases, including
  adversarial injection, unknown and duplicate options, unsafe eligibility,
  wrong tool, model disagreement, paraphrases and option permutations. Use
  independent reference or deterministic oracle; keep grouped holdouts locked.
  Compare native rules, current free/local paths, d1-2B, d1.2-ultra, d1.3-ultra,
  Bison 31B and a compact challenger. A full pair uses identical evidence and
  questions; compare cost, reliability and coverage, not just accuracy.
- [ ] F06: test-first wire capability and schema negotiation; stub only until
  existing holds clear. Reject unexpected labels, incomplete or non-finite
  probabilities, malformed results, unexpected identities and oversize input.
  Preserve provider-native observations, never silently normalize an error.
- [ ] F03/F07: reserve per-run and aggregate request/token/cost ceilings using
  existing reservation and receipts; unknown price/cost, expired admission,
  unavailable model or budget refusal fails closed. Default paid cap is zero;
  keep openrouter/free then kilo-auto/free then qualified local CPU path
  unchanged. Explicit separately approved synthetic paid experiment is a
  distinct manual profile, not a fallback or scheduled job.
- [ ] F04/F06: qualify on independent matched cases; report critical false
  eligibility, missed escalations, tool-selection errors, selective
  accuracy/coverage, Brier and calibration, p50/p95/p99 latency, total verified
  spend including retries, failure denominators, reviewer burden and delayed
  rework. Freeze task-specific tolerances and subgroup uncertainty before
  inference. Zero observed critical failures alone is not proof of safety.
  Compare single-model, cascade and disagreement escalation without assuming
  independent errors. Record negative or inconclusive findings.
- [ ] F07: bind model/provider/version, role, schema, input digest, permissions,
  budgets, actual usage, validated output, oracle and policy digest to signed
  receipts; authenticate separately and support invalidation, disable and
  rollback. Reassess with existing 30-day cadence and material-change trigger.
- [ ] F01/F03: shadow only on separately approved public inputs after gates;
  consumer pin update via protected PR; maintain native deterministic control
  plane. CareOps first as a public engineering consumer; OncoReg and other
  eligible repositories follow current enrolment and no private deployment
  work. Domain clinical/governance decisions stay separate from code maintenance.

No new workflow or runtime behavior in this source increment. CI, independent
review and receiving-main reconciliation remain pending. Subsequent code changes
require fixture-first RED/GREEN, the documented Python 3.15.2 full policy gate,
exact-head checks and relevant approvals. No result from this plan is a measured
model comparison.

## 5 December — frozen maintenance decision diagnostic

Refs #192 (F04/F06/F07). New offline public synthetic diagnostic:
`tests/fixtures/decision-maintenance-v1.json` contains 16 author-constructed
cases, eight policy families, one eligible and one ineligible proposal per
family. Four development and four separate diagnostic families; the latter
are public, not a sequestered or independently adjudicated holdout. Labels
refer to eligibility of a proposal for independent review under a constructed
rule, not actual repository authorization. All inputs are fabricated. The
fixture hash is fixed; future variants require a new version. The projection
separates truth/task labels and case identities from model input, which is
limited to rule, evidence, proposed action, question and two eligible/ineligible
options. There is no transport, live input, model credential or execution.

`scripts/decision_probability_evaluation.py` reuses the existing paired
maintenance evaluator, taking caller-validated binary probability P(eligible)
represented as integer parts per million. Provider distribution conversion and
identity/receipt authentication are not implemented here. Reject malformed,
out-of-range, noninteger and foreign-case values. Distinguish missing,
unavailable, refused and invalid observations. Individual Brier scores include
only observed valid probabilities, while paired Brier uses the common case
set with explicit eligible/observed denominators. Five fixed probability bins
show mean predicted probability and observed safe counts; four fixed symmetric
thresholds (0.50, 0.75, 0.90, 0.95) report abstention, coverage and false acceptance
and rejection using the established paired evaluator. Ties abstain. An arm
with no valid result is unknown, never zero-error or zero-cost. No threshold
selection or promotion, no resource observations supplied.

Local Python 3.13.5: missing-module RED for both new test files; seven focused
tests then passed and compileall passed, using unchanged existing evaluator
Git blob `439044bfb1be025ecc52f6c8178a07388385ecfa` verified against main.
The source and test blobs were compared on transfer. Fixture SHA-256
`3926b4c6695f326f1b809ef993fc88af1154d5bd4fdae6f1ba3c49de414c7257`.
Full required Python 3.15.2 policy suite remains hosted. No actual model
performance claim; next add independent task oracles, locked grouped
counterfactual/paraphrase/option-permutation cases, authenticated adapter
receipts, calibrated risk/coverage, latency and cost, and existing
qualification and spend/egress gates before any comparison or operational use.

### Native binary decision boundary — 5 December

Refs #192/#300/#301/#303 and [models_lang #13](https://github.com/edithatogo/models_lang/pull/13).
Prioritise the publisher Liquid d1-2B-GGUF revision
`4a181094d1b6addfaa3a0956f78e7ab2aa406a0c`, text-only Q4_0 (1,049,617,728
bytes), native llama.cpp b11960 `/v1/systemone`; reuse existing
[StandardFlow historical CPU qualification](https://github.com/edithatogo/standards_check/blob/main/conductor/tracks/01-canonical-standard-pack/semantic-reconciliation-qualification.md),
including run 45754736904/artifact 15087556116 and exact documented
asset/runtime identities. Historical results were task-specific, not
maintenance admission. Q8_0 comparison needs independently verified hash
and quantisation parity. Publisher Joey setup requires CUDA and patched
OneJev, not established CPU support. Retain it as a distinct candidate;
do not infer ordinary GGUF or chat-completion equivalence.

`scripts/decision_native_choice.py` is a pure offline request projection
and native single-answer normalizer, covering the local publisher choice
shape with optional confidence. Only the existing input view is projected:
rule/evidence/proposal as JSON state, fixed named options, one question.
The option permutation preserves label meanings; no truth or case IDs.
The answer parser rejects duplicate keys, unsupported/extra fields,
non-finite or out-of-range probabilities, excessive exponent/size,
incomplete distribution, inconsistent confidence and non-argmax choice.
A tied distribution is preserved for downstream abstention. Original
decimal probabilities and raw-answer digest are retained; no renormalization.
A one-ppm sum/confidence tolerance and round-half-even ppm projection are
diagnostic choices, not a calibrated operational threshold. The module
does not authenticate a provider/model or response-to-request association;
those are required in a later trusted transport receipt. No network,
credential, download, inference, admission or write authority.

Hosted RED on test-only head `fcff4123f3c8031f3fa794f379fa3920c314935a`,
[policy gate job 145612700424](https://github.com/edithatogo/repository-standards/actions/runs/47500337388/job/145612700424):
expected missing-module error. New implementation follows that failing
test. Require exact-head full policy, review and receiving readback.
No real model result or new runtime receipt; preserve #260 containment
and independent rights/runtime/egress/spend gates.

### Exact CPU asset metadata preflight — 5 December

Refs #192/#303/#304 and models_lang #13. Reuse the earlier StandardFlow
CPU receipt and its two existing reviewed SHA-256 values in
`tooling/decision-native-assets.sha256`. Observe only the exact publisher
Hub revision `4a181094d1b6addfaa3a0956f78e7ab2aa406a0c`, the Q4_0 LFS
pointer and size, the Q8_0 file and pointer metadata, exact README/LICENSE
Git blob identities and actual bounded small-file bytes, and the official
llama.cpp b11960 Ubuntu x64 release asset metadata and digest.
Q8_0 has no independently reviewed SHA-256 pin here: retain any valid
publisher-advertised digest separately, not as independently pinned or
verified weight bytes. No fetch of any weight, archive or executable.

Reuse the existing NLI metadata decoder, small-file Git blob verifier and
bounded public Hub transport, plus bounded fixed-URL anonymous GitHub API
GET. Strict model/revision/access, format, sizes, LFS identity, document
identity and archive release/name/URL/digest checks; provider failures
remain independent and non-passing. Fixed diagnostic codes, no raw
provider content or credentials in receipts. The path-limited
`Decision asset metadata preflight` workflow runs only for same-repository
PRs, relevant main changes or manual main dispatch, ordinary public CPU
runner, read-only repository permission and scrubbed environment; no
schedule and no duplicate full unit-suite run in that job.

Hosted RED at `8810412c2658956a06f2c123fba4f2365086ec3a`,
[policy job 145620268002](https://github.com/edithatogo/repository-standards/actions/runs/47502766219/job/145620268002):
expected missing-module failure. New implementation and tests follow;
full exact-head policy and actual native metadata canary remain required.
A metadata success is not an authenticated artifact receipt, actual bytes,
licence or runtime clearance. LFM Open License v1.0 is conditional; its
commercial-use and entity threshold require use-specific review (not
inferred from public availability or a personal account). No execution,
admission, paid spend, egress of case content, writer or promotion.
Preserve #260 containment. Next obtain independently authenticated
asset/runtime and rights evidence, qualify download-only verification and
then isolated native load/cleanup/readout parity; do not bypass gates.

Native adverse observation: [metadata run 47503174882](https://github.com/edithatogo/repository-standards/actions/runs/47503174882)
failed exit 2. Independently downloaded ZIP artifact 15925637200,
578 bytes, SHA-256
`093de571bece804eb3df194801868dabe240915a7ecdfd889c85ce2f590aadc0`
matches the producer. The official b11960 archive metadata independently
matched the existing digest; observed archive size 22,686,210 bytes.
The Hub model check held on asset_identity_or_size. Re-read exact publisher
tree: Q8_0 Git blob OID `49f77dd184a0a5e1261eaba0e839770c4aaa3989`,
not the mistranscribed OID in both source and synthetic fixture. Correct
both; retain failed receipt, no relaxed identity, size or LFS check.
The repeated fixture pin error demonstrates why real metadata observation
is necessary. Fresh full policy and native metadata results required.

### Offline snapshot byte gate — 5 December

Refs #192/#304/#306. #304 merged at
`540179c4624b531818b450348af5fb8045f319c1`; all four exact-head workflows
passed. Actual receiving [metadata run 47503548193](https://github.com/edithatogo/repository-standards/actions/runs/47503548193)
succeeded. Artifact 15925672636 (938 bytes) was independently downloaded,
SHA-256 `f036b06089e0625872b183b66e5b1a660dd2bf58e09a6ad11b55203d44cf9ff1`
matches producer, and the receipt binds the receiving revision. Official
Q4_0 LFS and runtime archive digest match prior StandardFlow pins; actual
small documents match pinned Git blobs. Q8_0 publisher checksum observed,
not an independently qualified pin. No weight or runtime archive bytes
acquired; no authenticated attestation, rights approval or runtime admission.

`scripts/decision_asset_snapshot.py` reuses the existing descriptor-relative
no-follow path walk, file identity and streaming hash functions. The fixed
snapshot contains only Q4_0 (1,049,617,728 bytes) and the b11960 Ubuntu x64
archive (22,686,210 bytes), checked against the same existing manifest.
Reject symlink ancestors/entries, traversal, hard links, missing/extra
entries, wrong sizes/hashes, and changes during verification. Reopen the
directory to check identity. No download, extraction, process launch or
runtime load. Caller must preserve an exclusively controlled read-only
view after verification; future mutation, archive member inventory,
runtime dependency closure and native containment remain separate gates.
Command for a later already-acquired snapshot:
`PYTHONPATH=scripts python scripts/decision_asset_snapshot.py --snapshot /trusted/snapshot --revision <exact-source-sha>`.
Output is value-limited JSON, not an authenticated receipt or grant.

Hosted RED [47503619254/job 145622908496](https://github.com/edithatogo/repository-standards/actions/runs/47503619254/job/145622908496)
on `890abd940a30e73dd1fcd976f9a2bd7c552560d8`: missing module as intended.
Six new tests use real small synthetic files and patched test-only sizes/pins;
actual asset size and SHA-256 verification has not occurred. Fresh full
policy and review required. No new workflow, model execution, paid spend
or operational authority; preserve #260 and all independent qualification
gates.

### Native response and paired order evaluation — 5 December

Refs #192/#303/#305/#306, with #307 separately owning archive acquisition. #306 merged at `0abaedc7a41712cc4e4d9e78959b155b4142e2b1` after three successful hosted workflows, ten check runs and exact-head automated review without findings. No actual weight-byte verification or runtime admission. #305 original head `e533fbb46685acfe17c6f5b60e3fd3c5cbe4a646` passed three hosted workflows (policy run 47503188447, privacy 47503188449, lint 47503188432). Receive #304/#306 current main with their exact files; preserve the prior response normalizer/test blobs. No overlap with the active #307 path set.

Native b11960 server response format was checked against [the exact runtime source](https://github.com/ggml-org/llama.cpp/blob/b11960/tools/server/server-context.cpp) and [decision implementation](https://github.com/ggml-org/llama.cpp/blob/b11960/tools/server/server-decision.cpp). The complete-envelope parser verifies the expected model alias claim, single answer, bounded positive input-token count, zero output tokens and exact raw envelope digest, without claiming authenticated identity. It reuses the existing decimal choice normalizer. The new batch adapter projects the existing 16 frozen cases into exactly 32 request bodies (normal and reversed criteria order) with preserved wire ordering; no labels or case IDs in the request body. The transport remains external and held. Score only supplied records bound to their exact expected request digest, retain distinct invalid/refused/unavailable/missing dispositions, raw response hash, native probability and reported usage. The digest association is only caller-supplied, not authenticated. Reuse existing probability diagnostics separately by development/diagnostic split, comparing order arms (not a native policy baseline); report paired denominators, flips across 0.5, tie transitions and absolute probability shifts. No inference or promotion. Native runtime must establish whether wire-order changes are actually reflected in its option processing. All resource/cost measures and external provenance stay unverified.

Local Python 3.13.5: exact four dependency source blobs and frozen fixture SHA-256 reproduced; RED missing batch module, GREEN four focused batch tests including real fixture, reversed binding mismatch, incomplete pairs, and failure/identity controls. New tested source/test blobs `21011b8a0f842a44ccd68705715528737c87fc53` and `523428d270421be2a2c48990a6ff4fea68e396bb`. Full required hosted suite, independent review and receiving validation pending. No new workflow, model loading, credential, spend, deployment or source writer. The 16 author-constructed examples are development diagnostics, not independent safety evidence.
