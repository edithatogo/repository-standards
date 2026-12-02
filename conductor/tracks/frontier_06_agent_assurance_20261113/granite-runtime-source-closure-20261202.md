# Granite model source inventories and loading constraints

Observed on **2 December 2026 (UTC)** against repository source
`bbccb1be9b2347ca6791241730dfb099ce40cfa4`. This records the remaining
model-repository files for the Granite candidates already named in the
[canonical merge model profile](../../../profiles/merge-conflict-models.json).
The [machine-readable observation](granite-runtime-source-closure-20261202.json)
contains every path, exact size, SHA-256, Git blob identity and immutable source
URL. It is evidence for preparing a future qualification candidate; it is not
an acquisition allowlist, runtime lock, authenticated receipt or admission.

## What this increment establishes

The pinned configurations, processor inputs, shard index and custom-source
references identify **7 Docling 2B, 9 Vision 4B and 19 Embedding R2 runtime
files** for the selected original-format local loading paths. Complete text
was read for **34 metadata, documentation, signature and Python source files,
527,528 bytes in total**. Each complete text was re-encoded as UTF-8 without
normalization, checked against its reported byte count, hashed with SHA-256,
and assigned its Git blob SHA-1. All 34 computed Git blob identities match
the publisher's exact-revision tree metadata. The Python files were parsed
as syntax for import/call inspection; none was imported or executed.

The Hugging Face connector supplied exact-revision text and file inventories.
Its file-stat responses do not expose LFS object hashes, so the publisher's
exact-revision tree API supplied the LFS expectations. Large-file pointers,
unverified publisher manifest claims and completely read text have distinct
evidence labels in the observation. **No model weight or tokenizer payload was
read**, no model was instantiated, and no dependency/runtime installation,
compute job, service scan, inference or admission occurred.

