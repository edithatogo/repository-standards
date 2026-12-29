# Independent review: D03 public source-checksum disposition

## Disposition and scope

No unresolved substantive finding in the six frozen Repository Standards paths. The candidate is acceptable for ordinary protected Repository Standards review and hosted validation. This is an independent source, provenance, reliability and documentation review by `/root/consumer_d03`; it is not a GitHub approval or evidence that receiving checks have already passed.

The reviewed remote base remains `81ea2e3fbd8692ed684bc5a75aa20c36518d3a4c`, tree `7ea2914284d47a428ca47d95d1ad00d900fbeb31`, independently confirmed through GitHub at review completion. The partial checkout's local baseline is not a remote source identity. The six files, their staged blobs and the publication manifest matched before and after verification. No author or root candidate file was edited.

## Exact classification and original evidence

The immutable introducing models_lang commit is `9ee8170fe894ae5a2f21363f16d04560de5c098c`, tree `62d5c5ec1d4728179a64920a8a5ca131cb190c19`, with sole parent `35af8227bc62824fd2170e3965dbfaaa98e7fe7c`. The finding occurs at line 884 of the original D03 independent-verification JSON, in the producer source inventory entry for `training/decision_models/liquid_prompt_tokens.py`.

I independently verified the public 35af source through original Git bytes and a base64 GitHub fetch: 23,716 bytes, Git blob `4999d9885aa8e75d9296b6bf21a2bd175622738f`. Its SHA-256 reproduces the original inventory field. The actual pinned Gitleaks scan of the immutable source range and receipt path reported exactly one matching occurrence. I compared the private captured value with that public source-byte derivation and retained only the fingerprint and bounded metadata. This identifies a checksum through its original derivation and provenance-map context; public visibility alone was not used as a noncredential test. No credential was tested or used.

The original 39,480-byte receipt remains SHA-256 `d052111dd0fe8ee060dd39df418cedaab0d33e5b52ae8b75a16f43c4a543e697`, Git blob `be3957fca31c9a183cb65275c0d7c7f24c02d301`. Both supplied redacted scan artifacts also remain unchanged. Raw private scanner reports, matches and stderr were not retained. The earlier classification-only record is historical and remains unchanged; this separate review covers the subsequent frozen registry patch.

## Mechanism and conservation

The addition uses the existing exact tuple of original commit, file, rule, line and matched-value fingerprint. It adds one explicit complete-file merge-copy binding to the same observed source commit and exact original blob. It does not add a pattern, filename, detector, repository-wide or staged-input exemption.

All 447 previous exact finding records retain their parsed values and order, and every prior exact-record object retains its bytes. All 14 prior copy bindings retain their parsed values and order. Only whitespace outside JSON strings in the first two copy objects changes; all other old copy object bytes remain identical. I checked this against the independently downloaded exact 81ea base, rather than relying solely on the author's snapshot or assertions.

| Registry | Prior / current records | Current bytes | Unchanged maximum | Remaining bytes |
|---|---:|---:|---:|---:|
| Exact findings | 447 / 448 | 311,175 | 311,296 | 121 |
| Explicit whole-file copies | 14 / 15 | 16,275 | 16,384 | 109 |

The scanner source, default Gitleaks configuration and AGENTS bytes match the independently fetched base. The 1,048,576-byte source-preimage limit is unchanged. The six staged paths exactly match the manifest; there are no additional staged paths or unstaged author edits, and `git diff --cached --check` passes.

I independently fetched the actual GitHub test-merge object `fa83261f2f55e6268e5661ee0e6a5b988fafd849`: it has the exact original tree, parents `[35af8227…, 9ee8170…]` and GitHub reports a verified signature. This corroborates the observed two-parent test-merge shape. The authored private merge fixture is separately identified as a fixture and is not presented as that hosted execution.

## Independent validation

I reproduced all eight new tests with the pinned actual Gitleaks 8.30.1 binary, original Git objects, and explicit source checkout; all eight passed in 11.741 seconds with zero skips on Python 3.12.16. The immutable source scan is blocked without its one exact review and admitted with that review. The private two-parent copy requires its complete-file binding. Authored negative controls keep altered commit, path, rule, line, value, source binding and file bytes blocked; ordinary squash, staged/no-commit input and an unreviewed adjacent finding also remain blocked.

The binary identity was SHA-256 `88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509`. I separately compared registry object spans, parsed values/order, manifest hashes, staged blobs and unchanged gate source. The author's 67 companion tests, Ruff and staged scan are recorded in the publication manifest; I did not repeat those broader checks or represent them as my own execution. The required complete Python 3.15.1 hosted gate remains pending.

Exact independent test command, from `repository-standards-native-privacy`:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=scripts:tests \
GITLEAKS_BINARY=/tmp/models-lang-qs04-guard/bin/gitleaks \
MODELS_LANG_D03_REVIEW_SOURCE=/workspace/scratch/d0fb80ffd22f/native-receiving-candidate \
/workspace/scratch/d0fb80ffd22f/models_lang/.venv/bin/python -B \
-m unittest test_secrets_models_lang_d03_source_review -v
```

## Frozen candidate

| Path | Bytes | SHA-256 |
|---|---:|---|
| `privacy/reviewed-findings.json` | 311,175 | `efdd8da073652ff5ed02889d38f81e3b58644d1353e77c9a8a0c322a0c4543ae` |
| `privacy/reviewed-merge-copies.json` | 16,275 | `32b87b3385908c9a3f7f620cc8ebc733100ccba069d6908d59c282e96f7967a1` |
| `privacy/reviewed-findings.md` | 31,725 | `605f963ce6285f423a0a1a36649daebd3f9026920bb33c6f4c0b210b572f8088` |
| `privacy/models-lang-d03-source-review-20261229.json` | 7,174 | `1d3a9ef65e94059477f211e10e063f23f81401f6416ae1f6bd614585756ea4f2` |
| `privacy/models-lang-d03-source-review-20261229.md` | 6,345 | `4704177aacfc8f914f724fb00211db418a5d0b8857396ed45d4aaf36bded2cc7` |
| `tests/test_secrets_models_lang_d03_source_review.py` | 13,266 | `2fb8fa837ea663b5bd3bbaa5854d4d1a682cd355fe0e2c0ceef96ca6180469c9` |

Full Git blob identities are retained in the publication manifest and independent conservation proof.

## Remaining receiving boundaries

The original ML privacy failure remains a failure until fresh checks run with an actually received central policy pin. Repository Standards protected receiving, the consumer's exact action revision update and fresh ML checks remain required. This review does not close issue 780 or establish model, dataset, task, release or deployment qualification.

The current patch does not admit a future ordinary receiving squash. Once its real identity exists, that distinct occurrence needs a separately reviewed exact entry. The current narrow remaining byte headroom does not authorize a cap increase; any later space adjustment must preserve prior records and be reviewed independently. The models_lang main branch's observed lack of administrative protection is unchanged.

There was no native model execution, local saved-response scoring, archive publication, remote mutation, scanner-rule change or original-evidence change during this review.

## Evidence records

- `native-d03-digest-independent-classification.json`: original source derivation and private scanner comparison; classification-only historical record.
- `native-privacy-independent-tests.log`: independent eight-test execution.
- `native-privacy-independent-registry-conservation.json`: base-to-candidate object/byte conservation and six exact staged blobs.
- `native-privacy-independent-remote.json`: fresh central-main and actual test-merge API observations.
- `native-privacy-publication-manifest.json`: author's frozen six-file manifest and separately attributed validation.
- `native-privacy-independent-review-freeze.json`: hashes binding this report and its evidence.
