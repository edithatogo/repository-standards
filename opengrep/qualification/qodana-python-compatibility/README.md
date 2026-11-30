# Python wildcard-selector compatibility and diagnostic integrity

The requested upstream revision remains
`ef50bd41b9200455901676fa816c9597e5b3b3a0`. Original rule files, licence bytes
and the Python-only manifest are unchanged. This record qualifies a temporary
derivative of `python_exec_rule-linux-command-wildcard-injection` and the
provider's handling of scanner diagnostics.

## Observed defect

The original rule places its function selector in an unsupported top-level
`metavariable-regex` mapping. Native core 1.33.1 and standalone 2.0.0 warn that
the field is ignored while returning all expected IDs, complete targets, zero
JSON errors and a successful exit. The 1.33.1 standalone wrapper does not emit
that warning in the retained control. Both prior provider runners discarded
stderr, so their JSON-only receipts did not establish complete rule interpretation.

The original SHA-256 is
`c78b58400f82dfb4b16f6d84549d0a587fc7ee00323159fdbee87e7991deb045`;
the qualified temporary derivative is
`1af468e26295af00a2d736207de6550d972f9c031471832772e67cc713f71b5e`.
The original and derived Git blobs are recorded in [the frozen transformation](frozen-transform.json).

The derivative puts a valid `$X` regex condition inside only the `os.$X`
alternative. The separate `subprocess.Popen` branch, shared `$CMD` constraint,
negative `os.spawnvp` context and every other parsed field remain intact.
The original regex remains unanchored. This implements inferred selector intent;
it is not equivalence to an engine that ignored that selector.

## Executed matching controls

The [main receipt](receipt.json) embeds all 18 exact literal source strings,
their hashes, commands, binary identities, outcomes and raw-report hashes.
These inputs were read by scanners and were never imported or executed.

| Engine | Loaded rule IDs | Targets | Positive matches | Negative nonmatches | Analysis errors / skipped rules |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standalone 1.33.1 | 1/1 | 18/18 | 13/13 | 5/5 | 0/0 |
| Standalone 2.0.0 | 1/1 | 18/18 | 13/13 | 5/5 | 0/0 |
| Native core 1.33.1 | 1/1 | 18/18 | 13/13 | 5/5 | 0/0 |

The five named `os` methods each matched both wildcard forms; `Popen` with
`shell=True` matched both. Unselected methods, non-wildcard arguments,
`shell=False` and the excluded context did not match. The original regex-prefix
case also matched. All processes exited zero, and no derivative emitted an
ignored-field warning. Parsed YAML comparison showed only the intended selector
placement/schema change. This bounded evidence does not establish general
vulnerability sensitivity or specificity.

The scratch orchestration and parsed-YAML comparison used Python 3.12.14 and
PyYAML 6.0.3; the three actual engine executables and their hashes are explicit.
Provider validation uses its separate qualified repository-local CPython 3.15.2.
The harness initially expected a CLI-only severity field in native JSON; it
was corrected and finalized against the unchanged raw reports without rescanning.
That correction is disclosed in the main receipt.

## Diagnostic gate

[Actual diagnostic-gate results](diagnostics-gate-receipt.json) reject the
original native and 2.0.0 warning. Only two exact, version-bound option notice
texts are permitted: the internal `--x-` notice on both CLIs and the ineffective
`--disable-version-check` notice on 2.0.0. They are counted in receipts.
Unknown, altered or appended warnings fail. Normal INFO paths containing words
such as `error` are not mistaken for diagnostic levels. ANSI and numeric elapsed
time prefixes are framing, not exceptions to the exact notice text.

Both entry points inspect bounded scan and version stderr before issuing a
receipt. Structural/source binding remains necessary because standalone 1.33.1
did not emit the original warning. Unit regressions require otherwise valid JSON
plus an ignored-field warning to fail, and preserve temporary-report cleanup.

The original rule and derived controls' stderr and individual aggregate receipts
are retained here. Raw reports were hash-verified during review; their hashes
remain in the receipts. Source strings can be materialized from
[input-cases.json](input-cases.json) for reproduction, and temporary rule bytes
are produced by the shared staging helper. No executable control files or
application findings are added to the repository.

Fresh all-profile and full policy validation results follow below. Earlier
receiving receipts remain historical; each consumer must advance to the
corrected immutable provider and obtain fresh execution evidence.

## Final provider validation (30 November 2026)

All eight profiles completed on both standalone engines: **393/393 IDs and
9/9 tracked benign source files**, with zero advisory matches, JSON errors or
skipped targets. The 1.33.1 receipt records eight exact option notices; the
2.0.0 receipt records sixteen. The separate Python entry point completed
**68/68 IDs and 1/1 target** on both versions, with zero matches or errors and
zero/one accepted notices respectively. All four aggregate receipts are
retained beside this record; the empty external stderr logs show that the
qualified runners emitted no unhandled diagnostics.

Full policy validation with repository-local CPython 3.15.2 reported
**745 tests, OK, with 38 declared capability skips** in 9.002 seconds. The
focused Qodana suites passed all 29 tests. An independent read-only review of
the final five implementation/test/manifest files found no concrete regression;
it did not run tests and is not human approval or merge authority.

The full manifest SHA-256 is
`9a3be44a7c0f48e6220784fcc303bcbe54e4cfbd1e55f7826676f7689298993b`.
The old Python manifest and all 393 original rule and licence bytes remain
unchanged. The source strings for this all-profile sweep are in
[all-profile-inputs.json](all-profile-inputs.json).

| Evidence file | SHA-256 |
| --- | --- |
| [qodana-sweep-1.33.1.json](qodana-sweep-1.33.1.json) | `672a4881b934c67b3186809088c946084b9b1e776539fe08ce4955718bea02a0` |
| [qodana-sweep-2.0.0.json](qodana-sweep-2.0.0.json) | `98d0c54590660f03ead60794ebafd52be51118a537582bdd7abc4c39f374b986` |
| [qodana-legacy-sweep-1.33.1.json](qodana-legacy-sweep-1.33.1.json) | `b8eb25e2cded1eb93b5431f43629c0289f4c5e9179a2bbd4ecfcfdf5725c6941` |
| [qodana-legacy-sweep-2.0.0.json](qodana-legacy-sweep-2.0.0.json) | `0024c2124de2d807333dd95e7a7a7726ea3150fd9ef5dc59434443a1e0d45ce0` |
| Full policy scratch log | `ef3fa3537e4c50f466516162d369dfdbf7914ab9010eeac4871681a19d03f911` |
