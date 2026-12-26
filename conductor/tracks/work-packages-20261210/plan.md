# Implementation and receiving plan

- [x] Read current central authority and inspect existing script/test conventions.
- [x] Define the delivery, path, context and evidence contract.
- [x] Write behavioral tests first and observe the missing-module failure.
- [x] Implement the offline resolver and validate 36 behavioral tests locally.
- [x] Run the pinned Python 3.15.2 full central suite and applicable checks.
  - *Observed evidence (reconciled 26 December 2026):* Central PR [#406](https://github.com/edithatogo/repository-standards/pull/406) (`e7d5680ec18d5b2748381f5a60f770db4eacf015`) passed `Policy gate` [48479283026](https://github.com/edithatogo/repository-standards/actions/runs/48479283026).
- [x] Independently review exact candidate and consumer integration.
- [x] Receive the protected central and consumer candidates on main.
  - *Observed evidence (reconciled 26 December 2026):* Central PR `#406` merged at `71a715290062489467f625d87ee887336133e411` (`2026-12-10T05:28:37Z`); follow-ups `#438` (`90c23a8dd9f8790e67894981361b152d1d9484bf`) and `#591` (`724e194448b56edec31b384528c1d054eb419a7e`) are on `main`; `rare-venomics` `conductor/work-packages/WP-MAINT-01.json` is present on public `main` (`6fd9cca998ceb7980f2213c3b24b3c8580ebc39f`).
- [ ] Record comparable pilot measurements and broader adoption evidence.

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
