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

## Phase 4. GitHub delivery to Hugging Face
- [x] Pin the Hub client and validate only the reviewed registry files.
- [x] Isolate main-branch OIDC publishing from read-only catalogue discovery.
- [ ] Verify the dataset's Trusted Publisher grant on a hosted runner.
- [ ] Read back the proposed bytes and reconcile the accepted parent separately.

## 26 December 2026 reconciliation

`#676` (`55b95ffb9e0589f5b027f1ee36c95f82b3e37324`, merged `2026-12-26T10:01:25Z`; push `Policy gate` [51931782699](https://github.com/edithatogo/repository-standards/actions/runs/51931782699) passed: `policy-gate` `160562213539`, `policy-coverage` `160563239892`) and `#688` (`49e553e6e4d1e55bf4e747e0a5ae99dfee1f81e9`, merged `2026-12-26T12:45:04Z`) are preserved intact. `metadata.json` now records `registry_authorisation: "publisher_configured_verification_pending"`; the first hosted permission check ([run 51945059752](https://github.com/edithatogo/repository-standards/actions/runs/51945059752/attempts/1)) validated the three reviewed files against 108 listings but returned `RepositoryNotFoundError` during its account permission check without proposing changes. Hosted upload-plan verification, upstream registry reception (`registry_update_received: false`), byte read-back, and `estate_rollout_verified: false` remain open.
