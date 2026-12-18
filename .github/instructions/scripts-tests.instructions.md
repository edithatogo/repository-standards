---
applyTo: "{scripts,tests}/**"
---

# Scripts and tests instructions

Authoritative repository rules live in [`AGENTS.md`](../../AGENTS.md). Follow
these invariants whenever editing `scripts/**` or `tests/**`:

- **Clean stdlib `policy-gate` compatibility:** Hosted `policy-gate` installs
  only the hash-verified policy dependencies (`PyYAML` and `fastjsonschema`)
  plus the Python standard library. Never introduce unguarded third-party
  imports such as `pytest`.
- **Guard optional third-party imports:** Prefer pure standard-library
  implementations (`unittest`, `ast`, `json`, `hashlib`, `subprocess`). Guard
  any optional non-stdlib import so failures stay explicit and fail-closed.
- **Respect pinned blob hashes:** Several integrity scripts pin exact Git blob
  SHA-1 digests in `PRODUCER_PINS` (`scripts/inventory_coverage_receipt.py`,
  `scripts/model_catalogue_evidence.py`, `scripts/inventory_ingestion.py`).
  Never edit a pinned file without coordinated pin review and updated evidence.
- **Fail-closed hygiene:** Keep scripts bounded with explicit timeouts, avoid
  printing secrets or raw credentials, and run under `-W error`.
- **Pre-push check:** Run `python3 scripts/agent_preflight.py --changed-only`
  before pushing to verify isolated stdlib execution, blob-pin integrity,
  `compileall`, and `git diff --check`.
