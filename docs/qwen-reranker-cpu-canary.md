# Qwen reranker CPU functional canary

This increment implements the existing Qwen candidate's executable qualification path
within F03/F06 SM03/SM08. The existing catalogue and asset-preparation manifest
retain their historical declarations. A separate
[execution condition](../profiles/qwen-reranker-cpu-condition.json) binds the
runtime, authored fixture, source manifest and resource limits.

## Evidence boundary

The [fixture](../tests/fixtures/qwen-reranker-functional-v1.json) preserves the
existing issue-reranker test's query and three candidate documents. Its native
decision envelope is authored test data. `decision_model_executed` and
`paired_evaluation` are false. The exact serialized decision envelope and
prepared request are retained, including the original nested field order used
by the native request builder.

Acceptance requires three finite, correctly bound native scores, complete input
token counts, verified asset/runtime identities, bounded resource use,
successful worker exit and confirmed cleanup. It specifies no winning
candidate. This fixture supplies no independent duplicate labels or ranking
benefit estimate. Liquid's actual eight maintainer-review decisions remain
ineligible for reranking and are not reused here.

The separate D03 benchmark has ten native residual requests and 111 answer
records, plus four deterministic controls. It requires a separately frozen
collection condition; neither the existing Liquid eight-request/100-answer
condition nor this three-candidate scorer condition covers it.

## Scoring contract

The optional [native scorer](../scripts/issue_reranker_native.py) loads the
six-file snapshot only after the existing asset verifier checks every byte.
Model and tokenizer loading use local files, the fast tokenizer and safetensors,
with remote model code disabled. The model executes on the CPU in float32,
using three threads, SDPA, evaluation mode and inference mode.

The pinned [publisher reference](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B/blob/e61197ed45024b0ed8a2d74b80b4d909f1255473/README.md)
defines the explicit prefix/body/suffix prompt. Each segment is encoded
separately without added special tokens, then concatenated. Query and candidate
title/body have a fixed JSON rendering; candidate numbers bind the response
without appearing in model text. The complete input must fit 2,048 tokens;
over-limit inputs are refused without truncation. The tokenizer must reproduce
the frozen `yes` and `no` IDs.

