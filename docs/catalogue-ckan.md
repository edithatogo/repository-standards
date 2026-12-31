# Search approved Unity Catalog metadata with CKAN

[Conductor phase 7](../conductor/tracks/dataset_catalogue_20261226/plan.md#phase-7-ckan-discovery) ·
[Qualification](../conductor/tracks/dataset_catalogue_20261226/qualification.md#ckan-discovery) ·
[Publication decisions](../profiles/ckan-publications.json)

Search the [local catalogue](http://127.0.0.1:5080/) on the operator host.
Try `physiology`, select a collection or browse [all datasets](http://127.0.0.1:5080/dataset/).
Each entry links to a source revision and, where available, the public project.
Read the source notices before reuse. A listing confers no access, licence or
scientific approval. A source may publish metadata only.

## Responsibilities

| Component | Responsibility |
| --- | --- |
| GitHub and Hugging Face | Publish source releases and determine access and terms. |
| [Owner catalogue](dataset-catalogue.md#owner-catalogue) | Verify listings and reviewed files. Register versioned tables in authenticated Unity Catalog. |
| [Projection](../scripts/catalogue_publication.py) | Check the current receipt, the public governance tables and independent public provider listings. Select approved fields. |
| [Local adapter](../tooling/ckan/actions.py) | Maintain CKAN entries and external links through CKAN actions. Compare the anonymous result and replay without changes. |
| [Web service](../tooling/ckan/portal.py) | Serve anonymous search and read-only metadata on host loopback while a bounded publication is valid. |

The publisher reads only the registered public `research.governance.datasets`
and `research.governance.github_projects` Parquet tables. It also checks the
registration properties of a reviewed GitHub-only release without opening the
analytical file. It verifies the immutable plan, receipt, registration, path,
digest and row count. No authenticated inventory, file list, payload, operator
path, source credential or Unity Catalog token goes into CKAN.

CKAN contains one listing per approved distribution identity. A Hub listing
needs a public, ungated, listed source at the observed revision and an approved
open canonical identity. An alias points to its canonical record. A public
GitHub project that accompanies a Hub release is a link. A separately reviewed
GitHub-only release has its own entry. The synthetic Voiage example links to
the methods notice at the reviewed commit. The local calculation restriction
and prohibition on redistribution and clinical inference remain in force.

## Operate the pair

Use the [owner prerequisites and feed](dataset-catalogue.md#refresh-and-query),
the [locked Python environment](dataset-catalogue.md#run-the-local-pilot), Linux, Docker Compose v2
with `--wait`, Bash, curl and Git. Use a trusted single-operator host. Reserve
loopback ports 18081 and 5080. Place the reviewed code on disk separately from
two disjoint, absolute state directories outside version control. The operator
must own both with mode 0700. Keep a verified copy of the code for the life
of the containers. The CKAN service mounts the portal code read-only.

```sh
export PATH="$PWD/.generated/catalogue-env/bin:$PATH"
umask 077
mkdir -m 700 -p "$OWNER_ROOT" "$CKAN_ROOT"
pair() {
    scripts/catalogue_with_portal.sh "$OWNER_ROOT" "$CKAN_ROOT" "$@"
}
pair start
# Supply a fresh authenticated owner-hub.json before each refresh.
pair refresh
pair verify
```

The [paired launcher](../scripts/catalogue_with_portal.sh) uses the owner
scripts in the same tree by default. For separately pinned engines, set
`OWNER_RUNTIME` to the verified owner source root. The installed operator
wrapper serialises calls, checks both manifests and runs the pair. Use it for
every refresh, including the existing six-hour owner polling cycle. A direct
owner-only refresh omits the portal interlock. The public GitHub workflow
runs offline contracts and the isolated pilot. It has no deployment path to
this host.

- **Start** checks the owner service and provisions a dedicated [Compose
  project](../tooling/ckan/compose.yaml). The web service starts closed.
  PostgreSQL and Solr use separate named volumes. Redis is ephemeral. The
  initial local provisioning action creates the organisation and editor.
  The writer requires editor membership and refuses a CKAN site administrator.
- **Refresh** closes access, refreshes and verifies the owner snapshot, then
  reconciles eligible entries. It checks the public list, search results and
  each detail record. A second reconciliation must make zero writes. An
  additional HTTP readback checks links, tags and fields. A failure removes
  the publication lease. The portal closes after eight hours without a
  successful sync, or earlier if the owner inventory reaches 36 hours.
- **Verify** rechecks the owner snapshot, live eligibility, public listing,
  search and every detail without extending the lease or editing metadata.
  The operator keeps `receipt.json` in each state directory. The CKAN receipt
  contains counts, comparison results, a projection digest and expiry time.
- **Suspend** closes the portal without removing its database. **Stop** stops
  CKAN and Unity Catalog and retains the state and volumes. Suspend the
  existing refresh schedule too when keeping the service offline.

The read-only API allows `package_search`, `package_list` and `package_show`.
The health endpoint remains available during a hold. HTTP 503 for catalogue
pages during a refresh or after expiry is intentional.

```sh
curl --noproxy '*' -fsS 'http://127.0.0.1:5080/api/3/action/package_search?q=physiology'
curl --noproxy '*' -fsS 'http://127.0.0.1:5080/api/3/action/package_show?id=hf-physiology-medallion'
```

## Check a refresh interval

Use the expected interval start in UTC. For a direct test, capture the
time **before** collecting the authenticated Hub inventory. For example,
to check the interval beginning at midnight on 31 December, run

```sh
pair status 2026-12-31T00:00:00Z
```

The command reads local evidence only. It checks the owner plan and both
receipts under shared locks. A successful sync stores the SHA-256 of the
exact owner receipt in the private CKAN receipt. The check verifies this
binding, the order of observations, the replay counts and the lease.
An installation upgraded from an older version needs one full paired
refresh to create the first bound receipt. Never reconstruct an old receipt.

| Exit | Meaning | Next step |
| --- | --- | --- |
| 0 | The feed was observed at or after the supplied start. Both receipts agree and the lease is current. | Match the timestamps to the scheduler's run record. Use `pair verify` for live content checks. |
| 2 with `fresh` false | The last verified pair predates the interval. | Record the missed observation before a direct retry. |
| 1 | A writer holds a lock, the pair is incomplete or invalid, or the lease expired. | Wait for any active writer, then check the operator logs privately. |

This check leaves publication and expiry unchanged. A direct run can also
produce fresh receipts. Service health, a future schedule entry and a
successful GitHub pilot cannot establish that an unattended owner run
completed. After recording a missed interval, follow the normal paired
refresh procedure with a new feed. Do not edit the lease.

## Review, withdraw and recover

1. Review public visibility, source rights, canonical identity, title and
   provenance before changing the [selection](../profiles/ckan-publications.json).
   A Hub decision binds the identity, family, role, canonical ID, public
   project and rights using `catalogue_publication.binding`. A revision can
   advance only when the provider and verified snapshot agree. A governance
   change requires a new review. The GitHub-only decision pins the commit,
   notice and SHA-256 of the registered properties in canonical JSON.
2. Validate the changes with the offline contracts. Install reviewed source
   and updated integrity manifests together. Restart after template or
   container changes. Supply a fresh owner feed and run the pair again.
3. An ineligible or removed listing becomes private on the next successful
   sync. Reapproval reuses its CKAN identity and retained resource IDs.
   An unowned public entry or conflicting identity stops reconciliation
   before the first mutation. On a failed check, leave the service closed,
   investigate the operator logs, repair the source or registration and
   repeat refresh and verification. Never edit the expiry file to reopen.
4. To roll back, suspend access, restore the previous verified code and
   decisions, recheck current eligibility and reconcile again. To detach
   CKAN, stop it with `python scripts/catalogue_ckan.py "$OWNER_ROOT"
   "$CKAN_ROOT" stop` and restore the owner-only launcher. Keep the databases
   and corresponding operator files together. Do not delete volumes as part
   of routine recovery.

```sh
PYTHONPATH=scripts:tests python -m unittest test_dataset_catalogue test_catalogue_ckan -v
```

Keep `portal.env`, local overrides, private logs, receipts and backups out of
source control. The database password file is generated at first start.
Do not share resolved Compose configuration. Filesystem and Docker
administrators control the installation. A deleted workspace needs a rebuild
or a protected backup. Internet hosting, shared accounts, uploads, DataStore,
bidirectional sync and additional release authority are outside this deployment.
