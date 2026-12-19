# F03 upgrade handoff — 19 December 2026

[Work package #192](https://github.com/edithatogo/repository-standards/issues/192)
under the [F03 plan](plan.md). This narrows the existing
[controller](../../../scripts/maintenance_upgrade.py) for independently
reviewed upgrades. The [tests](../../../tests/test_maintenance_upgrade.py)
use a synthetic provider, including a switch of non-status protection
and the audit deadline passing during intent. The
[transaction hold](https://github.com/edithatogo/repository-standards/issues/24#issuecomment-7863979287)
and [commissioning gates](../../../docs/cumulative-maintenance.md#commissioning-and-pause-controls)
remain. No consumer has been enrolled.

## Evidence required

For a prequalified producer pin only, the digest-pinned commission's
`upgrade_reviews[repository_id].required_checks` must list the exact,
nonempty set of active strict ruleset contexts. Every context must name
one of the independently verified PR jobs and bind GitHub Actions App
15368. An extra local requirement is a hold, **not** a reason to remove
the protection. Pin the full active rules response at the same time in
`rules_sha256`: use `mc.digest(sorted(rules, key=mc.canonical))` with
`maintenance_capabilities` as `mc`, from `rules/branches/{branch}?per_page=100`.
A full page is inconclusive. The digest covers non-status rules, including
PR review requirements, but not off-response settings or bypass actors.
No independently reviewed inventory and digest means no handoff.

Match every selected job (also the optional, non-required ones in the
verification plan) by its check-run URL to a unique completed success
from that App at the reviewed SHA. Read all attempts, not just the latest.
Hold on incomplete evidence, rerun ambiguity or changed protection. Recheck
after reserving merge intent; an uncertain outcome requires reconciliation,
never a second mutation. This does not commission a writer, bypass native
rules or qualify a new change class.

Require `owner_audit` in the same independent upgrade review. Before handoff,
the protected reader must persist the first HMAC-SHA256 draw over the
canonical JSON array `[repository_id, number]` (numeric PR number). On
reopen, head change, retry or key rotation reuse that sealed draw. The
writer receives only those two IDs, the original lowercase `draw_sha256`,
the independently verified private checkpoint `ledger_sha256` and the
complete audit summary. Never supply a sampling key or the journal to a
public worker. Missing or unverified private state means no commission.

As of the commission observation, require `complete: true` and counts for
all prior eligible automatic merges (`eligible`), selected (`sampled`),
audited on time (`completed`) and adverse (`adverse`). Include outstanding
obligations from previous windows. Set `oldest_pending_at` to the earliest
outstanding merge time (UTC epoch seconds) or null when none remain. Do not
clear a missed deadline with a late audit; stop and require incident review.
The writer binds the [10% selection](../../../docs/local-ai-pr-review-standard.md)
and evidence digest into merge intent. Selection does not request pre-merge
approval. Adverse evidence or a pending audit reaching seven days stops
handoff, including during intent. Cap commission expiry at the earliest
pending deadline so the API's own final authority check also enforces it.
These checks cannot authenticate an HMAC,
prove ledger completeness or perform the audit; those remain separate gates.
