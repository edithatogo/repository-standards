# Independent software repair recheck

## Verdict

**SW-1 and SW-2 are closed for the source identities below. No remaining blocking software finding was found in this bounded recheck.** This supersedes the pending repair status in `review-software.md`. It does not replace the separate statistical review, full repository gate or hosted receiving checks.

| Rechecked file in Repository Standards | SHA-256 |
| --- | --- |
| `scripts/issue_prompt_registry.py` | `5abcf852cb922179f0adc06b5e27ee3d7fd1d32373bc0b93fb970a9eb01adcfb` |
| `scripts/issue_prompt_calibration.py` | `d06fc925cdf5fd86a5c445eb3d0d2bb424e4fb9c277372e174db89353b71caa3` |
| `profiles/issue-prompt-registry-v2.json` | `89313d996d3542c560316436d22d2e6335b147c8c80d4231d72d9ea6ed625037` |

## Repair verification

### SW-1: completeness prerequisites — closed

The registry still rejects absent applicable questions for the dedicated P03/P13 experiments, validates the `noul` primitive before rewriting any supported completeness target, and modifies only known question names. The P15 category-only change remains meaningful and validates completeness primitives when present. Implementation and variant digests validate against the repaired source. Historical P00 bytes remain intact.

### SW-2: calibration artifact validation — closed

`_artifact` now checks the complete top-level field inventory before indexing, validates a self-consistent digest, verifies identity and domain shape, checks fit-population lists/counts/class support, and enforces experimental authority flags and method parameters. Its repaired validation paths consistently produce bounded `ValueError` reasons for the original reproductions.

Independent synthetic API and CLI probes returned:

| Malformed self-consistent artifact | API result | CLI result |
| --- | --- | --- |
| Missing `labels` | `ValueError: artifact_contract` | Exit 2, `calibration: artifact_contract` |
| `identity: []` | `ValueError: artifact_contract` | Exit 2, `calibration: artifact_contract` |
| `fit_case_ids: null` | `ValueError: artifact_population` | Exit 2, `calibration: artifact_population` |

These probes used the existing inert synthetic fixture, recomputed the artifact digest to test schema validation rather than simple corruption detection, and did not use native observations. Temporary probe files were removed automatically.

## Test evidence

Executed with Python 3.15.1:

```sh
PROMPT_PANEL_COLLECTION=/workspace/scratch/68392748755f/models_lang/conductor/tracks/qualification-system_20261229/evidence/prompt-receiving-20261230/run-52736793503/collection.json \
PYTHONPATH=scripts:tests .venv/bin/python -B -m unittest \
  test_issue_prompt_registry test_issue_prompt_calibration -v
```

**Result: 41 tests passed — 22 registry and 19 calibration tests.** This includes all ten original P00 request identities, the completeness repair regressions, malformed-artifact regressions, missing-response denominators, native-score exclusions, calibration isolation and overlap rejection. The new logistic-boundary/interior, missing-reference and single-evaluation-partition tests also passed; independent statistical acceptance remains with that reviewer.

Local Markdown links in `docs/issue-prompt-calibration.md` and `conductor/tracks/frontier_06_agent_assurance_20261113/prompt-qualification-20261230.md` were resolved against their actual directories; none was missing. External links and current hosted status were not re-authenticated in this bounded pass.

## Scope and limits

This recheck was read-only apart from its review reports. No source, benchmark, model permission, workflow or evidence file was edited. No native model inference, new tokenization, saved-native-response scoring, native-data calibration, Actions execution or spend occurred. The clean Models Lang preservation/intake/catalog checks from the initial review remain a separate recorded result; they were not rerun here.

The full offline suite was still owned by the integrator, and the separate statistical recheck was in progress. Passing these bounded checks does not grant model execution, task qualification, policy change, deployment or merge authority.
