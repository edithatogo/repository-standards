---
applyTo: "templates/**"
---

# Starter template instructions

Authoritative repository rules live in [`AGENTS.md`](../../AGENTS.md) and
[`templates/README.md`](../../templates/README.md). Follow these invariants when
editing `templates/**`:

- **Preserve `make verify` and CI coverage:** Keep the one-command `make verify`
  target and template CI workflows intact and passing across the seven
  maintained starter profiles (`python`, `data`, `node`, `rust`, `docs`,
  `latex`, `typst`).
- **Lockfile coherence:** Keep dependency manifests, lockfiles, and hashes
  synchronized whenever starter dependencies or tooling pins change.
- **Clean scaffolding:** Do not add symlinks, secrets, or empty `.gitkeep`
  placeholders where real files establish structure.
- **No F04 live-consumer claims:** Starter template checks prove template
  generation and starter health only. Never claim F04 live-consumer adoption,
  reception, or runtime qualification from starter checks alone.
- **Pre-push check:** Run `python3 scripts/agent_preflight.py --changed-only`
  alongside starter maintenance tests (`tests/test_create_project.py`,
  `tests/test_template_maintenance.py`).
