# Local PR automation increment — proposed 5 December 2026

Source audit checkpoint: `1bb369f75199a8f1c6a24fe55e447fbd77ded72f`.
Parent #192; dependencies F01/F02/F03/F04/F05/F07. Source proposal only; no
production or synthetic inference activation, no new writer, no new registry.
See [local AI PR review standard](../../../docs/local-ai-pr-review-standard.md).

- [ ] F06/F04: receive static task policy and response schema; verify strict decoding,
  exact diff anchors, preimages, role mapping, DLP and comment-budget negative controls.
- [ ] F03/F02: extend existing advisory PR triage with complete changed-file inventory,
  protected-path floor, semantic escalation, HMAC owner-audit sampling and stable
  private receipts. Do not weaken native holds, dependency gates or zero mandatory
  human approvals; obtain owner acceptance of post-merge audit policy before rollout.
- [ ] F02/offline security: reuse existing OpenGrep/Qodana, Zizmor, ShellCheck,
  Gitleaks/Presidio and Grype scopes. Qualify only the missing IaC scanner/rule bundle.
  Route opened/synchronize events via the existing controller; positive/safe fixtures,
  incomplete/unsupported targets and advisory-vs-automerge distinctions.
- [ ] F06/F04: assemble bounded context pack from immutable Git objects and base
  metadata; evaluate three roles and summary using existing paired evaluation/role
  admission. Semantic score is upward-only. Add independent finding oracle.
- [ ] F06/F05: provision and attest private runner/daemon, read-only immutable assets,
  local-only network policy and structured output. Preflight metadata only; do not
  lift #260, research or runtime gates. Compare one existing small model and one
  larger admitted coding candidate on the same frozen tasks; no speculative new stack.
- [ ] F03/F04: integrate bounded ordinary code/test proposal loop with existing
  candidate/tree/verification/reservation contracts. Conflict deterministic success
  and hard holds produce zero calls; eligible residual at most one bounded read-only
  model call after admission. Test stale head/base, overlapping writer, failed checks,
  adversarial tools, unchanged retry budget, and no self-approval.
- [ ] F07/F04: shadow receipts, human audit completion and paired performance metrics;
  independently set thresholds, cohort size, promotion and rollback criteria. Do not
  count source/queued/skipped/partial checks as accepted runtime.
- [ ] F03: diagnose public PR-target startup failures against GitHub Actions event
  policy and actual provider evidence; do not broadly enable the privileged event.
  Qualify normal PR wakeups and catch-up, exact-head CI and optional native merge queue
  (`merge_group` on every required check) before enabling existing writer/automerge.

No changes to active workflow permissions, managed-file manifest enrolment, policy
admission, remote writer, free-inference research approvals or model champions.

## 6 December 2026 — offline response validator

Stacked on #319. `scripts/local_ai_pr_review.py` performs bounded strict JSON decoding, canonical role and schema checks, relative path and exact unique head-hunk preimage validation. Inputs are caller-supplied synthetic head hunks, not authenticated Git evidence. An anchored proposal is not a verified defect, an approval, or a patch. DLP, full head/base binding, independent materiality verification, deduplication, summary/triage/tool semantics and runtime admission remain open; no live caller or network access is added.

Local RED: missing module. GREEN: eight new synthetic test methods and six existing static contract methods passed (Python 3.13.5, fastjsonschema 2.21.2); compileall passed on reconstructed files. Exact tested blobs: script `7ce5b834c8cc531ec34d70303f27ca6ccddc4a55`, tests `25bf124cd8d14e7d1a293c96b5e00ffa66546c42`. Full 3.15.2 policy suite, independent review, and receiving-main qualification remain required. On #319 the existing `pull_request_target` observer again returned startup_failure (run 47588858583, zero jobs); root cause and F03 remediation remain with the existing owner.
