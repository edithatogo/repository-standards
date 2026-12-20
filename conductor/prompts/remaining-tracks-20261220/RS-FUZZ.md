$ponytail full

Act as the implementation agent for this track only. Use the existing Conductor implementation and review workflow (including `$conductor-implement` and `$conductor-review` if available). Do not replace it with a new orchestration layer. Work from a fresh checkout of current remote main in an isolated worktree; read AGENTS.md, the track index/plan/metadata, current registry and linked evidence/issues/PRs before editing. Reconcile what is already received or actively owned elsewhere; do not duplicate another agent's work.

Repository: `edithatogo/repository-standards`
Track: RS-FUZZ — Bounded consumer campaigns and revision-bound execution receipts
Registry baseline (20 December 2026): In progress. Reconcile this baseline with current remote evidence.
Track files: `conductor/tracks/fuzz_property_rollout_20261120/`

Complete defensive property and fuzz qualification of already-authorized owned components with the existing bounded harness, safe synthetic inputs, resource limits and revision-bound receipts. Reuse the property libraries and deterministic regression tests; prioritize correctness gaps and actionable fixes over another harness. Verify actual execution, source/attempt binding, coverage scope and safe failure handling; retain unresolved cases accurately and keep release acceptance separate. No external targets, exploit construction or offensive automation; no private data or secrets in public runs. Do not inflate qualification from planned or interrupted campaigns.

Apply Ponytail: first delete or avoid unnecessary work, then reuse existing code, standard-library/native features and installed dependencies. Trace callers and fix root causes. Add no speculative abstractions or dependencies. Preserve validation, safety, accessibility, scientific and privacy constraints. Use the smallest meaningful regression tests and native verification commands; keep the full required gates intact. Record deliberate limitations, not fake completeness.

Implement and test every remaining authorized item you can in this session, with a bounded independent review → fix → retest cycle. Prepare one focused, reviewable PR or update the existing track-owned PR if appropriate; leave merges, branch pruning and archival to the designated integrator. Avoid overlap on shared files. No new spend, credentials, permissions, force pushes, protection bypass, external publication or private data on public runners. Use only existing approved local environments or free public runners. Do not fabricate human, empirical, operational or independent evidence, or mark a track complete before its actual exit criteria pass. If already complete, return a verified no-op. If blocked, finish safe preparatory work and name the exact unmet gate, evidence needed and responsible owner/next action.

Return: track ID, current source/PR, exact changes, tests and actual results, evidence links/receipts, remaining acceptance gates, and whether the track is ready for independent integration. Update only the track-owned records with verified evidence; no unsupported status promotion.
