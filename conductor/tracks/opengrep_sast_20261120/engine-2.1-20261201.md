# OpenGrep 2.1 parser qualification — 1 December 2026

Status: draft qualification candidate. Native hosted checks and independent
review must pass before provider or receiving caller admission.

The unchanged Workbench MiniSearch asset contains the conditional expression
`!0===t.fuzzy?.2:t.fuzzy`. OpenGrep 2.0.0 treats its question mark as optional
chaining and rejects valid JavaScript. Upstream [PR #945](https://github.com/opengrep/opengrep/pull/945),
merged as `23d8dfecac7ac9d252f5fd3d1c294c98c5a91274`, fixes this exact parser
case in JavaScript and TypeScript. The maintained [2.1.0 release](https://github.com/opengrep/opengrep/releases/tag/v2.1.0)
includes that fix.

## Immutable candidate and preserved behavior

Base: `cadb01d0743b28f30b3ed19d98e31fd3ffbd217b`.

The new Linux x86 engine is 161,695,104 bytes with SHA-256
`d6a68a84c01a3d8ee933f60847decf1b4d0fd7791a26833b32b95922baf28974`.
The earlier 2.0.0 binary remains the negative parser control, 161,274,624 bytes,
SHA-256 `37e93f4da5fd04a18c5c1febbdd12f7e98dfccd4d0c9cf2593bcb25eeb462da0`.

The version admission lists and the two transformation qualification records
include 2.1.0. Their original and derived hashes, all 393 original rule files,
licences, target extensions, strict receipt checks, notices for older versions,
and existing 1.33.1 canary are preserved. No source rewriting, exclusions,
warning wildcard, ignored parser failure or severity filter is added.
The exact two established option notice texts are separately bound to 2.1.0;
native execution must establish that contract.

## Required native qualification

The additional job in the existing explicit-target canary executes
`opengrep/qualify_engine_2_1.py` on CPython 3.15.2, using size/hash-verified
release binaries and a temporary environment without application tokens.

- Reproduce decimal-conditional PartialParsing with 2.0.0; require two
  conditional matches and no optional-chaining matches on 2.1.0.
- Reuse all 18 hash-verified Python wildcard-selector controls. They are static
  scanner inputs and are never imported or executed.
- Check true and false C# lambda/function predicate shapes. This is bounded
  expression compatibility, not certificate validation or full rule efficacy.
- Reuse the existing nine ordinary all-profile inputs; require all eight
  profiles and all 393 IDs, and run the legacy 68-rule Python entry point.
  Forced tracked Python files remain covered despite both ignore files.
- Scan unchanged Workbench
  `cfd77db8cf097a7f7f2e2d85ca6783b3e0e7c14f`; require all 210 targets,
  187 applicable rules, zero errors and complete strict receipts.

A separate requested diagnostic runs the existing offline 2.0.0 command
against the same clean Workbench commit. Its retained JSON contains only
source/rule/target/file hashes, source paths, finding identifiers and
coordinates, error type counts and execution identity. It is explicitly
unreviewed, does not alter the trusted local-flow receipt, and cannot turn a
scope change into acceptance. Raw source, finding messages and scanner
diagnostics are not uploaded.

Local checks in the current Python 3.13 environment cover syntax compilation,
YAML structure, exact transformation metadata agreement and rejection of
unqualified diagnostics. They are not native scanner or Python 3.15.2
qualification. The hosted policy gate runs the complete documented test target.
Keep this draft until the exact-head native canary, full policy suite,
applicable security checks and independent review pass. Workbench adoption
then needs its own immutable caller update and receiving-main receipt.

Rollback: revert this candidate and restore the previous version admission
metadata. Existing consumer pins and original source/rules are untouched.
