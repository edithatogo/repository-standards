# Exact MiniLM asset acquisition and signed receipt

Refs #192 and #196. This increment extends the existing NLI asset preflight
after the central batch runner in #265. Its scope is actual public model-byte
acquisition, closed-snapshot verification, disposal and authenticated evidence.
The benchmark's literal inference hold and all model-admission gates remain.

## Existing received evidence

The [wheel/install/import run 46426817334](https://github.com/edithatogo/repository-standards/actions/runs/46426817334/job/141875792496)
at `e3ff1926406d798fab044017b216db9d362f7d89`, attempt 1, already acquired
the frozen 24-wheel closure, resolved and installed it offline, and imported
NumPy 2.5.5, ONNX Runtime 1.23.2 and tokenizers 0.22.1 in a separate non-root,
read-only, network-disabled container. The retained ZIP, artifact 15381841839,
was independently downloaded on 2 December and its 4,371 bytes matched:

```text
85f7655528406b1860ba3fa91330cbd26f7d8d236cbb46a28531a73e583c3794
```

Its actual import receipt reports all 24 distributions, all nine isolation,
origin, ABI and provider checks true, and an unchanged installed tree of 3,728
files / 166,923,081 bytes. It still reports `model_executed: false` and
`production_runtime_qualified: false`. The lock remains
`9bc0a016dacca3f375e4d0d75098213b85a1b4c69e953e50f2bb2f2eae6277eb`.
The relevant runtime scripts, workflows and manifests are byte-identical
between that executed revision and the starting main `4a3e1d4b606ae00767a02b839d7e588d29982927`.
This supports reuse of those observations without claiming a new execution.

The [metadata run 46426817410](https://github.com/edithatogo/repository-standards/actions/runs/46426817410)
at the same revision passed both exact NLI identities and actual README/config
checks. Artifact 15380653499 was independently downloaded: 773 bytes, ZIP SHA-256
`ef52cfcf1b9804672d585c00cfeff19e0b0f30f21e8e1c5a742bd3a5b74cd956`.
Both candidates explicitly reported no downloaded tokenizer or weights.

## Fixed acquisition scope

The new [snapshot helper](../../../scripts/nli_asset_snapshot.py) selects only
`cross-encoder/nli-MiniLM2-L6-H768` at
`c847a3c0e1cad93a5343183ef183f3044e3fc7c2`. It uses the existing
[checksum manifest](../../../tooling/integration-model.sha256), whose SHA-256 is
`03132c488e980e4720f9ac8e1c59479c991c9ce4a6161bbae3417430bebe74f4`.

| Immutable Hub path | Snapshot filename | Exact bytes |
| --- | --- | ---: |
| `config.json` | `config.json` | 993 |
| `tokenizer.json` | `tokenizer.json` | 3,558,900 |
| `onnx/model_quint8_avx2.onnx` | `model_quint8_avx2.onnx` | 82,823,063 |
| **Total** | **Three files** | **86,382,956** |

The Hugging Face connector independently reread the pinned config and README
and enumerated these exact sizes on 2 December. Their original CRLF bytes
matched the existing SHA-256 values. The current unpinned Hub branch has
different config and tokenizer sizes; it cannot substitute for this snapshot.

Run exact metadata/access/small-file preflight first. Acquire anonymous HTTPS
bytes only from fixed immutable URLs, following a finite allowlist of HTTPS
asset redirects. Disable ambient proxies, authentication and cookies; never
retain signed redirect URLs or provider error text. Use finite network and
overall execution budgets, stream bounded chunks, enforce exact byte counts
and hashes, and invoke the existing no-follow closed-snapshot verifier. The
new temporary directory and files are private; release the snapshot before
reporting success. No weights enter the source tree, a reusable cache or a
workflow artifact. This acquires data without creating a model session,
loading a tokenizer or executing remote model code.

The receipt binds source revision, relevant source-file hashes, checksum
manifest, model revision, original paths, local filenames, measured sizes,
digests and metadata receipt. The producer alone does not authenticate those
claims. It declares the snapshot released, the model unretained, and execution,
rights, runtime, admission, promotion, write and merge authority false.

## Receiving workflow and authentication

The existing [NLI workflow](../../../.github/workflows/nli-asset-preflight.yml)
now tests and acquires on same-repository pull requests and on main. There is
no fork-target event, enabling dispatch input, new schedule or inference job.
Source and verifier changes trigger fresh qualification. Acquisition has only
read permission and a scrubbed process environment. Its artifact contains only
the two small metadata/snapshot JSON receipts, including failure evidence.

After successful acquisition on main, a separate signer job uses the existing
pinned provenance action. It receives only the artifact digest and has no
checkout or shell step. Only this job has OIDC and attestation-write permission.
The subsequent read-only verifier independently obtains GitHub workflow, run,
attempt, job and artifact metadata; downloads the bounded exact ZIP; and calls
the existing native GitHub attestation verifier with repository, source,
workflow, branch, issuer, runner and run-attempt constraints. It authenticates
the archive before interpreting the two strictly bounded JSON members, then
checks their claims against the current source and canonical model pins.

Verification runs within the same workflow, so the whole run may still be in
progress. Both acquisition and signer jobs must already have completed
successfully. A successful signature proves the selected producer supplied
the exact archive; it does not prove model fitness, rights or safe inference.
The separate verification receipt remains read-only and cannot admit a model.

## Granite and other candidates

Pinned Hugging Face inventories for all four Granite candidates were checked
again. Docling 500M/2B have tokenizer, tokenizer configuration, processor,
generation configuration and chat-template files in addition to weights.
Vision 4B also has a two-shard weight index. Embedding Vision R2 has its Dense
projection, module configurations and six local Python files; its published
module chain starts with `query_preprocessing.GraniteVisionTransformer`.
Its configuration identifies `MultiVectorEncoder` and MaxSim. These are
observed inventory/interface facts, not an executed or reviewed code closure.

Their existing [role assignments and immutable pins](../../../docs/merge-conflict-models.md)
remain correct. They are optional document/visual context providers, with
Docling 500M first, 2B as measured escalation, Vision for structured extraction
and the embedding model for retrieval. This increment does not download those
larger weights or introduce another runtime. Their complete assets, custom
code where applicable, processor/renderer settings, resource use and independent
task evidence remain their own qualification work.

## Acceptance and remaining gates

Require focused negative controls, the canonical Python 3.15.2 suite, exact-head
independent review and native hosted PR acquisition before integration. On
receiving main, require actual acquisition, signer and native verification
receipts; inspect their exact ZIP digests, source identities and false authority
claims. Local synthetic transport/attestation fixtures do not establish those
provider observations. Record observed acceptance and run URLs in the receiving
pull request rather than claiming queued or unexecuted checks as successful.

Actual ONNX/tokenizer loading, combined model/runtime resource measurement,
security and rights acceptance, and independent preservation-cohort evaluation
remain before inference or admission. F03 remote apply, scoped App credentials,
F01 live acceptance and explicit consumer enrollment remain distinct gates.
The central installation remains one copy used with explicit target manifests;
neither a signed asset receipt nor shared tooling enrolls every local repository.
