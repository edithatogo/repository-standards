# Layer B SHA-Pin & Safe-Deletion Audit (31 December 2026)

Inventory of **76 Layer B scripts (26,134 LOC)** across
`merge_conflict_*`, `conflict_*`, `issue_lifecycle*`, `maintenance_*`, and `conductor_*`
against `profiles/opengrep-frozen-admissions.json` and `profiles/security-scanners.json`.

## Summary

| Category | Files | LOC | Next Action |
| --- | ---: | ---: | --- |
| Unpinned, zero workflow/script callers (Wave 1 deletion candidates) | 13 | 2,983 | Verify test callers & delete first |
| Unpinned, active workflow or script callers | 41 | 13,138 | Migrate callers to Layer A / upstream OSS, then delete |
| SHA-pinned in frozen admissions / security scanners | 22 | 10,013 | Retire only with coordinated digest renewal |

## 1. Unpinned, Zero Workflow/Script Callers (Wave 1 Candidates)

| Script | LOC | Workflows | Other Scripts | Tests |
| --- | ---: | ---: | ---: | ---: |
| `scripts/issue_lifecycle_worker.py` | 641 | 0 | 0 | 4 |
| `scripts/merge_conflict_wakeups.py` | 369 | 0 | 0 | 3 |
| `scripts/conflict_service_metrics.py` | 318 | 0 | 0 | 2 |
| `scripts/maintenance_observer_adoption.py` | 315 | 0 | 0 | 1 |
| `scripts/maintenance_event_receipt.py` | 231 | 0 | 0 | 3 |
| `scripts/maintenance_failure_plan.py` | 202 | 0 | 0 | 1 |
| `scripts/maintenance_upgrade.py` | 201 | 0 | 0 | 1 |
| `scripts/merge_conflict_enroll.py` | 164 | 0 | 0 | 4 |
| `scripts/conflict_replay_evidence.py` | 159 | 0 | 0 | 1 |
| `scripts/maintenance_followup.py` | 126 | 0 | 0 | 1 |
| `scripts/merge_conflict_recovery_drill.py` | 126 | 0 | 0 | 1 |
| `scripts/maintenance_startup.py` | 72 | 0 | 0 | 1 |
| `scripts/maintenance_mutation.py` | 59 | 0 | 0 | 1 |

## 2. SHA-Pinned Scripts (Coordinated Digest Renewal Required)

| Script | LOC | Workflows | Other Scripts | Tests |
| --- | ---: | ---: | ---: | ---: |
| `scripts/merge_conflict_github.py` | 1697 | 6 | 18 | 21 |
| `scripts/conductor_cycle.py` | 1696 | 2 | 10 | 9 |
| `scripts/merge_conflict_remote_transaction.py` | 626 | 1 | 2 | 4 |
| `scripts/merge_conflict_external_check.py` | 488 | 1 | 2 | 5 |
| `scripts/merge_conflict_canary.py` | 446 | 2 | 5 | 5 |
| `scripts/merge_conflict_batch.py` | 414 | 2 | 12 | 3 |
| `scripts/merge_conflict_candidate.py` | 401 | 4 | 13 | 10 |
| `scripts/conductor_runtime.py` | 388 | 3 | 4 | 6 |
| `scripts/merge_conflict_tree.py` | 376 | 3 | 8 | 5 |
| `scripts/merge_conflict_uv_canary.py` | 375 | 1 | 1 | 3 |
| `scripts/maintenance_state.py` | 374 | 1 | 9 | 13 |
| `scripts/maintenance_inventory.py` | 373 | 1 | 8 | 10 |
| `scripts/merge_conflict_launch.py` | 367 | 1 | 3 | 3 |
| `scripts/merge_conflict_receive_pack.py` | 310 | 1 | 0 | 1 |
| `scripts/merge_conflict_repair.py` | 292 | 3 | 17 | 8 |
| `scripts/conductor_cycle_workflow.py` | 272 | 1 | 2 | 2 |
| `scripts/merge_conflict_verify.py` | 260 | 2 | 8 | 4 |
| `scripts/merge_conflict_install.py` | 219 | 2 | 3 | 2 |
| `scripts/merge_conflict_recovery.py` | 196 | 0 | 0 | 3 |
| `scripts/merge_conflict_watchdog_provider.py` | 193 | 0 | 0 | 2 |
| `scripts/merge_conflict_npm_canary.py` | 134 | 1 | 0 | 3 |
| `scripts/merge_conflict_external_probe.py` | 116 | 0 | 0 | 1 |

## 3. Surviving Multi-Run State Consolidation Targets

- `scripts/conductor_cycle.py` — consolidate with `issue_lifecycle_coordinator.py` and `maintenance_state.py` onto a single stdlib `sqlite3` checkpoint/resume contract inspired by LangGraph's `SqliteSaver`.
- `scripts/issue_lifecycle_coordinator.py` — migrate durable JSON/ledger state into the shared `sqlite3` store.
- `scripts/maintenance_state.py` — retire separate append-only ref glue once shared `sqlite3` checkpointing lands.

*(Note: evaluate `langgraph-checkpoint-sqlite` only if cross-job `interrupt()` / `Command(resume=...)` is explicitly required and Python 3.15 `--only-binary=:all:` wheels are available.)*
