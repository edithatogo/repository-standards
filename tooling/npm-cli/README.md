# Locked npm CLI security distribution

This directory supplies npm 12.2.3 with its original runtime source and an explicit, frozen dependency graph. The upstream npm archive bundles vulnerable tar, glob and minimatch versions, which consumer overrides cannot replace. The local npm archive removes that bundle and pins its 68 direct dependencies. All 416 nonmanifest npm source files retain their upstream hashes.

The lock retains the original indirect versions except the reviewed replacements: glob 14.0.9, minimatch 11.0.25, path-scurry 3.0.3, minimatch's nonrecursive matching helper 1.1.14, brace-expansion 5.1.6, and the tar distribution below. Native npm generated this lock. The separate build-tools graph contains compiler/bundler tools, required types and runtime compile inputs; it is independently audited. The root manifest also binds the project-initialization adapter described below.

## Runtime dependency maintenance — 30 December 2026

The minimatch 11.0.25 runtime update originated in
[Renovate PR #802](https://github.com/edithatogo/repository-standards/pull/802),
verified at commit `002b7fae814cf364ff87847c834e02e8288f4d74`.
The initial [runtime verification receipt](runtime-minimatch-verification-20261230.json)
records a frozen installation on Node 26.15.0, 16 passing ordinary npm checks,
both 18-case ordinary stream matrices, and zero findings in the native runtime
audit. It preserves the original archive identities and the build-tools audit
failure observed before the reconstruction below.

The original-tar-identity monitor still fails on 11 unreviewed records. The
monitor and both native audits remain required. Published latest npm 12.2.3
and pacote 22.0.2 still declare tar 7 ranges; the existing tar 8 compatibility
hold remains in force. Hosted Starter verification remains outstanding.

## Build-tools reconstruction — 30 December 2026

The build-tools lock adopts the exact minimatch 11.0.31 graph from
[PR #810](https://github.com/edithatogo/repository-standards/pull/810) at
`2f3c4a6f01c5415ee8173df57f0680f3cbd45772`. The existing reconstruction recipe
compiled the unchanged source and patches with that frozen graph. All 246
compiled archive members retain identical bytes and metadata. The only changed
archive member is the embedded provenance record.

The regenerated archive has the distinct `buildtools-20261230.tgz` suffix.
The preceding archive, provenance and qualification receipts are retained.
Current provenance records the new compilation lock and explicitly preserves
the earlier qualification object as historical evidence. The wrapper declares
the current tar archive as a root file dependency and uses the supported `$tar`
override reference for native lock regeneration.

The [reconstruction result](vendor/reconstruction-build-tools-20261230-result.json)
records exact reproduction of the adopted archive and the unchanged npm archive.
The [ordinary verification receipt](build-tools-minimatch-verification-20261230.json)
records a fresh frozen installation, zero findings in both native audits,
16 ordinary npm checks, and both 18-case stream matrices. The original tar
monitor still refuses the same 11 unreviewed records; this maintenance adds no
advisory admissions or new security-regression qualification claims.

## CI command scope

This distribution runs against existing manifests. It is used only for
automation and the generated Node and documentation projects. Its local
`init-package-json` override resolves to the private, dependency-free
[`ci-init`](ci-init/index.js) package. Bare `npm init` and `npm init -y`
stop with `EINITDISABLED` before writing a manifest. Use the starter generator
for scaffolding. This restriction is confined to this copy of npm and leaves
the system installation unchanged.

This removes the interactive initialization dependency and its transitive
`promzard` dependency from the installed graph while an upstream fix for
[issue #663](https://github.com/edithatogo/repository-standards/issues/663)
is unavailable. Neither upstream archive changes. The generator verifies the
adapter files against the same evidence manifest as the lock. The CLI tests
check that initialization fails explicitly, writes no file and cannot resolve
`promzard`. Both dependency audits and the tar advisory monitor remain in force.

To retire the restriction, review a fixed upstream dependency graph, remove
the override and adapter together, regenerate the lock and evidence hashes,
and repeat frozen installs and both starter verification runs.

## Private tar backport

`@repository-standards/tar7-backport@7.5.24-debian.2.1` is an explicitly private downstream package. Its upstream identity remains `tar@7.5.24` in its metadata and advisory monitor. It is built from verified Debian sources, five exact Debian security patches, and one small separately recorded stream-state correction. That correction preserves downstream backpressure after end-of-input, waits before final decompressor flush, and permits non-flowing readers whose output buffer is empty to receive more data.

The source archives and Debian signing identity are recorded in `vendor/debian-source-provenance.json`. Original licence files remain in both archives. Exact package manifests, patch files, source hashes, advisory mappings and validation evidence are committed alongside the archives. `vendor/advisory-coverage.json` accounts for all 23 original tar advisories: GHSA-ph3c-p786-j4rp is fixed in the upstream7.5.24 base; the other 22 require the recorded backports.

Public identifiers in provenance use explicit types: the npm source-file checksum map and Debian key-response checksum use `sha256:<hex>`, while Debian signing and primary fingerprints use `openpgp-v4-fingerprint:<hex>`. The prefixes describe the existing values; decoding removes only the stated prefix. The Debian `key_sha256` covers the complete response retrieved from `key_source_url`, including its HTML wrapper and armored public key block. Reconstruction requires the typed source hashes exactly and does not accept untyped or different-algorithm values.

The original tar 7.5.24 name/version still matches those 22 upstream advisories. Native audit alone therefore cannot establish the security of this private distribution. The separate monitor always queries the original tar identity, checks each complete advisory record against reviewed evidence, verifies installed bytes against the archive, and fails on new/changed advisories, missing evidence, modified bytes, unexpected files or network failure. Renaming is not treated as a security fix.

## Qualification and routine checks

Use Node 26.15.0. From the repository root:

```sh
npm ci --ignore-scripts --prefix tooling/npm-cli
node tooling/npm-cli/node_modules/npm/bin/npm-cli.js audit --prefix tooling/npm-cli
python3 tooling/npm-cli/audit_upstream_backport.py tooling/npm-cli/backport-manifest.json --installed tooling/npm-cli/node_modules/tar
python3 -m unittest discover -s tooling/npm-cli -p test_backport_monitor.py -v
node tooling/npm-cli/ordinary_stream_matrix.mjs tooling/npm-cli/node_modules/tar
python3 tooling/npm-cli/verify_npm_cli.py --npm tooling/npm-cli/node_modules/npm/bin/npm-cli.js --label qualification
```

The native tar suite passed 21,271 assertions across 36 files on Node 26.15.0/Linux x64 before the provenance representation update. That update changes only the embedded provenance JSON; the compiled files, source hashes and patches exercised by those suites are unchanged. The 85 published upstream security regression cases also passed before the metadata update, with byte-identical test sources mapped to the built package. The bounded ordinary stream matrix checks 18 cases across gzip, Brotli and zstd, three input-ending patterns, and flowing/readable consumers. Ordinary npm checks cover install, offline ci, pack, diff, workspaces, cache, executable linking and integrity rejection. They do not publish packages. Other operating systems are not claimed as independently qualified by this evidence.

`vendor/metadata-representation-qualification.json` records exact decoded provenance equality, the single changed archive member, fresh frozen installation, both ordinary stream matrices, all 13 ordinary npm checks, the original-identity monitor, native audit and deterministic reconstruction of the metadata-updated distribution.

The current integrity check requires exit status 1 with `EINTEGRITY`, unchanged
project manifest/lock inputs, and no successful installation lock in
`node_modules/.package-lock.json`. It records any residual package manifest in
the JSON receipt. Streaming extraction can write files before the final digest
is checked, and failed-install rollback is not an atomicity guarantee. A failed
installation is rejected regardless of whether residual files remain; this
fixture never executes or reuses them. The earlier 13-check receipt above is
historical and retains the observations made at that time.

## Reconstruction and updates

After installing the locked CLI, run `python3 tooling/npm-cli/rebuild_distributions.py` with Node 26.15.0 on PATH. It downloads checksum-pinned upstream sources, applies the recorded patches without fuzz, installs the frozen compiler dependencies from the conventional build-tools/package.json and package-lock.json graph with lifecycle scripts disabled, explicitly runs the inspected build tools, repacks both distributions and requires exact archive SHA256 matches. It does not overwrite committed artifacts.

`upstream-release.json` is the desired upstream npm version input for dependency automation. An update to that input must be accompanied by rebuilt, qualified archives, native lock regeneration, fresh advisory coverage, and refreshed evidence hashes. A version-only update fails verification. Once an upstream npm release supplies an entirely fixed compatible graph, replace this downstream distribution through the same qualification process and remove obsolete backports and monitoring together. Never dismiss new advisory records merely to make the gate pass.
