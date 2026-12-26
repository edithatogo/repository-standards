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
- [~] Submit the validated 31 public discovery records when registry write access is available.
- [ ] Confirm upstream registry reception and recheck public coverage.
