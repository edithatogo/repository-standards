# Local models for merge-conflict experiments

[The versioned candidate profile](../profiles/merge-conflict-models.json) records
eight exact model identities and their intended roles. Every entry is a
**candidate, not admitted**. The planner produces a bounded list for independent
synthetic review. It does not download models, run inference, install a runtime,
apply patches, promote a model or authorize merging.

`observed_on` records the UTC day on which public model metadata was checked.
The profile is an intentionally frozen snapshot, not a moving recommendation or
an automatic update feed. The existing [model-role registry](../registry/model-roles.json),
[candidate review](../scripts/model_candidate_review.py) and
[role-admission checks](../scripts/model_role_admission.py) remain separate gates.

## Sequence and model types

Start with native Git and a bounded structural merger. Use exact base/head
identities, preserve conflicts that the merger does not understand, and select
context with paths, conflict anchors, exact symbols and lexical search.
[Git's merge-tree documentation](https://git-scm.com/docs/git-merge-tree)
describes the native three-way operation; the structural JSON lane applies only
to supported object-key changes and abstains on arrays, duplicate keys and
overlapping edits. Parsing is not evidence that the resulting behavior is correct.

| Stage | Type and candidate | Purpose | Intended local runtime |
| --- | --- | --- | --- |
| First | Git, constrained structured JSON, lexical/symbol search | Establish reproducible repair and retrieval baselines without a model | Existing native tools |
| Optional context retrieval | `Qwen/Qwen3-Embedding-0.6B` | Test whether learned retrieval recovers context the lexical baseline missed | Qualified Transformers runtime |
| Optional shortlist ranking | `Qwen/Qwen3-Reranker-0.6B` | Test a bounded reranking pass only if it improves downstream repair | Qualified Transformers runtime |
| Text diagnostics | `cross-encoder/nli-MiniLM2-L6-H768` | Preserve the historical experiment identity for text-claim consistency | Qualified CPU ONNX Runtime |
| Text diagnostic challenger | `cross-encoder/nli-deberta-v3-xsmall` | Compare another compact entailment encoder with exact anchors and MiniLM | Qualified CPU ONNX Runtime |
| Cheap generation baseline | `Qwen/Qwen2.5-Coder-1.5B-Instruct` | Establish local patch-generation cost and quality after deterministic abstention | Qualified llama.cpp with first-party GGUF |
| Principal generation candidate | `Qwen/Qwen2.5-Coder-7B-Instruct` | Benchmark a medium coder against native repair and the 1.5B baseline | Qualified llama.cpp with first-party GGUF |
| Compact challenger | `ibm-granite/granite-4.2-3b` | Test whether a newer compact model improves the cost/quality tradeoff | Qualified llama.cpp with first-party GGUF |
| Explicit escalation | `Qwen/Qwen3-Coder-30B-A3B-Instruct` | Consider a defined failure class only on separately qualified hardware | Qualified local vLLM; artifact not selected |

The model list is small by design. Typed rules perform routing; native dependency
graphs and state machines describe relationships and progress. Parsers, type
checkers, tests and independent security checks verify proposed changes. There is
no need to install a generative model for every role in the wider taxonomy.

The two NLI encoders assess **natural-language entailment**, not code semantic
equivalence. Their scores cannot prove that a branch's functionality survived a
merge, override a failed independent check or authorize acceptance. The MiniLM
pin remains unchanged so its earlier small synthetic experiment is reproducible;
that historical result does not establish calibration or resolve its containment
gate. Model cards describe their textual NLI training and intended interface:
[MiniLM](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768) and
[DeBERTa xsmall](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall).

## Exact assets and hardware implications

The profile stores full 40-character source revisions. Quantized artifacts have
their **own** repository, full revision, filename, byte count and SHA-256. An
upstream model revision and a separately released GGUF revision are different
identities; their pairing does not prove a reproducible quantization derivation.
The eventual asset/runtime review must qualify the selected bytes, tokenizer,
configuration, chat template, decode settings and engine together.

| Local weight candidate | Exact artifact revision | Weight bytes | Pin provenance |
| --- | --- | ---: | --- |
| MiniLM AVX2 ONNX | `c847a3c0e1cad93a5343183ef183f3044e3fc7c2` | 82,823,063 | Existing independently checked repository pin |
| DeBERTa xsmall AVX2 ONNX | `a150876415327c80daeff35ca6f68f5ed8cf5c24` | 87,377,068 | Existing independently checked repository pin |
| Qwen Coder 1.5B Q4_K_M | `f86cb2c1fa58255f8052cc32aeede1b7482d4361` | 1,117,320,768 | First-party Hub metadata |
| Qwen Coder 7B Q4_K_M | `13fb94bfda8c8cf22497dc57b78f391a9acb426a` | 4,683,073,536 | First-party Hub metadata |
| Granite 4.2 3B Q4_K_M | `c40945d71cd90f249a56985e8155551a9188dc30` | 2,244,011,552 | First-party Hub metadata |

The NLI identities are also recorded in
[the NLI preflight](../scripts/nli_asset_preflight.py) and
[its pointer manifest](../tooling/nli-asset-pointers.sha256). First-party quantized
sources are the [Qwen 1.5B release](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/commit/f86cb2c1fa58255f8052cc32aeede1b7482d4361),
[Qwen 7B release](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF/commit/13fb94bfda8c8cf22497dc57b78f391a9acb426a)
and [Granite release](https://huggingface.co/ibm-granite/granite-4.2-3b-GGUF/commit/c40945d71cd90f249a56985e8155551a9188dc30).
Provider-published hashes were inspected without acquiring these weights. A
published checksum is not evidence that local bytes have been verified.

All eight shortlisted cards declare Apache-2.0. That declaration is provenance,
not a completed rights receipt. The embedding, reranker and 30B escalation have
no selected exact weight artifact in this profile and consequently retain
`exact_artifact_missing`, even if a caller supplies other receipt identifiers.

Weight size is a lower component of total resource demand. Account for resident
weights, KV cache, tokenization, inference buffers and runtime overhead at the
actual bounded context and output settings. Granite's provider API reports
3,659,737,600 parameters despite the `3b` name; the 30B Qwen model has
30,532,122,624 total parameters and approximately 3.3B active. Its active count
does not reduce storage to the size of a dense 3B model. BF16 weights alone are
approximately 61 GB before runtime overhead.
Sources: [Granite metadata](https://huggingface.co/api/models/ibm-granite/granite-4.2-3b),
[Qwen 30B metadata](https://huggingface.co/api/models/Qwen/Qwen3-Coder-30B-A3B-Instruct)
and [Qwen 30B model card](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct).

Granite is a challenger because a smaller artifact may be useful, not because
repository-edit superiority has been demonstrated. Its published 3B agentic
coding results are unreported in the model card. Pin its thinking mode and
template explicitly during any later experiment; do not execute custom parser
code from a model repository merely because a card includes it.
[Granite model card](https://huggingface.co/ibm-granite/granite-4.2-3b/blob/4e9c275e232f10211ec88644d106a1f6a1b60e06/README.md).

`LiquidAI/LFM2.5-1.2B-Instruct` is **surveillance only**. Its card declares a
custom `lfm1.0` license, and no distinct measured routing benefit currently
justifies another runtime. It cannot enter this planner's candidate list.
[Pinned Liquid model release](https://huggingface.co/LiquidAI/LFM2.5-1.2B-Instruct/commit/b9d816ab510f9a28dca37cb182e9da8b0226e13c)
and [license](https://huggingface.co/LiquidAI/LFM2.5-1.2B-Instruct/blob/b9d816ab510f9a28dca37cb182e9da8b0226e13c/LICENSE).

## Planner contract

[The planner](../scripts/merge_conflict_models.py) uses only the Python standard
library. Its public entry points are:

```python
load_profiles(path=DEFAULT_PROFILE_PATH) -> dict
validate_profiles(profile) -> list[str]  # [] means well-formed metadata
plan_models(profile, *, requested_roles, budget, evidence=None,
            lexical_failed=False, escalation_requested=False) -> dict
```

Supported requested roles are `coding`, `embedding`, `reranking` and `nli`.
Unknown roles, duplicate roles, mutable revisions, malformed artifact pins,
model-kind/role mismatches, nonfinite values, booleans used as numbers and extra
authority fields fail validation. Missing artifact metadata is retained as an
explicit hold rather than invented.

For example, the following plans review work and executes no models:

```python
from merge_conflict_models import load_profiles, plan_models

plan = plan_models(
    load_profiles(),
    requested_roles=["coding"],
    budget={
        "max_artifact_bytes": 6_000_000_000,
        "max_memory_bytes": 12_000_000_000,
        "max_context_tokens": 4096,
        "max_output_tokens": 1024,
        "max_latency_ms": 120_000,
        "max_candidates": 4,
    },
)
assert plan["selected_candidates"] == []  # No qualification receipts supplied.
assert plan["authority"]["inference_authorized"] is False
```

All six budget fields are required positive integers. Artifact, memory and
latency limits apply **per sequential candidate**, not to simultaneously loaded
models. Hard planning caps are 256 GB of artifact bytes, 512 GB of process
memory, 32,768 input tokens, 4,096 output tokens, 600,000 milliseconds and eight
candidates. Candidate context/output limits further reduce these ceilings;
these are planning limits, not assertions about a model's full advertised
context window. The selected-candidate cap never removes hold explanations.

Evidence is an optional mapping from candidate ID to documentary observations:

| Fields | Required binding or meaning |
| --- | --- |
| `profile_sha256` | `digest(profile)`; any profile change invalidates the old binding |
| `model_id`, `revision`, `role`, `runtime` | Exact candidate identity and intended local runtime |
| `artifact_sha256` | Exact selected weight hash in the profile |
| `asset_manifest_sha256` | Receipt binding all required weight, tokenizer, configuration and template assets |
| `rights_receipt_sha256` | Separate rights review receipt |
| `runtime_receipt_sha256` | Exact runtime/dependency and containment qualification receipt |
| `resource_receipt_sha256` | Receipt binding the measured hardware and resource observations |
| `peak_memory_bytes`, `latency_ms` | Whole-process observations that must fit the corresponding budget |
| `context_tokens`, `output_tokens` | Resource observations must cover at least the planned token limits |
| `hardware_qualified` | Explicit `true` additionally required for the 30B escalation |

Receipt digests are compared as identifiers; the planner does not authenticate
their contents, timestamps, signatures or provenance. Even a complete matching
set produces only `candidate_for_independent_review`, with
`evidence_authenticated: false`. All download, inference, admission, promotion,
write and merge authority remains false in the top-level plan and every row.
Any execution consumer must use the existing independent qualification gates;
it cannot treat this status, a checksum-shaped string or CLI exit code as permission.

The CLI reads local JSON only:

```sh
PYTHONPATH=scripts .venv/bin/python scripts/merge_conflict_models.py \
  --budget /path/to/budget.json --roles coding
```

Add `--evidence /path/to/evidence.json` only to assess existing documentary
inputs. `--lexical-failed` includes learned retrieval in the proposed review
sequence; `--escalation-requested` includes the hardware-gated escalation.
Neither switch supplies evidence. Exit code zero means planning completed;
individual holds remain in the JSON. Invalid input returns exit code two.

## What would justify admission

Freeze the synthetic cohort, expected outcomes, policy, independent oracles,
asset manifest, runtime and resource budget before comparing candidates. Include
conflict-marker leftovers, dropped requirements, overlapping edits, unsupported
structures, stale base/head identities and adversarial instructions in context.
Keep accepted solutions out of generation inputs. Separate calibration and
evaluation cases; do not promote from repeated scoring of the same tiny fixture.

Compare native repair and the cheap coder with the 7B candidate and Granite
sequentially. Measure unsafe acceptance and behavior loss before coverage,
latency and memory. Record abstentions and rejected candidates. Retrieval needs
to improve the downstream repair result, not merely an embedding similarity
score. Escalation needs a concrete unresolved case class and resource evidence.
Any model-generated patch remains bounded to declared paths/hunks and must pass
independent native checks. A model's confidence, agreement with another model or
tool-call-shaped output cannot become merge authority.

The current change adds metadata, validation, planning and negative-control tests.
It adds no benchmark result, model acquisition, inference runtime or deployment.
