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
