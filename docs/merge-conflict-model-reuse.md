# Merge-conflict model and workflow reuse

## Decision

Use deterministic repairs and benchmark existing models before training a
dedicated merge-conflict model. A future adapter is worthwhile only if it
improves independently checked resolutions of the conflicts that remain after
those repairs, within the same resource budget. Publishing a repository or
model card is not evidence that a checkpoint is qualified.

This review observed public primary sources and Hugging Face metadata on
2026-12-02. It read small model cards, licence text and file inventories. It did
not acquire weights or datasets, run inference or training, publish a model,
or admit any candidate. File sizes below are provider metadata, not hashes or
measurements of downloaded payloads. These are Git conflict-resolution models;
they are distinct from tools that combine neural-network weights.

The existing merge-model profile and admission machinery remain authoritative.
This document is research evidence and a proposed evaluation sequence, not a
second model catalogue or an inference configuration.

## Reuse sequence

1. Detect conflicts against exact base and PR head commits, retaining the merge
   base, conflict type and affected paths. An unknown or stale GitHub
   mergeability result is not a confirmed conflict or a clean merge.
2. Apply narrow deterministic patterns first: unchanged-side selection,
   identical changes, reviewed resolution reuse, and supported structured
   three-way merges. Preserve ambiguous ordering, incompatible changes and
   unsupported conflict types for escalation.
3. Benchmark a syntax-aware merger and the existing small code-model baselines
   on the residual cases. A model proposes a patch; repository validation and
   the protected merge workflow decide whether it is acceptable.
4. Recheck against fresh base/head identities after every accepted change.
   Bound attempts, changed bytes, execution time and model tokens; stop on a
   repeated state, failed validation, exhausted budget or changed authority.
   Recursive rechecking must not become an unbounded self-triggering loop.

### Existing deterministic tools

