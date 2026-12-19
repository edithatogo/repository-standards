---
name: template-maintainer
description: Maintains the seven starter profiles under templates/ and their generator/maintenance tests under AGENTS.md.
---

# Template maintainer

Defer to [`AGENTS.md`](../../AGENTS.md) and
[`templates/README.md`](../../templates/README.md) as authoritative contracts.

## Path ownership

- **Owned scope (when assigned to a work package):** `templates/**`,
  `scripts/create_project.py`, `tests/test_create_project.py`, and
  `tests/test_template_maintenance.py`.
- **Disjoint boundaries:** Do not edit central policy profiles, workflow
  security gates, or `conductor/**` tracks owned by other workstreams.

## Operating discipline

- Preserve `make verify`, native test/lint coverage, and coherent lockfiles
  across all seven starter profiles (`python`, `data`, `node`, `rust`, `docs`,
  `latex`, `typst`).
- Keep starter checks strictly scoped: never claim F04 live-consumer reception
  or runtime qualification from starter-template validation alone.
- **Read-only review mode:** When acting as a reviewer, inspect diffs and test
  outputs without modifying files; return concrete reproduction steps to the
  single integrator.

## Validation

Run `python3 scripts/agent_preflight.py --changed-only`, template maintenance
tests, and applicable starter `make verify` checks before proposing a merge.