Each candidate uses one forward pass with `use_cache=False` and
`logits_to_keep=1`. The pinned
[Transformers Qwen3 interface](https://huggingface.co/docs/transformers/v5.25.0/model_doc/qwen3)
supports retaining only the final input position's logits. The score is the
float32 `yes` logit minus the `no` logit. Both component logits and the finite
decimal-string difference are preserved. The consumer response retains its
existing six-field schema; execution provenance is a separate receipt bound to
the exact response bytes. Scores remain uncalibrated relevance diagnostics.

## Runtime provenance

The [wheel lock](../profiles/qwen-reranker-runtime-wheel-lock.json) is an
unchanged copy of the producer's previously observed CPU runtime closure:
42 hash-pinned wheels, including Torch 2.13.0+cpu, Transformers 5.25.0,
tokenizers 0.23.3 and safetensors 0.8.0. Its historical Nemotron receipt fields
remain intact; they describe the lock's origin and do not establish Qwen
execution. The source is
[models_lang at 3ffb278](https://github.com/edithatogo/models_lang/blob/3ffb2783f9196587cc05efa007bcaf2cd32799ec/conductor/tracks/local-model-qualification_20261108/evidence/nemotron-cpu-preparation-20261217/nemotron-cpu-runtime-wheel-lock.json).

The canary uses Python 3.12.16 in a separate environment. Installation uses
explicit wheel URLs, hashes, no dependency resolution and no retries. The
controller checks the complete install report and installed distribution
inventory, excluding only the pip bootstrap. The received native decision
contract at `195c374eb6cdc585dcfae538a4bd41f3bc308fe8` is independently checked
against its commit, tree and canonical package digest and supplied as source on
the Python path. It does not become an unpinned runtime distribution.

## Execution and limits

The [workflow](../.github/workflows/qwen-reranker-cpu-canary.yml) runs offline
checks on relevant source changes. Native execution requires an explicit
`execute_native_canary=true` manual dispatch on this public repository's main
branch, run attempt 1. The controller independently checks that run context.
The dispatch input defaults to false. This workflow adds no schedule.

| Limit | Frozen value |
| --- | ---: |
| Candidate forwards | 3 |
| Complete input tokens per candidate | 2,048 |
| Time per forward | 60 seconds |
| Aggregate scoring time | 180 seconds |
| Preparation time | 120 seconds |
| Active worker time | 330 seconds |
| Cleanup time | 20 seconds |
| Worker memory | 6 GiB |
| Worker swap | 0 |
| CPU threads / quota | 3 / 300% |
| Asset acquisition | 180 seconds |
| Minimum available memory / free disk | 8 GiB / 6 GiB |
| Maximum external model spend | US$0 |

An externally supervised transient systemd service contains the worker, with a
private network, read-only assets and writes limited to its evidence directory.
The supervisor checks active-forward and aggregate deadlines, cgroup memory and
OOM observations, exact worker/service identity, completion and exit status.
An identity-bound pre-exit memory observation may supply final accounting when
the kernel has already removed the exited cgroup. Cleanup must confirm that
the owned service and process group are empty. Partial output cannot establish
a successful run.

## Validation and retained results

Ordinary tests use fake runtimes and inert process observations. They neither
download model weights nor execute a model. The documented changed-path
preflight and required hosted policy/CodeQL checks apply to the complete
candidate. Actual execution occurs only after that source is independently
reviewed and received.

The native artifact contains the exact authored inputs, score response,
execution/install/tokenization/resource observations, partial or final worker
receipt, supervisor outcome and a member manifest. It excludes weights and
runtime packages. Failed observations remain failed. The receiving PR records
the exact source tree, hosted checks and subsequent immutable run/artifact
receipts, so source acceptance and runtime observations can be assessed together.

The [first acquisition receiving record](../conductor/tracks/frontier_06_agent_assurance_20261113/qwen-cpu-acquisition-20261229.md)
preserves received source PR #750 and failed native run `52448309695`.
That run verified the installed runtime but stopped before worker launch;
it supplies no model scores or model-weight byte verification. Its original
artifact remains failed while acquisition diagnostics are corrected.

Acquisition uses the immutable raw-file route for the four Git-managed
configuration/template files. LFS-backed tokenizer and model files retain the
resolve route. This targets the observed HTTP 307/curl 63 size-limit rejection
without relaxing any asset limit. Run `52452249230` subsequently verified all
six assets and produced all three native scores. The actual asset's exact
size and digest remain mandatory.
Each numeric acquisition receipt identifies the selected route without saving
redirect URLs or response bodies.

That run's worker completed and its exact 370-byte saved score response replayed
successfully. The supervisor nevertheless failed with `cgroup_process_inventory`
after the completed worker receipt; cleanup was confirmed. The original run
remains failed. The retained evidence does not include the failing process
inventory or a final manager exit observation, so an exit-transition race is a
supported explanation to test, not a proven historical cause. The linked
execution record preserves the score, token, timing and memory observations
separately from complete functional qualification.

The subsequent supervisor correction retains the failed process inventory,
resource counters and refreshed manager observations. Only a known empty
inventory with a previously verified running worker, a complete bound scoring
receipt, the unchanged saved response and matching pre-exit resource evidence
can enter a terminal-observation window. The window allows at most two seconds
and nine observations, within the original 330-second active-worker deadline.
Every observation must retain the same service identity and resource limits
and confirm that the owned group is empty. A fresh normal exit with status
zero, terminal-memory proof and confirmed cleanup remain necessary for a pass.
Invalid or unknown inventories, changed identities, OOM evidence and missing
completion or exit proof remain failures. Inert regressions verify this
specific observation sequence; they neither establish the historical cause
nor reclassify the original failed run. No native inference retry accompanies
this source correction.

Operational model admission, real-issue accuracy, calibration, independently
adjudicated grouped evaluation, candidate-retrieval recall and ranking benefit
remain separate SM03/SM08 work. The existing issue-write and maintenance
scheduling contracts retain their scope.
