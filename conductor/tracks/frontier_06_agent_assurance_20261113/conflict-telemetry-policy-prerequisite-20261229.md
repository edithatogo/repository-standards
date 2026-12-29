# Conflict telemetry policy prerequisite — 29 December 2026

This is the independently receivable policy prerequisite for the bounded CF-F
telemetry increment in the [shared conflict package](conflict-detection-first-20261229.md).
Its producer base is received main
`9668b9383fb2b6af8d76bbddc5c285ff2e686305`, tree
`739baba89966818c3ef6f789db11e2f8bade2a05`.

The initial draft commit `02d7d52b9abcde4511883934e10ec10d964395de` contained
only this evidence leaf; the catalogue and profile were unchanged. That created
the actual current review reference,
[PR #795](https://github.com/edithatogo/repository-standards/pull/795).
The current candidate now renews the four supported source/review bindings and
the root consumer's review metadata, and updates the profile's catalogue digest.
Actual proposed-producer pairing passes below. Complete policy validation,
hosted checks and ordinary protected receiving remain required.

## Exact local consumer and original execution

The integrated consumer preview is local commit
`977ba536e4dd908653717109f1173cfd6b71e6f6`, tree
`0b23973c8de52b9019681ea7294ff8dc44f81e7a`, with sole parent `9668b938`.
It contains the three reviewed telemetry files and ten Conductor updates.
This commit has not been published or observed through the provider. It is
an exact native Git input for local qualification, not a hosted execution.
The unrelated, then-open privacy PR #794 is outside this inventory.

The retained raw commit is 370 bytes, SHA-256
`7e1f19780428d869f9a353710262a4c07c1cd4ff4f41c2bfaf4fe9ca4812a061`.
Its 67,244-byte patch against received main has SHA-256
`fb27c00e202cfa428376ea7d7b9c0b880c486c51193b8d63ea843c2c18160563`.
The integrator retains both under
`evidence/conflict-service-telemetry/native-policy/consumer-source-retention`.
The source preview receipt is
`058c7519363eaf41d73bf52059f225f31145f36d98aeed7037fdc7df4079a3ef`.

The unchanged native capture from the
[#782 prerequisite](conflict-operational-policy-prerequisite-20261229.md)
ran against that exact clean commit and index. It observed a distinct network
namespace with only loopback and no IPv4 route. OpenGrep 1.33.1 scanned all
728 tracked Python files, 10,332,048 source bytes, with zero skips and zero
analysis errors. The complete report retains 148 observations: 94 WARNING,
one ERROR and 53 INFO. Inventory SHA-256 is
`b351e03dd2c4f9157f109589e962e6f52d351b964b4ecf30a43cb9a78839d8f8`.
Elapsed native capture time is 12.234202 seconds; peak child RSS is 290,600 KiB,
which measures the maximum single child rather than aggregate job memory.

| Original evidence | SHA-256 |
| --- | --- |
| Complete native report | `dc9c77453dacc8f7b98e48a6046e09badf3d28ea8b0ef9d9e49fa298e594e28a` |
| Native receipt | `8036776ff82ffdb0c47cb4747262f3a1d8222c1b6b989e866e52f1b90e6f54ca` |
| Exact input and observed isolation | `612e138f630bb582e8a9c8079d2e9e700ec234efc25225ac6e3f5a0c675b3ffb` |
| Original evidence manifest | `c7ed1bb9ce269e57fb0d979fcf65912cfa9f697cf5648100e56ed39c6f904175` |
| Received-catalogue negative result | `4f31d68201cf24c22e0bf1bb29d5f8b40f7a72b1c1eeca393e16d5d9dede6abe` |
| Independent native/source-context review | `97591c758869a905b411be31eb388657c8185bde44037e76a4015c60f4912ce9` |

Original native files remain under the integrator's
`evidence/conflict-service-telemetry/native-policy/consumer-977ba536-original`.
The wrapper explicitly records local-only source provenance; the capture's
public-source classification does not establish publication or provider freshness.

## Four bounded source-binding renewals

Applying the actual received producer
`7ae751e0cd3aee6c4cffb98e089e8485be518129` to the original native findings
matches 91 entries and leaves four inactive entries and four unresolved WARNING
observations. That received-catalogue result remains blocking and preserved.
The initial receipt is an actual native scan and received matcher application;
the later proposed-producer CLI execution is recorded separately below.

All four observations are `python_crypto_rule-hash-sha1` in
`scripts/merge_conflict_github.py`. Their complete native finding identities and
occurrence bytes are unchanged. The containing source changes from SHA-256
`1d1d7a40fd1d7df81f41e356cd036f26767c79a36f479cb2cc7358904ca034ce`
to `7153983c186307a4b851ea9dc891a6e0be597b1937381bc19b3c409ce23df6d6`.

| Native lines | Existing Git object context | Native finding SHA-256 |
| --- | --- | --- |
| 870–871 | Expected queue tree identity during loading | `8cea2c81fa362860192e87276fac8a6d62d990e4e8fa7fde3bba5be15e4551ed` |
| 889–891 | Decoded queue blob identity and size | `1986b0046441f4d967f224d4614835fb1770a6adf43f7d2e09853b3b11d787cd` |
| 1034–1035 | Canonical published queue blob identity | `34d16e067e75d0dbc92f04de499bdaaffb1162d47208e076749f39f95cd5ec40` |
| 1037–1038 | Published one-file queue tree identity | `3c9b215b9362a4f0d2d8df1079cba249dc6b4616ec00ae720a8b882b1e2d238d` |

Independent review confirms the complete `QueueStore` AST is unchanged from
received main. The original rationales describe Git protocol object identities;
these operations do not authorize the remote transaction or store passwords.
The proposed renewal is limited to these four containing-file bindings and
current review metadata. It preserves all other 91 root entries, the entire
`.github` consumer, original severities and finding identities, existing context
prerequisites, matching predicates, thresholds and enforcement pins.

Engine SHA-256 remains
`46e8133cc490f9f50518061590ce2f6be5a08afaeda034471c0ceda4b3899808`.
The 68-rule manifest remains
`a004b78f0f7cbe4594fdfeed85e6238e5fb3b405a9d7df4b71e42f2db0ea532b`,
effective rules
`64ab088103a24deb89687fbff1a8507aca3dd4224bc17fe5c8d5f6d91792faa8`,
and producer configuration
`6e3b8baee5759ff8645a4d0649383473a7c7a8b16e46a40aad1b9ed14a9bb542`.
The existing [#777 record](conflict-service-policy-prerequisite-20261229.md),
[#782 record](conflict-operational-policy-prerequisite-20261229.md), old
catalogue and negative applicability evidence remain historical originals.

## Actual proposed-producer pairing

The four current entry review URLs and root consumer review reference now bind
actual PR #795. The original [#776 review](https://github.com/edithatogo/repository-standards/pull/776)
and rationales remain preserved in Git history. No other finding decision or
community-consumer field changes. New catalogue SHA-256 is
`67d2715ed817143a7a1dc12b8b493e7ef5e94647e22dc1455b8a1a28c73128f1`;
the profile changes only that digest and has SHA-256
`5e6ab7d6f01c5a0072727c778be0272b248bc5ed93953ddfcde4d6fc0d707d48`.

The unchanged `security_scanners.py` enforcement CLI executed against the
same exact local consumer `977ba536`, using the proposed producer files.
The runner observed a distinct namespace with only loopback and no route,
then replaced the same process with the CLI. Native execution returned exit 0
and blocking verdict `pass`: 728 selected/scanned files, zero skips, all 95
WARNING/ERROR occurrences matched, zero inactive entries and zero unresolved
occurrences. All 148 observations remain represented; the 53 INFO occurrences
receive no admission. The original negative was not overwritten.

CLI metrics record 16.865 seconds and 287,060 KiB maximum single-child RSS.
The surrounding launch-to-exit interval is 17.025329 seconds; neither number
is an aggregate job-memory measurement or hosted service latency.

| Proposed pairing evidence | SHA-256 |
| --- | --- |
| Normalized reports | `689c98475807412020d61184eda17f05ada08e89dd5c34489937d4e2db97d1fb` |
| SARIF preserving every observation | `b52b282b7bc5f0780f18573b424ffa5c1faff78c904c7eb88c4d22bb24535bd4` |
| Native CLI metrics | `80145a71b63c74ffaa73e98e658dba9bbbabc74ef2d7cca7c6aa61cabba9aeac` |
| Observed execution namespace | `19cc6d7a818ab3398683e8fa6ad83a613afa1087dc1593513d58aec9eda6eec9` |

Original outputs remain under
`evidence/conflict-service-telemetry/native-policy/proposed-producer-enforced`.
All 44 existing catalogue, review and scanner-contract tests pass on native
Python 3.15.1 in 1.526 seconds. Their original log SHA-256 is
`1247c98ecdf5588e0404d25c3429d32cec96c50bcc59dbf0ce92b4f88bb10381`.
These local results do not receive the producer or authorize an unreceived pin.

## Receiving sequence and scope

| Priority | Acceptance requirement | Current evidence |
| --- | --- | --- |
| Must | Bind current review metadata to the actual producer PR; preserve historical rationales. | PR #795 exists; the initial leaf and old review remain historical. |
| Must | Run the unchanged native enforcement CLI against the frozen consumer and independently review all four decisions. | Actual local pairing passes; native/context review is retained; final candidate review remains a receiving gate. |
| Must | Pass focused tests, full policy validation and ordinary protected producer receiving before consumer adoption. | 44 focused tests pass; full hosted policy and protected receiving remain required. |
| Must | Requalify a changed consumer inventory or source. | This record binds only local preview `977ba536`; later receiving and pin adoption need their own evidence. |
| Should | Retain failed and superseded source/report/patch identities alongside final receipts. | Original received-catalogue failure, native originals, raw commit and patch are retained. |
| Will not | Grant model, claim, writer or merge authority; weaken scanner policy; infer sustained service. | All existing authority and operational gates remain unchanged. |

The telemetry entrypoint intentionally changes the conflict policy identity.
Its old pilot handoff must be replaced by a fresh exact queue/handoff after
ordinary consumer receiving. A pilot prepare/stale interval must remain on one
unchanged central revision. This policy prerequisite neither executes that
interval nor supplies live preparation timing, backlog age, estate coverage or
CF-D/CF-E/CF-F completion.
