# CTG exact numeric-span review — 5 December 2026

## Scope and ownership

This bounded increment starts from central commit
`76e91844da9eeeacd773c045b7b27b0989528cd6` on the isolated
`codex/ctg-exact-privacy-review-20261205` branch. A live ref check confirmed that
base before editing. Inspection of the changed-file lists for all six open
PRs (#308, #307, #302, #293, #292 and #291) found no overlap with the registry,
privacy scanner/tests or privacy track. This increment changes only the
registry and two CTG-specific provenance/qualification notes.

The established exact-span process accepts independent agent review with the
documented automated gates; it does not introduce a mandatory human or
second-maintainer approval. The shared scanner owns the exact disposition and
its qualification. The rcagent CTG lane owns its unchanged synthetic source,
evidence receipts and receiving checks. The wider privacy rollout,
offline-security runner acceptance and clinical governance remain open under
their existing owners.

## Exact-source classification

The saved synthetic reference is rcagent commit
`df291053d7dfd3b2addd8fdcd7d995051b3e4531`, path
`tests/fixtures/ctg_reference/prototype_receipt.json`, Git blob
`382bc792744833a60a8c910208308ac2d136e175`, SHA-256
`0edfaf267a399d0f678fb64edf99a09ad5f0e03a0acfa2ef88f7cc808df2824a`.
The 21,706-byte file is ASCII, making byte and Unicode offsets identical.
The complete matched numeric tokens are `waveform.fhr.ambiguous_percent` at
`[2322, 2330)` and `waveform.fhr.signal_loss_percent` at `[7727, 7735)`;
both are `PHONE_NUMBER` matches on line 1 with matched-value SHA-256
`fe68480005a67259a7ed08516f3219acb71a7770ea4316c39f2dbaf1ffaa8dea`.

Direct parsing of the immutable source confirms 481 samples: 477 observed,
4 ambiguous and 0 missing. The two complete numeric fields equal the existing
producer's rounded percentages for ambiguous samples and ambiguous plus
missing samples, respectively. Each entry links the immutable source,
applicable producer formula and synthetic-fixture documentation. The
[provenance note](../../../privacy/ctg-reviewed-findings.md) explains the
numeric roles and receipt boundary. No matched text or clinical records are
published in this receipt.

## Preserved baseline and bounded change

The unchanged scanner with the original registry reproduced **two blocking
matches, zero reviewed matches and zero advisories** on the exact committed
source. One selected file was scanned, with no skip and complete coverage of
that selected scope. This expected failure is retained separately from the
candidate result.

All 144 previous JSON records remain unchanged. The two additions yield
**146 records in 128,621 bytes**, within the unchanged **128 KiB** cap, with
2,451 bytes remaining. The original registry SHA-256 is
`cdc0a78625995b666cb99445462732055f7aefa4468433184aa9dc3f0329d47f`;
the candidate SHA-256 is
`b5ede2406abfab6586715812917de7ab3137085b4ef13caa9451708c14f976f0`.
The scanner source remains unchanged, SHA-256
`f8537c9f3c78168075904e60b372784ff3f633bc77f2f7243075631b87d81834`.
There is no recognizer, threshold, severity, profile, identity, file-selection,
capacity or consumer-override change.

## Real-recognizer controls

An isolated runtime was installed from the clean central base using the
documented hash-verified installer before tracked edits. It uses Python
3.15.2, Presidio 2.2.366 and checksum-verified Gitleaks 8.30.1. Recognition
uses the scanner's existing pattern recognizers; no NLP model, clinical model
or inference was used.

The bounded replay read the source with `git show` at its immutable commit,
verified the source and matched-value digests, numeric field boundaries and
producer formulas, and ran the real phone recognizer. Its matches were exactly
the two reviewed spans. Disposable Git repositories used the existing
`GitFixture` helper and established reserved-fictional-phone test vector;
the scanner computed each committed blob identity itself.

| Replay case | Blocking | Reviewed | Result |
| --- | ---: | ---: | --- |
| Original registry, exact committed source | 2 | 0 | Expected baseline failure |
| Candidate registry, exact committed source | 0 | 2 | Exact dispositions apply |
| Sensitive profile | 2 | 0 | Normal blocking retained |
| Staged exact source | 2 | 0 | Normal blocking retained |
| Changed blob, one appended newline | 2 | 0 | No inherited disposition |
| Changed path, unchanged bytes | 2 | 0 | No inherited disposition |
| Reserved fictional phone appended to the source | 3 | 0 | New blob and new match block |
| Separate neighboring unreviewed phone | 1 | 2 | Neighbor blocks; exact original dispositions remain |

Every case reported zero advisories, no skips and complete selected-scope
coverage; the separate-neighbor case scanned two files, all others one.
The existing suite already tests malformed and duplicate registry entries,
each identity mismatch, fixed capacity, consumer overrides, staged and
sensitive scans, and real-recognizer neighboring matches. The exact-source
replay qualifies these two data additions without duplicating the source or
adding a test that merely repeats registry constants.

## Executable qualification

The actual scanner suites passed **49 privacy tests and 40 secrets tests,
with zero skips**:

```sh
PYTHONPATH=scripts GITLEAKS_BINARY="$GITLEAKS_BINARY" "$SCANNER_PY" \
  -m unittest discover -s tests -p 'test_privacy*.py' -v
PYTHONPATH=scripts GITLEAKS_BINARY="$GITLEAKS_BINARY" "$SCANNER_PY" \
  -m unittest discover -s tests -p 'test_secrets_scan.py' -v
```

Set `SCANNER_PY` and `GITLEAKS_BINARY` to the installed isolated runtime's
`venv/bin/python` and checksum-verified `bin/gitleaks`.

The separate full policy suite was run in the documented hash-verified Python
3.15.2 policy environment, with the verified Gitleaks binary:

```sh
PYTHONPATH=scripts GITLEAKS_BINARY="$GITLEAKS_BINARY" \
  .venv/bin/python -m unittest discover -s tests -v
```

It exited **1** after 52.836 seconds: **1,598 tests discovered, 1,569 passed,
26 explicit Presidio capability skips, two failures and one error**. The
three unsuccessful tests are in the unchanged
`test_offline_dlp_socket_contract` module:

- `test_normal_local_round_trip_and_cleanup` — error;
- `test_bind_failure_preserves_original_error` — failure;
- `test_permission_failure_cleans_up_owned_socket` — failure.

Each reaches an `AF_UNIX` socket-construction `PermissionError` in this
execution environment before the intended socket operation. The failed local
gate is preserved; no test, requirement or failure was suppressed. Capability
skips in the policy environment are separate from the zero-skip real scanner
suites above. Current hosted qualification remains required.

The complete original rcagent PR changed-source range was replayed using
immutable refs, independently of the mutable consumer working tree:

```sh
"$SCANNER_PY" -I scripts/privacy_guard.py --root "$RCAGENT_ROOT" \
  --binary "$GITLEAKS_BINARY" \
  --base e7457040a0ad3bc63e7ee6fd16c07ceb856ad024 \
  --head df291053d7dfd3b2addd8fdcd7d995051b3e4531
```

This candidate guard exited **0**. Gitleaks found zero secrets. Presidio
selected and scanned **29 files**, with no skips, zero blocking findings,
two reviewed spans and **eight retained advisories**. One advisory is in
`tests/test_ctg_compatibility.py` and seven are in `uv.lock`; the report
correctly remains `status: advisory_findings`. Complete coverage describes
these selected changed text files, not the entire repository or unsupported
binary/media inputs. This run qualifies the historical source range only;
any updated rcagent receiving head needs its own applicable replay.

Value-free local command evidence is retained with the following hashes:

| Evidence filename | SHA-256 |
| --- | --- |
| `ctg-privacy-replay.py` | `e23cd1887f2a58b4aa90cfc90a1bb082ab782b236c7c8a915dc4f1b7ab06fb25` |
| `ctg-privacy-install.log` | `26ae4c8f749ee0958e5872766433c0305e94718e19514fc84b536d4f8135a667` |
| `ctg-privacy-baseline.json` | `dfdff0f0b1de82206f5d33bbab21aa92e83f14681854bdb8a77ff2e8b5f63564` |
| `ctg-privacy-candidate.json` | `1e4483d997426c648100f7bd6df3b5fffbaf3d56b77eb2208bc1bddcc8690b64` |
| `ctg-privacy-tests.log` | `7ddb278b431f025fefe0874a7f4930f8c34315df2790d96865d80b29783d241a` |
| `ctg-secrets-tests.log` | `1b43c0a6be464166acdb7e7ebf547c350502ab6820deb2a95913171ab2ac7ec5` |
| `ctg-privacy-receiving.jsonl` | `1308dd4fa46ea8eeb79173fe1dcc6b7cf768ad960c9b5e862616d99d983ce9c2` |
| `ctg-remediation-evidence/standards-policy-tests.log` | `3567d83c729cf701e3ba6191b2865da28526c712d9f3d1583bdc7b98c30f3fd8` |

The registry itself retains the complete exact identities and immutable
provenance links; no second source-data copy is required to use the review.

Independent engineering review accepted the exact source identities, numeric
roles, preserved prior records, negative controls, evidence hashes and both
notes without a blocking defect. That review is limited to the two source-span
dispositions; native and hosted qualification and consumer acceptance remain
separate gates.

## Remaining gates

The failed local policy gate remains explicit. Native commit checks and
current hosted `behavioral-tests` and candidate-source `canary-scan` are
still required. The central privacy
workflow's previously pinned action cannot alone qualify the candidate
registry. A consumer must explicitly adopt an immutable qualified central
revision and pass its own receiving checks; this local disposition does not
change rcagent's existing pin or erase its earlier failed check.

This receipt closes neither the CTG research-schema compatibility decision
nor offline-security runner acceptance. It authorizes no clinical trial,
real-record processing, inference or merge, and makes no whole-dataset
anonymity or clinical-validity claim.
