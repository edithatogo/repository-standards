# Dataset discovery and Unity Catalog

[Conductor track](../conductor/tracks/dataset_catalogue_20261226/index.md) ·
[Public registry](https://huggingface.co/datasets/edithatogo/dataset-estate-registry) ·
[Pilot inputs](../profiles/dataset-catalogue.json) ·
[Workflow](../.github/workflows/dataset-catalogue.yml)

Use the inexpensive discovery command for inventory questions. Use the local
service to test sharing stable names across projects. Both leave source
repositories, gates, citation identities and release decisions with their owners.
The pilot is a single-operator qualification of open-source Unity Catalog 0.8.0.
It does not provide production multi-user isolation or shared object storage.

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
