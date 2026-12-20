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
