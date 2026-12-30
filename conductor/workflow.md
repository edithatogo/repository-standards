# Workflow

Use isolated branches and one writer per checkout. Record owned paths and the
integration handoff. Write failing behavioral tests before code, implement,
then run focused checks and the complete policy suite at a coherent milestone.

Validation: `PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v`.
Verify the repo-local interpreter is Python 3.15.1. Preserve failures. Agent
correctness/security review replaces independent human-owner requirements.
Commit only owned files with normal hooks; open a PR and require hosted checks.
No policy deployment, repository activation or scientific acceptance is implied
by a profile declaration. Complete and archive only after all linked gates pass.

## Estate maintenance

Use the [shared automation checklist](tracks/frontier_03_managed_remediation_20261113/estate-autonomy-20261231.md) for issue, CI and
conformance work. Reuse an existing work package. Select one criterion,
its native check and a rollback before editing. Track attempted, received
and operational results separately. A missing dependency becomes a bounded
repair task for its owner, not an unbounded retry or a reason to stop the fleet.

## Bounded Conductor execution

The [execution cycle](../docs/conductor-cycle.md) supports phase or whole-track
selection on a provisioned isolated branch. Review each unit in a fresh read-only
session and return material findings to the same writer. The controller observes
checks, owns selected task markers and binds review to the candidate commit.
Persist budgets and interrupted attempts outside source. Existing work-package
ownership remains authoritative; reviews do not create extra task-level PRs.
Candidate readiness precedes hosted and receiving acceptance. Keep metadata and
dependent milestone completion open until their actual receiving conditions pass.
