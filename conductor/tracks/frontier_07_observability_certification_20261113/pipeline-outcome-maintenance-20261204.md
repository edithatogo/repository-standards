# Operational outcome maintenance — archive failure as a receiving case

Status: proposed extension of F07 observability and F03 bounded remediation;
refs #69 and #192, not a separate estate collector or writer. 2026-12-04.

## Actual observed case

- [August raw retention incident](https://github.com/edithatogo/fyi-archive/blob/0e656465c39cc8d48accbb4746ec298d7329ad46/conductor/tracks/nz_hf_automation_recovery_20260830/raw-retention-review.md):
  a credited batch omitted original request/attachment objects; subsequent
  verified artifact restore still provided only temporary retention.
- [October](https://github.com/edithatogo/fyi-archive/actions/runs/36848188458)
  and [November](https://github.com/edithatogo/fyi-archive/actions/runs/41298371645)
  consolidation attempted 205/200 rows against 33,217 previously published
  rows; the existing decrease guard refused both.
- [December](https://github.com/edithatogo/fyi-archive/actions/runs/46750506324)
  publication failed before upload because retained merge artifacts could
  not be downloaded. [Daily sync](https://github.com/edithatogo/fyi-archive/actions/runs/47151587940)
  passed remote verification with zero materialized rows; its diff is local-only.
- [Controller](https://github.com/edithatogo/fyi-archive/actions/runs/47285064146)
  recorded zero active workers and a zero daytime cap but described the
  disposition as worker blockage; next ID 250001 and zero pending batches.
  An exhausted ID horizon is not source completeness.
- Existing receiver candidates: archive #465 (queue), #467 (non-destructive
  publication and additive candidate), #468 (outcome/status correction),
  fyi-cli #536 (source-boundary plan), FOI-O #225 (downstream reconciliation).

## Additional capabilities warranted by this case

| Requirement | Reuse / first increment | Qualification boundary |
| --- | --- | --- |
| Operational outcome, not job conclusion | Existing consumer typed summary + existing central inventory/check receipt | Distinguish source observed, mirror verified, zero materialization, blocked, unknown, genuine no-change |
| Artifact durability and recoverability | GitHub artifact metadata and consumer-approved readback receipts; current F07 follow-up approach | Expiry horizon, last independently verified durable copy, expected downstream consumption; do not download arbitrary artifacts |
| Queue/lease truth | Consumer exact range/run/receipt and active-work state | Separate intentional pause, cap, exhausted range, orphaned/stale lease, missing receipt; never auto-release from age alone |
| Cross-repository dependencies | Existing estate repository IDs and exact producer/consumer pins | Detect qualified upstream release not consumed, stale API/CLI adapter, mismatched schema/pin; require consumer test evidence |
| Change safety | Existing deterministic repair, candidate verifier and scoped PR process | Detect replacement snapshot vs delta, unexpected identity loss, missing partition; count alone insufficient |
| Coverage and missingness | Existing bounded inventory and unknown/deferred status | Explicit denominator and conservation; no missing-is-zero or success-is-complete inference |
| Progress and failure budgets | Existing follow-up and bounded recursion | Track meaningful progress since last verified receipt; deduplicate by exact input/producer/consumer identity; no retry storms |
| Incident prevention | Existing maintenance evidence and policy tests | Reproduce a false-green, expired artifact, partial snapshot, zero work/cap and wrong consumer revision in synthetic fixtures |

## Implementation sequence

1. Start at the consumer: qualify archive #468 typed local-diff scope and
   separate controller disposition; qualify exact additive candidate and
   durable retention at the archive. No central artifact payload collection.
2. Define minimal optional outcome evidence mapping for one more estate
   consumer (e.g. CareOps deployment/recovery qualification): declared expected
   operation, observation scope, immutable input/output identities, observed
   progress counts, durable receipt status and outcome time. Keep private
   names, paths, logs and payloads out of public estate artifacts.
3. Extend the existing F07 collector/consumer receipt rather than create a
   second scheduled scanner. Read-only access, bounded paginated metadata,
   authenticated receipt validation, no inference from missing or inaccessible
   scope. Advisory dispositions only; standard receipt versions and immutable
   producer and consumer pins. Use capability declarations to avoid demanding
   a data-progress counter for ordinary libraries or intentionally static jobs.
4. First deterministic checks: expected vs actual operation; output freshness
   and progress with a declared observation window; artifact expiry before
   downstream receipt; pending versus actually active lease; source/consumer
   pin drift; snapshot/delta identity conservation. An expected quiet period,
   no new records after a verified source scan, deliberately closed window,
   external authorization block and stale/no observation are distinct.
5. Route reproducible low-risk fixes through the existing native Git/Ruff
   deterministic proposal path; semantic or rights-sensitive findings remain
   advisory and require explicit scope. Never grant a model cloud egress,
   credentials or automatic publication. No automatic rerun of source reads,
   expiry-driven recapture, controller reset or destructive state repair.
6. Independently replay synthetic positive/negative cases and one receiving
   consumer with actual read-only metadata, then record exact receiving-main
   results and retrospective outcome follow-up using the existing F07 contract.

CareOps LAI #387/#402/#403 are still candidate maintenance lanes, not evidence
of a production writer. Do not duplicate that code in consumer repositories.
Prefer native metadata and deterministic invariants; only escalate to a model
for genuinely semantic ambiguity. Preserve historical receipts and protected
source/rights boundaries. No new provider credentials, scheduled work, model
execution, automatic fixes or privileged activation authorized by this note.

## Scheduling-specific acceptance

An intentional NZ daytime source hold is an expected policy disposition,
not a failed worker. Distinguish source work windows (local civil timezone,
DST-aware), shared host budgets, zero work with a genuine source observation,
and missing observations. Offline restoration, validation and processing
must not be delayed merely because the source window is closed. The archive's
#469 adds a locally verified, immutable queue identity and a structural
readback gate for new bound controller state; it does not authenticate a
remote receipt or approve production acquisition. The central observer must
never widen a source budget or release a lease based on age or status alone.

## Runner availability and stage-aware recovery increment

The archive [offline AI security run 47289458613](https://github.com/edithatogo/fyi-archive/actions/runs/47289458613)
is queued with no assigned runner and labels `self-hosted, linux, x64,
ai-security-offline-apple` plus the run-specific label. This is a concrete
capability/availability observation, not a security failure or pass.
Distinguish required checks, advisory checks, queued/unsupported runner
capability, cancelled runs and stale head identities. Before rerunning,
verify exact current head, runner availability and retry budget; never
weaken the security lane or expose runner credentials. Track a bounded
queue-age threshold and report no-progress separately from active work.
Archive #470 extends the concrete case to exact selected queue identity,
private immutable raw storage readback and retained failed lease; a
structurally valid receipt does not by itself prove remote bytes. The
central observer remains read-only/advisory, reusing the existing collector
and F07 rather than copying the worker or reading raw payloads. No new
central scheduler, writer or credential configured.
