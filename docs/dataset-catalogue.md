# Dataset discovery, Unity Catalog and CKAN

[Conductor track](../conductor/tracks/dataset_catalogue_20261226/index.md) ·
[Public registry](https://huggingface.co/datasets/edithatogo/dataset-estate-registry) ·
[Pilot inputs](../profiles/dataset-catalogue.json) ·
[CKAN search portal](catalogue-ckan.md) ·
[Workflow](../.github/workflows/dataset-catalogue.yml)

Use the inexpensive discovery command for inventory questions. Use the local
service to test sharing stable names across projects. Both leave source
repositories, gates, citation identities and release decisions with their owners.
The pilot is a single-operator qualification of open-source Unity Catalog 0.8.0.
It does not provide production multi-user isolation or shared object storage.

## Owner catalogue

The [operator launcher](../scripts/catalogue_owner.sh) runs an independent,
authenticated Unity Catalog on loopback port 18081. Use it on a trusted
single-owner Linux host. Its named Docker volume `estate-owner-database`
holds the metadata database. Keep the private work directory, immutable
Parquet directories, plans and database together across restarts. A deleted
Cloud workspace or Docker volume requires recovery from backup or a rebuild.
Filesystem and Docker administrators can access the data. Do not expose this
instance to other users or attach it to the public workflow.

### Scope and inputs

- Inventory all repositories owned by the account and all Hub dataset repositories.
  Classify archived repositories and forks, scan active original GitHub trees,
  and compare authenticated and anonymous listings. This excludes organisations,
  collaborator projects, release attachments, models, Spaces and buckets.
- Record file candidates from the existing path classifier. Never follow
  symlinks, execute stored examples or fetch gated or private dataset contents.
  Repository licence labels are descriptive. They do not authorise a file.
- Keep the [public pilot](../profiles/dataset-catalogue.json) and the
  [additional file decisions](../profiles/catalogue-extensions.json) separate.
  Match Hub projections and revisions or public GitHub paths and blob IDs.
  Check every digest and part count. Keep CSV values as strings to preserve
  geography codes. JSONL fields are text, including serialised nested values.
  Consult the source files for the original types and null semantics.
- An addition requires a review of attribution, release notices and scope,
  a pinned revision and the exact files, row counts and digests. New listings
  can enter discovery without any payload grant. New or changed analytical
  inputs need review. A failed refresh blocks the owner query wrapper.

### Refresh and query

When CKAN is installed, use the [paired launcher](catalogue-ckan.md#operate-the-pair)
for service operations. It closes the portal before refreshing and republishes
eligible metadata only after owner verification. The commands below cover
the independent owner service.

Use the locked catalogue environment above and a GitHub owner session with
read-only access to repository metadata and source trees. Supply its standard
`GH_TOKEN` or `GITHUB_TOKEN` through the credential provider in the operator
process. Do not persist credentials in the service. Select an absolute,
operator-owned directory outside version control with mode 0700.

Page the authenticated Hub dataset search for the owner until the cursor is
exhausted. Atomically write `owner-hub.json` with mode 0600 in that directory.
Supply UTC ISO `observed_at` and a `datasets` array with one row per identity
containing `id`, `visibility` (public or private), `sha`, boolean `gated`,
`lastModified` and `license` (licence tags or unknown). Keep all listings,
receipts, logs and reports local. The feed expires after 30 minutes. The
installed owner schedule requests a fresh feed and runs both commands every
six hours. This polls for changes. The public daily Action remains separate.

```sh
scripts/catalogue_owner.sh "$OWNER_ROOT" refresh
scripts/catalogue_owner.sh "$OWNER_ROOT" verify
scripts/catalogue_owner.sh "$OWNER_ROOT" query \
  'SELECT provider, access, decision, count(*) FROM estate.governance.assets GROUP BY ALL'
```

Only submit trusted local SQL. Each refresh compares the estate with the
last accepted asset list, checks for access drift, registers versioned tables,
compares direct and UC-resolved reads, and repeats registration with zero
creates. A single writer publishes `receipt.json` last. Inspect its coverage,
change counts and verification time and the corresponding private
`reports/<plan_digest>.json`. The wrapper rejects snapshots over 36 hours old.
Investigate incomplete credentials or source removals before rebuilding a
smaller inventory in a fresh directory and service. Retain the previous pair
offline until the replacement passes. To suspend access, pause the schedule
and use `scripts/catalogue_owner.sh "$OWNER_ROOT" stop`. This preserves state.

The seven governance tables include the four public pilot tables and three
owner tables under `estate.governance`. Query `assets` for access, source
revision, modification time, licence, rights and analytical eligibility,
`candidates` for GitHub paths and blobs, and `sources` for reviewed per-file
lineage and notices. Only pinned inputs appear in analytical tables.

### Additional releases

| Schema under estate | Scope | Tables |
|---|---|---:|
| `foi_synthetic` | [Synthetic fixture manifest](https://huggingface.co/datasets/edithatogo/foi-process-event-logs/blob/48f51455b76e9686011417efe89215613a3ad439/manifest.json), excluding real logs | 17 |
| `toolcall_synthetic` | Repository-authored Apache-2.0 examples in separate train, validation and test splits | 3 |
| `digital_equity` | Nonempty tables from the CC BY 4.0 DigitalEquity release, grouping the national crosswalk parts | 9 |
| `voiage_synthetic` | [Synthetic worked example](https://github.com/edithatogo/voiage/blob/cbe2af5bf092d0a2e03dba7b49dcdce0bb7d3c58/paper/health-example-methods.md) for local calculation only | 4 |

Credit the Australian Bureau of Statistics, ASGS Edition 3 (2021), 2021 Census
Mesh Block Counts and SEIFA 2021, derived and reorganised by DigitalEquity.
See the pinned release licence for exclusions. The operator only changes
storage representation and groups parts. No clinical use, broader distribution
or scientific acceptance follows from registration.

## Discover public metadata

From the repository root with CPython 3.15.1, run

```sh
python scripts/dataset_catalogue.py .generated/discovery.json
```

The GitHub API may require a read-only `GITHUB_TOKEN` to exceed the anonymous
request limit. The tool uses that variable only for api.github.com. Use the
normal credential provider. Never put credentials in a file or CLI argument.
The Hub calls use public endpoints without a token.

* The Hub pass reads the registry by commit and checks the public listing twice.
  It preserves public and gated identities. Missing entries and unresolved
  canonical or access relationships are explicit. Historical private entries
  and private origins are excluded. Maintain private records separately.
* The GitHub pass lists public repositories for edithatogo, pins active original
  projects to their default-branch commits and walks the corresponding trees.
  It indexes data package descriptors, common manifests and likely table files
  by path and blob ID. Tests, fixtures and private directories are excluded.
  A candidate may be a sample or a pointer. Files with other layouts, external
  sources and release attachments may require project-specific discovery.
  A truncated or inaccessible tree fails the run and leaves an unknown status.
* A project commit is the observation point. It need not have produced the Hub
  release. The Hub commit and per-file digests bind the analytical inputs.
  Declaration of a table confers no redistribution or research authority.

## Run the local pilot

Use Bash, Docker, curl and a separate Python environment. The working path
must be absolute or relative to this checkout, with no spaces. Use one writer.
These commands start a named container bound only to 127.0.0.1 on port 18080.
They require no Databricks account. Run only on a trusted single-user machine.

```sh
uv venv --python 3.15.1 .generated/catalogue-env
uv pip install --python .generated/catalogue-env/bin/python --only-binary=:all: --require-hashes -r tooling/catalogue-requirements.txt
source .generated/catalogue-env/bin/activate
PYTHONPATH=scripts python -m unittest discover -s tests -p test_dataset_catalogue.py -v
scripts/catalogue_pilot.sh .generated/catalogue refresh
scripts/catalogue_pilot.sh .generated/catalogue query 'SELECT state, count(*) FROM research.governance.datasets GROUP BY state'
scripts/catalogue_pilot.sh .generated/catalogue query 'SELECT count(*) FROM medicines.global_atlas_bronze.source_inventory'
scripts/catalogue_pilot.sh .generated/catalogue stop
```

The launcher reuses its own container and mount. The UC bootstrap token stays
in the local process. UC must reject anonymous catalogue requests. The server
mounts the staged tables read-only. Anyone with direct filesystem or Docker
access may have access independently of UC. Keep the directory local and
outside version control. The SQL command is for trusted operator input only.

| Logical schema | Data available in the verified snapshot |
| --- | --- |
| `research.governance` | `datasets`, `github_projects`, `github_candidates`, `lineage` |
| `medicines.global_atlas_bronze` | Source inventory, including source rights and limits |
| `health_economics.nz_appropriations` | 18 distinct fiscal, evidence and field lineage configurations |
| `medicines.reimbursement` | Eight configurations including promotion decisions and lineage |

The adapter registers external Parquet directories and resolves them through
the [UC REST API](https://docs.unitycatalog.io/usage/api/tables/). DuckDB reads
the verified files using in-memory SQL views. This path does not require the
nightly Delta extension. The four discovery tables include cross-project links
and file provenance. Use the source-specific rights records before reusing any
data. Source coverage, scientific admission and downstream policy claims remain
outside the catalogue.

## Refresh and rollback

The [profile](../profiles/dataset-catalogue.json) permits only 96 named files
across three previously published releases for this local read test. New source
revisions or changes to the projected registry fields hold the pilot. Review
licensing, scope and current release manifests, then update the revision, paths,
per-file SHA-256 values, expected row counts and the digest of the projected
registry row using `sha256(dataset_catalogue.encode(row)).hexdigest()`. Review
and test the change before receiving it. A successful read is insufficient to
authorise additional sources. The daily workflow reuses this same path on an
ephemeral runner, with no external writer. It retains public discovery metadata
and the verification receipt for 14 days. PRs run offline contracts only.

Before registration, the tool checks file digests, row counts and schema, writes
one Parquet export per configuration and verifies both directions with
`EXCEPT ALL`. Null-only JSON fields become nullable strings. Each physical
table name ends in a digest of its export and source properties. No table is
dropped or replaced. An existing object must match. Compare direct and
UC-resolved read times in the receipt. They include local checksum validation
and are descriptive measurements for this machine.

A second registration must create zero objects. Only then does the new
receipt select its immutable plan. A failed registration can leave new
unselected UC entries. Keep the previous receipt, correct the input and retry.
To restore a prior snapshot, restore its verified receipt with the original
plan and local files, subject to current access and rights. To disable the pilot
stop the container and revert this work package. The container retains local
database state across stops. Its deletion discards that state. The source
artifacts remain at their original URLs.

## Deliver reviewed registry metadata from GitHub

The [registry workflow](../.github/workflows/huggingface-registry.yml)
connects this repository to the existing
[dataset estate registry](https://huggingface.co/datasets/edithatogo/dataset-estate-registry).
The catalogue discovery workflow remains read-only. The publisher may open
a Hub pull request for exactly three metadata files. Hub main stays under
the registry owner's control.

### Authorise this one dataset

With write access to the dataset, open
[Settings](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/settings),
choose **Trusted Publishers**, then **Add trusted publisher**. Configure
the [GitHub Actions provider](https://huggingface.co/docs/hub/trusted-publishers).

| Field | Exact value |
| --- | --- |
| Repository | `edithatogo/repository-standards` |
| Branch | `main` |
| Workflow | `huggingface-registry.yml` |
| Read-only | Unchecked |

The workflow filename is the basename. Scope all three claims. GitHub issues
an identity token to the delivery job. The Hub client exchanges it for a
one-hour grant to `datasets/edithatogo/dataset-estate-registry`. There is no
personal token or Git credential to copy into GitHub. Remove this publisher
in the same settings to block future exchanges. A previously issued grant
can remain valid for up to an hour.

### Validate, activate and recover

Use CPython 3.15.1 and a dedicated environment in the repository root.

```sh
uv venv --python 3.15.1 .generated/huggingface-env
uv pip install --python .generated/huggingface-env/bin/python --only-binary=:all: --require-hashes -r tooling/huggingface-requirements.txt
source .generated/huggingface-env/bin/activate
hf version
PYTHONPATH=scripts python -m unittest discover -s tests -p test_huggingface_registry.py -v
python scripts/huggingface_registry.py check
```

The local command and GitHub pull requests only check the proposal. The
[Actions page](https://github.com/edithatogo/repository-standards/actions/workflows/huggingface-registry.yml)
offers two manual runs on main. Choose **verify** to test write permission
without sending files. Choose **propose** to check permission, open the Hub
pull request and verify its three file hashes. Both stop on missing access.

The permission check uses the Hub's
[upload planning endpoint](https://huggingface.co/.well-known/openapi.md)
for this dataset on main. The request contains the validator filename,
its size and an empty sample. It must fail anonymously with HTTP 401 or
403, then return a regular file plan for that exact path under the workflow
identity. This operation stores no content. Discovery, proposal listing
and readback use public access. The only commit call requests a pull
request against the reviewed parent. If planning or submission fails,
check the stage and HTTP status before retrying. A plan alone does not
confirm a delivered proposal.

If the Hub returns HTTP 403 at PR creation after a successful plan, check
for an existing proposal first. The registry owner can submit the same
reviewed files with the pinned parent and exact proposal title using a
separate authorised Hub login. Keep personal credentials out of Actions.
Run **propose** again to verify the existing PR by digest. Record the
submitter and the readback separately in the [track](../conductor/tracks/dataset_catalogue_20261226/index.md).

A push of reviewed publisher inputs to main or the daily 16:53 UTC run tries
delivery automatically. An automatic run with a rejected publisher grant
reports a warning and sends nothing. Check the delivery summary for the
verified PR number. A green validation job alone proves no write access.
An existing matching proposal is read back. A changed parent, incompatible
inventory or closed proposal requires a new review. Once all approved files
are on Hub main, reruns only check their contents and coverage.

The [client](../scripts/huggingface_registry.py) fetches the pinned registry
and prior report anonymously. It keeps existing records in memory and appends
the [reviewed public batch](../profiles/huggingface-registry/additions.json).
It checks the schema and two live listings. The output allowlist covers
`catalog.json`, `reconciliation-report.md` and `validate_registry.py`.
GitHub stores the public additions, a report heading and the reviewed
validator. The full registry and source datasets stay out of workflow
artifacts. No dataset gates, identifiers or licensing decisions change.

For a new batch, review the current Hub revision and confirm the previous batch
is already present. Replace the additions with only the newly reviewed records;
do not append them to the previously received batch. Update the public inputs,
timestamp, proposal title and hash pins together, then run validation and
submit to GitHub. Do not refresh pins to silence a mismatch. Regenerate the
client lock with `uv pip compile --python 3.15.1 --generate-hashes --only-binary :all: --no-header -o tooling/huggingface-requirements.txt tooling/huggingface-requirements.in`.
To stop delivery, disable the publisher workflow and remove its trust entry.
Close any unwanted unmerged Hub proposal separately.
