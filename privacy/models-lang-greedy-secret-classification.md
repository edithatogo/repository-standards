# Exact classification of 14 greedy receiving scanner matches

## Result

All **14 `generic-api-key` occurrences** in the three requested files are **public content-integrity digests with verified supplied inputs**, not authentication values. They contain four unique matched values: one tokenizer-manifest checksum and three output-token checksums. There are **zero unresolved semantic classifications**.

The scanner still returns **exit 1, 14 blocking matches, zero reviewed matches**. This report does not grant a new scanner exception or alter the gate. All staged matches have an empty scanner `Commit` field; their eventual committed receiving coordinates remain to be observed. The native run's source commit is not a substitute for the future commit introducing these receiving files.

Only these three paths were classified, beneath `conductor/tracks/qualification-system_20261229/evidence/native-greedy-20261230/run-52737469376/`:

| File | Original bytes | SHA-256 | Scanner occurrences |
|---|---:|---|---:|
| `dflash2-receipt.json` | 19,178 | `f25b4f354c931d37e6b8e30c7a13e1bdcb2b66cdced16874b660923f025ae18a` | 7 |
| `dspark-receipt.json` | 18,268 | `e924c66d19d66a5b2d54aaabae7bc8900b368a1993bc8d2183c743c32b4b5e5b` | 1 |
| `native-summary.json` | 41,117 | `21e3c2d427b067749be69e1e12ca34a21e5effbc86193195130a1c43769f6eae` | 6 |

Each current file equals both its staged-index bytes and its complete original log-exported bytes. No original was reformatted, hidden, replaced or modified.

## Fingerprints and supplied-input proofs

The following are **SHA-256 fingerprints of the exact scanner-matched values**, not the matched values themselves. The classification does not depend on hexadecimal shape alone.

| Group | Value fingerprint | Meaning | Occurrences | Independently reproduced supplied input |
|---|---|---|---:|---|
| T | `bbdc3022fb0b3d735ef4172d45c0f0c1932be32df30b5f30b1570da64a84e1bc` | Target tokenizer field-manifest checksum | 2 | 11 original metadata fields, 1,420 canonical UTF-8 JSON bytes |
| A | `2d53a5f787ed9a359b81c8877c9454ae47fbbf26d3c5e2ef052a503ce1defc21` | Literal-fields output-token checksum | 4 | 24 original integer token IDs, 113 canonical bytes; arms 000 and 001 |
| B | `ffea302cff5ce9013a348886c87f45ae6f29430640670734956bfa7450c78dc4` | Negation output-token checksum | 4 | 9 original integer token IDs, 45 canonical bytes; arms 002 and 003 |
| C | `b744cc36cc78e34d785a68de53b4ad2783bf95dfd2ff1380cf033ee982d4920f` | Chronology output-token checksum | 4 | 19 original integer token IDs, 91 canonical bytes; arms 004 and 005 |

For A/B/C, each original worker observation's base64 completion response was decoded strictly and checked against its retained response digest. The `/tokens` arrays were then serialized with the exact canonical JSON convention in source `8284121a5d3799e1cb4a7e7744a7d2eb3fa71fe2`: UTF-8, sorted keys, compact comma/colon separators, `ensure_ascii=False`, and `allow_nan=False`. SHA-256 of those supplied bytes reproduces the observed output-token field. The corresponding original summary and portable receipt fields agree. This uses only known provided bytes and an established hash function; it does not search for unknown inputs or invoke a task scorer.

For T, the same operation over `metadata-target.json` at `/tokenizer_witness/fields` reproduces the tokenizer checksum in both portable receipts. The new original metadata file is 2,827 bytes with SHA-256 `af8825a2686e52b4b4be61b0ee57ebbd186eaa5934a9ca1b67db82f908dd0256`.

