# Fixed MiniLM loading and native resource qualification

This increment closes the implementation gap between verified model bytes and
a runtime that has only imported its libraries. It extends the existing
[NLI wheel workflow](../../../.github/workflows/nli-wheel-lock-canary.yml)
to construct the fixed ONNX session and tokenizer in a separate isolated
container, inspect their interface, measure loading resources and remove the
container and snapshot. It introduces no inference or model admission.

## Received prerequisites

[PR #266](https://github.com/edithatogo/repository-standards/pull/266) received
at `c1dbed53db94e0aaa8df1cdce7de886aa878b79c`. Its
[receiving-main run](https://github.com/edithatogo/repository-standards/actions/runs/46778353940)
successfully acquired the three MiniLM files, produced
[attestation 74935268](https://github.com/edithatogo/repository-standards/attestations/74935268)
and authenticated receipt artifact `15554349095`. Its ZIP SHA-256 was
`bee9d72dd7ecd705c120e9502b3312c0f805bd043c920967ddea971efd1e073e`.
That establishes asset acceptance, not a previous model-load result.

The accepted [wheel/import](nli-runtime-import-canary.md) and
[native isolation](native-runtime-isolation-canary.md) implementations supply
the runtime and containment design. The new execution repeats relevant checks
against its actual candidate; historical success does not qualify changed
executable bytes. The [source review](nli-model-source-review.md) records
publisher/base-model declarations and mixed training provenance for this
bounded diagnostic while retaining their stated limitations.

## Fixed experiment

| Input or control | Contract |
| --- | --- |
| Model | `cross-encoder/nli-MiniLM2-L6-H768` at `c847a3c0e1cad93a5343183ef183f3044e3fc7c2` |
| Assets | Canonical `config.json`, `tokenizer.json`, `model_quint8_avx2.onnx`; exactly 86,382,956 bytes; all hashes reverified before loading |
| Runtime | Existing Linux/amd64 Python 3.12.16 image and 24 hash-locked binary wheels; ONNX Runtime 1.23.2 and tokenizers 0.22.1 |
| Image | Manifest `1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d`; configuration `f4a31709c79ea38eafccf1234211e87d36625b5f9752d3df28319b43b48c0f23` |
| Lock | SHA-256 `9bc0a016dacca3f375e4d0d75098213b85a1b4c69e953e50f2bb2f2eae6277eb` |
| Native limits | One CPU, 1 GiB memory, no additional swap, 64 PIDs, 128 MiB noexec/nosuid/nodev scratch |
| Isolation | UID/GID 65534; no capabilities; no-new-privileges; seccomp; network disabled; read-only root, packages, assets and three mounted scripts |
| Loading | CPU provider only; sequential execution; one intra/inter-op thread; graph optimizations disabled; no custom operations or optimized-model output |
| Interface | Int64 `input_ids`/`attention_mask`, optionally `token_type_ids`; one rank-two float `logits` output with three classes |
| Termination | In-flight stdout cap of 32 KiB, 90-second attached-process deadline, bounded ID-based removal; outer 420-second GNU timeout with forced kill and workflow cleanup |

Graph optimizations are disabled because ONNX Runtime normally performs
transformations such as constant folding during initialization; see the
[publisher's documentation](https://onnxruntime.ai/docs/performance/model-optimizations/graph-optimizations.html).
The probe constructs objects but calls neither `session.run` nor tokenizer
encoding. The frozen preservation cohort is not an input. This provides no
accuracy, calibration, inference-throughput or merge-safety measurement.

## Ownership and cleanup

The acquisition helper exposes its verified ephemeral snapshot to a fixed
trusted in-process consumer. Its CLI gains no arbitrary callback, shell command,
model selector or retention mode. The host parent stays mode 0700. Files become
readable through the container's read-only bind while that inaccessible parent
prevents a shared host cache. The controller restores owner permissions and
returns only after removing the identified container. Acquisition then verifies
the bytes again and performs descriptor-scoped snapshot removal.

A job-specific name and random ownership label identify the container. Before
starting it, the controller independently inspects the actual image, mounts,
native controls, command and environment. A lost creation response recovers an
ID by the reserved name and verifies its ownership before removal. A syntactically
valid foreign ID is never sufficient authority to remove a container. Cleanup
failure overrides nominal success; the workflow also has a bounded cleanup trap
for forced host termination. Failure receipts conservatively disclose uncertain
model retention.

The installed tree and source hashes are compared before and after loading.
Asset mutation, package mutation or an unobserved native control holds
qualification. Package-controlled Python/native output is suppressed. Public
artifacts contain only bounded receipts. Only a separate main-only signer obtains
OIDC and attestation-write access; it has no checkout or model execution step.

## Receipt semantics

The receipt separates `model_loaded`, `tokenizer_loaded` and
`load_only_qualified` from `inference_executed`. It records monotonic duration
for session/tokenizer construction, process peak RSS in KiB, container peak and
current memory in bytes, actual cgroup limits and OOM counters. Process peak RSS
includes earlier imports and verification; cgroup memory includes charged cache
pages. Neither is inference working memory or a guarantee for another workload.

The receipt binds source revision/files, image, runtime lock, asset manifest,
asset receipt, installed-tree inventory and native load report. A separate
main-only consumer authenticates the original ZIP before parsing, verifies its
exact workflow/run/attempt/artifact, validates claims, and refreshes provider
observations afterward. Authentication is shared with the asset consumer through
two explicitly enumerated policies; payloads cannot select another producer.

All download, inference, admission, promotion, write and merge authority stays
false. Broad licence approval and production-runtime qualification remain false.
A successful authenticated load receipt supplies technical evidence for later
admission; it cannot authorize itself or promote a model.

## Qualification and remaining acceptance

Negative controls cover pre-load asset rejection, actual mount/process/resource
observations, changed commands/environment, lost creation responses, foreign IDs,
timeouts, unchanged package trees, forged receipts, malformed archives, signature
ordering and signer credential separation. The complete Python 3.15.2 policy
suite and exact-head hosted gates remain mandatory.

The implementation PR records tested commit/tree, failures and capability skips,
independent review identities, actual hosted load/resource measurements and
receiving-main authentication. Unit tests or queued workflows cannot establish
native acceptance. No Docker provider is assumed in the local editing workspace.

The legacy benchmark keeps its literal `if: false`. Its distinct historical
security-service receipt, full inference/rights admission and independently
adjudicated sequestered evaluation remain separate requirements. This increment's
source review and native loading cannot substitute for that service clearance.
No new human approver, inference API, training, paid compute, consumer rollout or
workstation-wide installation is introduced.

## 17 December 2026 — public image acquisition

Both attempts at [the receiving run](https://github.com/edithatogo/repository-standards/actions/runs/49895769392)
stopped at the public Python image pull. Docker Hub returned an authentication
error before the wheel download. A missing receipt is a consequence of that
failure.

Use the same fresh Docker configuration as the existing external check
workflow. The pull receives a private, newly created home and configuration
directory, the executable search path and the C locale. The image digest,
Linux AMD64 identity check, wheel hashes, offline steps and separate attestation
job stay in force. The host jobs use CPython 3.15.3. The locked model container
still requires 3.12.16. This change does not qualify a new model runtime.

The local test substitutes a failing Docker command. It verifies the exact
public pull, exclusion of inherited configuration and immediate failure
propagation. Native acquisition, isolated loading and attestation require
fresh hosted evidence for this workflow revision.
