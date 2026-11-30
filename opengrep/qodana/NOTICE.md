# Qodana rule snapshot and third-party notices

This directory retains all 393 original rule files from
`qodana/opengrep-sast-rules@ef50bd41b9200455901676fa816c9597e5b3b3a0`,
Git tree `0ab2c1ac3db09fdee9204fc9f0d5b57e0bda57a0`. The full inventory,
original IDs/languages, profile memberships, byte hashes and licence origins
are recorded in [all-manifest.json](all-manifest.json). No rule is reserialized
or relicensed. Original copyright, attribution and source headers remain intact.

| Original group | Rules | Retained terms |
| --- | --- | --- |
| Python, top-level C# and JavaScript, Scala/Java, and one Go TLS rule | 185 | MIT; GitLab attribution; [root licence](LICENSE) |
| Other Go rules | 26 | Apache 2.0; [complete text](licenses/Apache-2.0.txt) |
| C/C++ rules generated from Flawfinder | 62 | Headers say GPL 2.0; [complete text](licenses/GPL-2.0.txt) |
| `rules/lgpl/javascript` and `rules/lgpl/swift` | 80 | [LGPL v3](rules/lgpl/LICENSE), with its [GPL v3 companion](licenses/GPL-3.0.txt) |
| `jetbrains/javascript` and `jetbrains/csharp` | 40 | [LGPL-3.0-or-later plus Commons Clause v1.0](jetbrains/LICENSE), including JetBrains attribution and the [GPL v3 companion](licenses/GPL-3.0.txt) |

The repository's Apache-2.0 licence does not replace these third-party terms.
In particular, the JetBrains files retain the additional Commons Clause;
they are not labelled MIT or unrestricted LGPL. Use and redistribution remain
subject to the applicable original notices and licence conditions.

## Supplemental licence texts

Qodana supplies its root, LGPL and JetBrains licence files. The following
unmodified texts fill omissions in that snapshot; their immutable origins and
Git/SHA-256 identities are in the full manifest:

- GPL v2: Flawfinder `COPYING` at
  `e0d8827c3b714a883ce8036edc832721f4619524`. The original Flawfinder source
  referenced by the C rule headers states GPL v2 or later. The Qodana headers
  are preserved exactly rather than rewritten to that more precise grant.
- Apache 2.0: gosec `LICENSE.txt` at
  `244f1f6f4d1d0d14f89e79a73dab1219eabb5228`. This identifies the licence-text
  source; it is not a claimed derivation revision for Qodana's Go rules.
- GPL v3: SPDX `text/GPL-3.0-only.txt` at
  `cc4fe1ac462bd3ad3c81a07234baf7d9541ee871`. Its filename identifies the
  text source and does not narrow any upstream or-later grant.

## Retained Python profile

The 68 files under `python/` are unmodified source from
[qodana/opengrep-sast-rules](https://github.com/qodana/opengrep-sast-rules/tree/ef50bd41b9200455901676fa816c9597e5b3b3a0/python),
commit `ef50bd41b9200455901676fa816c9597e5b3b3a0`, Git tree
`0ab2c1ac3db09fdee9204fc9f0d5b57e0bda57a0`.

Each selected file declares the MIT licence and attribution to GitLab Inc.
The original headers are retained verbatim, together with the upstream
[LICENSE](LICENSE). These third-party files retain their original terms;
the repository's Apache-2.0 licence does not replace them.

The source owner previously reconciled all 68 Python Git blob identities with
the original GitLab SAST-rules Python snapshot at
`ff4230eacc7f9d9d4262da14a9e27da99c544fc7`. The runtime trust anchor here is the
Qodana commit, exact individual Git blob identities and SHA-256 digests in
[manifest.json](manifest.json). Rule IDs, language and severity are preserved.
No upstream test programs are included.

The original Python-only manifest remains byte-identical. The separate full
profile index includes the other language groups without changing this Python
selection. Do not assign the root MIT licence to the entire upstream repository.

The Python supplement is advisory for findings and fails on missing or changed
rule bytes, engine identity mismatch, parser/configuration errors, missing
tracked-file coverage or an incomplete loaded-rule receipt. All severities run.
It does not reconstruct or replace the historical mutable `p/python` pack.
Historical finding and coverage parity remain unavailable.

## Profile qualification limits

The full family inventory is Python 68, JavaScript/TypeScript 114, C/C++ 62,
C# 30, Go 27, Java 2, Scala 85 and Swift 5. C/C++ is one shared set, and the
40 rules explicitly declaring TypeScript are a subset of the 114 JavaScript
family. The two Java rules retain their upstream Scala-prefixed IDs.

One original C# rule, `csharp_crypto_rule-CertificateValidationDisabled`, fails
pattern parsing on both tested CLI versions, 1.33.1 and 2.0.0. Its original file
is retained. A separate, hash-bound compatibility transformation removes one
semicolon from its nested lambda-expression pattern only in the temporary scan
configuration. The complete original context, both alternatives, ID and metadata
remain intact. The manifest records the original and derived identities; the
aggregate receipt identifies the transformation when C# runs. No general pattern
rewrite or 29-rule fallback is allowed.

With that one-byte derivative, all 30 C# IDs loaded and processed an ordinary
predicate sample on both engines. Other families loaded their exact expected
inventories on ordinary benign samples with 1.33.1. These checks establish
bounded loading and target processing, not every rule's detection sensitivity.
The derivative is not described as unchanged upstream execution.

The tested 1.33.1 engine omits `.mts`/`.cts` targets; 2.0.0 processed them.
Both tested engines omit `.h++`. These extensions remain in the expected target
inventory so unsupported processing fails exact coverage checks. The snapshot
contains no Kotlin, Rust or Objective-C rules.
