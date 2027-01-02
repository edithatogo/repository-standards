# Evidence queue, ownership locks, and runner (partition 4)

Scope: partition 4 only. No `compile_aw`, infra, or rollout changes, and
no required gate is weakened.

## Pipeline

1. **Estate collector** - Estate conformance writes
   `audits/latest/estate-conformance.json`.
2. **Ranked issue queue** - `.github/workflows/evidence-queue.yml` runs on
   that workflow's successful completion (or manually), expands violations
   into items, and ranks them with `scripts/evidence_queue.py`
   (severity, then age; retries sink).
3. **Dashboard issue = source of truth** - the workflow upserts the single
   open `[dashboard] Evidence queue (source of truth)` issue (marker
   `evidence-queue-dashboard:v1`, label `evidence-queue`), top 100 items.
4. **Agent attempt** - one owning agent claims an item and opens a PR with
   the same lock label.
5. **Merge** - normal required checks/review apply unchanged.
6. **Verify-on-main receipt** - verification re-runs on `main`
   (`.github/workflows/reusable-evidence-verify.yml`); the receipt
   (`evidence-queue-receipt:v1`, main SHA, runner) marks it `verified`.
7. **Failures re-queue** - `attempt_fail`/`pr_closed`/`verify_fail`
   returns the item to `queued`, increments attempts, clears owner, and
   records `last_failure`.

## Ownership locks (one agent per repo/PR)

- Label `agent-lock:<agent-slug>`; `claim()` refuses a second agent and
  refuses everyone under conflicting locks; same-agent re-claim is
  idempotent.
- Concurrency group `evidence-queue-<repository>-<check>`,
  `cancel-in-progress: false`; dashboard writer uses
  `evidence-queue-dashboard`.
- Release on verify or re-queue.

## Runner routing (conserve private minutes)

- Private + pleiadesnas available:
  `[self-hosted, pleiadesnas, linux, x64]`.
- Private + unavailable: hosted fallback `ubuntu-latest`
  (`self_hosted_available: false`).
- Public: hosted `ubuntu-latest`, preserving pleiadesnas for private work.
- Same verify command on either runner: routing changes where the gate
  runs, never whether it runs.

```yaml
jobs:
  verify:
    uses: edithatogo/repository-standards/.github/workflows/reusable-evidence-verify.yml@main
    with:
      private: true
      self_hosted_available: true
      check: ruleset_main
```

## Runner registration - Dylan step (manual, one-off)

1. Private repo/org: Settings -> Actions -> Runners -> New self-hosted
   runner -> Linux x64.
2. On pleiadesnas run GitHub's download/config commands with labels
   `pleiadesnas,linux,x64` (`self-hosted` is added automatically):
   `./config.sh --url <url> --token <one-time-token> --labels pleiadesnas,linux,x64 --unattended`
3. `sudo ./svc.sh install && sudo ./svc.sh start`; confirm Idle/green.
4. Private-repo only: never run fork PR code on pleiadesnas.
5. Until confirmed, callers keep `self_hosted_available: false` (hosted
   fallback).

## Activation checklist

- [ ] Merge; run Evidence queue manually; confirm dashboard issue.
- [ ] Dylan registers pleiadesnas; flip `self_hosted_available: true`.
- [ ] First item completes attempt -> PR -> merge -> receipt.
