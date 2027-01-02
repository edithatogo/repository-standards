# External metadata-only catalogue canary

[Estate coordination issue #950](https://github.com/edithatogo/repository-standards/issues/950) · [Historical catalogue track](index.md)

## Scope and source contract

This is the first bounded follow-on work package. It extends the existing
projection rather than replacing the received catalogue. Historical qualification
and its counts are unchanged. No real Athena source, provider policy, operator
deployment, Unity Catalog registration, HF payload or scientific admission is
included.

- Stable source identity: `external:<authority-slug>:<source-slug>`, independent
  of edition, release and distribution. CKAN name is a deterministic hash of
  this identity. The versioned metadata object has exactly seven allowed fields:
  source ID, title, authority, edition, source URL, licence-information URL and
  access class. The two URLs are reviewed landing pages, not payload links.
- Separate exact-metadata SHA-256 approval plus timezone-aware expiry. Missing,
  expired and drifted decisions are excluded. Invalid metadata/approval shape is
  a hard failure. The approval is for discovery only, not rights to the
  underlying data. No automatic acceptance or downstream inference.
- The native CKAN projection accepts explicit synthetic inputs; the live
  snapshot and Hub/GitHub policy remain unchanged. The metadata-only serializer
  always emits zero resources, no inferred licence and no payload. No new
  catalogue backend or external network lookup.

## Evidence and receiving gates

- [x] Bounded offline unit tests: native publication, approval, downgrade,
  mocked CKAN reconciliation/list/search/detail readback, zero-write replay and
  expiry. 26 tests passed (22 existing + four new) under Python 3.15.1.
  The initial 3.11 run with macOS symlinked temporary paths failed six existing
  private-path assertions; using the actual supported runtime and canonical
  temporary directory passed the unchanged baseline (22/22), then the candidate
  (26/26). Ruff lint and compilation passed on the three changed Python files.
- [ ] Current-head full native policy suite, preflight and independent review.
  The working environment did not have a full repository checkout; the focused
  suite was rebuilt from the pinned public source. Do not equate that with full
  hosted CI.
- [ ] Isolated CKAN 2.12.2, not production: verify creation with no resources;
  downgrade a synthetic previously downloadable entry in place; verify old
  resource IDs/URLs absent from anonymous detail, resource pages, API, search
  and export, or prove those routes are blocked. Confirm cache behavior and
  withdrawal/restore, replay and fresh lease receipts. No Docker CLI was
  available for this author check; actual CKAN behavior has not been verified.
- [ ] Reconcile source-identity namespace with existing registry, include
  metadata-only authority/edition records in the existing governed Unity
  Catalog feed, and qualify exact approval parsing, lineage and withdrawal with
  the installed operator. Do not enable live external records until these gates
  and protected receiving pass.
- [ ] Assess all 117 Athena vocabularies individually against native
  licensing, exact versions and mapping rights. Preserve restricted/unknown
  payloads; no mixed Athena export. Only after external metadata canary
  acceptance qualify a reviewed rights-cleared source release, immutable
  manifest and one producer/four pinned consumer receipts (issue #950).
- [ ] Reconcile the owner's full estate, apply the shared contract in adoption
  waves and measure avoided duplication and actual receiving. The historical
  track remains completed for its original scope only; this new work is open.
