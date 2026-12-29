# GitHub Actions defaults for shared maintenance

**Blocked on repository administration access.** F02 owns the settings check
under [Deliverable 4](plan.md). The owner requested the read and write default
for a fixed set of 173 repositories with an active
`.github/workflows/merge-conflict-reconcile.yml`. All 173 defaults are
unknown. The Cloud run made no settings changes.

## Reconciliation

| UTC | Observation | Result |
| --- | --- | --- |
| 28 December 2026, 07:44 | The operator checked each existing setting before applying changes. | All 173 reads returned HTTP 403. The operator sent zero PUT requests. |
| 29 December 2026, 14:01 | A separate read-only check repeated the settings requests for the same repository IDs. | GitHub denied all 173 reads. No independent local result was available to verify. |
| 29 December 2026, 14:02–14:03 | [F01 inventory](../frontier_01_evidence_inventory_20261113/index.md) matched repository IDs, default branches, workflow IDs, paths and active states. | All 173 remained active. The source changed in 53 repositories. A further adopter falls outside the approved set. |

The selected workflows still declare `contents: read`. An explicit permission
continues to govern the job after a repository default changes. The inventory
also found 11 other active workflows across six repositories with jobs that
inherit the default. Check those jobs again before a change. Keep repository
names, numeric IDs, individual receipts and workflow paths in the private
operator record.

This request is a bounded exception to the [default permission guidance](../../../docs/solo-maintainer-standard.md).
It does not change the baseline for other repositories, enable disabled
workflows or grant the [F03 writer](../frontier_03_managed_remediation_20261113/index.md)
additional authority. The [completed catalogue pilot](../dataset_catalogue_20261226/index.md)
and its dataset-scoped publisher retain their own acceptance evidence.

## Resume and verify

1. Check for an existing operator run and its results before retrying.
   Reconcile the fixed IDs with the latest source and workflow state. Keep
   changed or unavailable targets open for review. Do not substitute adopters.
2. Use a repository administrator session to [read the current settings](https://docs.github.com/en/rest/actions/permissions#get-default-workflow-permissions-for-a-repository).
   Capture both `default_workflow_permissions` and
   `can_approve_pull_request_reviews`. A successful login or an active
   workflow alone cannot establish either value.
3. Skip repositories already set to `write`. For a verified `read` default,
   confirm the original settings still match and change only the default.
   Preserve the pull request approval option, workflow files and protections.
4. Read both fields back independently. Require one result for each of the
   173 distinct approved IDs, all defaults set to `write` and no approval
   changes. Retain before and after values and UTC times privately. Record
   the aggregate result in [F02 metadata](metadata.json). Keep any missing
   or denied read, mismatched identity or approval drift open.

For rollback, use the recorded before value only for a confirmed change by
this operation. Recheck that the current state matches the recorded result
before restoring the default and verify both fields afterward. Never infer
a previous value from a failed read.
