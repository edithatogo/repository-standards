# Python quality lane (#63)

This lane owns the additive Python quality reusable workflow, focused tests
and this record. The existing Python CI test and coverage-artifact isolation
contract is unchanged. Its default pytest/coverage command and separate
OIDC upload remain authoritative; the quality caller is complementary.

The new quality job runs checksum-pinned Ruff (0.14.10) and accepts only
none, mypy or pyright as explicit profile choices. Type checkers and their complete dependency closure must be declared in the
caller's tracked, hash-locked `requirements-audit.txt`. A selected checker
requires wheel-only hash verification in a fresh venv, no dynamic dependency
resolution, and a passing pip check. The source checkout is checked directly;
no editable project build is performed. An unsupported selection, missing
lock, unavailable wheel or missing executable fails. The default `none`
selection does not require a lock. The generator
repeat uses a stable seed, commit timestamp, locale and separate output
directories; both runs must produce nonempty regular artifacts with
byte-identical content. This is repeatability within one checkout, not
proof of hermetic independent builds. A repository-specific generator is
trusted caller code and must be read-only outside OUTPUT_DIR.

The distinct public dependency audit job requires a tracked nonempty
requirements-audit.txt from the actual complete installed/locked dependency
graph, exact versions and hashes. It uses a pinned pip-audit action with
strict/no-deps/require-hashes. Audit is an explicit opt-in for public package
names and versions only, and private callers do not transmit them to the
public service. No secret, OIDC or write authority is granted. An absent
lock, skipped private audit or unverified correspondence with actual
installed dependencies is not security acceptance; private consumers need
a separately approved local advisory-database approach. The caller must
review the lock for private or sensitive identifiers before enabling it.

A consumer can add a separate immutable python-quality.yml call after the
source is qualified; preserve its existing test/coverage workflow and check
names. No consumer rollout is asserted. The Python starter and each
consumer need a distinct exact-head receipt with actual Ruff, audit,
coverage, relevant type checking and repeatability evidence. Source
contract tests do not substitute for those hosted consumer results.

Ruff asset: [upstream release](https://github.com/astral-sh/ruff/releases/tag/0.14.10).
Audit action: [pinned implementation](https://github.com/pypa/gh-action-pip-audit/tree/1220774d901786e6f652ae159f7b6bc8fea6d266).

## Review correction

Both quality and audit jobs now use the same caller-selected Python runtime;
this prevents marker-based omissions due to a hard-coded 3.13 audit runtime.
A focused source-contract assertion verifies equality. Actual pip-audit tool
installation under each admitted runtime remains a hosted consumer gate.

## 5 December — Scorecard dependency pinning

Refs #72/#318. Actual receiving SARIF run 47523198312, artifact 15934420126
identified the optional `pip install -e '.[test]'` path. The existing caller
lock is now a local installation input independently of the public audit
flag; enabling a local type check does not enable public advisory queries.
The selected environment becomes available to the subsequent generator
after a successful type check. A caller must supply its complete runtime
and test/type-check closure, including any project-specific stubs. A
generator that needs an installed first-party package must arrange that
through its separately qualified build path, not this optional checker.
This is a deliberate source contract change requiring consumer
qualification before pin rollout; no existing consumer adoption is claimed.
Pip wheel hashes do not qualify additional external tool bootstrapping
(such as a Pyright wrapper's Node/npm setup) or actual caller environment
parity; those remain consumer acceptance gates.
