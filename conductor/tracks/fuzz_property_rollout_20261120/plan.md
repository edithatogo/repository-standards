# Execution plan — public fuzz and property rollout

## Scope and writer reservation

The rollout coordinator owns only:

- `conductor/tracks/fuzz_property_rollout_20261120/spec.md`
- `conductor/tracks/fuzz_property_rollout_20261120/plan.md`
- `conductor/tracks/fuzz_property_rollout_20261120/metadata.json`
- `conductor/tracks/fuzz_property_rollout_20261120/ledger.md`
- The additive rollout link in `conductor/tracks.md`.

No central profile, schema, implementation, managed-file manifest, index or
consumer branch is changed by this coordinating PR. Existing concurrent PRs and
track owners retain their work.

## Delivery checklist

- [x] Read the actual current base, agent instructions, workflow and F04 scope.
- [x] Inspect public candidate PRs and retain exact source revisions.
- [x] Separate implemented candidates, observed targeted runs, pending receipts,
  already adequate approaches and legitimate owner holds.
- [x] Record known full-gate failures without lowering their requirements.
- [x] Reconcile all 20 public implementation receipts and repaired candidate
  heads; retain pending campaigns as explicit open evidence rather than passes.
- [x] Run the repository's Python 3.15.2 one-command policy suite: 296 tests
  discovered, 258 passed and 38 optional scanner capability skips, no failures.
  Those skips do not establish scanner execution; final-byte checks are recorded
  in the coordinating PR.
- [x] Publish [coordinating draft #155](https://github.com/edithatogo/repository-standards/pull/155).
- [x] Observe the original coordinator head's hosted policy/privacy checks.
  Head `d6834063af98b41e50c3d93ff0e911a3035153cf` passed
  [policy](https://github.com/edithatogo/repository-standards/actions/runs/44609993510),
  [privacy](https://github.com/edithatogo/repository-standards/actions/runs/44609993624),
  [workflow security](https://github.com/edithatogo/repository-standards/actions/runs/44609993983)
  and [CodeQL](https://github.com/edithatogo/repository-standards/actions/runs/44609984816).
  These completed on 20 November 2026 AEST and were rechecked on 29 November.
- [ ] Reconcile consumer full gates, branch integration and receiving-main
  receipts before any rollout-acceptance claim or archival.

## Current-base reconciliation — 29 November 2026

The coordinator is being reconciled with central main
`041a5063c6f2f6c69a7ab0ad850a33c9ef2929e6`. The ledger retains its explicit
19 November observation window; its consumer statuses have not been promoted
from those historical receipts. A changed coordinator head needs fresh hosted
checks before integration. Consumer acceptance and receiving-main qualification
remain open independently of merging this documentation.

## Admission and handoff

Use the existing repository-owned gates; no new second-maintainer dependency is
introduced. Every ledger status is scoped to the linked revision and command.
Update a moving PR head as a new observation, retaining the distinction between
an old successful campaign and an untested replacement. Preserve failing
reproducers and classify environment restrictions separately from product bugs.
A contributor may remediate their owned paths; scientific/core-owner work and
frozen dependency stacks are not reassigned by this ledger.

The single policy command is:

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
```

Use the README's hash-verified tooling on the verified local Python 3.15.2
interpreter. Capability skips are explicit missing scanner evidence. No evidence
schema or executable-policy change is part of this leaf, so schema acceptance is
not claimed from these documentation edits.

## Current-base reconciliation — 26 December 2026

Reconciled against live public audit (`2026-12-26T10:57:03.085282+00:00`): **19** accessible public targets have merged PRs (`foi-process#144` closed unmerged, superseded by merged `#170`, plus 18 merged PRs). **1** inaccessible/non-public target is omitted per privacy rules. Recent non-success default-branch workflow runs were observed on `kairos` (`nightly` failure `51931250094`), `careops-sim` (`ci` failure `51850885110`, `Privacy protection` failure `51850885055`), `dapane` (`Privacy and secrets` failure `51924045343`, `Merge conflict reconciliation` cancelled `51787825714`), `paignia` (Dependabot workflow failure `51917249447`), `standards_check` (`Privacy and secrets` failure `51930837576`), and cancelled reconciliation/mutation runs on `mailweft`, `CiteLattice`, `tobac`, `UOGTO`, and `sourceright`; see [ledger.md](ledger.md#2026-12-26-reconciliation) for exact run IDs and SHAs. Track remains `in_progress` with `implementation_complete: false` and `estate_rollout_verified: false`.
