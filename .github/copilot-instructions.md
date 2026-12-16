# Copilot instructions

[`AGENTS.md`](../AGENTS.md) is the single authoritative instruction file for
this repository. Read `AGENTS.md` and the owning Conductor track before making
changes; this file is a thin tool-specific pointer and never overrides central
policy.

## Operating model and boundaries

- **Solo-maintainer model:** Automated checks, security gates, and read-only
  independent agent reviews replace mandatory human approvals. Never add
  `CODEOWNERS` approval requirements, team assignments, or a second-maintainer
  dependency.
- **Disjoint ownership:** Assign one integrator and one writer per overlapping
  path. Reviewers stay read-only and return bounded findings with evidence.
- **Safety and evidence:** Never commit credentials or private data, never
  force-push or bypass branch protection, and never infer live-consumer
  acceptance from local or starter-only checks.

## Validation

Run the fast deterministic preflight before pushing any branch:

```sh
python3 scripts/agent_preflight.py --changed-only
```

For full baseline verification run `python3 scripts/agent_preflight.py --full`
and the canonical policy gate documented in [`AGENTS.md`](../AGENTS.md#development-and-validation).

## Scoped instructions and role contracts

- Path-scoped instructions in `.github/instructions/` (`workflows`, `templates`,
  `scripts-tests`) refine domain rules while deferring to `AGENTS.md`.
- Role contracts in `.github/agents/` (`policy-engineer`, `template-maintainer`,
  `merge-train-operator`) define disjoint path ownership and read-only review
  discipline.
