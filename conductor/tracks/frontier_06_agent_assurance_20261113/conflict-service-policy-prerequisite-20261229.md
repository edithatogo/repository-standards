# Conflict service policy prerequisite — 29 December 2026

This is the independently receivable policy-producer prerequisite for the
existing F03/F06/F07 package in
[PR #776](https://github.com/edithatogo/repository-standards/pull/776).
Receive the producer through normal checks before the consumer adopts its
immutable pin. No scanner rule, matching predicate, severity threshold,
workflow guard, model admission or writer qualification changes here.

## Exact original review binding

Published consumer commit `da954f13064403e6fcbe6259c2d6d7b03e70abee` has
parent `3ddfb8371e3e6dfe02734a1394b43773142a3764` and tree
`f4a72a374d319065812175166ea95164dbcb9925`. The provider commit/tree/parent
response was independently read; its tree matches the integrator's local
qualification commit `f2c9ff14f66ce5810b284db784abb0ec3591fa2e`.

The original native scan covered 708/708 selected Python files and 9,858,602
source bytes, with zero skipped files or analysis errors. It retained 146
observations: 93 WARNING/ERROR and 53 INFO. Independent recomputation matched
its tracked-worktree inventory SHA-256
`6bf619aacb70bc91dc76202e43eadd3b862e168790297f590aef597b019a5dee`.
Original scan bytes remain unchanged in the integrator's runtime evidence.

| Original evidence | SHA-256 |
| --- | --- |
| Native report | `7a42031cf2544181abc636d6a48d02e78eee01364ca8d1e181d1ca20dfee8b5f` |
| Native receipt | `2afd45e3c4de310d3130cf92a891802f76d3bdae58faf1eaaff8c8a64158f26a` |

## Precise catalogue changes

Six findings still implement Git object identities. Their AST expressions
match received base `3ddfb837` exactly; their surrounding code and current use
were inspected. Changed enclosing-file bytes require renewed source binding.

| File | Entries | Binding refresh |
| --- | ---: | --- |
| `scripts/merge_conflict_github.py` | 4 | New native offsets/fingerprints and containing-file identity; the queue loader/publisher still computes exact Git blob/tree identities. |
| `scripts/maintenance_state.py` | 1 | Native fingerprint unchanged; new containing-file identity after conflict journal transitions. `oid` and `tree_id` remain unchanged. |
| `tests/test_merge_conflict_wakeups.py` | 1 | Native fingerprint unchanged; new containing-file identity after event-coverage tests. The mock provider still constructs synthetic Git metadata. |

Rule, severity, rationale and prerequisites are retained for these six entries;
their review URL binds to #776. The other 87 root-consumer entries and the
separate `.github` consumer record remain identical.

### Four absent fixture occurrences

Received [PR #770](https://github.com/edithatogo/repository-standards/pull/770),
commit `e4d77d7a74b97d436025d1cc63810e46efb19f50`, replaced four fixed
invented SHA-1 sentinels in `tests/test_secrets_scan.py` with SHA-256 prefixes
of 40 hexadecimal characters. This change already exists on the producer
base. The assertions and actual Git object identities were not changed.
Current file SHA-256:
`c7891e2626fe806ef4d36d6516832ae0c7b0b4596b8b8bc4da4f5ea0f95c977e`.

The complete current native scan contains none of those four occurrences.
Only their inactive catalogue records are retired. Original review remains
in Git history and [PR #745](https://github.com/edithatogo/repository-standards/pull/745#top).

| Retired finding SHA-256 | Invented fixture |
| --- | --- |
| `0a4e1ece66bf158ade16c40d8d605e512aa33f14fd9d4be5aa092b48bc13ceb4` | Pretrained-tokenizer revision |
| `1ee9f2f7c80cbf4c042a261513c96c178860c404892b305e2b407fc7e6851645` | Tokenizer revision |
| `4a2fb2612556c6bd724ac6bd68f2c96aa614469ac76d7359efcac9536bc304be` | Provenance-revision marker |
| `5bf7ad762c3cc9b16324fdc9517b9160f6f4a9c45b5c3975e90b91bcb1a8a542` | Public-object detector marker |

All four previously bound source SHA-256
`4571af91e8e10355a6d97f298cc1f5cd8a451784a7d8e6e53a2ee1b569aeebff`.
Retirement records absent source; it does not delete observations from the
new native report or erase the historical reviews.

## Producer policy and validation

Updated catalogue SHA-256:
`34c28e94e1a0fe6c513128f32401bb1c6b1779f9dcd8530eccb6697d9e9e354d`.
`profiles/security-scanners.json` binds that exact value. Schema and
qualification identities remain unchanged: OpenGrep 1.33.1, engine SHA-256
`46e8133cc490f9f50518061590ce2f6be5a08afaeda034471c0ceda4b3899808`,
68 rules, manifest SHA-256
`a004b78f0f7cbe4594fdfeed85e6238e5fb3b405a9d7df4b71e42f2db0ea532b`,
effective rules SHA-256
`64ab088103a24deb89687fbff1a8507aca3dd4224bc17fe5c8d5f6d91792faa8`.

All 44 focused admission, review and scanner-contract tests passed on the
repository-local Python 3.15.1 runtime. The producer retains the existing
received enforcement pin. Normal hosted receiving remains required.

### Actual native enforced pairing

After the original review snapshot, the consumer removed one unused import
from `tests/test_merge_conflict_fairness.py`. The three files carrying the six
reviewed findings are unchanged. The catalogue keeps the original `da954f130` review binding;
that historical scan is not relabelled as evidence for the changed inventory.

The native producer CLI was separately run against corrected local consumer
`5d2a750fa7012a0b2dd7c7aedcae3fc8fc85bdbb`, whose tree
`1740b4d2a8be3edbf04b58ec2ac7bfac9f7cbe2c` matches published consumer
`9dbb941021046b2fd64bc9735adcb1179842079d`.
Its current inventory SHA-256 is
`2a977c952b42f4f98b500c4b66d3f840812368e1a2e248b507d318ce29597256`.

Actual enforced result: exit 0, blocking verdict `pass`, 708 selected/scanned,
zero skipped, all 93 reviewed WARNING/ERROR observations admitted and zero
inactive catalogue entries. All 146 observations remain represented; 53 INFO
observations are retained separately. Elapsed time was 22.362 seconds;
279,928 KiB peak child RSS measures the maximum single child, not aggregate
job memory. Engine, rules, matching and threshold stayed unchanged.

| Fresh pairing output | SHA-256 |
| --- | --- |
| Normalized reports | `37d02b6a1c727f544ddbeb729813515a9f82d734e70f3d1fdb9ce17b0ecf8a7f` |
| SARIF | `a2c0c94b2fc7d2957eb440905072cf6fdeb2da76d3cb2736591ea32dd0e78fa5` |
| Metrics | `6ea233ac674d8862444c829b3eab83d80c89fa93e05eb9341fd1bf3e6f293d19` |

The integrator retains these outputs in
`conflict-service-validation/producer-consumer-enforced` in the workspace.
This local pairing is not hosted producer or consumer receiving.

## Receiving sequence

1. Independently review the six-refresh/four-retirement delta and receive the
   producer through ordinary checks.
2. Update #776 to the exact received producer pin and corresponding test
   assertion; requalify final consumer bytes under native enforcement.
3. Receive the consumer only after final checks and independent review.

This prerequisite does not complete CF-D3B, CF-E, CF-F, the provider transaction
gate or operational track readiness. Failed and superseded evidence retains
its original identity.