Its complete tokenizer-field list and model-asset dictionary equal the previously reviewed load metadata preserved at frozen source `8284121`, path `conductor/tracks/qualification-system_20261229/evidence/native-load-20261229/run-52465040043/metadata-target.json`. That preserved file is exactly 2,252 bytes with SHA-256 `98e5a0aad13ddf011e20512c53b4fe72d8ce6fd18706ed7410ba55fc2acc311b`, matching the earlier review's full-file identity. The older origin commit `8ffde4a5804272590d04ef2583d061f25ed71a6a` is not present as a local Git object; this review therefore binds the preserved full file at `8284121` and the existing review's declared size/hash, without claiming a new read of the unavailable origin object.

There is no model-weight checksum among these 14 matches. The shared target tokenizer checksum is the model-associated match, and its original model-asset binding was compared as described above.

## Exact JSON-pointer mapping

All occurrences are on line 1. Scanner columns were checked against the original ASCII bytes to disambiguate repeated values; the JSON report retains exact columns for every row.

| File | JSON pointer | Group |
|---|---|---|
| `dflash2-receipt.json` | `/target/tokenizer_sha256` | T |
| `dflash2-receipt.json` | `/observations/0/baseline/output_token_sha256` | A |
| `dflash2-receipt.json` | `/observations/0/accelerated/output_token_sha256` | A |
| `dflash2-receipt.json` | `/observations/1/baseline/output_token_sha256` | B |
| `dflash2-receipt.json` | `/observations/1/accelerated/output_token_sha256` | B |
| `dflash2-receipt.json` | `/observations/2/baseline/output_token_sha256` | C |
| `dflash2-receipt.json` | `/observations/2/accelerated/output_token_sha256` | C |
| `dspark-receipt.json` | `/target/tokenizer_sha256` | T |
| `native-summary.json` | `/observations/0/output_token_sha256` | A |
| `native-summary.json` | `/observations/1/output_token_sha256` | A |
| `native-summary.json` | `/observations/2/output_token_sha256` | B |
| `native-summary.json` | `/observations/3/output_token_sha256` | B |
| `native-summary.json` | `/observations/4/output_token_sha256` | C |
| `native-summary.json` | `/observations/5/output_token_sha256` | C |

## Existing reviews and remaining gate

The central registry already contains nine records with fingerprint T and four records for each of A, B and C, at other exact commit/path coordinates. The JSON proof records all those existing review identities and evidence URLs. Their agreement supports the semantic classification; it does not admit these new receiving paths or an unobserved future commit.

These 14 occurrences form **eight distinct `(path, rule, line, value fingerprint)` tuples** before a commit identity is available. Existing exact-identity policy must still govern whichever original and receiving commits are actually produced.

The central registry was observed unchanged at **452 records / 311,284 bytes**, against its existing **311,296-byte maximum**, leaving **12 bytes**. Its SHA-256 is `dc25d5862791b34f02b245b8a232f0fad1775b8418a7bf5018125cfd7cfb9ce1`. The additional exact reviews cannot fit within that remaining capacity. Separately reviewed bounded capacity or representation work is required before adding them; this task made no registry, scanner-configuration, policy-bound, ignore or suppression changes.

The original native run remains failed. Classification of content digests does not change its cleanup observation, completion counts, qualification or deployment status.

## Verification method and artifacts

The verified Gitleaks binary SHA-256 is `88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509`. The existing central staged scanner was run with an in-memory observer that returned the original decision function's result unchanged. Raw matches remained inside the scanner's private temporary report and process memory; only fingerprints, coordinates and JSON pointers were retained. The scan independently reproduced the exact 7/1/6 count and continued to block all 14 occurrences.

Reproducible artifacts in `/workspace/scratch/b7eff86470da/reviews/`:

- `greedy-secret-match-observe.py` and `greedy-secret-match-observation.json`: unchanged scanner decision and sanitized occurrence observations.
- `greedy-secret-match-classify.py` and `greedy-secret-classification.json`: exact pointer mapping, supplied-input proofs, source identities, prior review coordinates, and remaining gate.

No credential was tested or used. No native model, task scorer, network request or download was executed, and no repository file was changed.
