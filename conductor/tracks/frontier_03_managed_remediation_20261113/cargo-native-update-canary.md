# F03/F05 — native synthetic Cargo update qualification

Refs #192, #24, #227. Next native qualification of the existing read-only
Cargo inspector. No change to production inspector or SBOM parser, no
new package, resolver, writer or schedule. Dedicated path-limited
hosted canary on trusted same-repository PR/main. No private data,
token, or consumer source.

Construct three fixed synthetic vendored fixture-widget versions and a
single consumer test requiring feature checked and an unchanged answer.
Generate deterministic synthetic archive digests and actual per-file
checksums. Use preinstalled Cargo/rustc/rustdoc, record observed versions,
fresh CARGO_HOME and distinct temporary target directories, scrubbed
child environment, explicit directory-source replacement and Cargo
offline mode. Run native generate-lockfile and locked tests for base
and compatible patch; verify exact actual lockfile delta using the
accepted inspector. Require stale-lock refusal before regeneration,
then a second, semantically breaking numeric patch to resolve but fail
the unchanged consumer test. Finally tamper with a vendored file and
require the native checksum diagnostic with a fresh target. Require
specific reason and nonzero exit, not arbitrary failure. Verify locked
commands leave lock bytes unchanged. Trusted synthetic command group
timeout/cleanup; output checked after collection, not streaming bounded
arbitrary execution. No actual registry download, third-party code,
namespace-enforced network isolation, fully pinned compiler provenance
or production compatibility claim; offline Cargo mode is not a
network sandbox. All authority flags remain false.

Local Python 3.13.5: initial missing-module RED, four fixture/validation
methods passed, additional stale-lock diagnostic regression RED and
corrected, all four methods passed; compileall passed. Actual native
probe locally exited 2 with native_toolchain_unavailable. No actual
Cargo execution here. Exact probe and test blobs
d59ea94b884607c7150f12c4f604fafec9a7d3da and
57daba784b2709e4068c05297482fa18d5e70ee6. Existing inspector blob
5d484c378684928b2bd85888ad4444f36397411d and SBOM blob
727f1474178bbd4008933b536809bd8d49efb316 verified locally.
Full hosted suite, actual native artifact, independent exact-head review
and receiving-main verification required. Failure of actual native
controls is a hold, not proof of compatibility. This fixture does not
qualify the real CiteLattice update, registry assets, build scripts,
advisories, licensing, remote writer or automatic merge.
