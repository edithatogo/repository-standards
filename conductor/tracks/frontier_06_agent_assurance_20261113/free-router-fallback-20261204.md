# Free hosted inference and runner-local fallback — 4 December 2026

Refs [#192](https://github.com/edithatogo/repository-standards/issues/192), F03/F04/F06/F07, #24 and #69. Receiving main inspected at 57e4a2ef8ed8b0739ab9070d64bc7a41a400a6f8. This is a scoped amendment to the earlier local-only design, not a new track, registry, scheduler, service or writer. The existing synthetic-only inference/admission holds, #260 containment and independent acceptance gates remain intact.

## Routing contract and provider choices

Native Git, structural merge, lexical retrieval and typed rules first. Only unresolved, independently classified eligible tasks may enter model routing after qualification. First use OpenRouter `openrouter/free`, then Kilo `kilo-auto/free`; both are stable virtual model IDs with changing upstream candidates. For an explicit model preference, refresh the public catalogue and select only an eligible previously reviewed zero-price `:free` variant. Missing, repriced, unsuitable or unavailable variants are excluded; new variants are discovery candidates, not admitted models. After bounded hosted attempts, try an admitted local CPU model on the same GitHub Actions runner (separate isolated job if the trust boundary requires it). No GitHub Models service, external GPU server or persistent inference daemon. If no eligible route or independent validator rejects every proposal, abstain and escalate to the existing F03 queue.

| Provider | Decision |
| --- | --- |
| OpenRouter Free Router | First hosted route; documented zero-price virtual ID; dedicated restricted credential and provider-side zero-price enforcement must be qualified before sending any input. |
| Kilo Auto Free | Second hosted route; documented free virtual ID, anonymous free-only access where confirmed by actual canary; no paid tier, BYOK or paid fallback. Kilo warns that inputs may be logged or used to improve services, including NVIDIA trial endpoints. |
| NVIDIA NIM | Optional separate developer-prototyping candidate only, pending applicable terms, actual allowance and independent non-paid authorization; no production reliance. |
| Hugging Face | Existing Hub catalogue, pinned weights and optional hosted route only if a verified entitlement and independent availability warrant it. |
| ModelScope, Requesty, Vercel Gateway, OpenCode Zen, Groq | Compare documented recurring allowance, scope, terms, independence, zero-spend controls and measured residual need before adding adapters. No speculative integration. |
| Cloudflare | Defer unless smaller specialist tasks demonstrate a useful incremental allowance. |

Sources observed 2026-12-04: https://openrouter.ai/openrouter/free ; https://openrouter.ai/collections/free-models/ ; https://kilo.ai/docs/gateway/models-and-providers ; https://kilo.ai/docs/gateway/authentication ; https://kilo.ai/docs/getting-started/using-kilo-for-free ; https://build.nvidia.com/ . Public documents are not authenticated endpoint or contractual qualification. Shared upstream capacity may limit redundancy.

## Incremental acceptance

1. Source increment: reuse `bounded_process` for anonymous, fixed-URL, byte/deadline-bounded catalogue metadata only; strict text-chat free-variant filtering; synthetic route plan and stub validation/fallback. No prompt, key, actual model invocation, schedule change, dependency, writer or promotion. Both routers are conditional synthetic prototype routes. No public/private live PR content is authorized. Source tests use the existing unittest gate.
2. Qualify actual catalogue responses on the fixed trusted endpoints (GET only), including price fields, context and modality metadata, response size, missing/duplicate/repriced entries, rate-limit/transport failures; integrate sanitized observations into existing model catalogue surveillance/readiness and signed F07 evidence, not a second scheduled workflow. Unknown or incompatible metadata excludes a candidate. Fresh observations are necessary but not sufficient for zero spend.
3. Review trial terms and egress policy for each router and its underlying providers. Establish separate non-funded/restricted credentials or verified execution-time zero-price controls, disable paid fallbacks/BYOK/tools, bound input/output and request deadlines, independently check response model identity, usage and cost. Unknown actual model/cost is a hold, not evidence of free execution. Synthetic benign and malicious fixtures only; no confidential, private, patient, credential or live PR material. No endpoint that cannot guarantee authorized zero spend. Qualify anonymous Kilo free-only behavior, OpenRouter free routing, and NIM separately when eligible. No evasion of quotas.
4. Receive the existing F06 runtime/rights/security/admission gates before enabling actual inference. Use the existing local GGUF/ONNX candidates, immutable asset/runtime pins, isolated CPU execution, measured resources and cleanup. The local fallback sentinel is not an admitted model or runnable job. No lifting of #260's literal hold in this PR.
5. Compare actual validated outcomes using F04 oracles: transport success is not resolution. Record provider/actual model, role, prompt and source digest, latency, tokens, quota and verified cost, independent validation, abstention, regression and delayed rework, with no raw prompts, patches, secrets or private metadata in public receipts. Unknown identity/cost excludes qualification. Use existing F07 durable receipts and F03 reservations/concurrency, not a new datastore. Bound attempts across jobs centrally; respect provider cooldowns/Retry-After and quota. No nested unbounded retries.
6. Promote explicit candidates only after the existing independent role-admission and safety gates; compare routers as dynamic routes on frozen synthetic tasks, requalify on drift and suspend missing/paid models. Only then consider explicitly classified approved public-source canaries; operational/private egress requires separate approval and actual controls. Never use provider output to authorize itself, shell commands, changes to gates or merge. F01/F02/F03 writer and remote transaction gates remain separate.
7. Reuse existing consumer rollout, exact-head review and native protections. Add optional providers only when current two-router plus runner-local coverage has a measured shortfall. Keep prospective fine-tuning, adaptive ranking and new specialist endpoints deferred until empirical evidence justifies them.

## Implementation and evidence boundary

`scripts/free_inference.py` and `tests/test_free_inference.py` are deliberately small and dependency-free. A route plan has at most two virtual routes, one currently free reviewed explicit candidate per gateway, and one runner-local sentinel. The metadata fetch is an unused read-only helper; the caller supplies current snapshots and independently reviewed candidate order. It does not persist or attest freshness or qualify pricing in flight. The fallback simulator exercises unavailable/rejected/validated branches using injected stubs; it is not a live inference client. Existing scheduler, policy and admission registry are unchanged.

Focused RED: missing module. GREEN: seven synthetic methods passed using Python 3.13.5; exact local tested blobs script 931391dbe0e3d0a1f90bb096fed2821d1f0dd2ea and tests badbd11fbc0199e3414e847c00f7ba816703263d. Python 3.15.2 full policy suite, actual metadata transport, independent review and exact-head hosted checks are pending. This environment cannot clone the repository; do not claim full validation, inference execution, admission, production activation or completed rollout.

### Review correction — 4 December

Original exact-head 208d2b9180d1469e39c592e1011fd1b7b3eef540 policy, privacy and security-lint workflow runs [47312190839](https://github.com/edithatogo/repository-standards/actions/runs/47312190839), [47312190725](https://github.com/edithatogo/repository-standards/actions/runs/47312190725) and [47312190784](https://github.com/edithatogo/repository-standards/actions/runs/47312190784) passed. Amazon Q identified a real failure to normalize JSON parse errors. Strengthened tests reproduced both malformed JSON and duplicate-key subcase failures; all seven focused tests then passed on Python 3.13.5 after catching ValueError (including JSONDecodeError and UnicodeError). Exact corrected local Git blobs: script `6121b0943c46c14d0f789a8e34984a9a8386ff29`, tests `2b763e2cb108ae70e06ca17fdf6534f03ce32de6`. The prior green checks do not qualify the corrected head. The separate pricing comment confirms the required-key guard already excludes empty pricing. No inference was performed.

### Credential-free catalogue qualification increment — 4 December

Stacked on #279 at ef2c6373df9c1f2160f1f2290aef46e9eb4419e9. Four additional focused controls failed on the missing observation function and then all eleven tests passed locally (Python 3.13.5). Reject non-finite JSON, preserve partial observations, distinguish absent/nonzero virtual-router pricing and explicit free candidates, and retain inference_authorized=false. Exact local Git blobs: script `f13ae845c70ffebef1c4c1aa7236de4fb02f56f5`, tests `bf03f15afe1a4f4076e9177bac4b768fe80d1501`.

A temporary path-limited, read-only qualification workflow runs on the dedicated same-repository PR and receiving-main push. It uses only anonymous public catalogue GETs, fixed endpoints and bounds, no inference, tokens or prompts, and preserves the sanitized report on incomplete observations. It is not a second scheduled surveillance lane. Once actual compatibility is established, integrate into the existing pinned surveillance and evidence-consumer contract in one coordinated change and retire the qualification-only workflow. No changes to the existing attested producer or its pins in this increment. No admission or operational authorization is implied by advertised prices. Actual runner outcomes remain pending.

## Receiving-main reconciliation — 4 December

Owner merged [#279](https://github.com/edithatogo/repository-standards/pull/279) at `23bc7a67f09912283af306eff704247b04183297` and [#280](https://github.com/edithatogo/repository-standards/pull/280) at `e2afeda2b002b753168aba9369ac5fa665db7ac9` (observed current main). Final PR heads were 51e92bd60b29f78edea57ed2a5c35953dca8ec9e and 4295e9a5de75eb09cc9d40e646d3c6b0d1896f35; both review-thread inventories are resolved. Earlier policy suites [47313662707](https://github.com/edithatogo/repository-standards/actions/runs/47313662707) and [47315781387](https://github.com/edithatogo/repository-standards/actions/runs/47315781387) passed, and live metadata observations [47314294024](https://github.com/edithatogo/repository-standards/actions/runs/47314294024) and [47315781319](https://github.com/edithatogo/repository-standards/actions/runs/47315781319) passed. These establish actual credential-free catalogue compatibility on the observed earlier heads. Latest refreshed-head policy and receiving-main runs were queued when inspected; do not substitute older green runs for exact revision acceptance. Receiving blobs for the source and eleven tests are f13ae845c70ffebef1c4c1aa7236de4fb02f56f5 and bf03f15afe1a4f4076e9177bac4b768fe80d1501.

### Consolidation and zero-price routing refinement

Refs #19, #192 and #69. Retire the temporary PR qualification workflow; the unconditional policy gate runs the free-router unit tests on PRs. Reuse the existing main-only weekly/manual/path-limited model catalogue surveillance workflow, adding a focused free-router observation job and using the existing signer for a separate free-router archive. This avoids repeating the temporary PR test/GET lane and avoids a new schedule or inference service. Synchronize producer source pins and readiness push paths. Retain the original Hugging Face report schema and archive identity; the separate free-router artifact is signed observation only, not consumed by the existing Hub readiness verifier. A free provider outage records an explicit HOLD in the report and job summary; observe-only success means a report was produced, not eligibility, and preserves the independent Hub observation. Failure to create, test, upload or attest evidence still fails the workflow. Default strict CLI continues to return nonzero on partial/ineligible metadata. No raw response content, prompts or keys are retained.

The synthetic router planner formerly admitted both virtual IDs irrespective of current metadata. It now excludes a missing, malformed, or repriced virtual route, keeps the other independently eligible virtual route and reviewed explicit free variants, then attempts the runner-local sentinel when qualified. Current observed zero pricing is necessary, not proof of execution-time zero spend. No actual inference authority or model admission is granted. Local RED reproduced five adverse assertions and one missing observation-mode function; all 13 focused tests then passed on Python 3.13.5. Exact tested Git blobs: source d538884c57ce5a548b9320a1c726da876b5dabb5 and tests a3bcbe52ebe7d202b2cd49d0db64b883a376e52f. Full pinned CI and receiving-main surveillance/attestation/readiness remain separate gates.

Do not activate inference, relax remote-write/model holds, or treat signed discovery as admission. Next: verify the new signed free-router archive and actual provider terms, budget enforcement, request/response contract and approved synthetic inference canary; local runtime admission and fallback remain independent.

## 5 December 2026 — fixed synthetic gateway qualification

Refs #192 #69 #19. Existing discovery and signed surveillance remain authoritative for catalogue observations; no change to their pinned producer. Current public provider docs checked: [Kilo anonymous access](https://kilo.ai/docs/gateway/authentication), [Auto Free and data handling](https://kilo.ai/docs/getting-started/using-kilo-for-free), [gateway billing](https://kilo.ai/docs/gateway/usage-and-billing), [OpenRouter free router](https://openrouter.ai/openrouter/free), [request price ceiling](https://openrouter.ai/blog/tutorials/how-to-get-the-lowest-cost-llm-inference-on-openrouter/). Kilo anonymous free models are IP-rate-limited, and Auto Free may retain prompts or route to NVIDIA trial endpoints. OpenRouter free variants do not require a credit purchase; the same API key can also access paid models. Catalogue price alone does not prove cost at execution. This narrow fixed synthetic prompt is trial use only; no project data, personal data, source content, issue text or secrets are sent as prompts. No admission of maintenance inference.

Add a dedicated manual-only GitHub-hosted canary, no new schedule. Operator enables MAINTENANCE_FREE_INFERENCE_CANARY_ENABLED=true only for the qualification run and accepts the applicable provider trial/data terms. Choose kilo first (anonymous, no key). OpenRouter uses OPENROUTER_API_KEY only in its own step, and requires MAINTENANCE_OPENROUTER_UNFUNDED_CONFIRMED=true after independently confirming a dedicated unfunded account/workspace, no BYOK and no auto top-up; the flag is operator attestation, not verified billing configuration. No purchase or credit spend is requested. Request provider price ceiling prompt/completion/request/image=0, no provider fallback and required parameter support on OpenRouter. Kilo sends no credential or account context. Fixed arithmetic prompt, one POST, fresh zero-priced catalogue and explicit currently-free text candidate inventory, max 64 output tokens, no tools, no proxy or redirect, bounded response and wall time, no automatic retries. A resolved model must match an explicit eligible catalogue ID; alias-only or noncanonical response is held. Require explicit zero usage cost, no affirmative BYOK, bounded consistent token accounting, and independently verified answer. Unknown or nonzero cost, malformed response or unavailable model remains a hold; zero_cost_observed is provider-reported evidence, not proof of the account's ultimate bill. Do not emit raw responses, authorization headers or prompts in the receipt. All authority flags remain false, even on validated_synthetic. Read-only token and pinned trusted-main checkout; no repo data sent to a provider. No live request has been made.

## 11 December — credential observation and deterministic-first conflict canary

Extend the same manual workflow and adapter. The new `preflight` scenario makes
one fixed authenticated `GET /api/v1/key`, never an inference request. Retain
only booleans describing observed free-tier status, non-management key status,
zero recorded credit/BYOK usage, and remaining free-request quota. Missing,
malformed, paid, exhausted or unavailable metadata remains ineligible. Never
publish the raw key response, key label, account identity or credit quantities.
This observation cannot prove absence of configured BYOK or auto-top-up, or
that an account/workspace is dedicated. The existing independently confirmed
operator attestation is still required. Neither that flag alone nor mere secret
presence now permits an OpenRouter inference request: the live metadata
preflight must also pass.

The `conflict` scenario reuses `decision_conflict_cohort` and
`merge_conflict_repair`. Actual native Git and structural JSON controls run
before provider catalogue discovery or inference. Native success, structural
success, protected-path refusal and malformed-input refusal receive no model
calls. Only the existing fixed `features` fixture's `json_array_conflict`
residual is sent, with synthetic ancestor/head/base and authored intent. At most
one model proposal is requested. No real repository content or model-generated
code is executed. The response must satisfy the existing current-free-model,
zero-cost, bounded-token and no-tool checks, strict JSON parsing, exact input
binding and the separately authored content oracle. The oracle can reject a
well-formed proposal. `validated_synthetic_conflict` reports this single fixture;
it does not admit a model, prove general repair quality, or enable writes/merges.

After normal source qualification and reception, with
`MAINTENANCE_FREE_INFERENCE_CANARY_ENABLED=true`, inspect the existing secret
without asserting its account settings:

```sh
gh workflow run free-inference-canary.yml --repo edithatogo/repository-standards \
  -f provider=openrouter -f scenario=preflight
```

Only after the metadata receipt passes and the existing separate account
attestation is actually established, dispatch the same workflow with
`-f provider=openrouter -f scenario=conflict`. Keep the default arithmetic
scenario, fixed free router and zero price ceilings, no paid fallback,
first-attempt/manual/main restrictions and read-only GitHub permissions.
Disable the existing enable variable after the bounded commissioning run.

Primary provider contracts checked on 11 December 2026:
[current-key metadata and free limits](https://openrouter.ai/docs/api_reference/limits),
[free variants and free-only router behavior](https://openrouter.ai/docs/guides/routing/model-variants/free),
and [provider price ceilings](https://openrouter.ai/docs/guides/routing/provider-selection).
Provider metadata is an observation, not an independently audited billing or
retention guarantee. Source tests use synthetic responses; actual hosted
preflight and inference receipts remain commissioning evidence to obtain.

The first #410 hosted qualification held at the existing native canary's
`batch_mixed_hold_accounted` oracle after 21.7 seconds. Twelve instrumented
replays and an instrumented full suite did not reproduce it; no native call
exceeded 0.2 seconds. The failed receipt did not retain the candidate's hold
reason, so the elapsed time alone cannot establish a Git timeout. Retain only
fixed disposition/native-failure codes from that failed mixed batch and print
the bounded receipt in the existing external-verifier assertion. A forced
native timeout and an unrecognized private reason prove failure before any
transaction and diagnostic redaction. The mixed oracle, native deadlines and
all verification gates remain unchanged; exact-head hosted qualification is
still required.

Local RED missing module, then partial HTTP response regression reproduced an unhandled IncompleteRead. GREEN nine focused tests under Python 3.13.5 with the existing discovery module reconstructed at exact receiving Git blob d538884c57ce5a548b9320a1c726da876b5dabb5. Exact new script/test/workflow blobs d3dc5fa6088d56d34ff1c376cde55b72b3c62ef3 / 02bf5957aed3c7863ca2546494173712ac87cb20 / e32b38ac559cd29eb1be6131d337b892a1ba2e92. Full pinned policy and independent review remain hosted gates. Actual manual Kilo and optional OpenRouter outcomes, actual cost/identity receipts, provider terms and independent admission remain separate. Disable canary variables after qualification. Never substitute a synthetic arithmetic pass for repository repair-model authorization.

### Review and base reconciliation — 5 December

The original #295 policy, privacy and Actions security workflows passed. Unavailable inherits ValueError in the exact reused discovery module, and the existing ambiguous-response test exercises that exception. The outer deadline may interrupt a non-transport section; reproduce the missing JSON receipt, catch the outer Unavailable, and record request_attempted=null rather than assuming no delivery. All ten focused tests passed after correction on Python 3.13.5. Exact corrected script/test blobs 0be13bf0730e1feba86f00e8be11b9caf4cd9ad6 / 46701d092fb193a668b3a197d112a5d9a2679565. Receive #294 main 1e8aa4c597dc0ed5455561f9a674990c72722d6c in the same refresh; disjoint path inventory verified. Fresh hosted and independent review gates remain required. No live request or activation.

## Current commissioning checkpoint — 12 December 2026

Received [#414](https://github.com/edithatogo/repository-standards/pull/414) at
`3992143597183b232fa9f3ab74c5750543e73adc`. Its final PR policy run
[48804555377](https://github.com/edithatogo/repository-standards/actions/runs/48804555377)
executed 2,189 tests: 2,144 passed, 45 optional-tool skips, zero failures.
All four CodeQL analyses, privacy/secrets, Actions lint, synthetic repair,
transaction boundary tests and live public discovery passed. The earlier
mixed-batch failure did not recur; its underlying cause remains unproved.

The earlier #410 main `2a076ac1dcff55b7c93ff773a81590204bb0f61d` was
used for the first two manual, first-attempt runs at 21:53 Brisbane on
11 December. Later changed-source runs are identified separately below.
The enable variable was explicitly set for commissioning; the OpenRouter
unfunded-account attestation remained unset.

| Run | Actual result | Interpretation |
| --- | --- | --- |
| [Kilo conflict 48777208174](https://github.com/edithatogo/repository-standards/actions/runs/48777208174) | `held_transport_unavailable`; one request attempted | Native and structural controls passed; protected and malformed inputs were refused. The fixed semantic residual reached the provider request, but there is no validated model answer, observed cost, binding or independent-oracle pass. |
| [OpenRouter preflight 48777256744](https://github.com/edithatogo/repository-standards/actions/runs/48777256744) | `held_credential_metadata`; no inference request | Authenticated metadata was observed. Non-management key, zero recorded spend/BYOK and available free-request quota were observed; `free_tier_observed` was false. The existing key does not satisfy this canary's strict free-account condition. |
| [Kilo conflict 48779448446](https://github.com/edithatogo/repository-standards/actions/runs/48779448446) | `held_answer_invalid`; one request attempted on `fa22732357e6e796e1f925867268856ea3a0369f` | Native/structural controls passed. The response resolved `nvidia/nemotron-3-ultra-550b-a55b:free`, with provider-reported zero cost and 94 prompt / 64 completion / 158 total tokens. Answer-envelope validation refused it before candidate binding and the independent oracle were reached. |
| [Kilo conflict 48805670264](https://github.com/edithatogo/repository-standards/actions/runs/48805670264) | `held_answer_invalid`, `response_finish_reason=length`, `answer_validation=finish_not_stop`; first attempt on received #414 main at 00:44 Brisbane on 12 December | The response resolved `nvidia/nemotron-3.5-super-vl:free`, with provider-reported zero cost and 94 prompt / 64 completion / 158 total tokens. The actual non-stop finish held this run before candidate binding and oracle evaluation. Deterministic controls passed. |

The downloaded artifact archives matched GitHub's published SHA-256 digests:

- Kilo artifact `16519092357`:
  `d44296408ed890436924751f513dee2a34c187c2acd04efe5dfc537d80be8f7c`.
- OpenRouter artifact `16518272780`:
  `605911a592d6c41a9dd7a5912125614fbe27868bfa17626ea20c81b08766f549`.
- Earlier Kilo artifact `16518244800`:
  `7c348dabfe00e0b6b7bffc6790db43c256208c19e38c8fee6e0766668041966d`.
- Latest Kilo artifact `16534352540`:
  `f0b5548ce29b6b7296decf11ebda2bda91cf9e6b7f37f963e5ae6688912fadf1`.

The first Kilo receipt discarded the transport category. #413 added finite
transport diagnostics without changing request bounds; its exact-source hosted
qualification passed 2,178 tests with 45 optional-tool skips and no failures.
The changed-source probe then reached answer validation, so it does not explain
the first run's transport failure. Its answer-envelope hold could mean a
non-stop finish, malformed choice/message shape, wrong role, tool call or
non-string content. Reaching 64 completion tokens does not prove truncation.

Received #414 retains only fixed `response_finish_reason` and
`answer_validation` values, distinguishing envelope refusal, conflict JSON
validation and oracle evaluation. Private provider text, content, tool names
and unexpected finish values are not copied into receipts. A valid answer at
exactly 64 completion tokens still passes; a `length` finish remains held
before the oracle. Keep the existing endpoint, 64-token ceiling, transport and
outer deadlines, one-request budget, no-retry rule and all admission holds.

None of these results qualifies production model inference, repair publication or
autonomous merging. All authority flags remain false. A valid OpenRouter key
does not establish a dedicated unfunded account, absent BYOK, or disabled
auto-top-up. Do not set the operator attestation merely to override the
observed metadata. Account verification initially prevented restoring the
enable variable, but the saved variables table subsequently confirmed `false`
on 12 December, completing that cleanup. The workflow remains manual-only. No production
activation is implied by these diagnostics.

### Explicit Kilo instant qualification

The new separately selected `kilo-nemotron-instant` scenario tests the same
fixed conflict fixture using only `nvidia/nemotron-3.5-super-vl:free`. It does
not replace the existing Auto Free default or change the routing policy.
It is invalid with OpenRouter and refuses that combination before credential
metadata access, catalogue discovery or inference.

At public upstream commit `0e129759de2c9893a22686ca66e309c2328186ad`,
Kilo's [Auto Free resolver](https://github.com/Kilo-Org/cloud/blob/0e129759de2c9893a22686ca66e309c2328186ad/packages/web-shared/src/lib/ai-gateway/auto-model/resolution.ts)
selects model/reasoning settings and `applyResolvedModel` replaces the caller's
`reasoning` object and removes chat-completion `reasoning_effort`.
The [model handler](https://github.com/Kilo-Org/cloud/blob/0e129759de2c9893a22686ca66e309c2328186ad/packages/web-shared/src/lib/ai-gateway/handlers/llm-proxy-model-resolution.ts)
passes direct model IDs through unchanged. An offline replay of the actual
request transformation confirmed the override; it made no provider request.
Public source is supporting evidence, not proof of deployed configuration or
the reason for every previous held response. Hiding returned reasoning does
not establish that the provider stopped generating it.

The [current Kilo catalogue](https://ai-gateway.kilo.ai/api/v1/models) advertises
the fixed free model's instant variant with `reasoning.enabled=false` and
`reasoning.effort=none`. Each execution requires fresh zero-price text-candidate
eligibility, advertised `max_tokens` and `reasoning` support, and that exact
instant configuration. Missing, repriced or changed capabilities hold before
the request. The payload uses the fixed ID and those reasoning settings; the
response must name that same ID. The receipt records `requested_model` without
claiming the provider obeyed the reasoning configuration.

Preserve one request, no retries, 64 completion tokens, existing deadlines,
explicit zero-cost accounting, deterministic controls, strict JSON, binding
and the independent content oracle. All authority flags remain false.
The author's 47 focused/adjacent tests passed on Python 3.15.2 in 0.583 seconds;
independent review passed 30 canary tests in 0.437 seconds with no blocking
findings. Integrated full-suite, hosted and received-source evidence belongs
on the delivery PR; these local tests do not qualify live provider behavior.

After source qualification and reception, enable the existing variable for
one bounded run on `main` with `provider=kilo` and
`scenario=kilo-nemotron-instant`, then restore it to `false`. Verify the actual
archive digest, requested/resolved identity, zero-cost and token observations,
finish reason, binding and independent-oracle result. Even a complete success
qualifies only this fixed synthetic fixture. Production model admission,
paired repair-quality evaluation and remote writer qualification remain open.
