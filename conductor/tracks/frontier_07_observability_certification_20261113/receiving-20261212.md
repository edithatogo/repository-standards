# F07 receiving reconciliation — 12 December 2026

The current evidence supports a correction to the status record for
[#69](https://github.com/edithatogo/repository-standards/issues/69). The
November artifact was already recovered and diagnosed; it is no longer the
next missing action. Repeated collector execution and another local recovery
rehearsal are now observed. Complete historical coverage, durable deployment
and measured operational benefit remain unqualified.

The accompanying [aggregate evidence](evidence/receiving-20261212.json) binds
the source revisions, provider observations and exact retained receipt bytes.
This review acquired aggregate receipts only, without target inventory payloads
or a private-store database. It did not trigger or rerun a workflow.

## Latest observed coverage

[Scheduled run 48818205306](https://github.com/edithatogo/repository-standards/actions/runs/48818205306)
succeeded. Its 655-byte ZIP has SHA-256
`ed0701497ac7435bff12b484d358dc278de2a41f375e43b2d5a6aa6dca89be86`.
The ZIP's size, provider digest and CRC were independently checked. Its
[1,323-byte aggregate member](evidence/coverage-48818205306.json) has SHA-256
`4a324aca657fc708554cf3405e0b32657ecbc6a5d1f415e83107a5d56a411585`.

| Observation | Result | Meaning |
| --- | ---: | --- |
| Selected target runs | 6 | Fixed producer and completed interval |
| Available artifacts | 1 | Metadata availability only |
| Failed producer runs | 5 | Retained failures, not missing successes |
| Artifact metadata listing | Complete | Does not verify target archive contents |
| All targets have an available artifact | False | Interval remains `artifact_hold` |

The independent interval query received all 213 repository runs across three
pages and reproduced the six selected producer runs. That denominator does
not describe the whole estate or all historical attempts. This review did
not independently repeat native signature verification for the new coverage
receipt; a provider-hash-matched archive is not a signature-verification claim.

The latest eight observed schedule-event coverage runs all succeeded:
47700800037, 47785400539, 47972275606, 48138227796, 48297125706,
48466432440, 48673799661 and 48818205306. Their exact dates and source revisions
are in the aggregate evidence. The schedule query returned the first 100 of
178 repository run records. These eight observations establish repeated
execution, without establishing all intended intervals, authenticated history,
gap reconciliation, backfill or all-target archive coverage. Only the latest
coverage ZIP was downloaded in this review.

## Failed producer and later receiving outcome

[Producer run 48777136378](https://github.com/edithatogo/repository-standards/actions/runs/48777136378)
passed its plan job and failed attestation. The actual log for job
149955991684 reports HTTP 500 from the transparency log while creating an
entry. This is not evidence that the workflow lacked attestation permission.
The raw log has 4,110 bytes and SHA-256
`5df35321b4f6fe21f14ddce2e31fcb97fc5c2e245ae351b192e8aa95981c955d`.
No shared cause is assigned to the other four failed targets.

The producer workflow, coverage collector, interval assessor and monthly
aggregator are unchanged between that failed producer revision
`2a076ac1dcff55b7c93ff773a81590204bb0f61d` and the reviewed receiving main
`a4f020941e3641c75cd76e582b24ed4e6e6fdd73`.
[Later producer 48941841538](https://github.com/edithatogo/repository-standards/actions/runs/48941841538)
passed both plan and attestation. The earlier failure remains part of the
history; these observations provide no basis for a speculative runtime patch,
permission change or relaxed failure result.

## Snapshot retention and recovery

[Snapshot run 48941882591](https://github.com/edithatogo/repository-standards/actions/runs/48941882591)
succeeded on the same receiving main. Its independently checked 485-byte ZIP
has SHA-256
`89dd716c846a5bc1c40c6f33423108eb4cc69be2d74f25e18a90dbf5466882c1`.
The [745-byte receipt](evidence/snapshot-48941882591.json) has SHA-256
`a917c51f28dcb1b96c84db5ad6774e51c6c6d5e7378824f6cf7e09ef70a6b3e8`.
It records one authenticated observation and successful backup, reopen and
recovery in `ephemeral_runner` scope. Production persistence and historical
attempt completeness are explicitly false. The receipt describes the native
checks performed by its workflow; this review independently received its bytes.

## Remaining acceptance

The existing owner-approved persistent destination and retention owner,
separately protected backup identity/digest anchor, independent off-host
restoration and stale/rollback refusal remain required. The combined
recurrence/backfill task stays open because individual successful runs do
not establish a complete, conflict-preserving history.

The monthly metrics helper still evaluates supplied aggregate observations.
No deployed, independently labelled series of real repair outcomes, safety
labels, maintenance time or cost was established by this inspection. Such
measurements remain necessary before claiming operational benefit.

All track completion and estate-certification flags remain false. This
bounded receiving record neither closes #69 nor activates storage, writers,
models, providers or a scheduler. Its current checkpoint supersedes the
obsolete recovery instruction while preserving each dated earlier receipt.