- **Git rerere** records and reuses previous conflict resolutions. Use a
  reviewed, repository-scoped resolution history; reuse does not itself prove
  that the historical resolution remains semantically appropriate.
  [Official Git documentation](https://git-scm.com/docs/git-rerere).
- **Mergiraf** is a syntax-aware three-way merger and can be invoked after a
  conflict, without deploying a global merge driver. Its documentation explains
  independent edits, moved code and explicitly order-insensitive syntax
  contexts. Those are heuristics: for example, reflection can observe Java
  declaration order. Its standalone reconstruction expects `diff3`; `zdiff3`
  can remove common text needed to reconstruct a parseable base. Keep syntax
  parsing and repository checks after a proposed resolution. Qualifying its
  exact binary, dependency closure and GPLv3 distribution obligations is a
  separate step before installation or redistribution.
  [Usage](https://mergiraf.org/usage.html),
  [limitations](https://mergiraf.org/conflicts.html),
  [maintainer repository](https://upd.dev/mergiraf/mergiraf).
- **GitHub merge queue** validates queued changes against the evolving target
  branch; it does not infer conflict resolutions. Required Actions checks need
  the `merge_group` event. Availability depends on repository ownership and
  plan: the documentation covers public organization repositories and eligible
  private organization repositories. Do not assume a personal-repository
  estate can enable it everywhere.
  [Official merge-queue documentation](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue).

## Actual conflict-specific checkpoints

Each revision below was observed through the Hugging Face connector. A pinned
repository revision identifies the inventory; it is not an independent
signature, a verified weight digest, proof of training lineage, or permission
to execute the checkpoint.

| Candidate | Observed revision and artifact | Evidence and disposition |
| --- | --- | --- |
| `ankit-ml11/automerge-codet5` | `90c7ac251d9cca7c37a0cdb411cea18f1ff94b75`; `model.safetensors`, 241,984,552 bytes; 60,492,288 parameters reported | CodeT5-small conflict fine-tune; declares Apache-2.0 and 21,219 examples. Small enough to be a useful comparator. The card supplies no numeric held-out result, identifiable dataset revision or repository-level split, and its training-repository link is a placeholder. Candidate only. |
| `SoarAILabs/breeze-3b` | `89fc4dc9a48f83b71f005e994ef82074974907fa`; `breeze-3b.Q4_K_M.gguf`, 1,929,902,496 bytes | Claims rank-8 LoRA training on 7,165 curated ConGra examples. No quantitative held-out evaluation or reproducible split is supplied. Its Apache-2.0 declaration does not establish rights over its research-licensed Qwen 3B base. Hold for rights and provenance review. |
| `SoarAILabs/KiteResolve-20B` | `7f9d5838b8acc5bb6c1d9e52ab4a0c19198ada31`; `model-q4_k_m.gguf`, 15,805,136,352 bytes | GPT-OSS-20B conflict fine-tune, declaring Apache-2.0. Its own 50-sample table reports 22% exact match for the fine-tune versus 24% for the base, although token F1 improves. Its linked dataset could not be found through the connector. This does not establish superior conflict repair; hardware-gated research only. |
| `codys12/MergeLlama-7b` | `cb0f769d915e70c4eafdb405ca0b5f7bb19b453e`; `adapter_model.bin`, 134,263,757 bytes | CodeLlama derivative declaring the Llama 2 licence. The card leaves substantial training and evaluation details unspecified; the published adapter is a PyTorch `.bin` artifact. Low priority pending provenance, rights and safe-format qualification. |
| `ankit-ml11/automerge_model` | `76ef765ec0fd33905bf57daa89c9dc99c761b9e3`; `model.safetensors`, 891,598,632 bytes | The card claims FLAN-T5-large, 783M parameters, but provider safetensors metadata reports 222,892,032 parameters. The card also gives conflicting consolidation sample counts and a 256-token limit. Its labelled build metric is marker/brace/repetition checking, not compilation. Do not select until those inconsistencies are resolved. |

Pinned cards:

- [AutoMerge CodeT5](https://huggingface.co/ankit-ml11/automerge-codet5/blob/90c7ac251d9cca7c37a0cdb411cea18f1ff94b75/README.md)
- [Breeze-3B](https://huggingface.co/SoarAILabs/breeze-3b/blob/89fc4dc9a48f83b71f005e994ef82074974907fa/README.md)
- [KiteResolve-20B](https://huggingface.co/SoarAILabs/KiteResolve-20B/blob/7f9d5838b8acc5bb6c1d9e52ab4a0c19198ada31/README.md)
- [MergeLlama-7b](https://huggingface.co/codys12/MergeLlama-7b/blob/cb0f769d915e70c4eafdb405ca0b5f7bb19b453e/README.md)
- [AutoMerge model](https://huggingface.co/ankit-ml11/automerge_model/blob/76ef765ec0fd33905bf57daa89c9dc99c761b9e3/README.md)

The upstream Qwen2.5-Coder-3B-Instruct
[licence at `488639f1ff808d1d3d0ba301aef8c11461451ec5`](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct/blob/488639f1ff808d1d3d0ba301aef8c11461451ec5/LICENSE)
limits its grant to research/evaluation non-commercial purposes and requires a
separate licence for commercial use. A derivative model-card tag does not
replace those terms. This observation is a scope limitation, not legal clearance
for any proposed use.

### Existing general-code baselines

Retain the repository's pinned Qwen2.5-Coder 1.5B cheap baseline and 7B default
benchmark candidate, with the existing Granite code challenger and larger
hardware-gated escalation. Freshly observed upstream revisions were
`2e1fd397ee46e1388853d2af2c993145b0f1098a` for
[Qwen2.5-Coder-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct/tree/2e1fd397ee46e1388853d2af2c993145b0f1098a)
and `c03e6d358207e414f1eca0bb1891e29f1db0e242` for
[Qwen2.5-Coder-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct/tree/c03e6d358207e414f1eca0bb1891e29f1db0e242),
both declaring Apache-2.0. These observations do not silently update existing
profile pins or prove conflict-specific performance.

### Granite roles

| Existing candidate family | Appropriate merge-workflow role | Boundary |
| --- | --- | --- |
| Granite Docling V2 500M and 2B | Parse documents into structured content when a conflict concerns a PDF, scanned specification or document artifact | Document parsing does not generate or validate source-code resolutions. Prefer native text extraction when sufficient. |
| Granite Vision 5.0 4B | Inspect rendered document/UI differences when a visual comparison is necessary | A visual judgement is supporting evidence, not proof of program equivalence. Preserve the previously reviewed task-template constraints. |
| Granite Embedding 748M Vision R2 | Retrieve related pages or images for a visual conflict investigation | Retrieval is not code generation or a correctness verdict. Preserve local-only, custom-code and helper-execution constraints from the source review. |
| Existing Granite code model | Challenger for bounded code-repair generation | Compare with the same deterministic baselines, inputs, budgets and independent validation as other generators. |

Reuse the exact identities and closure evidence already recorded in the
[Granite runtime source-closure review](../conductor/tracks/frontier_06_agent_assurance_20261113/granite-runtime-source-closure-20261202.md).
These models do not inherit the MiniLM ONNX load qualification, and their
processor/runtime qualification remains separate. Adding visual models to
ordinary text-only conflicts would introduce resource and runtime costs without
an evidenced benefit.

## Research models and datasets

### Merge-Bench and LLMergeJ

[Merge-Bench](https://arxiv.org/abs/2605.25890) contains 7,938 conflict hunks
from 1,439 repositories across 11 languages. LLMergeJ is a Java-focused 14B
GRPO fine-tune; the paper reports 58.9% normalized agreement with developer
resolutions on its Java evaluation. That metric is not test-backed semantic
correctness. The paper acknowledges that source context and developer
resolutions may already occur in model pretraining.

The public [LLMerge training repository](https://github.com/benedikt-schesch/LLMerge)
was observed at `e90735eafcf057571c79912c95f20f3bd96a96d4`. Its README describes
producing local checkpoints; no release was returned by the GitHub releases
endpoint and no LLMerge checkpoint was located in the bounded Hugging Face
name search. Training code is reusable research evidence; a downloadable
qualified LLMergeJ checkpoint was not established.

The [Merge-Bench dataset release](https://github.com/benedikt-schesch/Merge-Bench/releases/tag/main)
reported release ID `271864749`, asset ID `330779294`, `merges.tar.gz`,
5,481,728 bytes, and provider digest
`sha256:4f0b63409776c7d987b808dd85959c40a09160c6f155381b66a9ed8356ea6ff8`.
The release was not immutable and the tag is `main`; retain the asset identity
and verify actual bytes before use. It was not downloaded during this review.
The code repository's licence does not by itself clear all collected source
files for training or redistribution.

### Other relevant sources

| Source | Useful reuse | Limitation |
| --- | --- | --- |
| [MergeBERT](https://www.microsoft.com/en-us/research/publication/program-merge-conflict-resolution-via-neural-transformers/) | Token-level three-way representations and classification of recurring resolution patterns | No usable public checkpoint was located in this review. Published research scores are not deployment qualification. |
| [DeepMerge](https://www.microsoft.com/en-us/research/publication/deepmerge-learning-to-merge-programs/) | Edit-aware sequence modelling of merge resolutions | Historical JavaScript research, with no usable public checkpoint established here. |
| [MergeGen replication package](https://github.com/dongjinhao-ruc/ase-merge) | CodeT5-based generation, conflict representation and training/evaluation design | The README describes training a local `best_model.pt`; this review did not establish a qualified released checkpoint or complete rights closure. |
| [ConGra, authors' repository](https://github.com/HKU-System-Security-Lab/ConGra/tree/c33fc916536497da754e2c0dd6376bce9e921456) | Multilingual, complexity-graded conflicts; base/left/right/resolution structure | Dataset licence and source-file rights were not fully established. Breeze claims training on ConGra, so overlapping ConGra examples cannot be assumed to be an independent test. |
| [MergeLlama dataset card](https://huggingface.co/datasets/codys12/MergeLlama/blob/04c0c1049f2a58670ef2c4be9ba397b57352b3e2/README.md) | A pinned derivative of the [FSE merge-conflict dataset](https://zenodo.org/records/6366908) | Declares CC-BY-4.0; underlying code licences, transformation lineage and repository-level splits still require review. |
| [Mergiraf collector dataset](https://zenodo.org/records/22165346) | 639,035 historical conflicts; base/left/right/expected files and source URLs support lineage checks | The 34.1 GB archive was not acquired. The record declares CC-BY-4.0 and explicitly directs users to each source file for its licence. Developer results can themselves retain defects or unresolved conflicts. |
| [SWE-Git-Bench](https://doi.org/10.7910/DVN/FSFEZX) | A smaller published cross-repository benchmark: 135 conflicts, 185 files, 23 repositories | Source identity, licences, overlap with training corpora and executable test coverage must be checked before admission. |

ConGra's published archive endpoint is
`https://figshare.com/ndownloader/files/46967428`; its README reports MD5
`869a312f577adcfe3a8654314a56d2a3`. That provider checksum is not a modern
authenticated provenance chain, and the archive was not acquired.

An indexed primary README for
[Create-Inc/merge-conflict-bench](https://github.com/Create-Inc/merge-conflict-bench)
describes 86 React-family cases with 2,540 behavioral tests. The live GitHub
connector returned 404 during this review. Treat this as a research lead whose
availability and immutable artifact identity remain unverified, not an admitted
benchmark dependency.

## Agentic workflow reuse

[Resolve.AI's author description](https://devpost.com/software/resolve-ai-2j97cg)
describes a Gemini-powered VS Code conflict assistant. It is not evidence of an
independent open-weight conflict-resolution checkpoint and would introduce a
hosted inference dependency. It is not the preferred implementation for this
local-model workflow.

[merge-conflict-agent](https://github.com/LChathuranga/merge-conflict-agent)
documents a local Ollama option, bounded read-only model tools and repository
validation before staging. Its own README calls it a learning project, reports
limited live-model testing and skips binary/delete/rename conflicts. Its design
is relevant; this review did not establish a pinned, audited release suitable
for direct deployment.

GitHub's current
[Actions event documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
links GitHub Agentic Workflows. Evaluate the native `gh-aw` approach as a
possible proposal executor before building another agent runtime. The exact
current release, feature availability, engine credentials, quota/billing,
licence, tool permissions and safe-output behavior were not verified in this
bounded review. No installation or activation is recommended from that mention
alone. A candidate must demonstrate a read-only default, bounded proposal
outputs, isolation from untrusted PR instructions, exact source binding and
compatibility with the existing admission and protected merge gates.

## Fine-tuning and release admission

### Proposed bounded experiment

First collect a rights-reviewed, deduplicated evaluation set from actual
residual conflicts. Split by repository and fork family, then by time; keep all
hunks from one merge together. Record base/left/right/merge commit identities,
path, source licence, extraction version and label review. Exclude evaluation
resolutions from training and retrieval. Public code can already occur in a
base model's pretraining; a new temporal holdout helps measure this limitation
but cannot prove absence of contamination.

Compare deterministic patterns, Mergiraf if qualified, the existing 1.5B/7B
generators and one small conflict-specific comparator. Measure accepted
resolutions, wrong resolutions, abstentions, preservation of both branches'
intended behavior, latency, tokens and peak memory. Exact match and CodeBLEU can
be secondary measurements; clean markers and parseable syntax are not a test
pass. Report results separately for conflict types and languages.

If this exposes a repeatable gap with enough reviewed training examples, try a
small adapter on the existing 1.5B code baseline before a full fine-tune or 14B
GRPO reproduction. Hugging Face documents
[LoRA/QLoRA adapter training](https://huggingface.co/docs/transformers/v5.24.1/quantization/finetune)
on a frozen quantized base. A proposed first experiment can cap one adapter,
one existing qualified device, one epoch, 1,000 reviewed training examples,
2,048 tokens per example and two hours of wall time. These are proposed stop
limits, not measured capacity or a promise of convergence. Memory/runtime
preflight must succeed first; no paid compute or background job is implied.
Do not silently truncate conflicts that exceed the context budget.

### Executable release gates

Before a GitHub recipe or Hugging Face adapter is presented as a qualified
release, the existing repository admission lane must be able to verify all of
the following from concrete artifacts:

1. **Identity and closure:** immutable base revision, tokenizer/config/processor
   files, adapter and dependency lock; exact bytes and SHA-256 manifests for all
   acquired assets; no unpinned fallback or automatic remote code execution.
2. **Rights and lineage:** upstream model terms, dataset and underlying source
   licences, required notices, permitted training/publication scope, immutable
   split manifests and recorded exclusions. Model-card tags alone are
   insufficient, and this research does not supply legal clearance.
3. **Reproducibility:** pinned training code/runtime, seed, hyperparameters,
   quantization, hardware and actual resource receipts. A claimed training
   recipe without its run evidence does not establish the checkpoint's origin.
4. **Independent evaluation:** frozen held-out cases, identical budgets for
   baselines and candidate, raw per-case outcomes and independent validators.
   Qualification requires an explicitly selected acceptance threshold and a
   demonstrated benefit over the best eligible baseline, not a favourable
   aggregate text-similarity score.
5. **Failure behavior:** adversarial/truncated inputs, unsupported languages,
   ambiguous changes, security-sensitive files, stale heads and failed checks
   must abstain or return a bounded failure. Validation must exercise the
   actual artifact and runtime; a planner-only result is insufficient.
6. **Publication scope:** publish an adapter and reproducible recipe only after
   the evidence and redistribution scope pass review. Include limitations,
   base identity, dataset lineage, evaluation splits and measured resources.
   Checkpoint publication must not grant write, merge, production or model
   admission authority.

Until these gates are met, the decision is **reuse and benchmark first; no new
trained weights and no model activation**. The central conflict workflow can
deliver useful detection, deterministic proposals and bounded rechecks while
model qualification proceeds independently.
