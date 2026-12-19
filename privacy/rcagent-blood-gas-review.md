# rcagent blood-gas OCR layout privacy review

## Source identity and reviewed meaning

[rcagent PR 267](https://github.com/edithatogo/rcagent/pull/267) retains the raw
Tesseract transcripts needed to replay a frozen synthetic thermal-slip experiment.
The [original privacy job](https://github.com/edithatogo/rcagent/actions/runs/49051932511/job/150882796718)
failed with 19 `AU_TFN` matches in 12 transcripts. The scanner interpreted digits
separated by tab characters across image-layout columns as formatted identifiers.

The reviewed source is immutable commit
[`8783d2d`](https://github.com/edithatogo/rcagent/commit/8783d2d3d18363d3cf148b2c736aed430289755a).
Every complete TSV blob is unchanged at receiving head
`0eb59fe92b4d39982f69dac028d8c63cc0a4f911` and its merge against
`0d4ea572ac91260bb6d677385d3e11c05c0bd365`.
The [synthetic fixture generator](https://github.com/edithatogo/rcagent/blob/5886976f69751b73bada45525adfb76c612b2a79/tests/fixtures/synthetic_blood_gas.py)
and [frozen manifest](https://github.com/edithatogo/rcagent/blob/5886976f69751b73bada45525adfb76c612b2a79/evaluation/blood-gas/thermal-development-v1/manifest.json)
were committed before the actual OCR run. The experiment keeps native OCR and
the explicitly declared pH-injection case separate. This privacy review makes
no claim about extraction accuracy or clinical validity.

All 19 matches cross only `left`, `top`, and `width` (zero-based columns 6–8).
Each comprises those three complete numeric cells separated by tabs: 13 word
rows, four line rows, and two paragraph rows. No match reaches the `text`
column, an analyte value, a timestamp, or a
patient/contact identifier. The exact whole blob fixes the header, column roles,
and surrounding content. Review independently reconciles the real recognizer's
entity, line, Unicode start/end offsets, and matched-value digest with those
columns and with the original failed job's complete value-free inventory.
The matched character sequences are not reproduced in this document.

Paths in this table are `<case>/evidence/ocr.tsv` below
`evaluation/blood-gas/thermal-development-v1/run-20261213/`.

| Case | Reviewed lines | Complete-file SHA-256 |
| --- | --- | --- |
| `blur` | 58 | `961f37a53d99cf5819852b4d09a5d4f842c5812d77e1dbbe530ed08f0842bc5c` |
| `clean` | 72 | `68a3f108b6cfc3fdc1b88066a96077f7c15aead05bc283cb4eef1c6421d31fca` |
| `faded` | 72 | `d13aa423bf72728412b67d0437acb2a6031f575ecfb051588f22524b0f3bb293` |
| `jpeg` | 68 | `f98959d3d9eff005860f1b6d3972a23f8d1e7d8d684d6c7f65d5192642c56c4f` |
| `local-fade-band` | 72 | `6a9727117b7f4061e1bbedd1ea1c407e906c7f227303cb86c90d2a2de913cbdc` |
| `missing-pco2` | 67 | `76b7b9ad8eef68867a0e68a8eeec4bf7978286685aae049b1381b1442ed8a214` |
| `missing-specimen` | 68 | `b16823eadfe1617fdfbf96d7c5b2b20a31ff99c3c5943e1034ad8a6d9f213ee7` |
| `ph-injection` | 72 | `68a3f108b6cfc3fdc1b88066a96077f7c15aead05bc283cb4eef1c6421d31fca` |
| `skew-left` | 8, 20, 24, 32, 33 | `529af292097ea0288897115bcb8e8783cfb3d2a830afd5f4ce0407680c0e231c` |
| `skew-right` | 8, 25, 34, 35 | `09135c0427e7d7e2bda8bf0d2acae186ef5d6d80ed4992abf900c0342e13c1b4` |
| `strong-fade` | 72 | `4d9c1ba49f9eb4e1e55a51d43e4db492b98d49e2b3b76f1f4dc777b4d484ba02` |
| `unrelated-text` | 31 | `56c95c48c6e4103e0165469c4c94a61293894ffe42f61f267ad7badcc06cd389` |

The exact identity inventory has SHA-256
`06eb11a29f37223f70255b621945495636ee155474b5f7e97d05679f101887b0`.
It is computed from UTF-8
`json.dumps(sorted(identity_tuples), separators=(",", ":"))`, using the scanner's
order: blob, canonical path, entity, line, Unicode start, Unicode end, value
SHA-256, profile. Each registry entry links the immutable source line and
synthetic generator. The public report contains counts and locations, not
matched text.

## Existing review boundary

The existing [trusted registry](reviewed-privacy-findings.json) receives only
these 19 identities. All 201 prior records remain unchanged, giving 220 entries
within the existing 256 KiB bound. The scanner implementation, dependency locks,
recognizers, thresholds, severity rules, report limits, and coverage accounting
are unchanged. Raw source PNG/TSV/receipt bytes remain intact in rcagent.

An exact review applies only to committed blobs under the `repository` profile.
The finding remains visible as `reviewed_nonidentifier`. A changed blob, path,
entity, line, offset, digest, or profile does not match it. The same digit sequence
in OCR text or another span remains subject to ordinary detection. Sensitive
and staged scans retain their blocking behavior. There is no TSV-format,
numeric-value, coordinate-column, path-prefix, or inline suppression rule.
The identity is content-addressed rather than repository-name-bound: its
admissibility rests on the intrinsically nonidentifying layout fragments fixed
by the complete blob, not on a consumer's claim that its data are synthetic.

## Local qualification

The [local receipt](../conductor/tracks/privacy_secrets_rollout_20261110/evidence/rcagent-blood-gas-local-20261213.json)
binds the tested changed source hashes, runtime, failure details, counts, and
value-free report/log digests. It records candidate evidence, not hosted acceptance.

The current source-built Presidio runtime was installed with
`privacy/install.sh` on Python 3.15.2 from the unchanged hash locks at
`a23be110d7fe8212a118db76b70dabf4d39707e7`; Gitleaks 8.30.1 was verified by the
same installer. No NLP model was downloaded. Before the registry addition,
replaying the exact receiving range with the current real recognizers reproduced
all 19 blocking findings, 27 advisories, 77 of 118 files scanned, and 41 binary
coverage gaps. Its inventory exactly matched the earlier hosted scanner.

Before adding the records, the focused test file ran nine methods with the real
recognizer: eight behavior tests passed and the inventory assertion failed as
expected (`0 != 19`), with zero skips. After adding them, the complete privacy
suite passed 69 tests and the secret suite passed 44 tests, both with zero skips.
The controls retain blocking findings for numeric OCR text, another identical
span, every changed identity field, changed headers or appended text, an
unreviewed path, staged input, and the sensitive profile. Reports remain
value-free. Independent review reconciled all 19 identities across 12 paths and
11 distinct blobs, their source bindings, and the frozen generator provenance.

The unchanged full guard then replayed the exact rcagent range and exited zero:

| Scanner | Reviewed | Blocking | Other observed scope |
| --- | ---: | ---: | --- |
| Gitleaks submitted commit range | 0 | 0 | Complete submitted range retained |
| Presidio changed blobs | 19 nonidentifiers | 0 | 27 advisory; 77/118 files scanned; 41 binary gaps |

Presidio remains `incomplete` with `coverage_complete=false`. The documented
one-command policy suite ran 2,347 tests: 2,284 passed, 60 optional scanner
capability skips, two failures, and one error. All three unsuccessful cases
are unchanged `OfflineDLPSocketContractTests` that encounter local
`PermissionError: [Errno 1] Operation not permitted` at `socket(AF_UNIX)`:
`test_normal_local_round_trip_and_cleanup`,
`test_bind_failure_preserves_original_error`, and
`test_permission_failure_cleans_up_owned_socket`. The latter two cannot reach
their intended simulated bind/chmod failure. No test, gate, or socket behavior
is changed. Actual hosted policy execution remains required to resolve this
environment limitation. The 60 skips do not replace the separate real privacy
and secret-scanner runs above.

Executed commands from the supplier checkout were:

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
PYTHONPATH=scripts GITLEAKS_BINARY="$GUARD/bin/gitleaks" \
  "$GUARD/venv/bin/python" -m unittest discover -s tests -p 'test_privacy*.py' -v
PYTHONPATH=scripts GITLEAKS_BINARY="$GUARD/bin/gitleaks" \
  "$GUARD/venv/bin/python" -m unittest discover -s tests -p 'test_secrets_scan.py' -v
"$GUARD/venv/bin/python" -I scripts/privacy_guard.py --root "$RCAGENT" \
  --binary "$GUARD/bin/gitleaks" \
  --base 0d4ea572ac91260bb6d677385d3e11c05c0bd365 \
  --head 0eb59fe92b4d39982f69dac028d8c63cc0a4f911
```

`GUARD` denotes the separately installed locked tooling directory and `RCAGENT`
the exact consumer checkout. These variables are explanatory path aliases, not
additional configuration accepted by the scanner.

## Hosted receiving and limits

The supplier change must pass its actual policy, privacy behavior, composite
canary, and applicable repository checks before normal integration. The consumer
then adopts the immutable received action commit and runs its own current-head
checks. Source qualification does not establish receiving success. The supplier
and consumer PR descriptions retain exact heads, trees, run URLs, and observed
outcomes; later results do not replace the historical failed run.

The binary coverage gaps and advisory findings remain visible. A zero blocking
count must not be reported as complete privacy coverage. This bounded review
does not close the broader privacy rollout, qualify the blood-gas adapter for
clinical admission, or authorize additional data. Rollback restores the prior
consumer action pin; source artifacts and prior scan receipts are preserved.
