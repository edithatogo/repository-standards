# Implementation and receiving plan

- [x] Read current central authority and inspect existing script/test conventions.
- [x] Define the delivery, path, context and evidence contract.
- [x] Write behavioral tests first and observe the missing-module failure.
- [x] Implement the offline resolver and validate 36 behavioral tests locally.
- [x] Run the pinned Python 3.15.2 full central suite and applicable checks.
  - *Observed evidence (26 December 2026):* At merge time, hosted `policy-gate.yml` runs passed on **CPython `3.15.2`**: `#406` (`headSha` `e7d5680ec18d5b2748381f5a60f770db4eacf015`) [run 48479283026](https://github.com/edithatogo/repository-standards/actions/runs/48479283026) (job `148922520597`: `2108` tests in `118.568s`, `OK (skipped=42)`; `CodeQL`, `zizmor`, `validate-policy`, `community-standards`, and `privacy-and-secrets` succeeded) and `#438` (`headSha` `80f56f50e4149f3dcacb6e89025068c0d61a281a`) [run 49053591615](https://github.com/edithatogo/repository-standards/actions/runs/49053591615) (job `150888151097`: `2341` tests in `116.414s`, `OK (skipped=52)`). Later interpreter pins differ and are **not** `3.15.2`: `#591` push [run 50461874220](https://github.com/edithatogo/repository-standards/actions/runs/50461874220) on `724e194448b56edec31b384528c1d054eb419a7e` ran **CPython `3.15.3`** (`modules=290/290 tests=3595 failures=0 errors=0 skipped=79`), and current `main` (`.github/workflows/policy-gate.yml` now pinned to **CPython `3.15.1`**) passed push [run 51930416108](https://github.com/edithatogo/repository-standards/actions/runs/51930416108) on `d6af91bafc69b41fff95175468e46a078c0381f5` (`modules=316/316 tests=3939 failures=0 errors=0 skipped=106`) and [run 51931782699](https://github.com/edithatogo/repository-standards/actions/runs/51931782699) on `55b95ffb9e0589f5b027f1ee36c95f82b3e37324` (`modules=317/317 tests=3956 failures=0 errors=0 skipped=115`, covering all `317` `tests/test_*.py` modules including `test_work_packages.py`). Local `.venv` (Python `3.12.16`): `test_work_packages` `42/42` OK.
- [ ] Independently review exact candidate and consumer integration.
  - *Status (26 December 2026):* Kept open; `qualification.json` records local contributor review on pre-commit hashes, while automated GitHub reviews did not yield a clean exact-final-head receipt (`#406` usage-limited; `#438` reviewed earlier SHA `1288fc1581` with unresolved findings; `#591` reviewed earlier SHA `e1da75110f` with unresolved findings).
- [ ] Receive the protected central and consumer candidates on main.
  - *Observed partial evidence (26 December 2026):* Central PRs merged on `main`: `#406` (`71a715290062489467f625d87ee887336133e411`, `2026-12-10T05:28:37Z`), `#438` (`90c23a8dd9f8790e67894981361b152d1d9484bf`, `2026-12-13T02:00:33Z`), and `#591` (`724e194448b56edec31b384528c1d054eb419a7e`, `2026-12-19T07:50:12Z`, `policy-gate` push `50461874220` success; no `push`-event `policy-gate` run returned for `#406` or `#438`). In `edithatogo/rare-venomics`, PR `#199` (`WP-MAINT-01`) merged as `a7d2b29f2136c8817450c51099d0987463c89a12` (`2026-12-10T09:21:32Z`) with `Strict CI` push [run 48514570997](https://github.com/edithatogo/rare-venomics/actions/runs/48514570997) `success`, and `conductor/work-packages/WP-MAINT-01.json` remains present on public `main` (`6fd9cca998ceb7980f2213c3b24b3c8580ebc39f`). Kept `[ ]` open pending formal consumer-reception sign-off (central PR `#406`/`#438`/`#591` and `rare-venomics` `WP-MAINT-01` observations are recorded in `qualification.json`, while formal consumer-reception reconciliation remains open).
- [ ] Record comparable pilot measurements and broader adoption evidence.
  - *Status (26 December 2026):* Kept open; `qualification.json` retains `sustained_pr_reduction: null` and `ci_minutes_per_accepted_capability: null`, and `rare-venomics#199` explicitly states its source-byte and elapsed-job figures are not billed minutes, token savings, or cost per accepted capability.

## Observed local evidence, 10 December 2026

The initial focused unittest run failed with `ModuleNotFoundError` because the
new resolver did not exist. After initial implementation, all 31 focused tests passed
using Python 3.12.16. The final 36-test focused suite also passed on the required
Python 3.15.2 interpreter. These runs exercised unsafe
paths, symlinks, byte budgets, malformed contracts, cycles, ownership, PR
conflicts, deterministic packets, evidence integrity and nonmutating CLI
execution. This is focused engineering evidence, not the full central suite, hosted or
receiving acceptance. JSON Schema meta-validation and four invalid-contract
checks passed using the existing Python 3.12.16 `jsonschema` installation. The
additional attempt in the pinned virtual environment failed because that
optional library is absent; no dependency was added. The resolver itself uses
only the standard library. Final candidate identity is supplied
by the integration owner after all contributors finish.

Writer ownership for this contributor is limited to the new core module,
work-package schema, focused tests, central standard and this track directory.
The integration owner owns consumer wiring, existing central indexes, rollout
and exact-source validation. Existing active work remains separate.

The independent integration review found that the reconciliation CLI could
report successful hashes while ignoring a malformed DAG. A new regression
reproduced exit status zero on an unknown prerequisite, then passed after the
CLI retained the integrity observations and included validation errors with a
nonzero exit. Full receiving and hosted qualification remain separate.

The independent review also reproduced three Git-invalid branch components
accepted by the initial contract. The final runtime and schema reject dot-prefixed
components and components ending in `.lock`; focused regression passes. Schema
path rules now also reject whitespace-only strings. Exclusions are explicitly
descriptive and never subtract from writer reservations.

## Integrated local qualification

The pinned Python 3.15.2 full suite executed 2,108 tests in 140.356 seconds.
It reported two failures and one error, all in existing offline-DLP Unix-socket
tests because this environment rejects socket creation; 42 optional capability
skips remain explicit. The same socket limitation was reproduced in the unchanged
focused socket suite. The 36 new core tests passed. No test or gate was weakened.
The [qualification record](qualification.json) binds source review and observed
results; exact candidate hosted policy checks and receiving remain required.

## 26 December 2026 reconciliation

- Central PR [#406](https://github.com/edithatogo/repository-standards/pull/406) (`e7d5680ec18d5b2748381f5a60f770db4eacf015`) passed `Policy gate` [48479283026](https://github.com/edithatogo/repository-standards/actions/runs/48479283026) and merged at `71a715290062489467f625d87ee887336133e411` (`2026-12-10T05:28:37Z`). Subsequent `scripts/work_packages.py` updates `#438` (`90c23a8dd9f8790e67894981361b152d1d9484bf`, `2026-12-13`) and `#591` (`724e194448b56edec31b384528c1d054eb419a7e`, `2026-12-19`) are received on `main`.
- `edithatogo/rare-venomics` `conductor/work-packages/WP-MAINT-01.json` is present on public `main` at `6fd9cca998ceb7980f2213c3b24b3c8580ebc39f`.
- Recent central merged PR cadence spans `#648`–`#682` (`2026-12-21` through `2026-12-26`).
- Comparable longitudinal pilot measurements (`sustained_pr_reduction: null`, `ci_minutes_per_accepted_capability: null`) and broader estate adoption (`estate_rollout_verified: false`, `implementation_complete: false`) remain open.
