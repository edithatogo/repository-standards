# Conflict operational policy prerequisite — 29 December 2026

This is the independently receivable policy prerequisite for
[PR #778](https://github.com/edithatogo/repository-standards/pull/778). The producer
is based on received main `ccec09530b3f78870aba9143fcdfb6f74c6c6aef`, tree
`fef8260e3b2680c702fa3f480ebd6ac4f902691e`. It changes only the existing exact
finding catalogue, its profile digest and this record. Local qualification
does not receive the producer or authorize adoption of an unreceived pin.

## Exact source and native evidence

Reviewed consumer `3931d1e27b4319121702b98afa0a327abd59d827` has tree
`9f70e3f28186f3c53afc2d4c131c6fc0375ced5f` and ordered parents
`c9763d60facc3487afdbc1e3b3c880f7ecdbf4f6` and
`ccec09530b3f78870aba9143fcdfb6f74c6c6aef`. GitHub commit and PR reads confirm
the identity; the qualification checkout has that exact commit and index
tree. The concurrent received archive-intake changes remain in this combined
source. Earlier qualification is not relabelled as its inventory evidence.

The complete native scan covered 715/715 tracked Python files and 10,019,966
source bytes, with zero skips or analysis errors. It retained 148 observations:
94 WARNING, one ERROR and 53 INFO. Inventory SHA-256:
`466afef72318f63b8e75ac2250c1e0922ba90da898907e5acfc8a36f017b0897`.
Elapsed time was 19.844 seconds; peak child RSS was 279,676 KiB, measuring the
maximum single child rather than aggregate job memory.

| Original evidence | SHA-256 |
| --- | --- |
| Complete native report | `3fc237f5d4abe2d03d90c913bbe8d4cc87105ac78d4647e55524af149638adb9` |
| Native receipt | `fab022f6004e04ca3688ade18b4e8f27731e16b5c91be4035ef471db595e2524` |
| Exact input and isolated runtime identity | `5b2132c499d6814919f4bbac811a109fa526d77c29091eb2a378859c6c7eb92c` |
| Existing-catalogue applicability result | `eb02487509a9353dc14fad5d0add51811476a121dbcf91e3349fd38908fd45ac` |

The received catalogue applied 92 entries, left one inactive and retained
three unresolved WARNING observations. That remains a blocking result under
the received policy. Originals are retained in the integrator's
`evidence/pr778-native-policy-3931d1e2` directory and
`evidence/pr778-3931-old-catalogue-match.json`.

## Three exact fixture decisions

All three observations are `python_crypto_rule-hash-sha1` at WARNING severity
in `tests/test_merge_conflict_wakeups.py`, whose full source SHA-256 is
`c22aaf3002e5f546d57ca881a2a14fcc7494566bc8658683fddc08ea2f3ca5c1`.
Full native finding identities, not coordinates alone, bind the decisions.

| Fixture context | Native finding SHA-256 | Rationale |
| --- | --- | --- |
| `PublicFixture.get`, line 57 | `ab2546972a8e831a07470ba4ad7a4992522cd52d95831644d8447b52d6e25af8` | Builds synthetic Git tree and contents metadata from in-memory workflow bytes; the original rationale is retained. |
| `TargetFixture.get`, lines 102–103 | `0e722abd01728834ae592ff289385866bb88fb2708e3ba1f122acb9509016417` | Builds synthetic nondefault target-branch tree entries from authored workflow strings. |
| `TargetFixture.get`, line 112 | `47164b60b8076624b77248be8e9617f89b48d3b87567778aba041d10665cecfb` | Builds the matching synthetic target-branch contents response from fixture bytes. |

These operations represent Git object identities within test fixtures. They
do not protect credentials or authenticate a real provider. The containing
file supplies the relevant context; no wider inventory prerequisite or
production-runtime admission is introduced.

The first occurrence renews prior finding
`a16eb38b6a6fb53f31015d8beffedf44e50d1e39893665b0457d5e91c75ce75f`,
which bound old source
`c29130aecb5ebd18f6f4289a9f9504b86b5704775e07d1eb7829f369856e6dcb`.
The other two are new exact decisions. The other 92 root entries and complete
`.github` consumer record remain unchanged. Root now has 95 reviewed
WARNING/ERROR entries. Original reviews remain in Git history and the
[#777 prerequisite](conflict-service-policy-prerequisite-20261229.md).

Updated catalogue SHA-256:
`05b296eb79a3fb7c8840fcf118692587985d41fbf62ee9afa7eaa3b99eed95b0`.
The profile changes only its binding to that digest. Engine, rules, schema,
matching predicates, thresholds and existing enforcement pins are unchanged:
OpenGrep 1.33.1, engine SHA-256
`46e8133cc490f9f50518061590ce2f6be5a08afaeda034471c0ceda4b3899808`,
68 rules, manifest SHA-256
`a004b78f0f7cbe4594fdfeed85e6238e5fb3b405a9d7df4b71e42f2db0ea532b`,
effective rules SHA-256
`64ab088103a24deb89687fbff1a8507aca3dd4224bc17fe5c8d5f6d91792faa8`
and producer configuration SHA-256
`6e3b8baee5759ff8645a4d0649383473a7c7a8b16e46a40aad1b9ed14a9bb542`.

## Actual proposed-producer pairing

The unchanged producer CLI was executed against the exact combined consumer,
inside an isolated network namespace, with the verified native executable.
It returned exit 0 and blocking verdict `pass`: 715 selected/scanned, zero
skipped, all 95 WARNING/ERROR observations matched and zero inactive entries.
All 148 observations remain represented, including 53 INFO observations with
no admission. Elapsed time was 25.257 seconds; maximum single-child RSS was
284,844 KiB.

| Pairing output | SHA-256 |
| --- | --- |
| Normalized reports | `8d5cc3466d12e7180f76277a0637af6cee435e2b30019f9a7565e1a85be66c73` |
| SARIF | `000f4ae7c06020184a02d8a726d3401a18b37ae4c5ad6d43c0669b33bce34018` |
| Metrics | `818669d7f74cd426c2b90db6a5c962d75d96bea2d34e2719bbd5b531a659980d` |

All 44 focused admission, review and scanner-contract tests passed on Python
3.15.1 in 2.173 seconds. Test-log SHA-256:
`692b0a9c54f2089baf030038c9960ccd8a32be48eb9eae3a4ebb2302b1af313e`.
Pairing files are retained in
`evidence/pr778-3931-proposed-producer-enforced`. Complete policy validation
and ordinary hosted producer and consumer receiving remain required.

## Preserved failed and superseded evidence

The original `c66b2975fc5dcc91b3f90c143a5a3a428749f686` scan retained 149
observations across 714 files, including the then-current benign sleep-fixture
`Popen` observation. Its native report SHA-256 is
`407ba94c32330dfe629ce37fdda0b5b9cc426b6d574e6efe758768886505bf9b`.
Hosted [run 52523602979](https://github.com/edithatogo/repository-standards/actions/runs/52523602979)
completed scanning and failed enrolled enforcement. Original artifact
18145107571 has SHA-256
`19f93a83ba200d0a1db0461081298098f3b272c7036cb544b50bbd014a5c7d42`;
its reports file SHA-256 is
`724e741335bb81964a06ce77eb71fd67f49624c4cff53697dd879f8a7d1808b4`.
These failures are not reinterpreted as successful qualification.

The portable fixed-executable sleep fixture no longer produces that native
observation in either later complete scan. No `Popen` entry or collector/
workflow prerequisite is added. The failed fixture and original observation
remain in source and evidence history.

The `c9763d60` scan and successful local pairing remain separately retained:
native report SHA-256
`3859a7d0162d588ed4096667886a5004259eebd66ffa6278a6290d00c6d9c191`,
pairing reports SHA-256
`864b7110c22be6f2f41117cd1050fa9351da590566a516897845cc776a0156e2`.
Its 715-file inventory predates the concurrent main changes. The old proposal
and superseded-base identity remain in `evidence/pr778-c976-policy-proposal`;
its worktree is also preserved. Two earlier namespace-observation preflight
failures occurred before scanner execution and remain recorded. Neither
counts as native analysis.

## Receiving requirements and priority

| Priority | Requirement |
| --- | --- |
| Must | Independently review these exact decisions, run complete policy checks, and receive the producer through ordinary repository protections. |
| Must | Adopt only the received producer commit in #778, update its pin assertion and qualify the resulting consumer before protected receiving. |
| Should | Retain original failed and superseded reports, source identities and native receipts with final receiving evidence. |
| Will not | Infer model task qualification, provider transaction qualification, Actions policy activation, estate coverage or writer authority from this prerequisite. |

The catalogue's review-source commit identifies the original reviewed scan.
Later consumer pin changes require fresh checks; they do not replace that
historical identity. This prerequisite does not complete CF-D, CF-E, CF-F,
issue #24 or issue #192.
