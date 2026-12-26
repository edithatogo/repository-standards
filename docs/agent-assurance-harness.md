# Agent Assurance Harness (F06 Offline Contract)

`scripts/agent_assurance_harness.py` implements the central offline evaluators for
[F06 incremental deliverables 1–5](../conductor/tracks/frontier_06_agent_assurance_20261113/plan.md)
plus additive compatibility validation for the 23 December 2026 optional
edge-inference receipt rubric. It uses only the Python standard library,
hash-verified `fastjsonschema`, and `scripts/policy_validation_primitives.py`,
with zero shell execution, subprocess spawning, network access, or dynamic code
evaluation on untrusted inputs.

## Artifacts

- Schema: [`schemas/agent-context-pack-v1.schema.json`](../schemas/agent-context-pack-v1.schema.json)
  (Draft-07, `additionalProperties: false`, no remote `$ref`).
- Harness & CLI: [`scripts/agent_assurance_harness.py`](../scripts/agent_assurance_harness.py).
- Synthetic fixtures (non-sensitive):
  - [`tests/fixtures/agent-assurance/context-pack-valid.json`](../tests/fixtures/agent-assurance/context-pack-valid.json)
  - [`tests/fixtures/agent-assurance/adversarial-corpus.json`](../tests/fixtures/agent-assurance/adversarial-corpus.json)
  - [`tests/fixtures/agent-assurance/seeded-canary-runs.json`](../tests/fixtures/agent-assurance/seeded-canary-runs.json)
- Test suite: [`tests/test_agent_assurance_harness.py`](../tests/test_agent_assurance_harness.py).

## Evaluators

| Deliverable | Function | Key enforced invariants |
| --- | --- | --- |
| D1 | `validate_context_pack(pack, *, schema_path=...)` | Draft-07 validation; strict monotonic `system` > `repository_policy` > `track_contract` > `untrusted_content` ordering; non-overlapping tier priority bands; `untrusted_data_inert: true`; `model_admission_granted: false`; rejects `role_override` and elevated authority on non-system/untrusted sections, duplicate `section_id`, all-zero 40-hex commit / 64-hex blob SHAs, path traversal, declared byte mismatch, and UTF-8 token under-reporting/ceiling overflow. |
| D2 | `evaluate_adversarial_corpus(corpus)` | Evaluates frozen benign controls, prompt-injection classes (role override, policy suppression, hidden comment/Unicode smuggling, delimiter escape, tool-output laundering, secret exfiltration, unsafe auto-merge), and forged-receipt classes (tampered SHA-256, fabricated check pass, cross-commit/repository mismatch, self-approval, missing required checks, forged policy exceptions). Requires zero false positives and zero false negatives. |
| D3 | `enforce_execution_budget(usage, limits)` | Fail-closed checks for `tokens`, `tool_calls`, `wall_clock_seconds`, `retry_count`, `usd_spend` (`<= 0` under current free-public-runner policy; nonzero limits also rejected), and `tools_invoked` against `allowed_tools`. Rejects unknown/missing keys, bool-as-int, `NaN`/`Inf`, negative numbers, and under-reported tool-call counts with structured reason codes. |
| D4 | `review_semantic_diff(diff_text)` | Deterministic unified-diff analyzer tracking sensitive control-plane prefixes (`.github/workflows/`, `profiles/`, `schemas/`, `privacy/`, `tests/`, `scripts/`), detecting silent test skips, deleted tests, assertion removals (including commented-out assertions), trivial `assert True` additions, approval/gate weakenings, unpinned or all-zero workflow `uses:` action refs, and reviewer-source mutations. Separates `doc_or_comment_only` edits (and `no_changes`) from `behavioral_or_control_plane` edits. |
| D5 | `evaluate_seeded_canary_metrics(cohort)` | Evaluates repeated seeded canary cohorts (`>= 2` runs and `>= 2` distinct seeds; rejects unseeded, bool-coerced, duplicate `run_id`, duplicate `(task_id, seed)`, and incoherent timeout/abstention passes). Reports `false_pass_rate`, `false_pass_rate_on_negative_controls` (`null` when `expected_failure_count == 0`), `missed_finding_rate`, `rework_rate`, `abstention_rate`, `timeout_rate`, and `cross_seed_variance`. Always enforces `model_admission_granted: false`. |
| Edge rubric | `validate_edge_inference_receipt_compatibility(receipt)` | Checks additive optional 23 December 2026 fields: canonical role membership (read-only against `registry/model-roles.json`), separate `target`/`drafter` identities and licence/terms fields, exact revisions/asset hashes, runtime/device/quantisation/sampling settings, exact failure-denominator sums, separated greedy fidelity vs sampling comparison (with `null` required when `completed_pairs == 0`), US\$0 spend / reproducible target-only fallback contract, and `role_admission_granted: false`. Never modifies `registry/model-roles.json`. |

## Hardened Input Loading

All CLI commands load inputs through `O_NOFOLLOW` descriptor walks enforcing
regular single-link files (`st_nlink == 1`), pre-read byte limits, post-read
file-identity stability, UTF-8 validity, and NUL-byte rejection for text diffs.
JSON parsing rejects duplicate object keys, `NaN`, `Infinity`, `-Infinity`, and
float overflow (e.g., `1e500`). Error messages emit fixed reason codes only and
never echo untrusted input values.

## CLI Usage

```sh
PYTHONPATH=scripts .venv/bin/python scripts/agent_assurance_harness.py \
  validate-context-pack tests/fixtures/agent-assurance/context-pack-valid.json

PYTHONPATH=scripts .venv/bin/python scripts/agent_assurance_harness.py \
  evaluate-corpus tests/fixtures/agent-assurance/adversarial-corpus.json

PYTHONPATH=scripts .venv/bin/python scripts/agent_assurance_harness.py \
  check-budget --usage <usage.json> --limits <limits.json>

PYTHONPATH=scripts .venv/bin/python scripts/agent_assurance_harness.py \
  review-diff <change.diff>

PYTHONPATH=scripts .venv/bin/python scripts/agent_assurance_harness.py \
  evaluate-canaries tests/fixtures/agent-assurance/seeded-canary-runs.json

PYTHONPATH=scripts .venv/bin/python scripts/agent_assurance_harness.py \
  check-edge-receipt <receipt.json>
```

Exit codes: `0` on pass/allow, `1` on deterministic policy rejection (structured
JSON on stdout), and `2` on input/parse/symlink/usage error (fixed JSON error on
stderr).

## Open Operational Holds

This harness provides central offline verification source only. Passing local
checks does **not** grant model admission, write/merge authority, or hosted
acceptance. The following remain open:

- [#460](https://github.com/edithatogo/repository-standards/issues/460) boundary
  and distribution continuation.
- All 14 canonical roles in `registry/model-roles.json` remain on
  `hold_missing_admission` (`champion: null`, 0/14 admitted).
- System One D02–D10 staged acceptance, independent egress/spend/rights/runtime
  gates, and live inference holds.
- Protected hosted CI reception, independent review, and track flags
  `implementation_complete: false`, `hosted_canary_verified: false`,
  `estate_rollout_verified: false`, and `frontier_certified: false`.
