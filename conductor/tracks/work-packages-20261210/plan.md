# Implementation and receiving plan

- [x] Read current central authority and inspect existing script/test conventions.
- [x] Define the delivery, path, context and evidence contract.
- [x] Write behavioral tests first and observe the missing-module failure.
- [x] Implement the offline resolver and validate 36 behavioral tests locally.
- [ ] Run the pinned Python 3.15.2 full central suite and applicable checks.
- [ ] Independently review exact candidate and consumer integration.
- [ ] Receive the protected central and consumer candidates on main.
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
