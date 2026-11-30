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
| `python` | 68 | Requires the recorded temporary wildcard-selector correction; original files remain intact |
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
   Original IDs are retained. The explicitly recorded C# expression and Python
   wildcard-selector corrections apply only to temporary copies with verified
   original and derived hashes.
4. Scans explicit targets with strict JSON/time/verbose receipts. The new runner
   disables Git and Semgrep ignore filtering for these explicit tracked paths;
   this does not discover untracked files or change any incumbent scanner.
5. Requires exact version, loaded IDs, expected target coverage, finding
   identities/severities, empty error and skipped inventories, and qualified
   scanner diagnostics. A warning about an ignored rule field fails even when
   the JSON reports zero errors.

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

The pinned CLIs emit an exact option notice for the internal `--x-` flag;
2.0.0 also emits an exact notice that `--disable-version-check` has no effect.
Only these version-bound, exact notice texts are permitted and counted. Other
warnings, errors, ignored rule fields and fixpoint timeouts fail. The environment
controls and structured report checks remain in force. This is not a blanket
warning exemption.

### Python wildcard-selector compatibility

Native-core qualification in NeoCam exposed an ignored field in
`python_exec_rule-linux-command-wildcard-injection`. Its original SHA-256 is
`c78b58400f82dfb4b16f6d84549d0a587fc7ee00323159fdbee87e7991deb045`
and Git blob is `aa774d89ce7d7419d8970148fc6b1c47eecbc215`.
The original places a function-name selector in a top-level
`metavariable-regex` mapping. OpenGrep documents that unknown top-level fields
are warned about and ignored; a valid regex constraint belongs inside a
`patterns` conjunction and identifies its metavariable explicitly.
See the official [rule syntax](https://www.opengrep.dev/docs/rule-syntax.html),
[regex condition](https://www.opengrep.dev/docs/rule-syntax/metavariable-regex.html)
and [conjunction](https://www.opengrep.dev/docs/rule-syntax/patterns.html) references.

The temporary derivative places the original function-name regex on `$X` inside
the `os.$X` alternative. It preserves the separate `subprocess.Popen` alternative,
the shared `$CMD` wildcard constraint, the negative `os.spawnvp` context and all
other rule metadata. The regex text is retained literally, including its prefix
matching behavior. Placing `$X` on the outer conjunction would risk losing the
`Popen` branch, which does not bind that metavariable.

This correction implements the selector intent inferred from the original rule;
it is not behavioral equivalence to an engine that ignored that selector. The
original file remains byte-identical. The exact derivative and bounded,
nonexecuted scanner-input controls are recorded in
[the compatibility receipt](../opengrep/qualification/qodana-python-compatibility/README.md).
They do not establish detection sensitivity for all contexts or all 68 rules.

Earlier provider receipts checked JSON and exit status but did not inspect the
captured stderr. Actual 2.0.0 reproduction returned all expected IDs and targets,
zero JSON errors and a passing exit status while warning that this selector was
ignored. Those historical receipts retain their recorded scope; they are not
evidence that every rule field was interpreted. Updated consumers require the
corrected provider and fresh execution evidence.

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
