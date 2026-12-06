# Recursive estate reconciliation and independent recovery — 5 December 2026

Status: owner requirement / proposed acceptance contract. No runtime activation, model admission, new credentials or remote mutation authority in this increment.
Parent: [#192](https://github.com/edithatogo/repository-standards/issues/192); dependency [#24](https://github.com/edithatogo/repository-standards/issues/24); existing [F03 plan](plan.md), [live reconciliation](live-conflict-reconciliation-20261202.md), and [estate programme](../../estate-autonomous-engineering-20261129.md). Reuse their controllers, policy, admission, reservations and receipts. No competing queue or writer.

## Required outcome

Every active owned repository, public or private, including repository-standards, is in the intended coverage universe. Discovery accounts for archived, disabled, inaccessible, intentionally excluded and unadmitted repositories separately; coverage is not authorization. Qualify deployment per archetype. Preserve existing owner holds, draft/review dispositions, fork rights, privacy, scientific acceptance and native branch protection; zero mandatory human approvals remains the solo-maintainer policy where native settings permit. A genuine ambiguity or refusal is visible, not counted as repaired.

Reconcile recursively after a PR repair, merge, base advance, dependency propagation, or changed qualified controller release. Continue across runs until no eligible conflict remains at current observed identities, or a documented budget, external dependency, legitimate hold or no-progress condition prevents continuation. The standards repository is a first-class consumer and cannot be excluded from recovery. Recursive processing is a durable work-state transition, not uncontrolled Actions invocation.

## Observed gap at source checkpoint

Main at 76e91844da9eeeacd773c045b7b27b0989528cd6. Scheduled estate observation [47460911211](https://github.com/edithatogo/repository-standards/actions/runs/47460911211) succeeded; queue commit 21fa17f7d93744ea97a80939cc57419e7c55f5ac contains 1,440 retained records, including historical identities (607 clear, 552 deferred, 279 held, two superseded), no candidate_ready or agent_required. 551 deferred records report sweep_preparation_budget; four preparations per central sweep, one per repo. These are observations, not completed repairs.

Direct PR-target [47516195582](https://github.com/edithatogo/repository-standards/actions/runs/47516195582) ended startup_failure before jobs; workflow-run [47516167046](https://github.com/edithatogo/repository-standards/actions/runs/47516167046) succeeded. Root cause not established. The current observer is read-only; the public metadata ledger cannot cover private state. Model inference and remote branch publication retain their own holds (#192/#24). A successful observation or synthetic local transaction is not end-to-end acceptance.

## Minimal resilient topology

1. Primary: existing central controller with qualified, immutable release identity, ordinary event wakeups and periodic catch-up.
2. Consumers: existing SHA-pinned reusable caller with independent per-repo observation and bounded work proposals. Maintain a reconciled inventory of deployed pins and observed execution. No new per-consumer model copies or credentials by default.
3. Recovery host: separately hosted small GitHub Actions watchdog in an owner-approved repository, not a workflow that depends on current repository-standards main or its reusable workflow being loadable. Start with read-only health observation and a pinned, separately stored, verified last-known-good recovery package. Reuse the deterministic repair and existing receipt/verifier interfaces; do not duplicate the full control plane. Do not select a recovery host, provision credentials or activate writes until the relevant existing gates pass.
4. Keep the current and previous independently qualified release packages and integrity/provenance receipts available outside the primary failure domain. Release includes the required source, runtime/dependency closure and verification contract. A mutable tag, cache hit, moving branch, primary self-report or a passing untrusted candidate is not a trust root. Protect signing/promotion separately from repair; an unqualified or revoked release is never selected.
5. A watchdog checks fresh native workflow status, last verified heartbeat, expected version and read-back evidence. Allow grace for delayed/queued runs and provider outages; distinguish failed, stale, disabled, revoked, indeterminate and healthy. When qualified, the fallback may prepare a narrowly scoped repair/revert PR for a regression in the primary or consumer caller. It uses normal required checks and the existing independent writer authority; it may not repair by removing enforcement, changing its own authorization, reverting intentional administrative disablement, forcing refs or silently replacing unrelated user changes. Start fallback deterministic-only; any model proposal follows ordinary F06 admission. If native checks or trust roots are unavailable, retain a visible hold and notify owner.

## Recursion, redundancy and concurrency

- Reuse F03 exact repository/PR/head/base/policy identity. Record durable state and causal parent across runs; re-observe actual current base and head before/after candidate generation, publication and merge. After verified acceptance enqueue affected open PRs and downstream versioned dependencies. New identities invalidate old evidence, not established attempt history.
- Same unchanged state deduplicates across primary, standby and consumers. One scoped writer lease per target; monotonically fenced generation or equivalent authoritative non-overwrite transaction, fresh preimages, idempotency key and immutable receipt. Failover must use the same authoritative arbitration; if it is unavailable, retain read-only proposals and refuse mutations. No assumption that Actions concurrency coordinates different repositories. Test two active claimants and a stale writer.
- Persist deferred work across runs; distinguish not attempted, attempted, failed, blocked, independently verified and superseded. Apply bounded per-run/per-item/per-estate retries and rate/cost/time ceilings. No unlimited recursion, blind retries, reset-on-restart or alternate route around a refusal. Fresh scans catch lost/suppressed events. Use dependency ordering and fairness across repositories, with priority for recovery of primary infrastructure, but no starvation or skip-by-age.
- Tune throughput against measured backlog, API and runner budgets; independent jobs may prepare disjoint candidates, but publication is serialized for overlapping target state. Maintain private receipts and work state in appropriately scoped private storage; publish only public-safe aggregate evidence. Prefer free hosted runners where supported; private minutes and storage budgets explicit, default paid expansion zero.
- Use documented explicit wakeups only for eligible changed work, with a durable dedupe key. GitHub repository-scoped GITHUB_TOKEN may suppress resulting events or require approval; workflow_run chains are limited and cron can be delayed. Use qualified scoped App or documented dispatch where appropriate, without granting the model credentials or bypassing settings. No attempt to circumvent platform limits or a disabled workflow.
- Keep independent health checks for the watchdog itself and a documented owner-controlled disable/recovery path. Do not promise resilience to an account-wide GitHub outage, loss of all trust roots or an owner revocation.

## Ordered acceptance, assigned to existing owners

- [ ] F01/F02 (#24): complete authenticated census including private targets; show explicit inaccessible/archived/disabled/held dispositions, least-privilege read and write allow/deny canaries, no private metadata in public artifacts.
- [ ] F03/F04: reproduce startup_failure, diagnose and fix with regression coverage; demonstrate PR event, push/CI wakeup, schedule and missed-event catch-up at the receiving revision. Prevent event storms and stale workflow-pin drift; qualify old/new caller compatibility.
- [ ] F03/F04: extend existing ledger/reservations for across-run recursive state and shared writer arbitration; qualify restart, duplicate/out-of-order wakeups, head/base changes, dependency propagation, exhausted budgets, and two-run convergence. Demonstrate no duplicate mutations and no forced ref writes.
- [ ] F03/F04/F05: select separate recovery host and qualify independently hosted read-only watchdog and prior-release recovery package; inject primary YAML startup failure, broken controller, stale heartbeat, runner failure, incompatible release, corrupted package and provider outage. Prove recovery proposes correct scoped change when eligible, and holds for disabled/revoked/missing trust or permission; test simultaneous active observers and stale lease rejection. No bypass of required checks or deliberate disablement.
- [ ] F06/F04: native and structural rules first; benchmark syntax-aware repair and admitted local models against residual cases, independent consumer oracles, adversarial fixtures and locked held-out cases. No model decides permission, changes gates or self-certifies.
- [ ] F03/F04 (#24): qualify remote writer happy/stale/denial/non-overwrite/repeat/rollback, fresh checks, exact-tree receiving evidence; show one real eligible public repair then a private pilot under its own controls. Repair standards itself through the independent qualified path and show a second conflict arising from the first merge is processed on fresh state.
- [ ] F07: measure verified repair coverage and harmful acceptance, time to convergence, age/backlog, missed wakeups, version drift, recovery time, duplicate writes, regression escape, reviewer burden and runner/API spend. Track unobservable or held outcomes separately. Promotion/rollback requires independent evidence; record negative results. Perform periodic bounded recovery drills.
- [ ] F01/F03/F07: staged enrollment of all active owned repos; report per-repo installed and executed versions, authorization and coverage gaps, explicitly reconcile GitHub issues and existing conductor tracks. Do not claim all conflicts resolved from observer green status.

Primary references: [GitHub token event semantics](https://docs.github.com/en/actions/concepts/security/github_token), [event and scheduling semantics](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), [reusable workflow configuration](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations), [workflow disablement](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows).

This document is a scope extension, not implementation evidence. Preserve the existing gates and concurrent F06 work. Implement each behavior fixture-first, run the canonical Python 3.15.2 policy suite and independently verify hosted receiving evidence before marking acceptance.

## Deterministic replay-first decision and acceptance rule — 6 December

This is a mandatory future dispatch invariant, not model admission. Reuse the
existing F03 controller, tree assembler, independent verification and F06
admission/reservation boundaries. Do not introduce another writer.

- Establish exact repository/PR/head/base/policy identity and fresh eligibility.
  Replay the qualified deterministic repair methods first.
- A deterministic candidate independently verified against its exact tree
  receives zero model calls. A candidate with missing, contradictory or failed
  verification is held, never escalated to a model.
- Missing evidence, failed mandatory checks, stale identity, blocked paths,
  owner holds, policy or permission denial, acquisition failures, and ambiguous
  or malformed inputs are hard holds. A model cannot decide to override them.
- Only an eligible unresolved conflict with a canonical semantic residual and
  no safe deterministic candidate may reach the read-only Liquid proposal path,
  after independently authenticated F06 admission and the existing durable
  call reservation. At most one bounded call per eligible operation identity;
  no retry or alternate model after a hold or exhausted budget. Proposal output
  requires independent acceptance and cannot authorize writes or merge itself.
- `replay_model_route` is an offline synthetic acceptance oracle in the existing
  controller module. It returns a simulated call budget and explicitly false
  authority fields; it does not authenticate fixture evidence, allocate a live
  reservation, dispatch inference, execute patches, or alter the live observer.
  Keep the tests and public/synthetic replay evaluation distinct from live
  routing and the separate #313 policy-oracle and #316 residual research.
- Verify the zero-call and one-call bounds with fixtures, including fresh
  identity, exact candidate-tree verification, failed/missing gates, protected
  paths, contradictory results, absent admission and exhausted budgets. F06
  coordinates admission; F04 verifies acceptance; F07 measures unsafe acceptance,
  post-merge regressions, abstention, cost, verified repairs and default-branch
  recoveries, not merely flags or drafts. No production enablement or authority
  change in this increment.

The test-only PR #321 baseline at `5dd43cce3149ded6937579526c7abb68daaca376`
[failed as intended](https://github.com/edithatogo/repository-standards/actions/runs/47592696442/job/145902485006):
the full policy run reported the missing replay route import, one error across
1,641 tests with 39 existing skips. Corrected-head qualification and independent
review remain separate requirements.
