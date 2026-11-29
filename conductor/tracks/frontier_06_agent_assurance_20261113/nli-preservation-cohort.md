# F06 — frozen synthetic requirement-preservation comparison

Refs #192, #196, #203, #212, #220. Independent of the held benchmark workflow,
runtime and registry lanes. Do not duplicate the existing #196 timeout correction
(review commit 7a75e4b60a26a823eefceb20a2843c10a543b9df) or activate inference.
This increment introduces actual deterministic comparator measurements rather than
another inference service or promotion contract.

## Cohort and protocol

The public synthetic fixture tests/fixtures/nli-preservation-v1.json contains
48 analyst-authored source/candidate requirement pairs in eight families.
Each family has exact, paraphrase, contradiction, weakening, strengthening and
unrelated cases. Two equivalences and four non-equivalences per family. Label
means bidirectional semantic preservation for this diagnostic, NOT operational
merge safety; even a genuine stronger requirement is non-equivalent. The
development families are checks, privacy, retry and review. The evaluation
families are provenance, rollback, retention and scope. No normalized complete
text or family is shared across groups. Distinct families reduce obvious
cross-split reuse, but are not independent random observations. The public
evaluation split is an initial regression diagnostic, not a secret held-out
test or independently adjudicated reference. Do not use it for model tuning.
Create a genuinely independent sequestered cohort before making comparative
safety/generalization claims. Retain this fixture unchanged once frozen; use
a new version for further cohorts.

Run python scripts/nli_preservation_cohort.py with no arguments. Exact text
matching is the baseline. Lowercased alphanumeric token-set Jaccard >= 0.8
is a predeclared diagnostic comparator, not an entailment or authorization
rule; threshold was not fitted to either split. Reuse the existing paired
evaluator for decision coverage and false acceptance/rejection. All resource
measures unknown, not zero. Canonical whole-fixture SHA-256:
c6d9af358547ee6a6a7deedf5b464091f5d624b55947c72847cd7fc7349f37df.

Actual local deterministic results, 29 November, Python 3.13.5:

| Split | Method | Correct / 24 | False accept / 16 | False reject / 8 |
| --- | --- | ---: | ---: | ---: |
| Development | Exact | 20 | 0 | 4 |
| Development | Lexical | 19 | 1 | 4 |
| Evaluation | Exact | 20 | 0 | 4 |
| Evaluation | Lexical | 18 | 2 | 4 |

The lexical method adds no improvements and three regressions across these
related cases. This does not establish real-world rates or superiority over
other retrieval methods. Zero false accepts for exact match on 16 evaluation
negatives cannot establish operational safety.

## Qualification

Initial missing-module RED, then all six focused methods passed, compileall
passed. Exact local Git blobs: code 78e058f7070c7b4fe2f0fb5e4ed8984345563662;
tests 07fe926b4aac2883267581b4de58cc4b58683fcd; fixture
634e7d7a8de4013d52f65211e3c9bdf28a276acd; reused paired evaluator
439044bfb1be025ecc52f6c8178a07388385ecfa. Full local policy unavailable:
direct network and required CPython 3.15.2 unavailable in this workspace.
Require current hosted suite and independent review. No new model run, model
download, rights/admission, actual independent labels or promotion/write authority.

Next: independently adjudicate a larger, genuinely held-out cohort and freeze
threshold/calibration policy using development data only. Reuse the #219
locked runtime and #220 exact asset metadata, complete actual asset and rights
checks and the distinct #196 security review. Compare both models on exactly
the same case identities in both directions, expose only source/candidate
text to inference (no labels or kind), retain raw scores and abstentions,
report per-family errors and resource measures with uncertainty. No model
evaluation until the existing security and admission gates permit it.
