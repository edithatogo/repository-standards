# Fixed npm regeneration and isolated frozen verification — 6 December 2026

Refs #192/#24/#323/#19, F03/F04/F05/F07. Base 912bedcc932b78efe8da7872614848580e0bc219.
The local reconciler's original unsafe lockfile path was removed in #323.
This increment qualifies a concrete package-manager workflow rather than
adding a second reconciler, queue, writer or general command executor.

## Scope

One source-owned invented npm dependency changes from version 1.0.0 to 2.0.0.
Construct fixed local tarballs with regular files, bound to the exact flat
Git tree and SHA-256 manifest. Seed a native old package-lock, require stale
npm ci to fail for the expected version mismatch, regenerate independently
twice using fresh workspaces/caches and compare exact lock bytes. Independently
check declared dependency version, resolved local file and SHA-512 integrity.
Refuse missing dependency on offline regeneration. Freeze-install in a
different workspace and cache, require unchanged manifest/lock, check both
installed package identity and actual independent Node assertion; a deliberately
wrong expected version must fail. Root and dependency lifecycle traps must
remain absent. No arbitrary consumer manifests, package scripts, registries,
build commands, project paths, provider tokens or model inputs.

Reuse merge_conflict_external_check and bounded_process. A closed npm profile
selects only the existing digest-pinned Node 24 image and fixed checker.
The default Python image, commands, limits and receipt schema remain unchanged.
The Node profile requires exact source-owned synthetic snapshot and checker
bytes, verifies image digest and actual runtime version, exact read-only
mounts, no privileged mode, no network, nonroot, dropped capabilities,
seccomp, read-only root, bounded memory/swap/CPU/PIDs and outer deadline.
All writable state is temporary; npm gets fresh local cache and empty
distinct config files, offline/ignore-scripts/no-audit/no-fund/no-bin-links,
scrubbed environment and fixed argument lists. The only actual executed
package code is the invented fixture, checked by a source-owned assertion.
The coordinator neither executes arbitrary tests nor stages/commits/pushes
a lockfile. No production sandbox/consumer-suite/lockfile authorization,
authenticated receipt, remote writer or model authority follows.

Use the existing merge-conflict-qualification workflow and a separate
npm artifact (preserve the existing two-file canary artifact contract).
The hosted pinned Node container must actually pass both runtime boundary
controls and the ten task controls. A fresh workspace is independent of
the regeneration's cache/working directory, not a separately trusted
production verifier. General consumer npm/uv/pnpm/Cargo regeneration and
offline dependency closure, scoped isolated dispatch and durable execution
reservation remain separate requirements. #24 and #192 remain open.

## Validation

Local test-first missing module RED then four fixture/outcome tests GREEN,
Python 3.13.5. Exact tested source/test blobs
1fbbfd35c0fec9f7fff62f77adad619bb69b4a7a,
d8eaaf89ccf10047a9acfedfd97b60d2499eb63a,
683e15149cd3cf042e9678056ca599b458ab1d74.
Native local Node 22.16.0/npm 10.9.2 exercise ran all ten task checks
successfully, regenerated SHA-256
c63864f39f84a30a238e5f3bbbf4a37f6f81db29987c08dc5c8cf53c0e2eb2f5.
An initial native config experiment revealed npm rejects using the same
/dev/null path for both config files; fixed separate empty user/global
config files are used. Compileall and Node syntax check passed.
Local Docker unavailable; no local container isolation evidence or
full checkout. Five protocol tests use the actual shared supervisor
with a fake Docker client; hosted suite and native pinned-image canary
required. Native pinned-image/Node 24 result, independent review and
receiving-main evidence remain outstanding.
