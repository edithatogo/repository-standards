# CF-D development comparison with the existing accurate tier

Status: prepared fixture-only experiment; no 9B execution is claimed here.
The existing F03/F06 integrator retains ownership under
[#192](https://github.com/edithatogo/repository-standards/issues/192) and the
[authoritative conflict track](conflict-detection-first-20261229.md).

This candidate is stacked on infrastructure [PR #778](https://github.com/edithatogo/repository-standards/pull/778),
commit `ab7ba71ec35bd3b68cd5a876c6e2ce04e702fb90`, tree
`3f47937a70c2b2501b2b889b324c22b377775b86`. Its parent receiving and policy
checks remain pending. Do not receive this child before its parent and the
child's own final-source checks. The owner has separately authorized bounded
authored-fixture evaluation; the existing owner-only PR execution guard permits
that experiment before receiving. This creates no live agent or writer admission.

## Comparison and preserved negative evidence

The change selects the existing `accurate` tier in the current collector and
setup step. Seven line replacements in two files change the selected tier,
model identity and descriptive labels. The setup action, managed manifest,
corpus, sampling, limits, transport, process verification and cleanup are unchanged.
No registry, scheduler, inference framework or new dependency is introduced.

Both original 4B experiments remain negative task evidence:

| Actual run | Source and tree | Original artifact and SHA-256 | Observed result |
| --- | --- | --- | --- |
| [52523603130](https://github.com/edithatogo/repository-standards/actions/runs/52523603130) | `c66b2975fc5dcc91b3f90c143a5a3a428749f686`; `96a40ca18b89473b25ddbd5e1b6d17298d022b34` | `18145848168`; `93f6b2b638dd98274531abeeb3627f75d400b0806eb2da6ece0af4ea548f15c3` | Twelve actual responses; 3/6 correct per pass; six matching repeated pairs. Total request latency 39.736268 seconds. |
| [52529081710](https://github.com/edithatogo/repository-standards/actions/runs/52529081710) | `3931d1e27b4319121702b98afa0a327abd59d827`; `9f70e3f28186f3c53afc2d4c131c6fc0375ced5f` | `18149242774`; `a85f4b126fa981c0cdbcebcc87f16bbfa09df8f36ad45b7aee59dd2beb5963b3` | Twelve actual responses; the same 3/6 correct per pass; all twelve response contents match the earlier run. Total request latency 66.145526 seconds. |

The implementation agent verified each original artifact, and a separate
reviewer independently recomputed its retained responses and literal semantic
outcomes. Features have the wrong order, the label drops `Draft`, and regions
retain `north` instead of `east`. Byte repeatability includes these errors.
There were no abstentions, refusals, invalid, unavailable or missing responses.
The six unique cases, repeated twice, are not twelve independent evaluation cases.

## Frozen experiment contract

| Input | Exact identity or retained constraint |
| --- | --- |
| Existing tier | `accurate`; `unsloth/Qwen3.5-9B-MTP-GGUF`; `Qwen3.5-9B-Q4_K_M.gguf`; alias `qwen3.5-9b-mtp` |
| Model revision | `9716a636ee4bddc3fed678220b7a33dd2a4160ae` |
| Model SHA-256 | `e8dd94817e95d6c0939102049d068418269978377b13616c4726235e232841fe` |
| Runtime | Existing checksum-pinned `llama.cpp` `b11960`, CPU MTP, Ubuntu 24.04, Python 3.15.1 |
| Setup action SHA-256 | `3fdc64d3929ce9bc44c42afbc7523cc59fa7d6031ec0ebf9a634d0e258744d4d` |
| Managed manifest SHA-256 | `3b0f8bc12b6a76f6ab7b8275f5d0c50e9b76c57bc672487d95a35f5150200cf1` |
| Fixture SHA-256 | `545d56a2e0530c211ce5296619dd16f2831046400b715e7317ede6341874fd40` |
| Request bundle SHA-256 | `08e0fbf81bdaaf4249e8a3b82c5676c03c7c4e677b1a090c67599cf7ee7f25c7` |
| Sampling SHA-256 | `a96b8d5b065f3b87d053ead1ed0aa1c9d890926a2ef5a2ffd3f20bdc9b6b31a7` |
| Request denominator | Six authored cases, two passes with reversed second-pass order, twelve requests maximum, no automatic retry |
| Request limits | Greedy seed 0, 256 completion tokens, 64 KiB retained response, 60 seconds per request, 600 seconds collection |
| Hosted limits | Existing 15-minute setup, 11-minute collection and 30-minute job deadlines; existing 8 GB unpacked model/runtime budget |

The accurate tier's existing `max_steps: 6` describes its maintenance-agent
loop. This separate fixture collector performs two repetitions of six independent
requests and commissions no agent loop. The request content and sampling stay
fixed; payload hashes change only as required to bind the selected model alias.
The actual model, executable, runtime files, source, process identity, request
bytes, raw responses, token reports, latency and resource observations must be
retained by the existing collector. Setup smoke remains separate from task counts.

No 9B latency or memory result is inferred from its weight size. Keep the current
limits and preserve an exceeded limit, failed setup or incomplete collection.
Process RSS/HWM does not establish aggregate runner memory or an enforced server
memory limit; network-namespace containment also remains unqualified here.

## Acceptance and receiving hold

| Priority | Acceptance |
| --- | --- |
| Must | Independently review the exact source delta and run the existing native contract tests before publishing the owned comparison branch. |
| Must | Verify original hosted artifacts and actual checkout/tree, model/runtime, raw-response, process and cleanup bindings; preserve the full twelve-request denominator and all negative outcomes. |
| Must | Compare the same six semantic outcomes with both retained 4B experiments, without changing prompts, labels or sampling after viewing 9B answers. |
| Must | Preserve the parent receiving hold and complete this child's own applicable final-source protected checks before receiving it. |
| Should | Report measured latency, token usage and process resource observations with their scope and unavailable fields. |
| Won't | Claim independent holdout, appropriate-abstention, whole-repository preservation, live claim lifecycle, task/runtime admission or publication qualification from this development corpus. |

All operational admission, live execution, write and merge authority flags remain
false. Even six correct cases would only support a subsequent independently
adjudicated holdout and failure-behavior evaluation under the existing CF-D gates.
Rollback restores the parent's two source files and preserves these experiment
identities and receipts. Historical 4B artifacts remain bound to their original
4B source; this 9B collector is not a replacement verifier for those bytes.
