# Implementation plan

## Phase 8. Refresh evidence

The catalogue integrator owns the paired launcher, local receipts, contract
tests and runbook. Keep the hosted pilot and the private schedule separate.

- [x] Reconcile [#842](https://github.com/edithatogo/repository-standards/pull/842)
  with its receiving tree, the next hosted refresh and live metadata changes.
- [x] Bind the CKAN receipt to the exact owner receipt. Check an explicit
  observation window without publishing, extending access or modifying state.
- [x] Reproduce the missed interval with a valid older pair. Test stale,
  mixed, held and busy states and exercise the checked operator path.
- [ ] Confirm an unattended owner refresh using a recorded execution and
  fresh matching receipts from the same interval. Keep this check open
  while only direct execution has been observed.

## Phase 7. CKAN discovery

The catalogue integrator owns the publisher, reviewed public selection,
deployment, offline tests, runbook and this track. Retain the separate
owner and public contracts. Keep live state outside source control.

- [x] Verify the receiving revision of phase 6 and review the metadata boundary.
- [x] Implement one-way projection, drift checks, withdrawal and replay.
- [x] Deploy CKAN and its database and index locally with isolated credentials.
- [x] Connect publication to successful owner refreshes and verify anonymous
  search, links, exclusions, restart, recovery and source immutability.
- [x] Record the [operator qualification](qualification.md#ckan-discovery)
  and run the native repository checks.

## Phase 6. Owner catalogue

The same work package owns the [operator deployment](../../../docs/dataset-catalogue.md#owner-catalogue).
Only the source implementation and public file decisions enter Git.
The operator retains private evidence. The public pilot remains independently
reversible and its historical receipts retain their original counts.

- [x] Compare authenticated discovery with both public listings. Classify
  archived and forked projects and scan active original trees.
- [x] Extend local analysis with reviewed Hub configurations and a pinned
  GitHub worked example. Verify exact inputs and exclude restricted payloads.
- [x] Start a separate authenticated service with a persistent database,
  reject anonymous access and verify every logical table after restart.
- [x] Install recurring owner reconciliation using fresh provider listings,
  bounded feed age, one writer, drift checks and an atomic receipt.
- [x] Check coverage, access, licence labels, lineage, freshness, queryability
  and holds with the [operator qualification](qualification.md#owner-verification).

## Phase 5. Physiology archive registry refresh — 30 December 2026

The existing catalogue work package owns this metadata-only refresh. The root
integrator owns independent review and external receiving; the assigned registry
writer owns `profiles/huggingface-registry/{additions.json,notice.md}`,
`scripts/huggingface_registry.py`, `tests/test_huggingface_registry.py`, the
live-state assertion in `tests/test_sync_conductor_views.py`, the
dataset-catalogue runbook, and this track's plan, index and metadata plus its
single status marker in `conductor/tracks.md`. Work is isolated on
`work/physiology-registry-20261230` from
`6874349bd7089e488f40b107d9d3417fb01d1788`.
The receiving base advanced through unrelated PR #807; the candidate was rebased
without conflicts to `7f761945fca4401f03e264dc352e58d8cafe0cb4`. Owned publisher,
input and test bytes were unchanged by that rebase; applicable focused checks
and preflight were repeated on the new base.

- [x] Recheck current main, all five open GitHub candidates and all open/draft
  registry Hub PRs: no overlapping batch or path owner was observed.
- [x] Verify the received registry at `15be17e7d05ef184cc0b2078bfae29dbdca3f8f6`:
  all three file hashes and all 31 previous addition records match. A complete
  fresh public listing has 109 identities, including three gated datasets;
  physiology-medallion is the sole public identity absent from the 108-entry
  public registry projection.
- [x] Replace the received additions with one conservative public archive row
  and bind the new parent, timestamp and exact output hashes. Preserve every
  previous record, policy and schema.
- [x] Execute the focused contract, read-only live proposal validation and
  changed-path preflight; preserve actual failures and incomplete attempts.
- [x] Obtain a complete policy-suite result on a capable receiving runner.
- [x] Independently review the exact candidate, pass applicable hosted checks
  and receive through the normal protected GitHub path.
- [x] Submit the reviewed batch as the registry owner, verify publisher readback and
  independently observe registry receiving and fresh complete public coverage.

The authoritative current-batch status is in [metadata.json](metadata.json).
The completed pilot and 108-entry receiving evidence below remain historical
facts. This refresh changes distribution metadata only; it provides no source,
rights, scientific, clinical or payload-preservation admission. Trusted Publisher
settings, grants, workflows, access labels and publisher scope remain unchanged.

### Author verification

The replacement-batch test first failed against the old 31-row input. After the
pin update, all 22 publisher tests passed with no skips under the existing locked
Hub environment. The read-only production `scripts/huggingface_registry.py check`
then passed for 109 public listings and exactly three proposed files; no
authorisation was requested. The executor required the existing estate-pinned
`socksio==1.0.0` transport package for its SOCKS proxy, installed only in the local
verification environment. Repository locks and hosted workflow dependencies did
not change.

Reopening the only completed track exposed a live-fixture assertion that required
at least one completed track at all times. The correction reconciles counts to
known reported states and each reported directory, identity and status to its
metadata. The existing completed-track open-gate/open-task checks remain; the
completed fixture explicitly checks its count. All 12 Conductor tests passed
with no skips, followed by the exact-base changed-path preflight across all ten
owned files. No runtime Conductor behavior changed.

The documented complete policy suite was invoked but its process ended with
exit 120 before a terminal unittest summary; its partial log is retained as
incomplete evidence. An earlier local live-check attempt also ended with exit
120; the subsequent complete read-only command passed. A storage constraint was
observed during investigation, but the exit cause was not established. These
attempts are not reported as full-suite success. The following checks supersede the initial pending results.

### Registration and local refresh

[Standards #811](https://github.com/edithatogo/repository-standards/pull/811)
merged at `527fa9a`. The ten files matched the
[independent review](evidence/physiology-registry-20261230/registry-candidate-c3ba0417969c-independent-review.json).
All three required checks passed. The [policy suite](https://github.com/edithatogo/repository-standards/actions/runs/52768104996/job/163325579497)
ran 5,157 tests across 390 modules with 154 skips and no failures or errors.
[Enrolled Python security](https://github.com/edithatogo/repository-standards/actions/runs/52768104986/job/163325580039)
and [Native starter (docs)](https://github.com/edithatogo/repository-standards/actions/runs/52768105060/job/163325590416)
failed separately on that commit.

The owner submitted [Hub PR #3](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/discussions/3)
while delivery was queued. The proposal and [merged revision](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/commit/2bf1c047ecaa60c7ad9aa39f871678c2067cceac)
matched all three reviewed hashes. The [publisher](https://github.com/edithatogo/repository-standards/actions/runs/52768105267)
then verified the files on Hub main. The new canonical record preserved all 110
prior records. The anonymous inventory matched 106 open and three gated listings.

The first local refresh stopped on a GitHub repository using 64-character
object IDs. After the scanner accepted full GitHub SHA-1 and SHA-256 identifiers
and required matching commit and blob widths, both physiology projects scanned
successfully. Hub pins stayed unchanged. The local query returned the new entry
as listed, with source-specific review required. All 31 pilot tables matched
on both passes, with zero new objects on replay. This verifies local discovery
and leaves the physiological payload outside the analytical pilot.

- [x] Verify the [hosted refresh on the merged scanner](qualification.md#hosted-physiology-refresh)
  and reproduce the receipt from its recorded inputs.

## Phase 1. Discovery
- [x] Reconcile paged public metadata and inventory repository manifests.
- [x] Repair the AC-05 reader in its owning project and verify live coverage.

## Phase 2. Qualification
- [x] Stage approved configurations by immutable source path and digest.
- [x] Register isolated tables and verify parity, access and no-op replay.

## Phase 3. Integration
- [x] Automate verification and document refresh, hold and rollback.
- [x] Validate local policy and verify immutable files against the Hub.
- [x] Check the received files and [first hosted refresh](https://github.com/edithatogo/repository-standards/actions/runs/51923651483) against the local pilot.
- [x] Submit the 31 reviewed discovery records in [Hub PR #2](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/discussions/2).
- [x] Confirm [registry reception](qualification.md#accepted-registry-and-catalogue-refresh) and recheck all 108 public listings.

## Phase 4. GitHub delivery to Hugging Face
- [x] Pin the Hub client and validate only the reviewed registry files.
- [x] Isolate main-branch OIDC publishing from read-only catalogue discovery.
- [x] Verify the dataset's Trusted Publisher grant with a hosted upload plan.
- [x] Verify the three proposed files by digest at the immutable Hub PR revision.
- [x] Match all three approved digests on registry main and repeat the hosted refresh.

## 26 December 2026 reconciliation

[PR #676](https://github.com/edithatogo/repository-standards/pull/676)
landed at `55b95ffb9e0589f5b027f1ee36c95f82b3e37324` at 10:01:25 UTC.
The [push policy gate](https://github.com/edithatogo/repository-standards/actions/runs/51931782699)
passed both jobs (`160562213539` and `160563239892`).
[PR #688](https://github.com/edithatogo/repository-standards/pull/688)
landed at `49e553e6e4d1e55bf4e747e0a5ae99dfee1f81e9` at 12:45:04 UTC
after the [account check](https://github.com/edithatogo/repository-standards/actions/runs/51945059752/attempts/1)
returned `RepositoryNotFoundError`.

The [hosted upload plan](https://github.com/edithatogo/repository-standards/actions/runs/51951046808)
passed. The owner opened the proposal after the Hub denied automated PR
creation. [Verification evidence](qualification.md#registry-proposal-and-readback)
covered the proposal at that point. The owner accepted it the following day.

## 27 December 2026 owner decision

The owner requested acceptance of the reviewed PR #2. The
[manual attempt](https://github.com/edithatogo/repository-standards/actions/runs/52064143887)
received HTTP 401 from the Hub merge endpoint. The temporary command was
removed in [#699](https://github.com/edithatogo/repository-standards/pull/699).

The owner merged PR #2 through the Hub client at 05:54 UTC. The
[accepted revision](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/commit/15be17e7d05ef184cc0b2078bfae29dbdca3f8f6)
matched the reviewed files and all 108 listings. The
[hosted refresh](https://github.com/edithatogo/repository-standards/actions/runs/52065502242)
found zero missing or held IDs and compared all 31 pilot tables twice.
This completes the public catalogue pilot. Wider rollout and private
collections remain outside this track.

## 29 December 2026 reconciliation

- [x] Reconcile both receiving commits with the [post-merge verification](qualification.md#post-merge-verification).
  The saved evidence confirms the 108 listing matches and the reproducible
  31-table replay. Keep the separate Atlas privacy findings outside pilot
  acceptance.
