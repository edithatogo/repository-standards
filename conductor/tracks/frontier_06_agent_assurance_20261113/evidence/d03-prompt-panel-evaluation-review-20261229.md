# Independent D03 consumer evaluator review

Reviewer: `/root/runtime_reconciliation`; author: `/root/consumer_d03`.
Reviewed read-only in `/workspace/scratch/d0fb80ffd22f/repository-standards-panel` on 29 December 2026. Applicable AGENTS, work-package, agentic development and Conductor instructions and the existing D03 prompt/pilot protocols were inspected. No reviewed repository file was edited and no actual saved native observations or models were evaluated.

## Outcome and exact candidate

**No outstanding substantive finding in this bounded development-evaluation increment after R1 correction.** This is source/scientific-accounting review, not protected receiving, a native benchmark result or task qualification.

| File | SHA-256 |
| --- | --- |
| `scripts/issue_prompt_panel_evaluation.py` | `9e6018ee3355bf72b977874590338d30048af6ecefb8dd0fea3231d6c04bd87c` |
| `tests/test_issue_prompt_panel_evaluation.py` | `e9117810d10a549067a666b71513eec8a1cbf3596669a47396565a5e318ed050` |
| `conductor/tracks/frontier_06_agent_assurance_20261113/d03-prompt-panel-evaluation-20261229.md` | `12079e0cc16b18485e6f82d997d34a7f42cf0b145911e4bf9b30514b2d5e02a5` |

## Finding resolved

R1: part-level failed/invalid status correctly excluded all rows from scoring, but the derived counts obscured original missing, unattempted, refused and other row-status distinctions. Those statuses survived only in the retained wrapper, while the documentation claimed separate counting.

The author preserved fail-closed scoring and added each part's complete eight-category `input_status_counts`, with `counts_kind: effective_scoring_eligibility` labelling the existing counts. The mixed-status failed-part regression retains the original 256-slot denominator and distinct input statuses while all 256 slots remain excluded from scoring. Documentation now states this distinction. Re-review confirmed the repair without changing resource, execution or admission gates.

## Checked scientific and interface boundaries

- Reuses the existing cohort, native normalizer, exact-argmax probability projection, advisory triage, multiclass Brier and paired maintenance evaluator. Brier remains the original 0–2 definition.
- Rechecks all four frozen plan hashes and request/option insertion order. Native consumer revision, pilot source bytes and scoring component digests are pinned. The evaluator-source and order-preserving input-object digests are separate from original file/archive identities.
- Retains the original 14 D03 cases, four controls and ten residual requests/111 answers per full panel. The distinct pilot retains 16 families, 64 candidate pairs, 12 positive families and four no-match controls; the four ranker panels contain 256 planned score slots.
- Failed supervision admits no scores. Original input statuses remain visible alongside scoring eligibility. Explicit policy fallback abstention does not become a valid model response, and actual missing observations remain missing.
- Uses exact Decimal score comparison and stable original-index ties. Producer bridge `saved_rows` invokes the existing `wave.verify_logits` check before a validated rank row can support a passed part. The consumer does not claim to authenticate execution or convert raw margins into calibrated probabilities.
- Requires all four candidate observations for a family's ranking. Rank-one/MRR/binary-nDCG apply only to the twelve positive families. The four no-match controls have no ranking-quality score. Within-pool ordering is not retrieval recall or proof that a match exists.
- Preserves the 0.95 Liquid proposal threshold. Only a unique ranker winner already proposed by Liquid can be confirmed. Ties, missing results or disagreement cannot introduce a proposal. This four-candidate analysis is explicitly a research simulation rather than the operational three-candidate cascade.
- Family-level paired bootstrap summaries retain within-family dependence, use observed complete pairs, report full-cohort unknown-outcome bounds and disclose post-collection exploratory specification, unverified independence, multiplicity limitations and possibly degenerate intervals. No equivalence or qualification claim follows.
- Preserves original resource objects and reported durations. It does not infer human review time, energy, cost, throughput improvement or a true memory peak from model call timing.
- Original D03 P00 replay is explicitly `not_supplied` and is not pooled with the new wave. Independent labels, group-disjoint qualification holdout and task/deployment admission remain open.

## Independent verification

Observed local interpreter: **Python 3.12.16**, in the existing models_lang environment. From the isolated consumer snapshot:

```sh
PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH=scripts:/workspace/scratch/d0fb80ffd22f/models_lang/src \
/workspace/scratch/d0fb80ffd22f/models_lang/.venv/bin/python -B \
  -m unittest discover -s tests -p test_issue_prompt_panel_evaluation.py -v
```

The first frozen candidate passed 21 authored fixture tests. After R1 repair, the same focused module passed **22 tests in 2.470 seconds**. `git diff --check` was clean, and post-test hashes matched the frozen candidate above. Tests construct authored software fixtures and exact plans; no actual native-result analysis or expanded campaign was performed.

Repository Standards' mandated **Python 3.15.1 full policy suite**, applicable hosted checks, exact candidate/received commit identities, protected merge and post-merge checks remain separate. The producer must pin the evaluator only after that receiving boundary, then run substantive saved-native evaluation in the reviewed hosted workflow and preserve its wrapper/import evidence through the appropriate intake profile.
