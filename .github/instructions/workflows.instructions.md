---
applyTo: ".github/workflows/**"
---

# Workflow instructions

Authoritative repository rules live in [`AGENTS.md`](../../AGENTS.md). Follow
these workflow-specific invariants whenever editing `.github/workflows/**`:

- **Pinned 40-char SHAs:** Pin every external `uses:` action to a full
  40-character lowercase commit SHA with a trailing version comment. Do not use
  mutable tags or branch refs.
- **Security lint (`zizmor`):** Keep `zizmor` clean. Declare minimal top-level
  `permissions: contents: read`, grant job-level write scopes only where strictly
  required. Do not add third-party runner-hardening agents such as
  `step-security/harden-runner`.
- **Checkout hygiene:** Set `persist-credentials: false` on every
  `actions/checkout` step.
- **Bounded execution:** Declare an explicit `concurrency:` group and explicit
  job-level `timeout-minutes:` on every workflow. Keep `workflow_run` allowlists
  explicit (never `["*"]`).
- **Solo-maintainer policy:** Never introduce `CODEOWNERS` approval requirements
  or mandatory human reviewer gates.
- **Bot-loop suppression:** Automated write/reconciliation workflows must
  guard against self-triggered runs (actor checks and explicit `concurrency:`
  groups) so bots cannot trigger recursive CI or PR loops.
- **Phased tool ordering:** Order checks from fastest deterministic feedback
  to slowest analysis (`format -> lint -> sast -> test`), keeping `shfmt` and
  `shellcheck` ahead of full test/build jobs where applicable.
- **Fine-grained tokens:** Prefer short-lived `GITHUB_TOKEN` permissions or
  fine-grained GitHub App installation tokens over long-lived PATs.
- **Pre-push check:** Run `python3 scripts/agent_preflight.py --changed-only`
  (which verifies pinned action SHA syntax and executes
  `tests/test_ci_trigger_hygiene.py` and `tests/test_workflow_pin_coherence.py`).
