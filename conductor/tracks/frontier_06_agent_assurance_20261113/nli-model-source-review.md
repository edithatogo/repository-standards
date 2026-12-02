# MiniLM source review and Docling asset closure

Observed on 2 December 2026 (UTC), against receiving repository source
`c1dbed53db94e0aaa8df1cdce7de886aa878b79c`. This is a review of first-party
source declarations and exact public metadata. It supports the next bounded
MiniLM **load-only diagnostic** under the existing F06 qualification lane.
It supplies neither a model admission decision nor a production-rights claim.

The [existing acquisition record](nli-asset-snapshot-20261202.md),
[native import record](nli-runtime-import-canary.md) and canonical
[three-file checksum manifest](../../../tooling/integration-model.sha256)
remain authoritative for their respective evidence. This review does not
replace their actual byte verification or authenticate an execution receipt.
No model weights, training datasets or inference outputs were acquired during
this source review. The small model cards, configurations and template were
read through the Hugging Face connector at immutable revisions.

Subsequent [PR #267 receiving acceptance](index.md#subsequent-reception-and-scheduled-readiness)
established the bounded native MiniLM load and authenticated its receipt.
That observed loading does not broaden this source/rights review into inference
or production approval. The separate [Granite source inventory](granite-runtime-source-closure-20261202.md)
extends the 500M record below to Docling 2B, Vision 4B and Embedding R2, with
complete small-file hashes and explicit unverified payload/runtime limits.

## MiniLM: declarations established for the narrow probe

The checkpoint is `cross-encoder/nli-MiniLM2-L6-H768` at
`c847a3c0e1cad93a5343183ef183f3044e3fc7c2`. Its [pinned model card][nli-card]
declares `apache-2.0`, names
`nreimers/MiniLMv2-L6-H768-distilled-from-RoBERTa-Large` as its base, and names
SNLI and MultiNLI as its fine-tuning datasets. It describes three-way natural
language inference. The [pinned configuration][nli-config] identifies
`RobertaForSequenceClassification`, six transformer layers, hidden size 768,
and labels contradiction=0, entailment=1, neutral=2. It contains no `auto_map`.
These facts describe the model and its published lineage; they do not make NLI
a code-correctness or merge-acceptance oracle.

The complete pinned root inventory has no separate `LICENSE` or `NOTICE` file.
The Apache declaration therefore comes from the publisher's card. The
[Apache 2.0 text][apache] describes the grant and its conditions, including
license and attribution preservation on redistribution, modification notices,
and applicable NOTICE content. This review does not reinterpret that declaration
as a guarantee about every upstream input or third-party right.

The base model's [observed README][base-card] points to Microsoft's MiniLM
project, but supplies no independent license declaration or training inventory.
Its source-review revision is
`242150e6be5fb4f7cdb66dbc6bffac542ff828ca`. That is an independently observed
pin for this review; the fine-tuned checkpoint card does **not** disclose which
base-model revision it actually used. Microsoft's [pinned MiniLM README][minilm]
lists the L6xH768 MiniLMv2 variant with RoBERTa-Large as teacher and directs the
reader to the repository's [MIT license][mit]. MIT requires preservation of
its copyright and permission notice. The project-level MIT statement is useful
upstream evidence; it does not fill the missing exact derivation record of the
Hugging Face checkpoint.

### Training provenance and its limits

| Declared origin | First-party evidence | Consequence for this review |
| --- | --- | --- |
| SNLI | The [Stanford project page][snli] releases SNLI under CC BY-SA 4.0 and identifies its Flickr30k caption origin. | Record the dataset and its terms; do not relabel it Apache or acquire its rows for this probe. |
| MultiNLI | The [publisher's paper, section 2.2][multinli-paper] describes section-specific terms: most material follows the OANC license; some fiction follows Creative Commons 3.0 terms with the stated author permission; other fiction is public domain in the United States. The [NYU archive][multinli-archive] likewise says licenses vary by section. | Preserve the mixed provenance. A single model-card license does not establish one uniform dataset license or worldwide public-domain status. |
| MiniLMv2 distillation | The [MiniLMv2 paper, section 4.1][minilm-paper] says the RoBERTa-distilled experiments use pretraining data similar to RoBERTa's. Its adjacent Wikipedia/BookCorpus statement describes the BERT-teacher experiments. | Do not substitute the BERT corpus description for this RoBERTa-derived model or infer exact corpus snapshots. |

In particular, MultiNLI's paper describes *Seven Swords* with Creative Commons
Share-Alike 3.0 Unported terms and explicit author permission, and *Living
History* and *Password Incorrect* with Creative Commons Attribution 3.0
Unported terms. These disclosures concern the source material. This review
does not determine their complete downstream legal effect on learned weights.

The checkpoint card does not identify exact fine-tuning dataset snapshots,
the base revision actually consumed, the teacher checkpoint revision or a
complete material-rights chain. The observed ONNX/quantized artifact identity
also does not establish every conversion step's provenance. Those limits are
explicit; they should not be replaced with an unsupported assertion that
synthetic diagnostic use removes the model's training history.

### Concrete scope that this review supports

The useful next evidence is construction and inspection of a CPU ONNX session
and local tokenizer from the already pinned three-file snapshot in the existing
isolated runtime lane. A load-only probe does not call `session.run`, evaluate
text pairs, process repository or private material, acquire dataset rows,
fine-tune the model, or redistribute model assets. It can establish that the
exact assets load with the frozen runtime and expose the expected interface.
It cannot establish semantic quality, calibrated thresholds or preservation of
a proposed change.

The published license declarations and training origins have now been reviewed
for that narrow activity. The sources examined identify no additional
publisher-specific restriction directed at loading this checkpoint locally.
This is a bounded documentary assessment, not a conclusion about all legal
rights or an execution credential. Keep actual containment, fixed resource
limits, model-byte checks and source-bound authenticated receipts in the
existing lane. Its broad rights, production-runtime, model-admission, promotion,
write and merge authority remain unqualified. This review adds no mandatory
human approver and does not enable the held inference job.

### Reproducible source identities

The following hashes were calculated from the complete UTF-8 source content
returned by exact-revision Hugging Face reads, preserving the original line
endings. They are source-review observations, not independently signed Hub
provenance. The MiniLM configuration also agrees with the existing asset
manifest. Keep the model/tokenizer/ONNX byte receipts separate.

| Source | Exact bytes | SHA-256 |
| --- | ---: | --- |
| MiniLM `README.md` | 2,763 | `274f089c1bc2041a57f59ca4a3a67748f19a4f1fc642449692984978d677d10b` |
| MiniLM `config.json` | 993 | `8e5e5a78c49ae3de93ba511c07fe76b895e148b486829429b2027d11e97be1f1` |
| Base-model `README.md` at its source-review pin | 133 | `a3941d6541f4dc1dc2ee53d75cc2dd08a4e6e2bc0cfd76fae511eab1f6b851e5` |

## Runtime advisory applicability for the load-only probe

The [GHSA-jrf5-f6jp-7vxc / CVE-2026-85670 advisory][bpe-advisory] reports a
load-time BPE scratch-buffer panic observed in 0.23.1, with unknown affected
and patched version ranges. The [upstream report][bpe-report] is issue #2094;
its closure as `not_planned` does not establish a fix. The frozen lane uses
tokenizers 0.22.1, so applicability was checked against exact upstream source:

| Reviewed source | Concrete behavior in `BpeBuilder::build` |
| --- | --- |
| [v0.22.1 at `afaae088837b277c19f90604a1111a272838857b`][bpe-0221] | Lines 168–192 allocate the concatenated merge string with `format!` and then check vocabulary membership. There is no `max_len` scratch buffer or unchecked UTF-8 conversion in this path. Source Git blob: `2f560b7e3f24087f8250aaaf2c4ca2a61c323763`. |
| [v0.23.1 at `7f1623b90b5adfb9bc327d4c3468d2f70bbce262`][bpe-0231] | Lines 228–269 compute the longest vocabulary key, allocate that fixed buffer and write concatenated merge bytes into indexed slices. [PR #2010][bpe-optimization], merged as `51a6e8201a72b20ae06aa6fd1d06a100d2a210d7`, introduced this replacement. Source Git blob: `6cd243298b709eb64484286d8539d879130d3ebf`. |

The reported scratch-buffer optimization is absent from the reviewed 0.22.1
source. Its older `b[prefix_len..]` expression can still panic for a malformed
nonempty prefix length or UTF-8 boundary; this is not a general finding that
0.22.1 is vulnerability-free. A bounded read of the [exact MiniLM tokenizer][nli-tokenizer]
shows `continuing_subword_prefix` is the empty string, giving `prefix_len = 0`.
The actual probe must verify the **complete** tokenizer payload against the
canonical manifest before parsing or loading it: SHA-256
`ff6f6cebf55bcccc4a80b52e956f16ae9d11b0bad02c7db4e7b36975488bf840`.
The inspected header alone cannot authenticate the file or replace that check.

The publisher's [visualizer fix, PR #1937][visualizer-fix], adds HTML escaping
to `EncodingVisualizer.consecutive_chars_to_html`. The reviewed 0.22.1
[visualizer source][visualizer-0221] lacks that escaping, while 0.23.1 includes
it. This probe does not instantiate a visualizer, encode text or render HTML.
The 0.22.1 [Python `from_file` binding, lines 656–658][tokenizer-binding-0221],
calls the Rust tokenizer loader directly; it does not invoke the visualizer.
The HTML issue therefore does not lie on this probe's declared call path.

These are source-level, path-specific applicability findings. They do not
establish reproducible build provenance for the frozen wheel, a complete
dependency-vulnerability review, service clearance or general model safety.
Keep the existing hash-verified wheel and asset identities, isolated load-only
execution and authenticated evidence requirements. No runtime upgrade or
inference activation follows from this review.

## Docling 500M: complete listed runtime bundle

The optional document-parser candidate remains
`ibm-granite/granite-docling-v2-500m` at
`54ee27705cf09546fe711a6641a30fc65db52bf9`.
The [exact tree][docling-tree], [card][docling-card] and configuration files
were read using `hf://models/ibm-granite/granite-docling-v2-500m@54ee27705cf09546fe711a6641a30fc65db52bf9/<path>`.
The observed default branch was independently checked against that complete
commit before reading the published large-file pointers. Future acquisitions
must continue using the immutable revision.

The original Transformers bundle has **seven runtime files**, totaling
**1,166,725,039 bytes**. There is one unsharded safetensors file, no shard index,
no separate MTP bundle, no external vocabulary/merges file and no repository
Python module in this pinned tree. The full `tokenizer.json` is the selected
tokenizer artifact. This is a complete listed-file inventory for the original
format, not proof that an untested runtime can load it.
The published [weight pointer][docling-weights] and
[tokenizer pointer][docling-tokenizer] supply the two large-file digests below.

| Path | Exact bytes | SHA-256 | Evidence level |
| --- | ---: | --- | --- |
| `model.safetensors` | 1,153,217,716 | `eb24074394103f012c7286c221bcc44bd90724b1d0ee7a592efb205cdeac8338` | Published large-file pointer; payload not downloaded in this review |
| `tokenizer.json` | 13,385,514 | `15021f1dcf6a15acdd41da0894165be39af26e75ca96b0bcd9db9a444fa62461` | Published large-file pointer; payload not downloaded in this review |
| `tokenizer_config.json` | 118,543 | `3dbc3e8ffeec5820216ad7dbcf2aadb9c39e2d532ddc95d561693435df444924` | Complete exact-revision metadata content read and hashed |
| `config.json` | 1,798 | `95410800f2199a6df5b83199712888c8384690f658edc8b8014997a97371b4c9` | Complete exact-revision metadata content read and hashed |
| `processor_config.json` | 758 | `cf36736a8c0cdc9cb2e357f293747d8d777e7b96b01c952e5eb569834ef259cd` | Complete exact-revision metadata content read and hashed |
| `generation_config.json` | 122 | `a9841f04a9bdc454da2b014adabe9af0e2a8fa7b6a2672db28b61748628badc0` | Complete exact-revision metadata content read and hashed |
| `chat_template.jinja` | 588 | `a4b0bf4348b014acca131da664d05b61e39d5dc8af980f1913846a57ccc6d289` | Complete exact-revision metadata content read and hashed |

The model card is an additional provenance document: 21,809 bytes, SHA-256
`e2f80d3bf40217a1dd1e285dd4f4a567c6e6b12a9a2a5ea36bf7fd925a12452d`.
The tree also contains `.gitattributes`, one root report illustration and four
illustrations under `assets/`; none is a runtime model dependency. A future
closed snapshot should explicitly select the seven runtime paths and retain
its card/license evidence through the existing evidence lane, rather than
silently allow extra files inside the model root. This document is an
observation record, not a second canonical catalogue or asset manifest.

### Runtime and evaluation requirements

The [configuration][docling-config] specifies
`GraniteDoclingForConditionalGeneration`, model type `granite_docling`,
`bfloat16` tensors, `granite_docling_text` and `granite_docling_vision`
subconfigurations, and three MTP layers. The [processor configuration][docling-processor] selects
`GraniteDoclingProcessor` / `GraniteDoclingImageProcessor`; the tokenizer
[configuration][docling-tokenizer-config] selects `GPT2Tokenizer`. There is no `auto_map` in the reviewed
configurations. The template is a separate reviewed input. Absence of repository
Python code does not qualify the imported native runtime or image decoders.

The pinned card requires Transformers at least 5.23.0 with torch, torchvision,
Pillow and docling-core. Its vLLM example still uses a nightly installation;
the exported configuration's `5.21.0.dev0` string is not a reproducible runtime
lock. The card's Apache 2.0 declaration and Granite 4.0-350m base identity are
recorded, but this inventory does not complete Docling's training-rights review.

The next Docling increment must reuse the existing acquisition, closed-tree
verification and authenticated-receipt design for these actual seven payloads.
It needs its own compatible frozen dependency closure before loading; the
MiniLM ONNX installation cannot qualify this different architecture. It also
needs explicit image decoding limits, page/pixel/patch budgets, route selection
and output bounds. The processor defaults to 512-pixel tiles, at most 32
patches, with separate dense-route settings up to 54 patches; the card describes
64 versus 256 tokens per tile for the selected route. These are configuration
facts, not measured memory ceilings.

For a later diagnostic, begin with locally generated pages and a native document
extraction baseline. Check text, reading order, tables, location tags and
truncation against an independent expected document. The card requires preserving
special tokens during DocLang decoding. A generation token limit alone cannot
establish page completeness. Document parsing supplies review context; it does
not prove that a source-code merge is correct. No Docling acquisition, execution,
runtime promotion or automatic admission is enabled by this review.

## Primary sources

[nli-card]: https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768/blob/c847a3c0e1cad93a5343183ef183f3044e3fc7c2/README.md
[nli-config]: https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768/blob/c847a3c0e1cad93a5343183ef183f3044e3fc7c2/config.json
[nli-tokenizer]: https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768/blob/c847a3c0e1cad93a5343183ef183f3044e3fc7c2/tokenizer.json
[bpe-advisory]: https://github.com/advisories/GHSA-jrf5-f6jp-7vxc
[bpe-report]: https://github.com/huggingface/tokenizers/issues/2094
[bpe-0221]: https://github.com/huggingface/tokenizers/blob/afaae088837b277c19f90604a1111a272838857b/tokenizers/src/models/bpe/model.rs
[bpe-0231]: https://github.com/huggingface/tokenizers/blob/7f1623b90b5adfb9bc327d4c3468d2f70bbce262/tokenizers/src/models/bpe/model.rs
[bpe-optimization]: https://github.com/huggingface/tokenizers/pull/2010
[visualizer-fix]: https://github.com/huggingface/tokenizers/pull/1937
[visualizer-0221]: https://github.com/huggingface/tokenizers/blob/afaae088837b277c19f90604a1111a272838857b/bindings/python/py_src/tokenizers/tools/visualizer.py
[tokenizer-binding-0221]: https://github.com/huggingface/tokenizers/blob/afaae088837b277c19f90604a1111a272838857b/bindings/python/src/tokenizer.rs
[base-card]: https://huggingface.co/nreimers/MiniLMv2-L6-H768-distilled-from-RoBERTa-Large/blob/242150e6be5fb4f7cdb66dbc6bffac542ff828ca/README.md
[minilm]: https://github.com/microsoft/unilm/blob/cda88a406ecf1e696a2e7ee3476ec9cb73471ed3/minilm/README.md
[mit]: https://github.com/microsoft/unilm/blob/0e31c7c09737df491e7ff74ded19614b884c52b4/LICENSE
[apache]: https://www.apache.org/licenses/LICENSE-2.0
[snli]: https://nlp.stanford.edu/projects/snli/
[multinli-paper]: https://aclanthology.org/N18-1101.pdf
[multinli-archive]: https://archive.nyu.edu/handle/2451/41736
[minilm-paper]: https://arxiv.org/pdf/2012.15828
[docling-tree]: https://huggingface.co/ibm-granite/granite-docling-v2-500m/tree/54ee27705cf09546fe711a6641a30fc65db52bf9
[docling-card]: https://huggingface.co/ibm-granite/granite-docling-v2-500m/blob/54ee27705cf09546fe711a6641a30fc65db52bf9/README.md
[docling-config]: https://huggingface.co/ibm-granite/granite-docling-v2-500m/blob/54ee27705cf09546fe711a6641a30fc65db52bf9/config.json
[docling-weights]: https://huggingface.co/ibm-granite/granite-docling-v2-500m/blob/54ee27705cf09546fe711a6641a30fc65db52bf9/model.safetensors
[docling-tokenizer]: https://huggingface.co/ibm-granite/granite-docling-v2-500m/blob/54ee27705cf09546fe711a6641a30fc65db52bf9/tokenizer.json
[docling-processor]: https://huggingface.co/ibm-granite/granite-docling-v2-500m/blob/54ee27705cf09546fe711a6641a30fc65db52bf9/processor_config.json
[docling-tokenizer-config]: https://huggingface.co/ibm-granite/granite-docling-v2-500m/blob/54ee27705cf09546fe711a6641a30fc65db52bf9/tokenizer_config.json
