# Canonical issue-tree planning preflight (Wave 2, #76)

Ownership: this lane adds only the preflight, its tests and this record.
The [existing reporter](../docs/duplicate-tracker-report.md) is unchanged.
The central scanner and aggregate publisher only PATCH existing designated
issues; they do not have a bulk parent-creation entry point to wrap. Do not
enable an estate writer to meet this issue.

Before preparing a Scorecard or Tooling batch, collect and independently
classify the complete current snapshot described by the reporter. Run:

```sh
PYTHONPATH=scripts python scripts/tracker_preflight.py \
  --input snapshot.json --operation children
```

The exact central repository and canonical parents #54 and #61 are fixed.
Snapshots older than five minutes, future-dated, incomplete, ambiguous,
missing a canonical parent or containing duplicates are held. Parent
creation is rejected even with a complete clean snapshot. Exit 0 means
only reuse of both observed canonical parents is eligible for planning;
exit 1 is hold/reject, exit 2 invalid input. A normalized snapshot digest,
decision and duplicate/canonical pairs form a single deterministic note.
A candidate pair is not an instruction to close anything.

No input grants write authority or establishes snapshot provenance.
Before any authorized writer operation, independently refresh the live
inventory, validate relationships, reserve the intended operation, check
the receiving state again, and retain an owner disposition and rationale.
Never close a parent based only on the report. Existing F01 and F03
credential, reservation and recovery gates remain unchanged. A future
bulk issue creator must call this preflight; no existing writer is
silently changed. Automatic legacy closure remains open pending a qualified writer and live
receiving checks. To build a deterministic, read-only legacy-closure plan
bound to an exact snapshot digest and explicit owner-approved dispositions:

```sh
PYTHONPATH=scripts python scripts/tracker_preflight.py \
  --input snapshot.json --operation closure-plan \
  --dispositions dispositions.json
```

`--dispositions` is required for `--operation closure-plan` and rejected for
`parents` and `children`. Inputs are read via strict no-follow regular-file
checks (`O_NOFOLLOW`, single link, bounded UTF-8, no duplicate keys, no
`NaN`/`Infinity`). Closure-plan always emits `snapshot_verified: false`,
`write_authorized: false`, and `closure_executed: false`. Exit 0 covers only
`ready_for_authorized_closure` and `no_closure_needed`; exit 1 covers
`hold_stale_snapshot`, `hold_incomplete_snapshot`,
`hold_disposition_mismatch`, and `hold_missing_disposition`; exit 2 covers
invalid or unavailable input. Canonical parents #54 and #61 are never
eligible closure targets.

Local TDD: missing-module failure followed by six synthetic tests passing
on Python 3.13.5 in an isolated reconstructed source directory. The
repository's Python 3.15.2 full suite and exact-head hosted checks remain
necessary. Local full clone unavailable (GitHub DNS).
