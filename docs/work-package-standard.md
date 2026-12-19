# Work-package delivery and context contract

A work package is a coherent change with one receiving and rollback boundary.
Tasks, commits, experiments, Conductor milestones and evidence receipts can share
one package and one PR. Review fixes and incomplete documentation remain on the
existing compatible candidate. Split a candidate when its scientific,
permission, integration, ownership or rollback boundary requires separation.
A larger patch is not automatically a better package.

## Authority and ownership

The versioned [manifest schema](../schemas/work-package-v1.schema.json) describes
local packages. Existing Conductor dependency records remain the only mutable
milestone-readiness authority. The manifest adds delivery ownership; it does not
copy scientific status or replace Conductor. The central
[resolver](../scripts/work_packages.py) reads explicit local files. It performs
no Git operation, network request, command execution, writer activation, merge,
publication or milestone mutation.

Each package declares an integrator, one branch, its PR number when known,
existing milestone IDs, acceptance criteria, exclusions and explicit context.
Writers receive nonoverlapping exact files or directory prefixes ending in `/`.
Exclusions describe scope; they do not subtract paths from a writer reservation.
Declare narrower literal writer paths when part of a directory is owned elsewhere.
The integrator receives contributions and owns integration. Review agents are
read-only. Active, review and held packages reserve their paths: an external
hold does not release a candidate to another writer. Planned and received
packages have no active reservation. Existing open PRs remain relevant even
when no package manifest represents them.

The registry permits at most 100 unfinished packages (planned, active, review
or held) and 1,000 total retained records. Received packages form logical
history without moving source-bound files or losing lookup, duplicate checks
or evidence verification. Directory-backed records additionally have a 16 MiB
aggregate input budget; the existing per-file and per-context limits remain.
These limits do not authorise status changes or the deletion of history.

A path is repository-relative, literal and free of traversal, wildcard syntax,
Git internals or symlink components. File readers reject missing/nonregular
files and files larger than 1 MiB; declared context is limited to 4 MiB per
package. Writer paths may identify not-yet-created files. Prefixes have path
component boundaries, so `docs/` does not reserve `docs-other/`.

## Deterministic interface

Consumers pin this implementation and invoke it rather than maintaining their
own resolver. A consumer may have a thin local adapter for its conventional
paths. Pinning and qualification follow existing dependency-delivery policy;
no new scheduler or installation in every source directory is required.

```sh
python scripts/work_packages.py --root . \
  --manifest conductor/work-packages.json --dag conductor/dependencies.json validate
python scripts/work_packages.py --root . \
  --manifest conductor/work-packages.json --dag conductor/dependencies.json context WP-01
python scripts/work_packages.py --root . \
  --manifest conductor/work-packages.json --dag conductor/dependencies.json ready
python scripts/work_packages.py --root . \
  --manifest conductor/work-packages.json --dag conductor/dependencies.json \
  --snapshot artifacts/repository-snapshot.json conflicts
python scripts/work_packages.py --root . \
  --manifest conductor/work-packages.json --dag conductor/dependencies.json reconcile WP-01
```

These paths illustrate a consumer declaration; they are not a claim that this
central repository contains those particular local manifests. CLI manifest,
DAG and snapshot arguments are literal paths relative to `--root`. JSON is
written to standard output. Invalid contracts, unsafe reads and evidence
integrity failures return a nonzero exit status. `--package WP-01` is also
accepted. `--changed-path` can be repeated with `--package` for local ownership
checks without executing Git.

The importable API is `validate_manifest`, `check_conflicts`, `ready_milestones`,
`resolve_context` and `reconcile_evidence`. The first two return sorted errors;
other operations reject invalid input with `ValueError`. The resolver includes
only the selected package's milestone ancestors, declared context paths with
byte counts and SHA-256 hashes, input document digests, ownership and supplied
repository observations. It does not inject file content as instructions.
The actual files still need to be read by the agent doing the work.

## Repository observations

An optional snapshot contains `repository`, `base_sha`, `head_sha`, `open_prs`
and optional `observed_at`. Each PR has `number`, `head_sha`, `base_sha`,
`files` and optional `package_id`. SHA fields are exact 40- or 64-character
lowercase hexadecimal identities. The snapshot collector is external to this
module and must establish its own provenance, pagination and freshness.

A supplied snapshot is labelled `supplied_unverified`; absent observations are
`not_supplied`. Freshness is always `unknown` to this offline resolver. A passing
snapshot check means only that the supplied declaration is internally
consistent. It does not prove current GitHub state or a fresh merge tree.
Re-observe current base, candidate, open PR ownership and required checks before
integration. An own-PR declaration cannot mask a mismatched package ID or an
undeclared changed path. Other PRs overlapping reserved paths are conflicts.

## Evidence reconciliation

Evidence entries declare `kind`, `path`, SHA-256 and optionally `source_sha`.
Kinds distinguish implementation, execution, acceptance and receiving. A package
marked `received` requires both acceptance and receiving entries with explicit
source identities; a bare status label cannot satisfy this declaration contract. These are
claims made by the evidence producer, not acceptance awarded by the resolver.
Reconciliation reports missing, changed or matching bytes. It compares an
explicit source declaration with an optional snapshot head; no declaration or
snapshot produces `unknown`. A matching declaration is labelled
`matches_snapshot_declaration`, not verified execution or main receiving.

Every report explicitly denies write authority, scientific acceptance and
remote-state verification. Proposed status transitions are empty. A passing
integrity report cannot close a milestone, waive source rights, clear an
institutional or scientific gate, or turn storage publication into scientific
admission. Existing evidence evaluators and receiving checks retain that role.
Immutable historical receipts remain valid history when their source differs
from the current candidate; they cannot attest changed bytes.

## Adoption and measurement

Pilot a coherent package in one consumer before broader application. Preserve
normal native hooks, exact current-source checks, privacy, numerical and domain
acceptance. Use existing CI workflows and managed-file delivery. Configure a
second consumer only after reading its local instructions and preserving its
scientific or product boundaries; central policy alone is not activation.

Measure context bytes for the same task, PRs and CI minutes per accepted
capability, receipt-only follow-ups, conflicts and review rework. Keep observed
measurements distinct from goals, simulations and incomplete windows. Raw PR
count can fall while review difficulty rises, so include acceptance and rework.
No target reduction is a claimed result until the comparative observations exist.
