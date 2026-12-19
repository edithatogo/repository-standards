# F03 commission evidence — 19 December 2026

Refs [#24](https://github.com/edithatogo/repository-standards/issues/24) and
[#192](https://github.com/edithatogo/repository-standards/issues/192).
**Held.** This specifies checks on a future reviewed commission, not an
instruction to create one. Do not dispatch another live transaction before
provider reconciliation and separate authorization. Do not enable a writer,
start a pilot, change protections or buy a plan on this evidence.

## Original transaction evidence

The [central workflow](../../../docs/merge-conflict-automation.md#central-synthetic-transaction)
keeps automatic boundary tests separate from remote qualification.
Only a completed, successful first manual attempt of workflow `438767012`
on central main can supply a `canary`. Require the reviewed workflow `path`,
`revision`, run `id`, integer `attempt` 1 and `artifacts` containing both
`denial` and `write`. Each pin is the numeric artifact `id` and lowercase
`sha256` of the **original ZIP**, without the algorithm prefix. Obtain and
review these independently before fixing the commission digest in policy.
Never pin a fresh hash of a repacked file or trust a digest from the receipt.

The public worker checks both exact source sets, native run and step results,
archive metadata and bytes and the denial, nine transactions including
compensation and cleanup, and explicit refusal of the real head advance.
It rereads artifact metadata and the run. A skip, expired ZIP, rerun,
missing request evidence or mixed result is not success. In particular
[50450265666](https://github.com/edithatogo/repository-standards/actions/runs/50450265666/job/155666950607)
does not qualify. Expiry means stop and review, not permission to repeat.
This check is neither an independent signature nor an App writer canary.

## Private witness

The external control reader, **not** a public job or the state App, must
review private evidence and deliver the following `state_proof` inside the
existing digest-pinned commission. Do not include `state_gates`, names of
private targets in public reports, or an extra key in the worker.

- Bind the same `observed_at` and state `repository_id`. Require
  `actions_enabled: false` from [Actions permissions](https://docs.github.com/en/rest/actions/permissions#get-github-actions-permissions-for-a-repository).
  Record the separate reader's `app_id`, `installation_id`, single-item
  `repository_ids` and read-only `permissions` (metadata and administration)
  under `reader`. Authenticate the App, installation, exact selection and
  source responses privately. The worker checks their binding, not the
  truth of a self-issued assertion.
- Retain original private evidence for `zero_cost`,
  `local_ownership_excluded` and `rollback_tested`. Pin each SHA-256 under
  `evidence`. Prove interrupted checkpoint recovery without repeating a
  write, including rejection of a forged ancestor. Never delete a watermark.
  [Private repository rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)
  require an eligible plan. Unknown entitlement or added cost means hold;
  no fallback to an unprotected free private repository or public state.
- Record two [repository rulesets](https://docs.github.com/en/rest/repos/rules#get-a-repository-ruleset)
  as `branch` and `tag`. Use active rules without bypass or exclusions.
  For `refs/heads/f03-state-v1/*` require deletion and non-fast-forward
  prevention. For `refs/tags/f03-watermark-v1/*/*` require deletion and
  update prevention. The state App must not be exempt. Recheck IDs, source,
  target, exact conditions, complete rules, enforcement and update timestamps
  using the existing state token. The data reader may not see bypass actors;
  the independent admin observation must show an empty list, and the current
  caller must report no bypass. Verify the store is still the same private,
  non-fork repository before each journal or target write, including after
  granting a token. A changed or unavailable control stops work.

The protected commission digest is the trust anchor. The job does not
possess administrative access, independently measure billing or verify the
private evidence bytes. The issuer must revoke on drift rather than wait
for expiry. A live read is not an atomic lock. Follow the
[stop and recovery procedure](../../../docs/cumulative-maintenance.md#interrupted-private-checkpoint).
On rollback keep hosted operation off; never reuse a labels-only commission
or remove already accrued charges. No change to approval counts or grants.
