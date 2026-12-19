# Can a smaller CPU classifier diagnose CI failures from step names?

19 December 2026 · [#192](https://github.com/edithatogo/repository-standards/issues/192) · F06 · **No trial on v1.**

Keep the deterministic checks and saved-response comparison. Do not train
or stage this candidate. A different model cannot recover information
that the [worker input][v1] discards.

## A counterexample before inference

The [negative control][red] on [central source][central] ran two checks on
the same synthetic task, `Verify package`. Its assertion that two isolated
faults would produce distinguishable step-only states failed. To reproduce
the [experiment][probe] in a disposable public Linux job:

1. Start with `def plus_one(n): return n + 1` in `toy.py`. In a separate
   file import the function and assert `plus_one(2) == 3`.
2. Run both the [pinned Ruff][ruff] 0.14.10 check
   (`ruff check --isolated --no-cache --select F401 --output-format json toy.py`)
   and the assertion under CPython 3.15.3. Check the diagnostic code and
   assertion failure, not just nonzero exit status.
3. Add an unused `import os` only: exits **(1, 0)**. Instead change the
   addition to `+ 2` only: **(0, 1)**. Both faults: **(1, 1)**. Neither:
   **(0, 0)**. Run each variant in a fresh directory.
4. Project each single failure onto v1: both yield
   `{"step":"Verify package"}`. The rules abstain. Case IDs and question
   bindings are not features. A deterministic step-only classifier must
   give the same answer to both, so it cannot be correct on both.

For this pair, independently verifying which single check failed separates
**inspect lint** from **inspect tests**. Abstain on both, neither, missing
results or tool errors. This is a routing control, not a cause, retry
decision, model score or estimate of real-world prevalence. Keep the
examples and variants out of blind cohorts.

## One classical alternative: a random forest

We screened [ci-failure-triage][tree] at
`abbb6dd5e21cd839ab3a71bc60d1c4e64914b862`, not a hosted service.
The probe checked eight source and metadata files against their Git blob
IDs and logged SHA-256 digests. It did not fetch training rows, run
upstream code, load a model or install candidate dependencies.

- **Inputs:** [prediction][classifier] takes text and a flip rate.
  [Features][features] use infrastructure signatures and TF-IDF;
  the [pipeline][pipeline] uses logs plus either a history-derived
  rate, a cached value or a low-confidence zero. **0 of 6** frozen
  residual requests contain log text or an observed flip rate. A step
  title plus a default zero is a different experiment. Never
  send logs or add a shared cache to make it fit.
- **Labels:** the [published matrix][metrics] gives 118/125 correct on
  the author's synthetic/curated split. Two of 36 regressions were called
  `INFRA`. Neither `INFRA` nor `FLAKY` establishes a transient. The four
  labels lack distinct lint and pin classes. Do not translate the headline
  accuracy into our class metric or count these as observed retry decisions.
- **Lineage:** the [recipe][train] fits TF-IDF and 300 trees from 375 of
  500 rows (stratified, seed 42). The tree lists the generator and CSV
  (Git blobs `e1c50b07272d9197cdae54b6dc14bb3e97a70885` and
  `c1b6919b56e42b4dd39627aaf0ea79c61c512fbc`). The tree has no fitted
  bundle. The [MIT grant][license] requires notice retention. It is not
  independent evidence of row provenance or rights to a future bundle.
- **CPU:** at least two samples per leaf gives at most 187 leaves and
  373 nodes per binary tree, 111,900 nodes in all. This bounds structure,
  not installed bytes, memory or latency. The [build][build] trains on
  Python 3.11 and the loader uses joblib. Never load untrusted bundles.
  The [declared NumPy range][deps] (≥1.26, <2) had no compatible non-yanked
  [PyPI wheels][numpy] for this Linux x86-64 CPython 3.15.3 job. That
  finding does not rule out a separate runtime or establish its safety.

**Next decision:** test whether independently verified checker outcomes
alone resolve a useful set of synthetic incidents before considering another
model. Bind results to the same source, run, attempt, trusted checker and
complete check inventory. Freeze a separate protocol with equal evidence
for both arms. Leave v1, all pins and the existing retry policy unchanged.

[v1]: ../../../docs/language-maintenance-assurance.md#frozen-ci-comparison-v1
[central]: https://github.com/edithatogo/repository-standards/commit/61ada1c0c05ff9e421f76652f7a7a9a8ef60804e
[red]: https://github.com/edithatogo/repository-standards/actions/runs/50458657410/job/155692907502
[probe]: https://github.com/edithatogo/repository-standards/blob/3a1a19e217e4afc8c76ca4794d3d61a047ecc89d/.github/workflows/verify-ci-fit.yml
[ruff]: ../../../.github/workflows/python-quality.yml
[tree]: https://github.com/koutilyaY/ci-failure-triage/tree/abbb6dd5e21cd839ab3a71bc60d1c4e64914b862
[classifier]: https://github.com/koutilyaY/ci-failure-triage/blob/abbb6dd5e21cd839ab3a71bc60d1c4e64914b862/app/core/classifier.py
[features]: https://github.com/koutilyaY/ci-failure-triage/blob/abbb6dd5e21cd839ab3a71bc60d1c4e64914b862/app/core/features.py
[pipeline]: https://github.com/koutilyaY/ci-failure-triage/blob/abbb6dd5e21cd839ab3a71bc60d1c4e64914b862/app/core/pipeline.py
[metrics]: https://github.com/koutilyaY/ci-failure-triage/blob/abbb6dd5e21cd839ab3a71bc60d1c4e64914b862/data/model_metrics.json
[train]: https://github.com/koutilyaY/ci-failure-triage/blob/abbb6dd5e21cd839ab3a71bc60d1c4e64914b862/scripts/train_model.py
[license]: https://github.com/koutilyaY/ci-failure-triage/blob/abbb6dd5e21cd839ab3a71bc60d1c4e64914b862/LICENSE
[build]: https://github.com/koutilyaY/ci-failure-triage/blob/abbb6dd5e21cd839ab3a71bc60d1c4e64914b862/Dockerfile
[deps]: https://github.com/koutilyaY/ci-failure-triage/blob/abbb6dd5e21cd839ab3a71bc60d1c4e64914b862/pyproject.toml
[numpy]: https://pypi.org/pypi/numpy/json
