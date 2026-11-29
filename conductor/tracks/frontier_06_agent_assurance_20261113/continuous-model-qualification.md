# Continuous local-model discovery and qualification — 29 November 2026

Refs #192, #69, F06/F07, #203, #208. This increment does not edit the held
#196 or #202 candidates, existing scanner workflows, the shared track index
or any activation policy. Main prior to this increment: c68a136581a23687e145a1bd09d0653a14e0749e.

## Existing workflows and model evidence

Main has 25 workflow definitions: seven language/document CI workflows
(Python, Rust, Node, data, docs, LaTeX, Typst), privacy/secrets and its tests,
Zizmor, Scorecard, coverage evidence, criticality, product metadata,
estate conformance, managed-remediation planning, supply-chain evidence,
Grype policy and release rescan, Rust dependency policy, the reusable
offline AI-security receipt adapter, policy gate, PR inventory,
inventory-coverage and signed inventory snapshot canary. Reusable definitions
and actual consumer activation are distinct. Estate collection still requires
its dedicated credential; remediation apply remains fail-closed. Presidio
uses pattern/checksum recognizers without a neural NLP model. The offline
security adapter verifies an external runner receipt, not model superiority.

#196 contains the only executed F06 maintenance-model experiment. It pins
cross-encoder/nli-MiniLM2-L6-H768 to c847a3c0e1cad93a5343183ef183f3044e3fc7c2,
with checksum-pinned ONNX assets. Its 12 synthetic cases (11 correct vs 9 exact,
zero false accepts among eight negative labels for both) do not qualify a
production champion. The separate security-review receipt is still missing;
#202 exact-head independent submitted approval remains missing. Both heads
require fresh receiving-main evidence. No additional inference experiment until
the existing F06 gate permits it.

## Implemented catalogue workflow

The new main-only model-catalog-watch workflow runs weekly Monday 01:43 UTC,
manual dispatch and relevant main push. It uses pinned existing actions,
Python 3.15.2 and no new packages. The public Hugging Face HTTPS metadata
collector strips the environment, sends no token, disallows redirects/proxies,
uses fixed provider endpoints and caps request size, timeout, page size and
total workflow duration. It never obtains weights, model-card text, private
source or runs a model. Each of ten roles has explicit curated candidates plus
bounded newest-created and download-sorted searches. All output rows are
untrusted metadata observations, not measured rankings, runtime/rights
qualification or endorsement. Unknown licences, custom code, unknown formats/
parameter estimates and >8B parameter hints are holds. Even apparently
permissive metadata requires full licence/asset/runtime review. Search terms,
downloads and release dates are not measures of maintenance capability.
The 8B figure is an initial screening heuristic, not proof of runner fit.
Conflicting metadata, partial responses and unavailable seed observations are
explicitly accounted; no arbitrary raw provider payloads are published.
The report flags the experimental MiniLM pin's observed catalogue drift,
not an instruction to update its pin. All roles have benchmark_state=not_run;
global catalogue completeness, benchmarks executed, promotion and write
authorization remain false. Public metadata artifacts expire after 90 days.

Initial candidates include Qwen3-Embedding/Reranker-0.6B, BGE-Reranker-v2-M3,
ModernBERT-base-nli, Qwen2.5-Coder-1.5B and Qwen3.5 2B/4B, Liquid LFM2.5
1.2B Instruct/Thinking, GLiNER and optional guard/VLM candidates. Jina v5
embedding and v3.5 reranker are research comparators with CC BY-NC 4.0
restrictions, not presumed operationally admissible. New large MoE checkpoints
must be evaluated by total memory/weight requirements, not activated parameter
count. The list is not a claim to have found the world's best or newest model.

## Qualification and safe updates

1. Weekly discovery reports new candidate metadata and current revisions.
   Track catalogue freshness, provider failures, candidate changes and actual
   subsequent evaluation coverage separately. No live model download or
   arbitrary model selection by discovery alone.
2. Resolve #196 and #202 with independent evidence and fresh receiving checks.
   Complete F01 credential-visible live collection and F02 before F03 writer
   activation. Provision approved private Linux storage with signed receipts,
   retention preserving replay identity, capacity alarms and off-host recovery.
3. For each role, freeze a versioned independently labelled held-out cohort,
   deterministic baseline and (where qualified) champion. Pin exact candidate
   weights, tokenizer/config, runtime image/wheel closure, licence, corpus,
   oracle and policy. Qualify native offline sandbox boundaries, resource caps,
   timeouts, process cleanup and negative controls before inference.
4. Run monthly and on reviewed candidate/runner/corpus changes; require a
   bounded synthetic experiment first, then independent evaluation and review
   of held-out tasks. Use the existing paired_maintenance_evaluation for typed
   decision outcomes, maintenance_followup for delayed outcomes, and role-specific
   ranking, span and repair oracles. Reuse qualified native providers; do not
   create a second inference service or treat model-produced tests as oracle.
   Retrieval/reranking use Recall@k/nDCG; routing uses typed success/abstention;
   CI uses wrong-retry and missed failure counts; repair uses immutable tests
   and semantic/security checks; reasoning and security use false acceptance
   and counterexample recall; privacy uses independent spans and FN/FP;
   visual validation is optional only where rendering defects warrant it.
5. Report paired improvement/regression, held-out coverage, safety errors,
   uncertainty, p95 time/peak RSS/runner cost, missingness and resource
   measurements. Require no forbidden acceptances or policy regressions,
   adequate independent sample sizes, prespecified noninferiority/superiority
   margins and compute budget. Never substitute a benchmark card for local
   comparison. Default to deterministic baseline or abstention when evidence
   is missing. Incumbent remains pinned; do not update based on rank alone.
6. Recommend only evidence-supported changes via scoped PR, exact-head
   security/independent review and protected integration; record previous
   pins and rollback, requalification on changed assets/runner/policy/data,
   and automatic suspension of unqualified execution. No automatic promotion.
7. Retain independent outcome receipts and delayed follow-up, quantify
   maintenance effort/cost and escaped defects, compare recurrence across
   repository archetypes, introduce preventive controls and opt-in risk-tiered
   pilots only after qualified App-writer scope denial, idempotency and rollback.
   Extend to Renovate, documentation, review, bounded issue remediation,
   community standards, code quality and tests using deterministic tools first.

Steps 2–7 are requirements, not claims of implemented recurring inference,
qualification, automatic model replacement or estate deployment. The schedule
of discovery is independent of the held inference lane.

## Local qualification

Python 3.13.5: missing-module RED followed by 14 passing focused methods;
added transport and malformed-JSON tests, all 16 focused methods passed.
Source and test Git blobs: 9f74bcfb5ea1a6c8fbc010c700975c39cbb233a2 and
328ece4a1d60ccaef917fa285475a98bd82e83ea. Workflow blob:
b5c5ff3294e10188531fd3d76397c7e9ae124a0f. Local direct Hub network unavailable;
native provider canary on receiving main required. The repository full suite,
applicable hosted checks and independent exact-head automated review must pass
before integration. No operational discovery success claimed before reading
the native canary result.
