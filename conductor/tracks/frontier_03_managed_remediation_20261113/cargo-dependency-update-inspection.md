# F03/F05 — deterministic Cargo dependency-update inspection

Refs #192, #24; A03 in the existing estate roadmap. This is a bounded advisory
adapter for the existing F03 inspection route, not another control plane, writer,
model, resolver, or replacement for Renovate. It makes no API calls and never
executes Cargo, package scripts, or code from the target repository.

Use scripts/cargo_dependency_update.py with --kind manifest or lock, --before,
--after, --before-blob and --after-blob. The caller must supply the actual bytes
and independently observed exact Git blob IDs at the PR's reviewed base/head.
Git SHA-1 here is a content identity check, not an authenticated provenance
receipt. No path or PR source identity is inferred from the file bytes.

Manifest comparison uses TOML and exact-type recursive equality of the complete
parsed document after masking only corresponding changed version slots in
dependency tables (including workspace and target tables). Classifies numeric
version-prefix changes without resolving Cargo ranges. Unsupported operators/
arity changes, nonregistry sources, prereleases, downgrades, major and zero-major
changes, and non-version semantic changes remain held. Every manifest-only
result holds for missing independent resolution; formatting/comment-only
differences are not semantic changes. The complete PR diff must still be checked.

Lock comparison reuses scripts/cargo_lock_sbom.py (unchanged) for source inventory
and graph validation. Bounds input to 2 MiB, 2000 package records and 20000
dependency entries. Refuses unsupported lock metadata, duplicate dependencies,
checksum placement on nonregistry packages and unresolved/ambiguous edges.
Counts added/removed version-specific package identities and graph edges,
checksum changes for unchanged identities, and unambiguous same-source
crates.io version transitions. It holds unmatched/ambiguous replacements,
source changes, unexpected checksum changes, lock format changes and unsupported
version transitions. Graph counts reflect version-specific edges, not proven
API changes or binary linkage. Even patch-only results are inspection proposals,
not compatibility, vulnerability, licence, source provenance, resolution or
merge approval. Reports contain only blob IDs, counts and fixed reason codes,
not raw manifests, dependency names, paths or registry URLs. Treat reports from
private repositories as private; aggregate policy still applies.

## Observed public example

Read-only native GitHub observation of public CiteLattice #35, open at base
c1654c5c0453e03fde38aabdfbf8fedc2e4a5a84 and head
02e5de84b251afb83d876720cde5efcfae689329. The observed diff contained exactly two
modified Cargo.toml files and no changed lockfile. Acquired those exact four
public Git blobs via the connector, reconstructed their original bytes locally
and independently matched the Git blob hashes before running the actual CLI.

- backend-probes/Cargo.toml: 9ae5b5b7a67efc1de8d4f33aa882c749fd11ab17 to
  af509307a539628e3b849fac3b11c77bf76f5d37. Parquet declaration 56 to 60.
  One major change, hold_major/version and manifest-only resolution hold
  (actual reason codes major_version_change, manifest_only_resolution_unverified).
- crates/citelattice-export/Cargo.toml: 09dc6c36b4f96fe4ce2b4f652ae9b3e290017f9e
  to ac9ecc5bab662574e986c5c5dedfdcf065486bad. Parquet 60.1.0 to 60.2.0.
  One minor change, manifest-only resolution hold.

Both returned disposition=hold and all authorization flags false. This is a
single public PR observation, not a full estate scan, not dependency acceptance,
and no target repo source or state was changed. Source comments indicate the
backend probes require separate isolated compatibility/licence/performance
qualification. Do not infer that a security-labelled update is safe to merge.

## Validation and next gate

Python 3.13.5: missing-module RED; nine focused tests passed; added two failing
negative subcases (duplicate edge and misplaced checksum), corrected and reran all
nine methods successfully. compileall passed. Exact existing SBOM blob
727f1474178bbd4008933b536809bd8d49efb316; implementation
5d484c378684928b2bd85888ad4444f36397411d; tests
be835e4a25288061e913233b39516f26bb95e7ec. Full local policy unavailable due to
direct GitHub DNS and qualified Python runtime unavailable in this workspace.
Require hosted policy and exact-head independent review, then receiving checks.
No scheduled collector or signed inventory schema changed. Extend to actual
native resolution/rebuild, review upstream advisories/licences, exact-head
evidence and existing F03 plan/reservation and App gates before automation.
