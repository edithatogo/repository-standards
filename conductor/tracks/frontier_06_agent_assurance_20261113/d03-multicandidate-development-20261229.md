# D03 multi-candidate development pilot and evaluation protocol

Status: authored synthetic development fixture; no independent adjudication,
locked holdout, new inference, policy modification or operational qualification.

## Why this increment exists

The received prompt panels in #763 describe matched native and generative
experiments. The actual Liquid D03 replay (producer run 52467004338 and
consumer run 52468582497) imported ten responses and 111 answers, but no case
was eligible for the conditional reranker. That is an observed zero-eligible
cascade. The Qwen functional run 52462073969 is a different authored fixture;
its three valid scores cannot be paired with D03 decisions.

The [pilot inputs](../../../tests/fixtures/d03-multicandidate-pilot/inputs.json)
provide sixteen benign synthetic query families, each with four fixed candidates.
Twelve families have a proposed same-outcome match and four have no proposed
match. The positive positions are balanced (three per slot). The examples are
ordinary documentation/maintenance requests, not actual issues or adversarial
security cases. Each family is a unit; four candidates or repeated prompts
do not create four independent cases.

The [draft reference](../../../tests/fixtures/d03-multicandidate-pilot/draft-reference.json)
is intentionally separate from inputs. Its labels are author proposals, not an
independent reference. Do not pass it to a model as context. The accompanying
offline inventory test verifies the denominator, separation and balance. It
makes no claim about task correctness. No model requests were made for this
pilot.

## Label and analysis protocol

- Freeze query text, candidate inventory and source-family identity before
  adjudication. Reviewers label each pair independently without model scores.
  Distinguish same requested outcome at the same scope, related but distinct,
  broader/narrower work, unrelated, and genuinely indeterminate. A proposed
  reference is never an independent label. Resolve disagreements explicitly;
  retain indeterminate outcomes and their count.
- D03 and this exposed pilot are development material. Construct separate
  family-disjoint calibration and locked evaluation sets; do not split
  permutations, paraphrases or related issues across sets. Freeze labels,
  comparison roster, acceptance bounds and statistical analysis before opening
  locked results. All model and prompt selection happens on development.
- First wave: historical P00 versus P01/P02/P03 for ordinary category and
  completeness wording. Change one semantic factor at a time. Compare
  P04/P05/P06/P09 later; require separate applicability labels for P07.
  Keep existing safety, authority and operational gates unchanged. No
  experimental optimization of abuse/security decision gates is in this pilot.
- Compare native and structured generative models using identical question
  meanings, source families, output labels and planned denominators. Keep
  native probability metrics separate from discrete answers. Preserve
  unavailable, invalid, timeout and abstention observations.
- For ranking, compare R00–R03 and the incumbent lexical retrieval baseline
  on identical candidate inventories after independent labels are received.
  Report retrieval recall at a fixed k separately from ranking MRR and nDCG.
  On no-match cases report false duplicate suggestions separately; ranking
  among irrelevant candidates cannot establish that a match exists.
- Report the full-cascade and eligible-only denominators. In the operational
  policy arm, a zero-eligible result is complete without a second model call.
  A separate research-only ranker arm may score fixed benign labelled
  candidate sets under its own reviewed condition; it does not override an
  upstream abstention or authorize issue mutations.
- Use family-level paired uncertainty and predeclared primary metrics; for
  example report paired difference in correct disposition and reviewer burden,
  selective risk/coverage, native Brier and log loss where defined, rank
  quality, failure rate, latency, memory, tokens and observed cost. Report
  intervals and missingness instead of interpreting small denominators as
  proof. A zero-error one-sided exact 95% upper bound below 5% would require
  at least 59 independent negative cases for that specific error denominator;
  this is an illustrative sample-size constraint, not an approved acceptance
  threshold. Do not infer population accuracy from this small pilot.
- Each actual new run needs an exact reviewed model, runtime, prompt/rendering,
  resource and rights condition. No change to existing allowlists, no
  unrestricted workload, paid fallback, live issue data, security operations,
  or writer/merge/closure authority is introduced. A functional result is
  not task qualification.

## Cadence observation

The central local-agent-maintenance workflow was active at cron 43 0,12 * * *
(10:43 and 22:43 Australia/Brisbane) when inspected on 29 December. The inspected
100 natural scheduled runs included only one matching successful run 52404089585.
Configuration is verified; sustained twice-daily delivery is not. Do not count
manual, push or PR checks as natural schedule receipts, or attribute that
run to an unverified slot. Continue retaining exact event and source receipts
through the existing SM02 observation unit.

## Next acceptance boundary

Receive the fixture/test through ordinary source checks. Independent adjudication
and compatible runtime/rendering qualification remain separate prerequisites.
The test verifies authored construction only; no new decision or reranker
observations, calibration, quality estimate or operational admission are
claimed.
