# Independent software and operational review

## Initial decision and snapshot

**Changes requested for two interface gaps. No blocking finding in the additive Models Lang evidence, intake or functional-record receiving material.** This initial review predates the announced repairs; any later recheck must supersede it explicitly.

Repository Standards base: `6874349bd7089e488f40b107d9d3417fb01d1788`. Models Lang base: `8284121a5d3799e1cb4a7e7744a7d2eb3fa71fe2`.

| Initial new source in Repository Standards | SHA-256 |
| --- | --- |
| `scripts/issue_prompt_registry.py` | `550de2ad861bafcfbe90aeafd42c2cb742ecd236d037fe90c8c4ac2af4127523` |
| `scripts/issue_prompt_calibration.py` | `90184cc2233e6017dc19ad9129de6bd8af7dc575d136261c6a935077b1ce2911` |
| `profiles/issue-prompt-registry-v2.json` | `fdb1ddd27389a01197c59d232b9b1aaf5b4c19d799dfd7bbac8d2c794c81a143` |

Read the applicable `repository-standards/AGENTS.md`; no applicable additional file was found in Models Lang or the workspace ancestry. No source, benchmark, evidence or workflow file was edited by this reviewer. This report is the only durable review output.

## Findings

### SW-1 — P2: completeness arms accept absent or incompatible target questions

**Location:** `/workspace/scratch/68392748755f/repository-standards/scripts/issue_prompt_registry.py`, `_completeness` and P03/P13 in `_requests`.

The helper updates any matching question name without verifying a binary `noul` primitive, and succeeds when no matching completeness question exists. P03 components also accept a matching name of the wrong primitive before replacement. Generic request validation therefore does not establish compatibility with the named experiment.

**Offline proof:** From `tests/test_issue_prompt_registry.py::request()`, keep only the original category question. P03 and P13 both render successfully and return the unchanged questions. Separately, replace `complete_bug` with a copy of the category choice question: P03, P13 and P15 accept it and apply binary completeness wording to a category-choice answer domain.

**Impact:** A future paired comparison can record an implemented arm with an absent manipulation or incompatible answer primitive. Current execution and promotion remain disabled.

**Repair:** Require an applicable known completeness target for P03/P13, validate target primitives before rewriting, and add negative tests for absent and mistyped targets. Combined rubric arms should validate every completeness target they actually change. Refresh implementation and variant identities after repairs.

The prompt-framework writer subsequently reported a repair; it is not included in this initial verdict.

### SW-2 — P3: malformed calibration artifacts escape the bounded error contract

**Location:** `/workspace/scratch/68392748755f/repository-standards/scripts/issue_prompt_calibration.py`, `_artifact`, `apply`, `evaluate`, and `main`.

Artifact validation checks a digest and selected fields but not the complete shape before later indexing. A content digest is not a schema check. The CLI catches `ValueError` and `OSError`, so malformed self-consistent artifacts can instead produce unhandled exceptions.

**Offline proof:** Fit only the inert fixture from `tests/test_issue_prompt_calibration.py`. Copy the artifact, remove `labels`, recompute its digest with `_digest`, and call `apply` on a synthetic binary vector: `KeyError: 'labels'`. Setting `identity` to an empty list with a recomputed digest gives `AttributeError: 'list' object has no attribute 'get'`. Null `fit_case_ids` is not rejected by the shared artifact validator during `apply`.

**Impact:** Invalid imported artifacts do not consistently receive the predictable contract rejection. They fail closed; this is an error-handling and reproducibility issue rather than an authority escalation.

**Repair:** Validate the complete artifact schema, identity, labels, fit-population identifiers, counts and parameters before use; return bounded `ValueError` reasons. Add API and CLI regressions. The integrator reported that this is being repaired.

### Statistical-review overlap

Code inspection also found that `_rows` permits `label: null`, while `_report` counts any accepted prediction against null as wrong. This was reported to the integrator; its statistical reviewer independently owns that finding and repair. It is not counted as a third software finding here.

## Completed verification

### New Repository Standards behavior

On Python 3.15.1, ran:

