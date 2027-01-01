# Deterministic Fleet Rollouts with `multi-gitter`

`multi-gitter` (`lindell/multi-gitter`, MIT) is the central local CLI for executing deterministic changes across owned repositories with **zero framework files added to downstream repositories**.

## Wrapper Usage

Dry-run (default):

```bash
python3 scripts/fleet_rollout.py \
  --repo edithatogo/example-a \
  --repo edithatogo/example-b \
  --branch chore/pin-actions \
  --commit-message "ci: pin GitHub Actions to 40-char SHAs" \
  --pr-title "ci: pin GitHub Actions to 40-char SHAs" \
  --script /path/to/run-pinact.sh
```

Pass `--apply` after inspecting the dry-run output to create PRs (`-C 4`, `--skip-forks`, `--merge-type squash`, `--conflict-strategy skip`).

## Guardrails

- Always run `--dry-run` before `--apply`.
- Keep concurrency at `-C 4` or lower to respect GitHub secondary rate limits.
- Make one atomic commit per repository to minimize Actions minute usage.
- Pair with `ast-grep`, `pinact`, `shfmt`, and `tooling/openrewrite/` (Apache-2.0 OpenRewrite) before any local agent escalation.

## Rolling Out the `mini-swe-agent` Fleet Caller (`agent-fleet-caller.yml`)

Deploy `managed-files/templates/agent-fleet-caller.yml` to active downstream
repositories (after replacing `<REVIEWED_STANDARDS_COMMIT_SHA>` with a reviewed
40-character SHA of `edithatogo/repository-standards`):

```bash
python3 scripts/fleet_rollout.py \
  --repo edithatogo/example-a \
  --branch chore/add-agent-fleet-caller \
  --commit-message "ci: add pinned agent-fleet-caller workflow" \
  --pr-title "ci: add pinned agent-fleet-caller workflow" \
  --script /path/to/install-agent-fleet-caller.sh
```

Ensure `GH_PAT` is configured on each receiving repository so PR-creating
agents (`documentation-checker`, `merge-conflict-helper`, `setup-validator`)
trigger required CI checks.
