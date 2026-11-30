# Read-only duplicate tracker report

Issue [#76](https://github.com/edithatogo/repository-standards/issues/76) calls for
preventing duplicate Scorecard and Tooling tracker trees. This first increment
reports explicitly classified parent candidates from a caller-supplied snapshot.
It makes no GitHub requests and cannot create, close or edit issues.

## Prepare a snapshot

Collect the complete open-issue inventory for the intended repository, excluding
pull requests. Independently check the repository, permissions, pagination,
reported count and observation time. If the count or scope cannot be verified,
set `snapshot_complete` to `false`. A changing issue set can make an otherwise
complete observation stale; refresh it before any separate decision.

Provide an explicit canonical issue number for each intent and classify each
observed issue as a `parent`, `child`, `other`, or `unknown`. Parent and child
records require a named intent; `other` uses `null`; `unknown` may use `null` or
an intent. Do not infer parenthood from a shared prefix or select the oldest
issue as canonical. An unclassified issue is `unknown`, never silently omitted.
Issue bodies and private metadata are neither needed nor accepted.

The following is a fictional, abbreviated input whose count describes only the
example. Real snapshots must include the whole observed open-issue inventory.

```json
{
  "schema_version": 1,
  "repository": "example/repository",
  "observed_at": "2026-11-30T12:00:00Z",
  "snapshot_complete": true,
  "open_issue_total": 3,
  "expected_parents": {"scorecard": 54, "tooling": 61},
  "issues": [
    {"number": 54, "intent": "scorecard", "kind": "parent"},
    {"number": 55, "intent": "scorecard", "kind": "child"},
    {"number": 61, "intent": "tooling", "kind": "parent"}
  ]
}
```

Run the reporter with a new output path:

```sh
python scripts/duplicate_issue_report.py --input snapshot.json --output report.json
```

The output is deterministic for the same classified observations and includes
a digest of the normalized input. Existing output files are not overwritten.
For each intent it lists all observed parents and, only when the specified
canonical parent is also observed, the other potential duplicates. Incomplete
counts, an incomplete snapshot or any unknown classification hold every intent;
a missing canonical parent is also held. Even `single_observed_parent` only
describes the supplied classifications. `snapshot_verified` and
`write_authorized` are always false: the completeness flag and count are caller
assertions, not independent proof of the snapshot's provenance or freshness.

## Remaining acceptance

An owner must verify actual intent, relationships, current state and rationale
before any closure decision. This increment is not connected to a bulk-creation
preflight and does not perform or authorize duplicate closure. Issue #76 remains
open until the creation guard and separately governed, auditable disposition of
legacy trackers have been implemented and verified.
