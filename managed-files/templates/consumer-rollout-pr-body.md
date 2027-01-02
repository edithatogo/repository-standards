Automated consumer rollout from `edithatogo/repository-standards` (partition 3: managed-files sync).

- Consumer: `{{REPO}}`
- Pinned standards commit: `{{PIN_SHA}}`
- Delivery: pinned caller-update PR riding the merge train (squash auto-merge / merge queue where configured). This PR is not merged directly by the sync.
- Ownership lock: checked before opening; no open issue/PR carried an ownership-lock label (`standards:ownership-lock`, `ownership-lock`, or `managed-files:locked`).
- Local ownership: existing files that are not managed callers were not overwritten.

Updated managed caller files:

{{FILES}}

To pause future rollouts for this repository, open an issue or PR labelled `standards:ownership-lock`.