| Existing candidate | Immutable revision | Selected runtime files | Expected total bytes | Evidence added here |
| --- | --- | ---: | ---: | --- |
| Granite Docling V2 500M | `54ee27705cf09546fe711a6641a30fc65db52bf9` | 7 | 1,166,725,039 | Refer to the existing [500M inventory](nli-model-source-review.md#docling-500m-complete-listed-runtime-bundle); no duplicate observation |
| Granite Docling V2 2B | `1a542535d21bf6cc423f9b0fa96e94641b65217a` | 7 | 5,380,645,444 | Five complete runtime metadata files and expected weight/tokenizer identities |
| Granite Vision 5.0 4B | `3f336654d2c97e104c69039dbaa86aad50754069` | 9 | 8,001,849,489 | Six complete runtime metadata files, both shard expectations and tokenizer expectation |
| Granite Embedding 748M Vision R2 | `7998c8b63ecc66aa266005eff1bba8b920c1b2d5` | 19 | 1,530,385,378 | Sixteen complete runtime source/configuration files and three expected payloads |

Totals cover the selected runtime files only. Cards, licences, signature
envelopes, illustrative images and the optional embedding helper are separate.
These totals are storage expectations, not measured memory requirements.
The selected file sets are inferred from the pinned model repositories and
declared loading interfaces. They are not proof of a successful offline load
or of the imported package dependency closure.

## Docling V2 2B: same file layout, different processor settings

Canonical model:
`ibm-granite/granite-docling-v2-2b@1a542535d21bf6cc423f9b0fa96e94641b65217a`.

The [pinned tree][docling-tree] contains one unsharded
`model.safetensors`, `tokenizer.json`, `tokenizer_config.json`,
`config.json`, `processor_config.json`, `generation_config.json` and
`chat_template.jinja`. There is no separate MTP directory, weight index,
repository Python module or external vocabulary/merges file in this tree.
The five small runtime files were read in full and hashed. The weight and
tokenizer expectations are:

| Path | Expected bytes | Expected SHA-256 | Basis |
| --- | ---: | --- | --- |
| `model.safetensors` | 5,367,138,000 | `c2b92b0eb8d8d94b839f186d4fc6a622dca4e512ca893b5b191439db56cb86a3` | Exact-revision HF LFS metadata; payload unread |
| `tokenizer.json` | 13,385,514 | `15021f1dcf6a15acdd41da0894165be39af26e75ca96b0bcd9db9a444fa62461` | Exact-revision HF LFS metadata; payload unread |

The tokenizer payload expectation equals the existing 500M expectation.
The tokenizer configuration does not: the 2B file is 118,519 bytes with
SHA-256 `bd6d42822612120f084dfedaf9774a6ea66df8ad262e90ec3a0855c87cde56ca`.
The 588-byte chat template does match the previously observed 500M template
hash. Reuse of an identical expected payload is possible in the existing
content-addressed design after actual byte acceptance; matching sizes alone
are insufficient.

The [configuration][docling-config] names
`GraniteDoclingForConditionalGeneration`, model type `granite_docling`,
BF16 tensors and three MTP layers. Its text model has 24 layers and hidden
size 2,048. The [processor][docling-processor] selects
`GraniteDoclingProcessor` / `GraniteDoclingImageProcessor`, 512-pixel tiles,
`image_seq_len: 256` and `use_fine_route: false`; the model configuration
uses `scale_factor: 2`. These differ from the 500M density-routing settings.
The tokenizer configuration identifies `GPT2Tokenizer`. The reviewed
configurations contain no `auto_map`.

The [pinned card][docling-card] declares Apache 2.0 and a Transformers
requirement of at least 5.23.0 with torch, torchvision, Pillow and docling-core.
The saved `transformers_version: 5.23.0.dev0` is export metadata, not a lock.
Full dependency pins, compatible platform wheels, decoder/resource limits and
actual loading remain unqualified. This is a document-parsing candidate:
evaluation needs independent text, structure, reading-order and truncation
oracles, beginning with a native document extraction baseline. Its output
cannot establish source-code merge correctness.

## Vision 5.0 4B: close the index and preserve task semantics

Canonical model:
`ibm-granite/granite-vision-5.0-4b@3f336654d2c97e104c69039dbaa86aad50754069`.

The nine selected files are the two safetensors shards,
`model.safetensors.index.json`, `tokenizer.json`,
`tokenizer_config.json`, `config.json`, `processor_config.json`,
`generation_config.json` and `chat_template.jinja`.
The [complete index][vision-index] is 117,568 bytes with SHA-256
`211a35ff81f457cd52dadf0cd0eadac81fdf80433d082adc2053364f51420fcf`.
All **1,083 tensor mappings** name exactly the following two files:

| Path | Expected bytes | Expected SHA-256 |
| --- | ---: | --- |
| `model-00001-of-00002.safetensors` | 4,960,094,856 | `37c8c8ca3af065742d74ce6e6ed9897a8d084fd2a9ad05a06714249aab3f28ce` |
| `model-00002-of-00002.safetensors` | 3,034,465,472 | `f58d962bc289dd82f5ebe437ac4b054c59b2cbe78ce7e536adca73dfbabc18b5` |

These are publisher LFS expectations; neither shard was read. The index's
`total_size` is 7,994,407,808 tensor bytes, while the two files total
7,994,560,328 bytes. The acquisition budget must use file bytes including
headers, rather than the tensor-only size.

The tokenizer is a regular Git object, not an LFS pointer:
7,153,792 bytes, Git blob
`67d1c730a55031f1c853974e3b7355eee6f58b9a`.
Its expected SHA-256,
`edfbad9de41abe50fa7c47e088c53da440695a73cedc99b8c2b178871a3f229a`,
comes from the decoded resource list in the pinned [`model.sig`][vision-sig].
This is an **unverified publisher assertion**, not an independently calculated
hash of the tokenizer payload. A future acquisition must calculate that hash
from the complete actual file.

The [configuration][vision-config] names
`Granite4VisionForConditionalGeneration` / `granite4_vision`; the
[processor][vision-processor] uses `Granite4VisionProcessor` with
`LlavaNextImageProcessor`, 384-pixel crops and explicit grid choices.
There is no repository Python module or `auto_map` in the reviewed tree and
configurations. The [card][vision-card] requires Transformers at least 5.8.1;
its installation example pins torch 2.10.0 with a CUDA wheel source and adds
accelerate, tokenizers and Pillow. The saved configuration says 5.19.0.
These are compatibility clues, not an accepted dependency set.
The card's pandas/lxml packages support a display helper, rather than defining
the core model/processor closure.

The 11,814-byte [chat template][vision-template] is part of the behavior
being qualified. Its `expand_tags` macro recognizes `<chart2code>`,
`<chart2csv>`, `<chart2summary>`, `<tables_html>` and `<tables_otsl>`.
For a tagged user message it retains media markers, substitutes a canonical
task prompt and **discards the other user text**; initial system content is
handled separately. A later merge-review adapter
must not assume appended review instructions survive that transformation.
Freeze the template, select a documented task explicitly, and test the exact
prompt/media mapping before evaluating output. Chart-generated code remains
untrusted output; this inventory authorizes no execution of it.
Native rendering/extraction and independent expected visual changes remain the
baseline and oracle for any future comparison experiment.

## Embedding Vision R2: both heads and the custom-source path

Canonical model:
`ibm-granite/granite-embedding-748m-vision-r2@7998c8b63ecc66aa266005eff1bba8b920c1b2d5`.

The [module chain][embedding-modules] uses a custom transformer,
CLS pooling, a 768-to-128-dimensional Dense projection on token embeddings,
a multi-vector mask, token-vector normalization and sentence-vector
normalization. The selected file set is:

| Component | Required paths |
| --- | --- |
| Model and tokenizer payloads | `model.safetensors`, `2_Dense/model.safetensors`, `tokenizer.json` |
| Main configurations | `config.json`, `config_sentence_transformers.json`, `modules.json`, `processor_config.json`, `sentence_bert_config.json`, `tokenizer_config.json` |
| Module configurations | `1_Pooling/config.json`, `2_Dense/config.json`, `3_MultiVectorMask/config.json`, `4_Normalize/config.json`, `5_Normalize/config.json` |
| Custom Python sources | `query_preprocessing.py`, `configuration_modernvbert_granite_naflex_qformer.py`, `modeling_modernvbert_granite_naflex_qformer.py`, `processing_modernvbert_granite_naflex_qformer.py`, `siglip2_local.py` |

The Dense weight is not optional when preserving the declared multi-vector
head. The three expected payloads are:

| Path | Expected bytes | Expected SHA-256 |
| --- | ---: | --- |
| `model.safetensors` | 1,496,441,472 | `a39160089adbbfa41bf464ad48974b6ce8bc8752cdab229a8a1fd0d7a70d8c8a` |
| `2_Dense/model.safetensors` | 393,304 | `9fa827d5613b60f27eac19f66c8cb6b0b529b321037d16a4bd6547930f78cb14` |
| `tokenizer.json` | 33,393,761 | `0921fcd65531dc9990afc2d7d7b4ee2897ce04bf104afd4076f5e74c816daa88` |

All three values are exact-revision HF LFS expectations, also present in the
publisher envelope; the payloads remain unread. The sixteen other runtime
files were read in full and hashed. The optional `joint_encoder.py` helper
is an additional 5,695 bytes, SHA-256
`5380b3227545a4b93b9d807eeed54871e919c01b3e4cc43249b5e9ad244c1ac3`.
It is not named by the canonical module/configuration loading chain.

### Concrete adapter constraints from static source

The [card][embedding-card] requires `MultiVectorEncoder`,
sentence-transformers 6 or later, Transformers 5.4.0 or later and Pillow.
Its use of custom code requires a separately reviewed local source bundle.
The saved metadata lists sentence-transformers 6.0.0, Transformers 5.15.1 and
torch 2.10.0+cu128. Imported packages also include numpy, safetensors and
Hugging Face Hub. No compatible frozen dependency closure has been prepared.

The [configuration source][embedding-config-code] resolves base repositories
when nested configurations are absent or contain explicit model-name
selectors. The saved exact configuration instead includes nested text/vision
configurations and null pretrained-seeding names. Inspection indicates those
particular fallback branches need not run for this supplied configuration;
it does not prove that a chosen library loader will avoid every fallback.
A no-argument configuration construction can resolve unpinned bases.

The [model source][embedding-model-code] includes
`from_pretrained_models` and tensor-seeding helpers with unrevisioned
`AutoModel.from_pretrained` / `snapshot_download` calls. These are separate
training/assembly paths. The [processor source][embedding-processor-code]
has a `from_config` helper that resolves an external vision processor and
uses `build_tokenizer` to load the named tokenizer. Its defaults include
`google/siglip2-so400m-patch16-naflex` and the IBM 311M text base.
Those helpers cannot be treated as an offline load of the selected bundle.

A future adapter must select the reviewed local model, tokenizer and
processor files, reject unexpected asset/module resolution, and demonstrate
loading with native network denial. Pin attention and preprocessing devices
rather than accept automatic GPU/backend selection. Image patch limits,
thread pools, package-tree changes and resource accounting need native
qualification with the actual dependency set.

The optional [`JointEncoder.as_mteb_model`][embedding-helper] contains a
specific load-only hazard: the single-vector branch calls
`encode_single_vector(["probe"])` to obtain the embedding dimension.
That is model inference even though it appears inside adapter setup.
Do not call this helper in a load-only canary. The declared 768-dimensional
sentence head and 128-dimensional token head can be inspected as metadata;
their operational behavior still needs a later authorized evaluation.

These embeddings support document retrieval. Retrieval ranking, multi-vector
MaxSim behavior and query preprocessing need independent labeled relevance
tests against lexical retrieval. Embedding similarity does not establish that
a merge preserves program behavior.

## Publisher envelopes: consistency is not authentication

Both Vision and Embedding provide a pinned `model.sig` containing a DSSE
envelope and an X.509 certificate chain. Their decoded resource lists contain
28 and 22 entries respectively; each has zero transparency-log entries.
All **7 Vision** and **19 Embedding** completely read resources covered by
those lists match the declared resource SHA-256 values. The model.sig files
themselves were separately hashed:

| Envelope | Exact bytes | SHA-256 |
| --- | ---: | --- |
| Vision | 12,269 | `9ca21fea43b51fd63951edb39876a8d74cea02d85b75e2ce4bf6cb0d11a28c07` |
| Embedding | 10,621 | `51ece5c8df49a6278e6e3bfa649fb38598818438fd3efcfbf399ac99ab5dff80` |

This checks decoding and digest consistency only. The signer identity,
certificate chain and DSSE signatures were not authenticated; no transparency
or revocation result is asserted. A bundled certificate is not an independently
trusted root. The expected model and tokenizer hashes are still subject to
complete native byte verification before use.

All three cards declare Apache 2.0; the embedding repository additionally
contains a complete licence file, 11,358 bytes with SHA-256
`cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`.
These observations do not resolve all training-data rights or authorize
production use.

## Reuse the accepted lane and retain the actual gates

The existing [MiniLM source and rights review](nli-model-source-review.md),
[asset acquisition](nli-asset-snapshot-20261202.md) and
[load-only canary](nli-model-load-canary.md) remain canonical. Their
closed-tree, stable streaming hash checks, bounded acquisition, isolated
loading, cleanup and independently authenticated receipt design are the
reuse points for a future Granite candidate. No second catalogue, shared
cache service, inference service or admission contract is introduced here.

The source-inventory gap for these three pinned repositories is now explicit.
The remaining runtime gap cannot be closed from metadata alone: select and
freeze a compatible platform-specific package/image closure, acquire and
verify the selected actual files in the existing lane, prepare a narrowly
defined local loader with the constraints above, and qualify it under native
controls. The current MiniLM image supplies ONNX Runtime 1.23.2 and tokenizers
0.22.1; it does not supply a qualified Transformers/torch runtime for these
architectures. Asset names, exported version strings or another model's
successful load are insufficient.

The separate historical [#196 security-review record][security-record]
requested an independently attributable review of exact candidate bytes.
Ordinary code reviews completed, but the security-review marker remained
unset. The [last detailed service account][security-service] states that no
scan was submitted because service prerequisites were unmet, and therefore
there was no scan ID or clearance. Later protected source reception and
MiniLM loading do not replace that distinct receipt. Reconcile the current
candidate and obtain applicable independent security findings through a
supported route; do not issue another identical request against the obsolete
head or treat this source inventory as clearance. This record adds no human
approver. The separate #202 special submitted-approval exception was already
retired by the [recorded owner decision][approval-decision].

All model acquisition, inference, admission, promotion, write and merge
authority remains false in the observation. The active registry, profile
schema, operational workflows and held legacy benchmark are unchanged.
The next useful acquisition candidate remains Docling 500M after its runtime
is frozen, because its existing seven-file inventory has the smallest
document-parsing payload of these two Docling options. That ordering is a
resource-based preparation choice, not a measured quality ranking.

## Primary sources

[docling-tree]: https://huggingface.co/ibm-granite/granite-docling-v2-2b/tree/1a542535d21bf6cc423f9b0fa96e94641b65217a
[docling-card]: https://huggingface.co/ibm-granite/granite-docling-v2-2b/blob/1a542535d21bf6cc423f9b0fa96e94641b65217a/README.md
[docling-config]: https://huggingface.co/ibm-granite/granite-docling-v2-2b/blob/1a542535d21bf6cc423f9b0fa96e94641b65217a/config.json
[docling-processor]: https://huggingface.co/ibm-granite/granite-docling-v2-2b/blob/1a542535d21bf6cc423f9b0fa96e94641b65217a/processor_config.json
[vision-card]: https://huggingface.co/ibm-granite/granite-vision-5.0-4b/blob/3f336654d2c97e104c69039dbaa86aad50754069/README.md
[vision-config]: https://huggingface.co/ibm-granite/granite-vision-5.0-4b/blob/3f336654d2c97e104c69039dbaa86aad50754069/config.json
[vision-processor]: https://huggingface.co/ibm-granite/granite-vision-5.0-4b/blob/3f336654d2c97e104c69039dbaa86aad50754069/processor_config.json
[vision-index]: https://huggingface.co/ibm-granite/granite-vision-5.0-4b/blob/3f336654d2c97e104c69039dbaa86aad50754069/model.safetensors.index.json
[vision-template]: https://huggingface.co/ibm-granite/granite-vision-5.0-4b/blob/3f336654d2c97e104c69039dbaa86aad50754069/chat_template.jinja
[vision-sig]: https://huggingface.co/ibm-granite/granite-vision-5.0-4b/blob/3f336654d2c97e104c69039dbaa86aad50754069/model.sig
[embedding-card]: https://huggingface.co/ibm-granite/granite-embedding-748m-vision-r2/blob/7998c8b63ecc66aa266005eff1bba8b920c1b2d5/README.md
[embedding-modules]: https://huggingface.co/ibm-granite/granite-embedding-748m-vision-r2/blob/7998c8b63ecc66aa266005eff1bba8b920c1b2d5/modules.json
[embedding-config-code]: https://huggingface.co/ibm-granite/granite-embedding-748m-vision-r2/blob/7998c8b63ecc66aa266005eff1bba8b920c1b2d5/configuration_modernvbert_granite_naflex_qformer.py
[embedding-model-code]: https://huggingface.co/ibm-granite/granite-embedding-748m-vision-r2/blob/7998c8b63ecc66aa266005eff1bba8b920c1b2d5/modeling_modernvbert_granite_naflex_qformer.py
[embedding-processor-code]: https://huggingface.co/ibm-granite/granite-embedding-748m-vision-r2/blob/7998c8b63ecc66aa266005eff1bba8b920c1b2d5/processing_modernvbert_granite_naflex_qformer.py
[embedding-helper]: https://huggingface.co/ibm-granite/granite-embedding-748m-vision-r2/blob/7998c8b63ecc66aa266005eff1bba8b920c1b2d5/joint_encoder.py
[security-record]: https://github.com/edithatogo/repository-standards/pull/196#issuecomment-7187026090
[security-service]: https://github.com/edithatogo/repository-standards/pull/196#issuecomment-7255602526
[approval-decision]: https://github.com/edithatogo/repository-standards/pull/202#issuecomment-7255064839
