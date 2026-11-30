# Pinned Qodana language profiles

This candidate incorporates all **393 original rule files** from
`qodana/opengrep-sast-rules@ef50bd41b9200455901676fa816c9597e5b3b3a0`.
It adds a separate composite action at
`.github/actions/opengrep-qodana-profiles` and retains the original Python pilot
and consumers' existing immutable pins.

## Rule and licence inventory

The [complete manifest](../opengrep/qodana/all-manifest.json) binds every raw
rule, original ID, declared language, severity and Git/SHA-256 identity. All
source bytes and original headers are retained. The
[notices](../opengrep/qodana/NOTICE.md) distinguish the MIT, Apache 2.0, GPL,
LGPL and JetBrains Commons Clause groups. Original licence files and the missing
GPL v2, Apache 2.0 and GPL v3 companion texts are included with immutable origins.
The repository's own licence does not replace any of those grants or conditions.

| Profile | Unique original rules | Initial compatibility result |
| --- | --- | --- |
| `python` | 68 | Exact Python inventory previously qualified on 1.33.1 and receiving source |
| `javascript-typescript` | 114 | Complete on ordinary JS, JSX, TS, TSX, MJS and CJS samples with 1.33.1 |
| `c-cpp` | 62 | Complete on tested C/C++ source and headers with 1.33.1; the `.h++` gap is recorded below |
| `csharp` | 30 | Complete on both engines with the recorded one-byte temporary compatibility transform |
| `go` | 27 | Complete benign-sample receipt with 1.33.1 |
| `java` | 2 | Complete benign-sample receipt with 1.33.1 |
| `scala` | 85 | Complete benign-sample receipt with 1.33.1 |
| `swift` | 5 | Complete benign-sample receipt with 1.33.1 |

The 62 C/C++ rules are one shared set. Forty of the 114 JavaScript-family rules
explicitly declare TypeScript; 1.33.1 also loaded all 114 and processed ordinary
TS/TSX samples together. The two Java rules keep their original Scala-prefixed
IDs. The snapshot contains no Rust, Kotlin or Objective-C rules.

## Execution contract

Pin the composite to an immutable reviewed commit, identified by the source PR.
The caller supplies an absolute standalone OpenGrep CLI path, exact version and
SHA-256, and selects its already qualified repository-local Python environment.
Native-core-only consumers require their own compatible adapter.

`source_path` is a repository-relative directory, defaulting to `.`. `profiles`
is either `auto` or a comma-separated list of the names above. Automatic mode
selects every family represented by the tracked file extensions in that scope.
Explicit profiles without targets are reported as not applicable. A selection
with no runnable targets cannot produce a passing empty scan.

For every selected qualified profile the runner:

1. Verifies the complete raw rule, licence and notice inventory, including the
   retained Python-only manifest. Missing, changed, extra or symlinked files fail.
2. Builds its source inventory from literal Git-tracked paths, checks regular
   files and rejects source-directory escapes or symlinks.
3. Stages only the profile's rule files in a temporary configuration tree.
   Original bytes and IDs are retained, except for the explicitly recorded
   one-byte C# expression correction with verified original and derived hashes.
4. Scans explicit targets with strict JSON/time/verbose receipts. The new runner
   disables Git and Semgrep ignore filtering for these explicit tracked paths;
   this does not discover untracked files or change any incumbent scanner.
5. Requires exact version, loaded IDs, expected target coverage, finding
   identities/severities, and empty error and skipped inventories.

The pinned engines expose `--x-ignore-semgrepignore-files` as an internal flag.
Its use is bounded by exact executable hashes, actual compatibility execution
and complete target accounting. Requalify it when adopting another engine.
This resolves an observed 1.33.1 receipt inconsistency in which explicit test
files appeared in both the scanned and ignored lists.

Findings at every severity are advisory. Execution, configuration, parser,
integrity and incomplete-coverage failures remain failures. Reports and
diagnostics are temporary; the action prints aggregate profile receipts without
raw findings or source. Metrics and version-check environment switches are off.
No rule registry is queried. A missing, changed or undeclared compatibility
transformation fails before scanning; C# must execute all 30 original IDs.

## Compatibility boundaries and evidence

[Seventeen recorded runs](../opengrep/qualification/qodana-profiles-20261130/summary.json)
use exact original rule bytes and ordinary benign source, with all expected and
loaded IDs, target inventories, commands and receipt hashes retained. Their
summary SHA-256 is
`6b77cf6f936e18182c9ea6c9a9d80527ca5a6c124a2695dd85b70d3f1746fd4b`.
They establish bounded rule loading and target processing, not detection
sensitivity for every rule, arbitrary syntax or historical registry parity.

The measured exceptions are:

- `csharp_crypto_rule-CertificateValidationDisabled`, original blob
  `9c1395916a63f81a598913a08188bedb5b573b33`, rejects the pattern
  `(...) => true;` on both tested engines. The recorded transformation removes
  its trailing semicolon in the temporary execution copy, producing the
  expression pattern `(...) => true`. The raw upstream file remains intact.
- `.mts` and `.cts` are omitted by 1.33.1 and were fully processed by 2.0.0.
  Select the qualified 2.0.0 executable for source scopes containing them.
- `.h++` was omitted by both tested versions. It remains an expected target
  extension, so a receiving scope containing it fails coverage instead of
  quietly losing the file.

OpenGrep 2.0.0 warns that `--disable-version-check` has no effect. This known
option warning is not classified as an analysis failure; the environment
controls and structured report checks remain in force. No blanket stderr
warning suppression or incomplete-analysis exception is added.

### C# expression compatibility

The outer assignment pattern already contains the statement terminator. The
nested `$CALLBACK` pattern describes an expression, so deleting its extra
terminator is consistent with that context. A parsed-YAML comparison confirmed
that exactly one scalar changes; both alternatives and all surrounding security
conditions remain intact. A general semicolon-removal rewrite is prohibited.

The original SHA-256 is
`d16c9c9b2eaa13d8f5117281583fcabaa59d10d75b25d2bf43a5ebeff0894db3`;
the temporary derivative must be
`d5410e6ed8706a1e841b2ba74faefa293621b878229dbaa1c1dbaa7485a57502`.
[Compatibility evidence](../opengrep/qualification/qodana-csharp-compatibility/summary.json)
records complete 30-ID/one-file runs on 1.33.1 and 2.0.0, and separate benign
predicate-shape checks preserving true-lambda/function matches without matching
false or data-dependent predicates. No certificate/network or vulnerability
reproduction was used. The original unparseable rule supplies no successful
execution for a behavioral-equivalence comparison; full contextual sensitivity
and false-positive/negative behavior remain unestablished.

Existing required checks, blocking rule sets, baseline adjudications, offline
scanner images and separate owner qualification remain in force. Each receiver
needs its own exact source/engine receipt. No branch protection, source release,
deployment, application dependency or scientific acceptance change is implied.

Rollback a receiver by reverting its new supplementary action call and related
setup/documentation. Keep its original scanners and their pins intact.
