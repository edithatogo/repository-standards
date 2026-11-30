# Rust tooling lane (#64)

This lane owns the additive Rust advisory-audit reusable workflow, its tests
and this record. The existing Rust CI (formatting, Clippy, cargo-llvm-cov
and Codecov) and separate cargo-deny dependency-policy workflow remain
unchanged. Coverage via llvm-cov is the existing open-source equivalent
to tarpaulin; the new caller must not replace the test or licence check.

The new audit pins the cargo-audit 0.22.0 Linux x86-64 release binary by
its published SHA-256, requires the workspace root and a tracked Cargo.lock,
checks resolution using cargo metadata --locked, records the lock digest,
and runs cargo audit against that lock with normal current RustSec database
retrieval. No advisory-ignore, stale-db fallback or continue-on-error is
provided. Library callers without a lock can explicitly allow a temporary
resolution; its digest and status must not be represented as a reproducible
committed lock. Workspaces outside the checkout are held. No token,
OIDC permission, artifact publication or provider registration is added.

For reproducible build checks select a qualified exact Rust toolchain,
commit the appropriate workspace lock, use cargo build --locked (and
--offline when dependencies have already been independently verified and
cached), record source revision and toolchain, set SOURCE_DATE_EPOCH from
the commit, disable incremental builds and compare relevant outputs from
separate clean target directories. A changed target path, platform or
compiler/linker may change the bytes; classify and explain nondeterminism
rather than claiming reproducibility from a single green build. Library
resolution with an ephemeral lock is a different experiment.

Consumer callers can add the immutable rust-audit.yml workflow alongside
the two existing workflows once qualified. The existing rust starter and
each Rust workspace require actual exact-head cargo-audit, cargo-deny,
coverage and appropriate repeat-build evidence. The new source/contract
tests are not those hosted runs. The original Rust starter has no committed
Cargo.lock, so a deliberate library-resolution decision is needed.
No estate-wide deployment is implied.

Upstream: [cargo-audit release](https://github.com/rustsec/rustsec/releases/tag/cargo-audit/v0.22.0).

## Review correction

The pinned cargo-audit source loads current-project .cargo/audit.toml and
CARGO_HOME/audit.toml, which can filter or suppress advisories. After normal
workspace resolution, copy and compare the actual lock in a newly created
scratch directory with a fresh CARGO_HOME; run the audit there, not in the
caller checkout. Do not inherit caller ignore or database overrides. A benign
mock-executable boundary test checks both config locations and the copied lock;
actual cargo-audit runtime and database retrieval remain separate gates.
