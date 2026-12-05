# Signed model catalogue and monthly readiness monitor

F06/F07, refs #192, #213, #216, #217. Separate assurance slice, not inference,
admission or promotion. Existing #196 security-review and #202 independent
submitted-approval holds remain. F01 credential and private durable storage
remain operator-controlled. No new model download, experiment, privilege or
repository writer.

## Implementation

The existing weekly/main-push public metadata producer signs the exact ZIP
digest returned by its pinned upload action in a separate minimal signer job
only after successful collection. The existing 14-role catalogue remains
canonical; failed collection is preserved but not signed as successful.
The signer has OIDC/attestations write only in its isolated job; acquisition
retains read-only permissions and anonymous bounded Hub requests.

A separate main-only read-only consumer runs independently on producer-path
pushes to main, Mondays at 04:43 UTC, monthly on day 1 at 03:43 UTC, and on
manual dispatch. It deliberately does not use workflow_run. A trusted push
selects the exact receiving-main head and waits at most twelve bounded
provider queries with eleven ten-second sleeps for the producer to complete.
A missing, ambiguous, failed or substituted producer is held. Selection
binds run ID, attempt and revision; no implicit older or rerun substitution.
The monthly selection requires a scheduled observation in a bounded preceding
eight-day window and never silently chooses an older successful run over the
latest failure. This is a cadence/readiness check, not a completed monthly
model benchmark. It fails on missing/incomplete listing and unavailable or
unreviewed evidence. It does not prove exhaustive history, guarantee schedule
delivery or replace independently monitored freshness.

The consumer binds the exact repository/workflow/run/attempt/revision and
archive to separately retrieved provider metadata; uses the existing bounded
GitHub transport and native attested_evidence verifier; checks six explicitly
reviewed producer Git blob pins; validates bounded single-member ZIP, strict
JSON and the schema-v3 canonical role/seed/authority contract; requires signature
and run binding and refreshes mutable metadata afterward. Source pins are
reviewed component identities, not full execution dependency closure. No
unsigned fallback. Role-level output records candidate counts, screening
counts, baseline, canonical metric and cadence with explicit hold_missing_admission
or hold_no_candidates. All authority and actual benchmark flags remain false.
No candidate identifier, model bytes, private source, raw provider output or
credentials in the readiness report. The current registry has no champion.
Neither screening-clear metadata nor a successful signed producer run admits
any model. Both artifacts still expire after 30 days; durable retention,
authenticated outcome and benchmark evidence remain separate gates.

## Evidence

Base 1c1415f48489b26cc2bff4a6b449780a6fc90698 includes #217 actual
candidate wheel acquisition/resolution with all six receiving checks passed.
The catalogue producer source and paired evaluator dependencies are exact
merged blobs. Local Python 3.13.5: missing-module RED followed by all 13
focused unittest methods GREEN. Compilation passed. Tested exact source/test
blobs 5cf857bb2abd5a25bc4a98b9f9673c31d8274af1 and
0eca16c3a5d111f12c3ccf5796193e7f012bf2c5. Producer and consumer workflow blobs
f4545ac8bcf4c0b0f5d8445786020034590f42b5 and
31751c2217c3aa85558f64049f019ffc2774dcd2; producer pin checked locally.
The previously verified unsigned #216 archive (SHA-256
5a13473c7b8094419f3be7269781466fb392387d352c1c5ee77238e571deb024)
also passed the new content validator with 321 distinct candidates, 14
roles and experimental revision_changed. This was content validation only,
not a signed receipt or current scheduled success.

Hosted policy, current-head independent review, receiving-main producer
and independent consumer canaries and actual verified aggregate artifact
remain required. Monthly cadence and failed-run behavior require operational
readback. No expansion of model execution or promotion authority.

## Review and security corrections

The original submitted head 2376ffb967b7d073de231e7e46cdcee5d62ca28a had
a hosted zizmor code-scanning failure for the workflow_run trigger and an
independent P1 finding for a mistyped paired evaluator blob pin. Both are
corrected without suppression or reduced acceptance requirements. The new
independent push and scheduled observer is read-only, checks exact producer
completion and rejects changed attempt or revision. The actual checkout
files are hashed in a new regression, which reproduced the incorrect
38-character pin before correcting it to the verified merged 40-character
blob 439044bfb1be025ecc52f6c8178a07388385ecfa. Six producer pins match
actual bytes, not mock constants. Added three push/selection controls and
one pin regression. Local Python 3.13.5: 17 readiness and 24 existing
catalogue tests passed (41 total), compilation passed; exact corrected blobs:

- script: 3768a9e99be2bbf5840ebecc2234ea3029d9f614
- tests: d7e57d5e7d15cf250e5c1b65985ba7459fc49832
- readiness workflow: 992c378ba8c22d6976df59db6bc0669768102154

The producer workflow and its signing job are unchanged from initial #218.
Fresh exact-head checks, review and actual independent producer/consumer
canaries remain necessary. Recurrence and durable storage are not qualified.

## 5 December 2026 — authenticated role-specific review queue

