# CI diagnosis: ModernBERT source and redistribution review

19 December 2026 · [#192](https://github.com/edithatogo/repository-standards/issues/192) · **Hold. Saved responses only.**

The public records identify one checkpoint and a possible Python dependency
set. They do **not** establish the exact training parent, tokenizer derivation,
permission for the intended distribution, or a qualified worker. This is a
source review, not a legal determination, model admission or installation lock.
The [F06 plan](plan.md) controls execution. No model weights, tokenizer
vocabulary, training rows or candidate wheels were fetched in this review.

## Which files can we identify?

[Hosted check][job] on [central source][source], attempt 1, used the
[pinned metadata probe][probe]. The [fine-tune inventory][tree] has seven
files including the card and Git attributes, no separate LICENSE or NOTICE.
These are the five runtime entries. Sizes and Git object names are from the
publisher; the weight Git object describes a pointer, **not** the payload.

- `model.safetensors` (598,442,860 bytes): LFS SHA-256
  `86c32c52ce38b8f26e028ca959b06daee3a5f3f6947c63258bc8695dde88a465`.
- `config.json` (5,541 bytes): verified SHA-256
  `f0d479a376b7deb30d5a00c14114f40b937097d0791ec20ca95e57347ae76391`.
- `tokenizer.json` (3,583,499 bytes): listed Git blob
  `8ea39e71cc1824df51b469faf38605f7810731e9`.
- `tokenizer_config.json` (20,867 bytes): verified SHA-256
  `9654072f7c873161814043cf08cb5ed72f71d0b935abcd4e267935cb34352c21`.
- `special_tokens_map.json` (694 bytes): listed Git blob
  `6bf65ea14185a88eef7e24b41c86a953a58dcbad`.

The [fine-tune card][card] names `answerdotai/ModernBERT-base`, not a
revision. Its three tokenizer-related blobs match the [first tokenizer
upload][upload]. Of 28 commits returned for the [base history][base-history],
23 were dated at or before that upload (2024-12-20 10:11:34 UTC). Neither
of the two observed vocabulary-file variants nor either tokenizer-config
variant matched the fine-tune. The special-token map **did** match one
variant. Against [5756c58a][near], the only differing decoded tokenizer
configuration key was `extra_special_tokens`; the added-token settings
matched. Byte differences can reflect serialization. Neither tokenization
equivalence nor the training parent follows from this comparison.

The [ModernBERT authors][modern] describe a modified OLMo tokenizer;
the [OLMo authors][olmo] describe a modified GPT-NeoX-20B tokenizer.
[AI2's PII-token variant][pii] and [GPT-NeoX-20B][neox] declare Apache-2.0.
These corroborate a family history, **not** a verified chain of exact inputs.
Request upstream revisions, vocabulary and configuration transformations,
and applicable notices from the publisher rather than substituting a base file.

## What terms need review?

- The [fine-tune][card] declares Apache-2.0 and the [base card][base]
  explicitly includes model weights. The [Hub terms][hub] preserve license
  notices. Public access alone does not clear third-party rights. For covered
  redistribution, [Apache-2.0 §4][apache] requires a license copy, prominent
  change notices on modified files, retention of pertinent source notices
  and reproduction of applicable NOTICE attributions. Inventory upstream and
  packaged notices separately.
- The [configuration][config] lists 133 tasks, not their versions or terms.
  The card explicitly names ANLI; the [publisher][anli] identifies
  [CC BY-NC 4.0][nc]. The contemporaneous [label-NLI card][label] says
  `other`. [SNLI and MultiNLI also have distinct source terms][prior].
  Do not apply one license to all datasets, assume a free runner makes an
  activity noncommercial, or infer that dataset terms necessarily attach to
  learned weights. Obtain the actual training manifest and an independent
  assessment covering this intended use and public image distribution.

## CPU dependency observations

The [first check][failed] stopped on two edges to PyYAML and rejected a
related repository inventory over its size bound. The [second check][job]
used the revision's file inventory for the 102-entry GPT-NeoX repository
and an explicit, separately pinned PyYAML wheel. No existing lock changed.

For CPython 3.15.3 on GitHub's x86-64 Ubuntu 24.04 runner, the
[metadata inventory](modernbert-ci-source-20261219.json) records 38
distributions reachable from CPU Torch 2.15.0+cpu, Transformers 5.22.2,
Safetensors 0.8.0 and Tokenizers 0.23.3. The probe reused [CPU metadata][cpu],
[extra hashes][extra] and [privacy hashes][privacy], **not** those products'
qualifications. PyYAML 6.0.5 uses the same wheel hash in [APM][apm] and
[arXiv][arxiv]. The scanner separately builds PyYAML; its two lock files
alone are not a complete wheel inventory.

The probe selected compatible non-yanked PyPI wheels by allowed SHA-256
and platform tag, checked the separate Torch metadata digest, and followed
active `Requires-Dist` markers and requested extras. No unresolved declared
edges remained. `wheel_sha256` is an expectation; `metadata_sha256` hashes
the actual sidecar. The snapshot hash covers compact sorted JSON mapping
each normalized name to `[bytes, wheel_sha256, metadata_sha256]`. Short
license fields or classifiers are hints only; null means no short hint.
There were 117 License-File headers, **not** 117 reviewed texts.

- [Torch][torch] requires retaining or reproducing the copyright, conditions
  and disclaimer and forbids unapproved endorsement. Its wheel alone declares
  61 license files. [Transformers][tr], [Safetensors][safe] and
  [Tokenizers][tok] publish Apache-2.0 source licenses. Review actual bundled
  components, including native libraries, NumPy's mixed terms and tqdm's
  MPL-2.0 and MIT declarations. Zero headers do not imply no obligations.
- Listed wheel archives (265,916,160 bytes) plus runtime entries
  (602,053,461) total **867,969,621 bytes**. This is **not** an image size,
  a dependency installation, a vulnerability scan or a peak memory test.
  Interpreter, OS, unpacked libraries, optional imports, worker and notices
  remain unverified. No credit against the 1.2 GB or 4 GiB gates.
- The [fine-tune][config] has **2,048 positions** despite the contemporary
  base's 8,192. Count both inputs and special tokens; abstain on overflow.
  Class IDs 0/1/2 mean entailment/neutral/contradiction. Require a separately
  tested CI mapping with abstention, not the old NLI order or a retry decision.

Resume only after independent rights review of the missing evidence and
separate authorization. Require actual file verification and fresh runtime,
resource and containment evidence before any inference. Otherwise retain
the null CI pin and deterministic route. Recheck on drift or by 18 January 2027.

[job]: https://github.com/edithatogo/repository-standards/actions/runs/50455391099/job/155682687325
[failed]: https://github.com/edithatogo/repository-standards/actions/runs/50455246219/job/155682230086
[source]: https://github.com/edithatogo/repository-standards/commit/c1d4fdbcafb611297b5e69aaf16101c7220b3d83
[probe]: https://github.com/edithatogo/repository-standards/blob/5359cae351b334ea95494522fef06b5838bf2919/.github/workflows/verify-pr192.yml
[tree]: https://huggingface.co/tasksource/ModernBERT-base-nli/tree/de4ab7e77845098b7fab7f6ab9d370ddff27b19c
[card]: https://huggingface.co/tasksource/ModernBERT-base-nli/blob/de4ab7e77845098b7fab7f6ab9d370ddff27b19c/README.md
[config]: https://huggingface.co/tasksource/ModernBERT-base-nli/blob/de4ab7e77845098b7fab7f6ab9d370ddff27b19c/config.json
[upload]: https://huggingface.co/tasksource/ModernBERT-base-nli/commit/f5d417a864f3e7b63a3447ae7df0be1f7305a528
[base-history]: https://huggingface.co/api/models/answerdotai/ModernBERT-base/commits/8949b909ec900327062f0ebf497f51aef5e6f0c8
[near]: https://huggingface.co/answerdotai/ModernBERT-base/tree/5756c58a31a2478f9e62146021f48295a92c3da5
[modern]: https://arxiv.org/html/2412.13663v1#S2.SS2.SSS1
[olmo]: https://arxiv.org/html/2402.00838v1
[pii]: https://huggingface.co/allenai/eleuther-ai-gpt-neox-20b-pii-special/blob/0ea6f6a1d16ea914427e69153a10bf15200e1eb4/README.md
[neox]: https://huggingface.co/EleutherAI/gpt-neox-20b/blob/c292233c833e336628618a88a648727eb3dff0a7/README.md
[base]: https://huggingface.co/answerdotai/ModernBERT-base/blob/8949b909ec900327062f0ebf497f51aef5e6f0c8/README.md#license
[hub]: https://huggingface.co/terms-of-service
[apache]: https://www.apache.org/licenses/LICENSE-2.0
[anli]: https://github.com/facebookresearch/anli/blob/b5ce27af54a53bd495af7260fdc485000eed15f8/README.md#license
[nc]: https://github.com/facebookresearch/anli/blob/b5ce27af54a53bd495af7260fdc485000eed15f8/LICENSE
[label]: https://huggingface.co/datasets/tasksource/zero-shot-label-nli/blob/b363c895cd4b15b814b9dbd7e4466cd301c96b2a/README.md
[prior]: nli-model-source-review.md#training-provenance-and-its-limits
[cpu]: ../../../security/offline-ai/provision/sources.json
[extra]: ../../../security/offline-ai/provision/requirements.extra.lock
[privacy]: ../../../privacy/requirements.lock
[apm]: ../../../tooling/agent-skills-apm/requirements.txt
[arxiv]: ../../../publishing/arxiv/requirements-arxiv.txt
[torch]: https://github.com/pytorch/pytorch/blob/v2.15.0/LICENSE
[tr]: https://github.com/huggingface/transformers/blob/v5.22.2/LICENSE
[safe]: https://github.com/huggingface/safetensors/blob/v0.8.0/LICENSE
[tok]: https://github.com/huggingface/tokenizers/blob/v0.23.3/LICENSE
