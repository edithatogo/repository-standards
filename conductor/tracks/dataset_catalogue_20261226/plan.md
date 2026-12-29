# Implementation plan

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
