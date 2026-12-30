# D03 actual receiving checksum review — 30 December 2026

## Observed failure and source derivation

The original [models_lang privacy job](https://github.com/edithatogo/models_lang/actions/runs/52572641036/job/162668460855)
reports one `generic-api-key` detection, zero reviewed and one blocking finding.
It belongs to the actual sole-parent receiving commit
`8284121a5d3799e1cb4a7e7744a7d2eb3fa71fe2`, whose parent is
`35af8227bc62824fd2170e3965dbfaaa98e7fe7c` and tree is
`393110bf3b89666db8817a2acd7937bd4419fa2b`. The failed job remains historical
evidence; the candidate does not rerun or replace it.

The finding is line 884 of
`conductor/tracks/qualification-system_20261229/evidence/native-d03-52557266059/d03-native-52557266059-independent-verification.json`.
The complete 39,480-byte receipt is identical to the originally reviewed
introducing receipt, Git blob `be3957fca31c9a183cb65275c0d7c7f24c02d301`.
The field is in its producer source inventory. Hashing the exact 23,716 bytes of
`training/decision_models/liquid_prompt_tokens.py` at the pinned parent reproduces
that field; hashing the UTF-8 hexadecimal value reproduces its registered
fingerprint. The public source blob is
`4999d9885aa8e75d9296b6bf21a2bd175622738f`.

This identifies a source-content checksum through its reproducible derivation.
Public visibility by itself is not used to classify a value as nonsecret.
No credential was used or tested. The original receipt, model observations,
negative results and earlier privacy decisions are unchanged. The
[sanitized verification record](models-lang-d03-receiving-review-20261230.json)
binds the exact source, finding, scanner and conservation observations.

## Narrow change and conservation

The original introducing-commit review and explicit two-parent merge-copy proof
do not cover this sole-parent squash. This candidate appends one exact tuple of
actual commit, path, rule, line and matched-value digest. It adds no merge-copy
binding and does not admit a future commit, changed line, changed value, staged
input or unreviewed adjacent finding.

Current producer base is `6874349bd7089e488f40b107d9d3417fb01d1788`.
Its 451-entry registry already occupies the complete 311,296-byte allowance after
separate received GL-KVM work. All 451 parsed records, their order and every
quoted string token remain unchanged. Compaction removes only 884 whitespace
bytes within existing object indices 51–100; 401 prior object texts are identical.
The one addition occupies 872 bytes, leaving 452 records and 311,284 bytes under
the unchanged 304 KiB cap. The 15-entry, 16,275-byte copy registry is byte-identical.
Scanner rules, matcher, source-preimage limit and both registry caps are unchanged.

All 12 action, installer, lock, builder, scanner, configuration, licence and
Presidio-review inputs remain byte-identical to the consumer's existing
`b1b84b5fe892f0646165605695c799158357ba30` action pin. Only the exact findings
registry differs in the action's runtime inputs. The intervening GL-KVM records
and this single addition remain distinct reviewed decisions. Unrelated central
maintenance source is outside the action's runtime closure.

## Author validation and receiving boundary

The new four-test regression initially produced three expected failures and
one source-verification pass. The new tests and existing D03 source suite then
passed 12 native tests with zero skips on Python 3.15.1 and checksum-verified
Gitleaks 8.30.1. The actual received commit range produces 1 detected / 0 reviewed /
1 blocking when this exact review is withheld, and 1 / 1 / 0 with it. Existing
native controls retain exact-coordinate, staged-input, whole-file, ordinary
squash and unreviewed-neighbor rejection behavior.

The broader native scanner, exact-line registry and D03 suite passed 60 tests
in 49.153 seconds with zero skips. This overlaps the preceding 12-test result;
the counts are not additive. Exact-base changed-path preflight passed all
applicable checks on the six paths. Staged Gitleaks detected no findings.

The documented complete policy command ran 5,093 tests in 328.144 seconds:
4,934 passed, 156 skipped, two failed and one errored. All three unsuccessful
tests belong to the unchanged `test_offline_dlp_socket_contract` module. This
executor denies creation of Unix sockets with `PermissionError: EPERM` before
`server_bind`; the same six-test module reproduces the three results in
isolation. No test or guard was weakened, skipped or changed for this limitation.
Complete hosted policy execution on a capable runner remains mandatory.

A separate `--full-history` check traverses all locally reachable refs, using
`--all --full-history --diff-merges=first-parent`. It returned 202 detections,
89 reviewed and 113 blocking occurrences. All remaining occurrences belong to
112 distinct fingerprints at the earlier received PR89 squash
`f07555443d26459ffb6412c210e59b44034e4f63`, line 1 of
`conductor/tracks/qualification-system_20261229/evidence/d03-intake-20261229/native-run.json`.
That commit is an ancestor of current main. This historical file requires its
own source-based review; it is not covered by this one-occurrence addition.
The public summary is truncated while these aggregate counts cover the full
scan. The repaired push-range result does not establish full-history cleanliness.
The 308,101-byte losslessly compacted registry leaves 3,195 bytes under its
unchanged cap, insufficient for 112 further exact review entries. Representation
or capacity changes require a separate reviewed work package.

Reproduce with a complete models_lang source checkout containing both the actual
receiving commit and the original introducing commit `9ee8170fe894ae5a2f21363f16d04560de5c098c`:

```sh
PYTHONPATH=scripts:tests \
GITLEAKS_BINARY=/absolute/path/to/verified/gitleaks \
MODELS_LANG_D03_REVIEW_SOURCE=/absolute/path/to/models_lang \
.venv/bin/python -m unittest \
  test_secrets_models_lang_d03_receiving_review \
  test_secrets_models_lang_d03_source_review -v
```

These are newly executed author observations. The previous execution worktree
was unavailable; its frozen patch and incomplete review have not been recovered
or claimed as this candidate's evidence. Independent review of this exact
candidate, complete applicable offline/hosted policy gates and ordinary protected
producer receiving remain required. The consumer may adopt only the actual
received producer commit and must obtain its own fresh privacy check. Consumer
D03 evaluator pins do not change. No scientific, model, device, release or
deployment acceptance follows from this privacy disposition.
