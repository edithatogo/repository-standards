# F06 — native synthetic CPU-container isolation canary

Independent native evidence increment for #192 and the held #202 synthetic runtime
contract. Does not modify #196, #202, model-role registry, catalogue or benchmark
lanes. No inference, model-weight acquisition, live repair, private repository data,
production approval or privileged writer. Only fixed trusted synthetic code runs
inside a pinned official Linux/amd64 Python image on an ephemeral GitHub-hosted
runner. No self-hosted runner or additional secrets.

Official image metadata: [Python 3.12 slim Bookworm amd64](https://github.com/docker-library/repo-info/blob/master/repos/python/remote/3.12-slim-bookworm.md).
Pin the platform manifest and independently check the documented config image ID
and platform after pull. This qualifies the selected image identity, not all
supply-chain provenance, vulnerability or production dependency gates.

The native probe observes UID/GID, dropped capabilities, no-new-privileges and
seccomp, read-only root/input, writable noexec/nosuid/nodev scratch, loopback-only
network and absent route to TEST-NET, absence of credential-like environment
names and an unmounted synthetic host sentinel, cgroup-v2 memory/swap/CPU/PID
limits. It exercises a synthetic two-wheel hash-locked pip dry-run in the same
container: complete closure, missing transitive hash, substituted hash. It then
launches a separate bounded child/sleep control, requires a real timeout with a
READY marker and running container, force-removes only the created container ID
and independently checks absence. An unavailable probe or any false control
fails closed. Timeout/cancellation of container creation itself can leave state
until ephemeral runner teardown; do not treat this as a general production
execution or host process supervisor. No untrusted workloads are executed.
Trusted fixed subprocess outputs are checked for a size budget after collection;
production model-output streaming bounds, dependency/image attestations and
resource exhaustion/cancellation under arbitrary code remain separate gates.

Local Python 3.13.5: missing-module RED, seven passing focused tests, then missing
image verification API RED and nine passing focused tests, compile checks pass.
Source/test blobs `0a8240e441520a8e65851973ef6f1daba7bf20bd` and
`a6e464c33ad1411d39354941e9a2f53824022f0f`. Docker unavailable locally; only
hosted native run and artifact establish these controls. Full hosted suite,
exact-head independent review and receiving verification required. Retain
#196 separate security review, #202 independently submitted exact-head approval,
real model wheel/weight closure and risk gates. This does not replace the held
runtime contract or authorize its integration.

## Related operator and candidate gates

The corrected catalogue #214 main run
[46243080648](https://github.com/edithatogo/repository-standards/actions/runs/46243080648)
observed 33/33 queries across 11 roles. Independently downloaded artifact
15303131136 (17870 bytes) matches SHA-256
e32203bf46ef30819b61205bf6bc82f482cff32105ae5fbfc501bf5b88ca1289;
global completeness and inference/promotion flags false. The historical cause
of individual failures was not directly logged; subsequent queries reproduced
legacy creation-date floor inversions, addressed by #214.

Hugging Face candidate preflight (29 November 2026, metadata only):
[MiniLM NLI](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768)
82.1M parameters, AVX2 int8 ONNX 82,823,063 bytes; 
[DeBERTa-v3-xsmall NLI](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall)
70.8M parameters, AVX2 int8 ONNX 87,377,068 bytes;
[DeBERTa-v3-small NLI](https://huggingface.co/cross-encoder/nli-deberta-v3-small)
141.9M parameters, AVX2 int8 ONNX 172,503,005 bytes. All declare Apache-2.0.
Xsmall is the first candidate within the historical 100MB per-file budget.
Small needs an explicitly approved larger envelope; ModernBERT-base-nli
declares Apache-2.0 but current model listing contains safetensors, not a
native ONNX artifact. No exact-revision hashes, conversion, rights clearance
or comparative model execution claimed from current file lists.
[Liquid LFM3-1.7B](https://huggingface.co/LiquidAI/LFM3-1.7B) is a newer
routing/structured-language candidate with a custom license and custom-code
tag; its card cautions against agentic coding and complex reasoning. Keep
license and safe native runtime admission held; compare actual task outcomes.

An empty private off-host backup bucket was provisioned in the owner's personal
Hugging Face account; no estate data transferred. Bucket storage is mutable
and non-versioned. It is not the live Linux SQLite filesystem, immutable
retention, qualified encryption, access/recovery or production persistence.
Use a separately approved dedicated credential and immutable/content-addressed
encrypted backup objects with independently retained digests and tested restore.
Do not put private evidence or backup credentials in the public repo or logs.
F01 still needs ESTATE_AUDIT_TOKEN provisioned through secure Actions settings.
