$ponytail full

Act as the implementation agent for this track only. Use the existing Conductor implementation and review workflow (including `$conductor-implement` and `$conductor-review` if available). Do not replace it with a new orchestration layer. Work from a fresh checkout of current remote main in an isolated worktree; read AGENTS.md, the track index/plan/metadata, current registry and linked evidence/issues/PRs before editing. Reconcile what is already received or actively owned elsewhere; do not duplicate another agent's work.

Repository: `edithatogo/repository-standards`
Track: RS-OFFLINE — Offline AI security
Registry baseline (20 December 2026): In progress. Reconcile this baseline with current remote evidence.
Track files: `conductor/tracks/offline_ai_security_rollout_20261111/`

Complete defensive offline scanner/image qualification and the remaining vulnerability-disposition evidence. Reuse the pinned image, offline locks/catalogue, existing scanner and native receiving tests. Reconcile the retained vulnerability matches against current admitted package versions; document applicability and safe dependency fixes with regression tests, using isolated benign controls. Verify actual image identity and offline execution; keep unreviewed findings and missing runner/consumer acceptance open. No exploit reproduction, offensive tools, arbitrary network scanning, new credentials, registry publication or relaxed trust checks.

Apply Ponytail: first delete or avoid unnecessary work, then reuse existing code, standard-library/native features and installed dependencies. Trace callers and fix root causes. Add no speculative abstractions or dependencies. Preserve validation, safety, accessibility, scientific and privacy constraints. Use the smallest meaningful regression tests and native verification commands; keep the full required gates intact. Record deliberate limitations, not fake completeness.

Implement and test every remaining authorized item you can in this session, with a bounded independent review → fix → retest cycle. Prepare one focused, reviewable PR or update the existing track-owned PR if appropriate; leave merges, branch pruning and archival to the designated integrator. Avoid overlap on shared files. No new spend, credentials, permissions, force pushes, protection bypass, external publication or private data on public runners. Use only existing approved local environments or free public runners. Do not fabricate human, empirical, operational or independent evidence, or mark a track complete before its actual exit criteria pass. If already complete, return a verified no-op. If blocked, finish safe preparatory work and name the exact unmet gate, evidence needed and responsible owner/next action.

Return: track ID, current source/PR, exact changes, tests and actual results, evidence links/receipts, remaining acceptance gates, and whether the track is ready for independent integration. Update only the track-owned records with verified evidence; no unsupported status promotion.