Refs #192 #69 #19. #295 merged at `b7128af0d22dbf9a1bff4da850e1d8b5c7558b2d` after all three refreshed workflows, ten observed check runs and independent review passed. The manual synthetic gateway adapter is received, not operationally qualified. The existing signed Hub snapshot (producer 47323795363, artifact 15836826169, SHA-256 359f75698871a2d775521c455c7dfe06a4cd42a309e75e165969e46b24f39f98) contains 323 distinct candidates over 14 roles; the companion free archive 15834707314 (ef745634447f0a277634807dcf3588a892a671e123904ffa3ba5f5a45a8d217e) contains 11 OpenRouter and 9 Kilo candidates. Local downloaded ZIP digests were independently reproduced; the existing readiness receipt verifies the Hub signature, not the free archive signature. Do not misrepresent either catalogue as performance evidence.

Extend the existing read-only consumer to separately authenticate the companion free archive against the same pinned producer, exact run/attempt/revision and digest. Validate the fixed v1 schema, bounded free IDs and consistent partial/provider observations. A missing or invalid free archive is explicitly held rather than silently replaced with older/unsigned data; Hub evidence is independently preserved, and mutable run/archive identities are refreshed. No producer or schedule changes. The next normal weekly/monthly readiness run or an explicit manual dispatch qualifies native execution of the updated consumer.

The readiness output now intentionally includes a bounded public model-identity queue rather than counts alone: at most three curated local comparators, three absent comparator observations and one small screened discovery lead per role. Seed revisions retain their exact observed identity; explicit pin drift is held. Reuse the existing role/metric taxonomy, not a new registry. Compact candidate priority is a review heuristic, not quality ranking or admission. Curated specialist comparisons: [Granite Embedding 97M multilingual R2](https://huggingface.co/ibm-granite/granite-embedding-97m-multilingual-r2) against Qwen embedding, [BAAI bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) against Qwen reranker, [GLiNER2 PII](https://huggingface.co/fastino/gliner2-privacy-filter-PII-multi) against the existing privacy seed; GLiNER2's own model card notes substantial false-positive limitations. Only currently observed models appear as local candidates. Hosted role hypotheses select from currently advertised explicit free IDs: Nemotron 3.5 Lightning and ERNIE 5.5 Flash for coding/reasoning, Nemotron 3 Ultra as escalation comparator, LFM3-1.7B for simple diagnosis/routing/language. Source: [OpenRouter free models](https://openrouter.ai/collections/free-models), [ERNIE model](https://openrouter.ai/baidu/ernie-5.5-flash-preview:free), [Nemotron Ultra](https://openrouter.ai/nvidia/nemotron-3-ultra-550b-a55b:free), [LFM3 GGUF](https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF). LFM3 GGUF declares lfm1.0; rights and runtime must be reviewed independently. Parameter hints are not resident memory measurements. Newly observed free IDs not yet classified are surfaced for review, not routed. No hosted privacy/security/verification or other specialist role selected from text-chat metadata. Explicit free availability is distinct from router eligibility and execution-time cost. All evaluation, promotion, inference and write authority remain false.

Next: measure paired role-specific performance using the existing frozen cohort, native baseline, independent oracle, zero harmful acceptances/regression controls, runtime/rights evidence and cost per durable repair. Retain the runner-local and App writer holds. No model champion is declared. Local TDD: missing-module RED followed by initial six passing tests; additional missing namespace/absent seed/taxonomy tests reproduced failures, all seven final focused methods passed on Python 3.13.5. Exact helper/test blobs `abac29ecabc416a6808977b469086c06a0c43808` / `952817690f5d8c4398c4f557d3df7af4c783e250`. Integrated verifier changes and two integration regressions await the full pinned hosted policy suite and independent review. This is a metadata shortlist, not a completed benchmark.

### Review clarification — 5 December

Partial-provider eligibility already short-circuits on `status == observed` before indexing price metadata. Added explicit regression for each unavailable/invalid provider while its counterpart remains eligible; all eight focused tests passed locally on Python 3.13.5. Exact tested test blob `3359acfd9e407ced583a40704e115785bfe58fd6`; the original queue helper remains unchanged. Return a new free readiness dict when binding attestation evidence rather than mutate the fresh description. Hosted checks still required. No inference or admission authority.

## 5 December — concurrent decision-model receiving reconciliation

Main advanced to `a0a57c4778e8b898612b9c8237ea109e501077aa` with the F06 [decision model comparison](decision-model-comparison-20261205.md), adding exact public observations for `LiquidAI/d1-2B` and `baselabs/bison-1`. The only overlapping file is this consumer's verifier; independently compared the common-base/current bytes and found exactly two updated producer pins for catalogue source and tests. Retain those receiving pins, the complete curated decision seed set and the prior signed free-catalogue consumer and queue implementation. All four #296 workflows and independent review passed at `cd09c7f5f6703ffe557a4934394a72bcbdfd5f02`; new combined head requires fresh hosted verification. The latest receiving producer/readiness runs 47492294948 and 47492294918 succeeded with the decision seeds; those receipts do not qualify the new consumer. No change to source producer, schedule, model authority or paid budget.