```sh
PROMPT_PANEL_COLLECTION=/workspace/scratch/68392748755f/models_lang/conductor/tracks/qualification-system_20261229/evidence/prompt-receiving-20261230/run-52736793503/collection.json \
PYTHONPATH=scripts:tests .venv/bin/python -B -m unittest \
  test_issue_prompt_registry test_issue_prompt_calibration -v
```

**All 33 tests passed**, including the normally optional historical P00 test. The exact historical collection hash and all ten retained request hashes matched. Additional negative probes used inert fixture inputs only. No native response scores were computed.

The registry preserves its historical compiler and uses a distinct namespace. Deferred P07/P09/P10/P11 reject rendering. Family compatibility blocks the Jev/Nemotron adapters and incompatible reranker/decision combinations. Qwen output is labelled as a logical body with ranking-score semantics; generated labels are not native probabilities. Native token counts remain unknown. Execution, promotion, write and policy-application flags remain false.

Calibration tests cover missing/invalid/unavailable/refused/abstained planned denominators, calibration-only fitting, fit/evaluation case-family-input overlap, ties, existing holds, identity integrity and score-kind separation. No tests were represented as native performance evidence. Statistical fitting and metric design have a separate review.

### Models Lang receiving

Direct file checks and existing read-only contract functions established:

- All **66** receiving-manifest entries match their sizes and SHA-256 values. There are no unlisted preserved files other than the manifest itself.
- Original and fresh historical replay ZIPs contain the same **17** member names, with identical internal bytes. Their distinct container hashes are preserved.
- Both new catalogue report hashes match. Existing `consumer_evaluation.load_intake` accepts both as `review_only`, with `qualification_admitted: false`.
- All **20** original qualification records are unchanged from HEAD. Exactly **four** records are appended. All **24** records pass existing `qualification.load_registry`; the generated dashboard equals `render_dashboard` output byte for byte.
- Every evidence reference in the four additions hashes correctly. Their observed/planned cases are 20/20 base, 20/20 rubric, 64/64 pairs and 256/256 ranking, with zero independent groups and no quality metric or approval.
- Terminal cgroup peaks match the archived supervision records: base 1,427,025,920 bytes; rubric 1,434,259,456; pairs 1,194,668,032; rank 2,774,614,016. All four archives record passed terminal verification and confirmed cleanup. These are archived workload observations, not new local measurements or general hardware claims.

Receiving prose separates functional execution, development comparisons, independent qualification and deployment. It retains failed-wave history, says no calibrator was fitted, and makes no new-inference claim for replay/receiving. The reviewed diff introduces no workflow, allowlist, native runtime, paid runner or policy-threshold change.

## Limits and remaining gates

No model inference, new native tokenization, saved-native-response scoring, native-data calibration, Actions dispatch, permission/protection change, publishing or merge approval was performed. Current GitHub run status and administrative protection settings were not independently re-authenticated; the review verifies preserved local evidence and its existing intake contracts. Live receiving remains with the integrator.

The benchmark/adjudication process and literature have separate reviewers. The initial dataset test file was read; the in-progress benchmark build was not treated as a completed test target. Pending integration-document links were intentionally not failed solely because their writer was still working.

The full offline gate, exact repaired-head tests, independent repair review and applicable hosted receiving checks remain required. The 33-test result applies only to the initial source identities above.

## Repair recheck 1: completeness renderer

**SW-1 closed** for `scripts/issue_prompt_registry.py` SHA-256 `5abcf852cb922179f0adc06b5e27ee3d7fd1d32373bc0b93fb970a9eb01adcfb` and its refreshed manifest identities.

The shared helper now requires at least one known completeness question for P03/P13, checks the `noul` primitive before rewriting, and returns the exact affected names. P13 appends its evidence wording only to those names. P15 can still perform a genuine category-only rubric change and validates every known completeness question present. Unknown `complete_custom` instructions remain untouched.

The reviewer independently reran all **22 registry tests**, including the exact historical P00 collection check, and all passed. New tests cover absent targets, wrong primitives across component/holistic/evidence/combined arms, and preserving unknown question instructions. Historical source was not edited. SW-2 remains pending a separate calibration repair recheck.
