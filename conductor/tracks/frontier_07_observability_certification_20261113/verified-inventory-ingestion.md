# Verified inventory ingestion and private recovery — 29 November 2026

Refs #69 and #192. Independent F07 increment based on receiving commit
`499f1943d93e5ad23051fb93d5eed5d1379f176c` (#205). This follows the
[metadata collector](inventory-acquisition-coverage.md) and
[snapshot ledger](inventory-snapshot-telemetry.md). It preserves the #196
separate security-review hold and #202 submitted exact-head approval hold.

## Scope and ownership

Owned changes: the metadata collector's private observation/transport interface;
new ingestion and private-store modules, focused tests, this note, and a new
main-only push/manual canary. The existing inventory producer, held candidates,
shared track registry, model experiments and privileged workflows are unchanged.
The canary has no schedule and uses only contents/actions read permissions.

## Provider observations to actual archive bytes

`inventory_coverage.observe` exposes private `(run, artifact)` candidates from
the same bounded pass used to produce the public coverage report. `collect`
retains its previous metadata-only report contract. Incomplete run pagination
fails before any archive download. Per-run artifact-listing failures remain
visible and do not erase independently valid neighboring observations.

`inventory_ingestion.ingest` verifies the three approved producer component
Git blob identities through contents API reads at each exact source revision:

| Component | Approved blob |
|---|---|
| `.github/workflows/pr-integration-plan.yml` | `45ff955b20a525265859f8d83c2694c681aa7970` |
| `scripts/pr_integration_plan.py` | `54f77f214efe560bcaa9a653f77c7d86299fb827` |
| `tests/test_pr_integration_plan.py` | `34e8d2a52491d09b907f4d35aff1c70490cea94c` |

These pins bind the named reviewed components. They do not establish the full
execution dependency closure or a producer signature. Source drift requires
an explicitly reviewed pin update, rather than automatic trust of new bytes.

Downloads use locally constructed GitHub artifact-ID endpoints. Metadata URLs
are ignored. The native `gh api` transport streams stdout with a byte limit,
monotonic deadline and child kill/reap cleanup; it does not stage unlimited
provider output. Metadata responses retain the 16 MiB cap, archive responses
the existing 256 KiB cap. GET uses a fixed GitHub hostname, argv without a shell,
and no provider stderr in reports. The installed CLI/configuration and caller's
read-only credential context remain trusted dependencies.

Each downloaded ZIP passes the existing strict archive, digest, payload,
repository, workflow, attempt, revision and observation-time checks. Separate
run and artifact reads after download must still match the observed identities
and pass validation before insertion. A rerun, expiration or metadata change
is a failed observation, not permission to relabel the old archive.

Per-snapshot transactions preserve successful inserts when a later candidate
fails. Reports distinguish new rows, exact repeats, source-pin refusal, failed
downloads, rejected archives, changed/unavailable metadata, logical identity
conflicts and storage failures. SQLite constraint/IO failures which the existing
ledger intentionally sanitizes remain storage failures. Empty windows and failed
producer runs cannot report complete ingestion. Counts describe snapshots;
they are not unique PRs, repair outcomes or measured maintenance savings.

## Private storage lifecycle

`inventory_private_store` requires caller-provisioned absolute Linux directories
owned by the current UID with mode `0700`. Directory components cannot be
symlinks. Database, backup and lock files must be regular, owned, mode `0600`,
and have one hard link. Paths are validated through held directory descriptors;
exclusive advisory locks protect managed opens. SQLite canonicalizes descriptor
paths, so callers must trust the ancestor namespace: concurrent ancestor renames,
same-UID hostile processes and unmanaged SQLite writers are outside this boundary.

The database uses an application ID, schema version 1, exact schema validation,
integrity checks, FULL synchronization, DELETE journals, disabled trusted schema
and a one-second busy timeout. Limits are 16 MiB, 10,000 total snapshots and
1,000 snapshots per repository (the existing bounded-history interface). New
rows fail at capacity; exact repeats remain idempotent. No automatic pruning
or destructive migration is supplied. Unknown/unversioned schemas are refused.

All existing SQLite sidecars are refused. A crash leaving a hot journal requires
recovery from a verified backup into a fresh directory; automatic journal
recovery is not qualified. This conservative behavior is an operational limit,
not a claim of continuous availability.

`backup_store` takes a consistent SQLite backup into private staging, validates
it, computes SHA-256/size and publishes without replacing any existing file.
`restore_store` requires an independently supplied expected digest, verifies the
staged database, and publishes only to an absent destination. Both fsync the file
and directory. Backup rotation, private off-host placement, retention, deployment
ownership, capacity monitoring and disaster recovery remain operational gates.

## Canary and qualification

The command below creates temporary private directories, performs real provider
acquisition and ingestion, closes/reopens the ledger, backs it up, restores it
into a fresh directory and compares aggregate history. It then removes the
private data. Only its aggregate JSON report is printed.

```sh
python scripts/inventory_ingestion.py \
  --repository edithatogo/repository-standards \
  --repository-id 1318044577 --workflow-id 431362678
```

The default observation window is the preceding two days. Optional `--start`
and `--end` must be supplied together as UTC seconds, no more than seven days
apart, with no future endpoint. Exit zero requires every observed target run
to have a recorded verified snapshot and a successful local recovery check.
Partial ingestion and recovery failures retain their aggregate accounting.

The hosted `Inventory snapshot canary` runs on relevant main pushes or manual
dispatch. It emits only `inventory-ingestion.json` with 30-day retention; neither
SQLite databases, backups, per-PR data nor raw provider metadata are uploaded.
`production_persistence_verified`, `attestation_verified`,
`historical_attempts_complete` and `write_authorized` remain false. Recovery
scope is explicitly `ephemeral_runner`.

Local qualification uses Python 3.13.5, with policy dependencies installed from
the repository's hash-verified requirements. This is supplementary evidence;
qualified Python 3.15.2 is not installed locally. Initial missing-module RED
receipts were preserved for ingestion and storage. Behavioral tests cover
partial listings, substituted bytes, reruns, source drift, partial commits,
replay, native subprocess overflow/deadline/cleanup, private paths and modes,
overlap, storage limits, tampered backups, no replacement, and recovery.

The complete local policy suite discovered 461 tests: 423 passed, 38 existing
capability skips, zero failures. The 53 inventory-focused methods passed.
An independent agent reviewed the executable changes and ran 31 new focused
methods on Python 3.12.14, plus a malformed-refresh negative probe; no blocking
finding was reproduced. Its ancestor-namespace caveat is documented above.
This supplementary agent review is not a submitted GitHub approval and does
not satisfy either held candidate's separate requirement.

Initial hosted Python 3.15.2 [policy job 141255609262](https://github.com/edithatogo/repository-standards/actions/runs/46233926680/job/141255609262)
on candidate `f0e07b27cce5a89942b71adf93bc173f829f6e48` discovered 461 tests,
with one capacity-test error and 38 capability skips. The test regenerated its
ZIP after 1,000 fsynced insertions; a changed ZIP timestamp produced different
bytes, which the ledger correctly rejected as a conflicting snapshot. The test
now retains its original exact archive fixture for replay. No production check
was weakened. The corrected head requires fresh hosted qualification.

The receiving-main native GitHub canary, full hosted policy suite, applicable
checks and independent exact-head automated review remain required. Record
their exact commit, jobs, test totals, artifact digest and actual report before
marking hosted acquisition/recovery qualified. Local fixture transport tests
do not establish actual provider execution.

## Remaining gates

1. Qualify actual producer attestation via F04. The current producer does not
   sign its payload. Signing JSON and verifying an upload-created ZIP are
   different subjects; select and bind the exact signed bytes explicitly.
2. Provision an approved private persistent destination, bounded retention,
   capacity monitoring, off-host backups and operational recovery evidence.
   Preserve coverage gaps across repeated windows and replay protections across
   retention boundaries. A temporary runner directory is not that deployment.
3. Add independently observed outcome events, delayed follow-up and missing-data
   semantics without taking over #202's held aggregation contract. Independent
   safety/correctness labels and resource measurements remain necessary for
   meaningful paired impact estimates.
4. Preserve F01/F02/F03/F04/F06/F07 activation gates, #196's separate security
   review and #202's submitted approval. No new inference, live repair replay,
   App writer, automatic promotion or estate rollout follows from this change.
