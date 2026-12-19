# Native CPU decision runtime archive observation — 5 December 2026

Refs [#192](https://github.com/edithatogo/repository-standards/issues/192),
[#304](https://github.com/edithatogo/repository-standards/pull/304),
[#306](https://github.com/edithatogo/repository-standards/pull/306) and
[#307](https://github.com/edithatogo/repository-standards/pull/307).
This lane deliberately does not modify the #305 envelope or #306 byte
verification paths. The earlier [comparison plan](decision-model-comparison-20261205.md)
and #260 containment remain authoritative.

The pinned llama.cpp b11960 upstream [LICENSE](https://github.com/ggml-org/llama.cpp/blob/b11960/LICENSE)
was read directly (Git blob e7dca554bcb802f98408383a864404e3aa4eacca, MIT).
This supports the isolated public release download/inspection increment only;
the complete bundled dependency and attribution inventory has not been
qualified. The distinct Liquid LFM Open License v1.0 conditional rights,
model-weight acquisition, actual load, inference and operational use remain
separate gates.

Reuse the prior reviewed CPU archive SHA-256 in
`tooling/decision-native-assets.sha256` and #304 exact observed size
22,686,210 bytes. One fixed HTTPS GET and at most three redirects to the
explicit GitHub release CDN hosts, no proxy/environment auth or credential
transport. Bound inactivity, wall-clock, compressed size, inflated size
(256 MiB), member count (512) and path length. Retain only a JSON receipt.
Do not extract any member to disk or run any downloaded binary. Check
compressed byte length and SHA-256 before decoding. Inspect tar inventory,
reject traversal, absolute paths, case-insensitive collisions, invalid
ancestor types, special members, hard links, setuid/setgid and escaping,
dangling or cyclic links. Only same-directory symlinks to declared regular
files through an acyclic chain are considered. Stream-hash regular members
in memory and bind canonical inventory identity. Require exactly one
executable llama-server with ELF64 little-endian x86-64 header. This is
static identity, not a loader, dependency or ABI qualification.
The dedicated path-triggered ordinary public CPU canary has no schedule,
secrets, write token, model asset, inference or executable launch. No weight
downloads or paid inference; no new policy, admission or deployment authority.
Independent signed provenance, native isolation, immutable extraction and
runtime dependency closure remain outstanding.

Hosted RED: test-only head
`50326fd8be86c596c7b48bc58f5b4875439b1e3d`,
[policy job 145652381996](https://github.com/edithatogo/repository-standards/actions/runs/47513026109/job/145652381996)
confirmed the missing-module failure. Require fresh full policy and
native archive observation on the corrected head, independent review and
receiving-main evidence. No successful native archive observation is
claimed until the actual verified receipt exists.

Cross-project coordination: handoffs posted to #305, Iatonoesis #5,
standards_check #158, rcagent #207, careops #409, models_lang #13,
map-racma-hhs #94, oncoreg-nlp #3 and central OncoReg enrolment #283.
Only common engineering contracts may be reused; domain-specific rights,
labels, experimental acceptance and deployment remain with each owner.

## Static ELF dependency and ABI inventory — 5 December

Refs #192 and parent #307. Keep the parent's successful
[archive canary 47513357995](https://github.com/edithatogo/repository-standards/actions/runs/47513357995)
as historical exact-head evidence. Artifact 15929414235 independently
checksum-matched
`74bdea2046d0ba23c6e259beef6b3dee5d617d8973a5140baf2778b38a84a905`.
The existing compressed archive SHA-256, size, safe member inventory and
server identity remain required and unchanged.

This stacked increment adds `scripts/decision_runtime_elf.py` and extends
the same archive canary, not a new workflow, scheduler, asset downloader,
extraction step or binary execution. Parse bounded ELF64 little-endian
x86-64 file-backed program headers, dynamic string tables, DT_NEEDED,
DT_SONAME, DT_RPATH/DT_RUNPATH, PT_INTERP and DT_VERNEED/DT_VERNEEDNUM.
Validate virtual-to-file mapping, program header and dynamic budgets,
termination, names and version-chain bounds. Non-approved loader search
paths are held without retaining their raw strings. Parse only regular
ELF files from the already digest-verified archive; never call ldd or
the downloaded interpreter. Existing archive validation applies before
interpreting the complete dependency inventory.

A matching same-directory ELF name/safe symlink is only a bundled
candidate, not loader resolution. Record external library names and
required version labels; no claim of satisfied symbols, transitive host
closure, correct loader path, plugins/dlopen, ISA support, dependency
rights, immutable extracted tree or usable runtime. The eventual pinned
base image must establish the actual loader/library identities, version
definitions, controlled lookup, isolation and resource/cleanup evidence.
All authority flags remain false. No Liquid weight acquisition, inference
or spend. Preserve #260 and use-specific model rights.

Local Python 3.13.5: missing-module RED, then five focused tests passed.
Source Git blob `cac51237bc8333407e35e1f5e9667c94ad23e4d1`,
test blob `215c143803f9133aa0f43075f0ac90e84560aa4a`;
both matched exact remote bytes. Cross-checked DT_NEEDED names for
local true, readelf, libstdc++ and libc against the system readelf
static inspection (not downloaded binaries, no actual version
compatibility assertion). Additional archive integration test requires
fresh hosted execution; full Python 3.15.2 suite, native receipt and
independent review remain pending. No extra full-suite run in the
archive job; path-scoped triggers reuse the existing canary.
