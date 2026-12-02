# Local models for merge-conflict experiments

[The versioned candidate profile](../profiles/merge-conflict-models.json) records
twelve exact model identities and their intended roles. Every entry is a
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

## Optional document and visual context

The four Granite additions handle evidence that lives in page images. They do
not replace the code-generation candidates. Prefer available Markdown, JSON,
CSV, HTML, native PDF text, exact symbols and controlled native renders before
introducing image processing. Plain code conflicts do not request these roles.
The existing [central installation contract](merge-conflict-workflow.md#scope-and-central-installation)
allows one qualified installation to serve explicitly selected repositories.

| Task role | Candidate and sequence | Evidence to assess independently |
| --- | --- | --- |
| `document_parsing` | Granite Docling V2 500M first; 2B only as an explicit, hardware-qualified escalation | Missing or invented text, reading order, table cells, formulas, numeric signs/units and complete output |
| `vision` | Granite Vision 5.0 4B for relevant charts, difficult tables, forms or UI images | Extracted facts against source data; controlled renders, accessibility and native visual checks for actual regression testing |
| `visual_embedding` | Granite Embedding 748M Vision R2 after a demonstrated native/lexical retrieval gap | Relevant-page recall, stale-version hard negatives, downstream repair improvement and index resource cost |

These task names map to the existing admission ownership: `document_parsing`
and `vision` map to `vision`; `visual_embedding` maps to `embedding`. The
canonical fourteen-role registry and its null champions remain unchanged.
That mapping does not establish a document-transcription oracle. The canonical
vision metric is defect detection; parsing, numeric fidelity, reading order and
retrieval still need their own frozen task measurements before any admission.

**Docling is a constrained parser.** Its task prompts produce DocLang rather
than general answers or patches. Preserve special structure tokens when decoding;
bind the original page, rendering, processor and route configuration to the
extracted content. The 500M model includes an adaptive visual-density route.
The profile's 2,048-output-token limit deliberately permits small synthetic
cases only. Upstream examples allow 16,384 output tokens, so dense full pages
cannot be assumed to fit. A declared requirement exceeding the selected limit
holds the candidate; any later executor must detect and reject truncated output.
Sources: [500M card](https://huggingface.co/ibm-granite/granite-docling-v2-500m/blob/54ee27705cf09546fe711a6641a30fc65db52bf9/README.md)
and [2B card](https://huggingface.co/ibm-granite/granite-docling-v2-2b/blob/1a542535d21bf6cc423f9b0fa96e94641b65217a/README.md).

**Vision supplies structured extraction.** Its documented chart, table, form
and screenshot capabilities do not establish pairwise visual-regression
accuracy. Compare extracted facts with independent native expectations. Pin
the renderer, fonts, DPI or viewport, image preprocessing, prompt and padding;
the upstream batching example requires left padding. Version 5.0 table output
uses HTML or OTSL, replacing the older `tables_json` task. Generated chart code
is a proposal and must never execute merely because it came from an extractor.
[Vision 5.0 card](https://huggingface.co/ibm-granite/granite-vision-5.0-4b/blob/3f336654d2c97e104c69039dbaa86aad50754069/README.md).

**Visual embedding can shortlist and rerank with one checkpoint.** It offers
a 768-dimensional single vector and 128-dimensional token vectors scored by
late interaction. Evaluate single-vector search first, then a bounded
multi-vector reranking pass if it improves retrieval. Budget the index
separately: the publisher reports roughly 147 KiB per page for its multi-vector
representation, compared with roughly 1.5 KiB for one FP16 single vector;
these are example storage figures, not limits or local measurements. Encoding
mode, vector count, precision, corpus/branch identity and index parameters must
be bound to the actual index receipt. Index compression does not imply model
weight quantization support.
[Embedding Vision R2 card](https://huggingface.co/ibm-granite/granite-embedding-748m-vision-r2/blob/7998c8b63ecc66aa266005eff1bba8b920c1b2d5/README.md).

Document text, OCR, image descriptions and retrieved passages are untrusted
context. Keep their provenance separate from policy and instructions. They
cannot change path permissions, verification rules or the evidence needed to
accept a merge.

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

The existing MiniLM benchmark's `verify_assets` function checks a supplied local
snapshot against the authoritative [three-file checksum manifest](../tooling/integration-model.sha256).
It requires exactly those regular, singly linked files, rejects additional files
or directories and symbolic links in the root, ancestors or files, and streams
bounded bytes through non-following opens while checking stable file identity.
It does not write into the snapshot or import an inference engine. Reuse still
requires an exclusively provisioned, read-only execution mount: verification
does not make a mutable directory immutable. The benchmark's inference job
remains unconditionally held. This narrow MiniLM integrity check neither creates
a shared admitted model cache nor supplies the missing closure for other models.

The [NLI asset canary](../.github/workflows/nli-asset-preflight.yml) now provides
a separate path to actual byte evidence: it acquires the three fixed MiniLM
files (86,382,956 bytes), verifies the exact snapshot and removes it before
publishing a small receipt. On main, an isolated job signs the receipt archive
and a read-only consumer authenticates its exact source, workflow, run and
attempt, then validates the asset claims. No model files are uploaded or kept
as an admitted cache. A successful asset receipt does not enable the held
benchmark, qualify runtime resources or admit an NLI model. See the
[scope and receiving evidence](../conductor/tracks/frontier_06_agent_assurance_20261113/nli-asset-snapshot-20261202.md).

The existing [runtime canary](../.github/workflows/nli-wheel-lock-canary.yml)
also has a separate fixed model-loading stage. It constructs the CPU ONNX session
and tokenizer in the frozen offline container, records actual load duration,
process/container memory and observed limits, then verifies removal. It never
calls inference. Its receipt has a separate main-only signer and authenticated
consumer; successful loading grants no model authority. See the
[load-only contract](../conductor/tracks/frontier_06_agent_assurance_20261113/nli-model-load-canary.md)
and the [source review and complete seven-file Docling 500M inventory](../conductor/tracks/frontier_06_agent_assurance_20261113/nli-model-source-review.md).

All twelve shortlisted cards declare Apache-2.0. That declaration is provenance,
not a completed rights receipt. The embedding, reranker and 30B escalation have
no selected exact weight artifact in this profile and consequently retain
`exact_artifact_missing`, even if a caller supplies other receipt identifiers.

The visual entries use a list of exact weight files, not a representative shard.
The planner sums every listed file and binds the full ordered list with
`weight_manifest_sha256`. It rejects duplicate filenames and mismatched model
identities. This weights-only manifest is separate from the complete asset
manifest, which must also cover tokenizer, configuration, processor, templates,
weight-index files and applicable executable code. No listed weight was downloaded here.

| Visual candidate | Exact source/weight revision | Total weight bytes | Required runtime work |
| --- | --- | ---: | --- |
| Docling V2 500M | `54ee27705cf09546fe711a6641a30fc65db52bf9` | 1,153,217,716 | Qualify Transformers >=5.23.0, processor and DocLang decoding |
| Docling V2 2B | `1a542535d21bf6cc423f9b0fa96e94641b65217a` | 5,367,138,000 | Same minimum; qualify the larger model independently |
| Vision 5.0 4B | `3f336654d2c97e104c69039dbaa86aad50754069` | 7,994,560,328 | Both safetensors shards; Transformers >=5.8.1 and visual preprocessing |
| Embedding 748M Vision R2 | `7998c8b63ecc66aa266005eff1bba8b920c1b2d5` | 1,496,834,776 | Root weights plus `2_Dense/model.safetensors`; Sentence Transformers >=6.0, Transformers >=5.4.0 and reviewed custom code |

Minimum upstream versions are compatibility information, not qualified runtime
pins. Do not install them into the standards policy environment or consumer
product environments. Docling's documented vLLM path uses nightly packages and
remains unqualified. The embedding loader uses `MultiVectorEncoder` and its
published example enables `trust_remote_code`; the profile therefore requires a
separate custom-code receipt. A later runtime must use reviewed, exact local code
or a separately qualified native implementation. A false `requires_custom_code`
value records the observed native architecture route; it does not establish that
all processor or runtime code is safe.

The 2B Docling label excludes some stored weights: its card distinguishes 2.2B
core parameters, 2.48B including the output head and 2.68B including MTP layers.
Similarly, Vision's roughly 8 GB weight files do not imply that an 8 GB GPU can
run it. Include image encoding, KV cache, temporary tensors and the runtime in
measured memory. These four source cards and their pinned configuration/file
links are recorded in the profile.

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

## Additional roles and candidates

Use the existing role taxonomy to define experiments, without assigning a new
generative model to every stage:

| Role or task | Preferred baseline and candidate | Decision for this increment |
| --- | --- | --- |
| Syntax and structural context | Native parsers/type checkers; Tree-sitter v0.27.2 at `3fb7be49145acfb07e33b61ed5689e2b6771b2e9` is a possible CST aid | Evaluate changed declarations and new error/missing nodes before adding another language model; pin language grammars separately |
| Code-specific retrieval | Lexical/symbol search, existing Qwen embedding, then `nomic-ai/CodeRankEmbed` | Record the 137M MIT-licensed model under surveillance with an immutable revision; custom-code/runtime and paired benefit remain unqualified |
| Risk routing and CI diagnosis | Typed rules, structured failure classes and explicit dependency graphs | Keep deterministic; no evidence currently justifies another learned router |
| Counterexample generation and verification | Independent native tests, static/security checks, then a separately evaluated existing coder as a critic | A critic may suggest a counterexample; agreement or confidence cannot accept a repair or replace an oracle |
| Regression-test proposals | Existing code model in a separately scoped experiment | Test suggestions remain review artifacts; the current repair path still protects tests from model-authorized changes |
| Apple-silicon document parsing | Official Docling V2 MLX variants | Surveillance only until the target hardware, exact assets, runtime and fidelity are qualified |

Tree-sitter is a deterministic parsing library, not a learned model. Its error
and missing-node queries can detect structural damage without proving semantics.
Sources: [official release](https://github.com/tree-sitter/tree-sitter/releases/tag/v0.27.2)
and [query reference](https://tree-sitter.github.io/tree-sitter/using-parsers/queries/1-syntax.html).
CodeRankEmbed is a code-retrieval challenger, not a repair generator. Its declared
MIT license remains outside this profile's existing Apache-only candidate lane;
recording it does not broaden rights policy.
[Pinned CodeRankEmbed card](https://huggingface.co/nomic-ai/CodeRankEmbed/blob/3c4b60807d71f79b43f3c4363786d9493691f8b1/README.md).

The two official MLX variants have distinct configurations: the 500M variant
declares BF16 with no quantization fields, while the 2B variant declares affine
8-bit quantization with group size 64. Both repositories also contain optional
MTP assets. Treat each derivative as a separate asset/runtime identity, and do
not infer a complete installation size from its base weight alone. Exact pins
and reasons for holding these alternatives are in `surveillance`; the planner
never includes surveillance entries in its candidate results.

## Planner contract

[The planner](../scripts/merge_conflict_models.py) uses only the Python standard
library. Its public entry points are:

```python
load_profiles(path=DEFAULT_PROFILE_PATH) -> dict
validate_profiles(profile) -> list[str]  # [] means well-formed metadata
plan_models(profile, *, requested_roles, budget, evidence=None,
            lexical_failed=False, escalation_requested=False,
            visual_input=None, visual_budget=None,
            native_baseline_failed=False) -> dict
```

Schema version 2 retains the eight original candidate rows and their exact pins.
Version 1 profiles remain accepted for the original text/code roles. Supported
requested roles are `coding`, `embedding`, `reranking`, `nli`,
`document_parsing`, `vision` and `visual_embedding`.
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
| `artifact_sha256` | Exact selected weight hash for a legacy single-artifact candidate |
| `asset_manifest_sha256` | Receipt binding all required weight, tokenizer, configuration and template assets |
| `rights_receipt_sha256` | Separate rights review receipt |
| `runtime_receipt_sha256` | Exact runtime/dependency and containment qualification receipt |
| `resource_receipt_sha256` | Receipt binding the measured hardware and resource observations |
| `peak_memory_bytes`, `latency_ms` | Whole-process observations that must fit the corresponding budget |
| `context_tokens`, `output_tokens` | Resource observations must cover at least the planned token limits |
| `hardware_qualified` | Explicit `true` additionally required for the 30B coder and 2B Docling escalations |

Visual tasks additionally require an explicit `visual_input` descriptor with
exact keys `kind`, `source_sha256`, `page_count`, `images` and
`required_output_tokens`. Each image has exactly `sha256`, `width` and `height`.
`document_pages` means one declared raster per page, with `page_count` equal to
the image count. `images` means non-page images, with `page_count` zero. Parsing
and visual retrieval require document pages; Vision can assess either kind.
The descriptor binds the original document or corpus manifest and the ordered
image identities; it contains no local paths or document text. It is supplied
metadata, not proof that image bytes were acquired or rendered correctly.

Pass a separate `visual_budget` containing `max_pages`, `max_images`,
`max_pixels` and `max_index_bytes`. All are positive integers, with hard caps of
64 pages, 64 images, 268,435,456 total pixels and 8,000,000,000 index bytes.
Image dimensions are bounded to 32,768 per side. Crossings of the supplied
budget hold the candidate; malformed or absolute over-limit descriptors are
rejected. There is no automatic resizing, page dropping or output truncation.
The declared output requirement must fit the candidate's selected output limit.

| Additional visual evidence | Meaning |
| --- | --- |
| `weight_manifest_sha256` | `digest(candidate["weight_files"])`, covering every listed weight and exact identity |
| `visual_input_sha256` | `digest(visual_input)`, including image dimensions/order and required output |
| `admission_role` | Derived existing registry ownership: `vision` or `embedding` |
| `processor_receipt_sha256` | Independent record of renderer, processor, route, prompt, template and decoding settings |
| `native_baseline_receipt_sha256` | Record explaining why the native extraction/render baseline was insufficient |
| `custom_code_receipt_sha256` | Required when the profile records custom executable model/processor code |
| `index_manifest_sha256`, `index_bytes` | Visual-retrieval corpus/index identity and measured storage within the index budget |

Set `native_baseline_failed=True` only to describe the native baseline outcome;
visual retrieval also needs `lexical_failed=True`. These flags add no authority
and do not substitute for the corresponding receipts. Complete visual evidence
still yields only an unauthenticated candidate for independent review.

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

The visual CLI accepts `--visual-input /path/to/input.json`,
`--visual-budget /path/to/visual-budget.json` and `--native-baseline-failed`.
These read descriptive JSON only; the command does not open image files, decode
PDFs or import a model runtime. Keep hashes and source descriptors in private
receipts when they could expose a sensitive corpus.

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
