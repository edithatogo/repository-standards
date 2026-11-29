# F03/F05 — Python hash-lock dependency inspection

Refs #192, #24; complements the accepted Cargo adapter #227. Extend the
existing inspection route, not the policy engine, writer, dependency resolver
or Renovate provider. No additional package or scheduled workflow.

Read-only CLI scripts/pip_dependency_update.py compares caller-supplied
before/after lockfile bytes with independently observed Git blob IDs.
Supports a bounded ASCII subset of pip exact pins and SHA-256 alternatives,
including indented hash continuations, LF/CRLF, normalized names and comments.
Refuses includes, indexes, markers, extras, URL requirements, other options,
non-SHA-256 hashes, empty continuations, duplicate package or digest
identities and unsupported encoding. Limits 2 MiB, 2,000 packages and 20,000
hashes per input. The version token grammar is not a complete PEP 440 parser;
versions outside the simple numeric component subset remain explicitly held,
even in an unchanged dependency context. Numeric component differences
are descriptive, not SemVer compatibility. Holds package set changes, major
and zero-major changes, downgrades, other version differences, same-version
hash changes, digest reassignment, and unchanged dependency content.
Reports only counts, fixed reason codes and supplied blob identities. Private
inputs and reports remain private. Never installs, imports, executes or
resolves packages. Source authenticity, full PR applicability, environment
markers, target platform, resolver completeness, advisory/licence and runtime
compatibility verification are separate. All merge/write flags false.

## Observed historical public example

Compared privacy/build-requirements.lock at
a5e25796939e43b81141f5cd0b55400377421a58 (Python 3.15.1 scanner)
and ed8070a3d95364b00d197471378febc46ff1ec87 (3.15.2 scanner).
Both exact 4,143-byte blobs reconstructed from fetched public content and
matched Git blob IDs 6ffca403db1d4e6236773e7053ed6e2d916f2f0d and
f16eb5c6fd196ff1fe65544069a7fe3c9104b996. Actual CLI found five packages
on each side, zero version/package/hash changes and no_dependency_change.
Only the interpreter-target comment differs; this does not qualify runtime
compatibility or the full historical PR. This is a historical no-op
diagnostic, not a live Renovate update or production resolution.

## Qualification

Recovered prepared local draft. On Python 3.13.5 the existing focused suite
reproduced two failing empty-continuation subcases. Corrected the parser;
nine focused methods passed. Added a failing unsupported-version-context
regression, corrected the hold and all ten methods passed. compileall passed.
Exact source and test Git blobs 8d4ec478bb7ac1d6eb087bc790ed5cc5e967a460
and 35954b68b7ec56d65916714f02b18a7015673d80. Full local policy unavailable:
direct GitHub DNS and required Python 3.15.2 unavailable. Require full hosted
policy and independent exact-head review; verify receiving main separately.
Do not activate dependency resolution, installation, model inference,
automatic merging or writer authority from this report. Preserve #196's
distinct security hold, F01 and operator/persistence gates. #224 remains
owned separately.
