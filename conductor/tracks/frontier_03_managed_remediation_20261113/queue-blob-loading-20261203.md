# F03 — immutable large queue loading

Related: #192 and #24. Base receiving commit
`70407f9d0de7aa02ddc0e3109bd3460d5886c4a2`.

## Observed defect

The [first receiving estate run](https://github.com/edithatogo/repository-standards/actions/runs/46942910883)
failed after three requests with `invalid_queue_content`, before discovery,
retention or any queue write. Its self-caller independently succeeded on the same
receiving revision, with one repository, zero open PR rows and zero preparation.
These outcomes are distinct; central queue cleanup was not accepted.

The unchanged previous queue at `cbff9713d8510bfdaf0ac74fe30c2b0741644549`
contains 2,044,199 bytes, 2,716 records and eight charged records. Its actual
Contents API response has `encoding: none` and empty content. GitHub documents
that inline content is omitted for files over 1 MiB. A retry against unchanged
source cannot fix this interface mismatch.

## Correction and boundaries

Resolve the state-ref commit to its exact complete root tree, require only the
regular nonexecutable `queue.json` leaf, then retrieve the immutable Git blob.
Check each advertised identity, exact sizes, encoding, recomputed native Git tree
and blob hashes, strict JSON and the existing state contract. Declared oversize
is refused before downloading the blob. Encoded/decoded limits remain bounded.
Only an absent ref initializes empty state; a missing commit/tree/blob or malformed
response never discards previous state. Commit the loaded head/digest in memory
only after complete validation.

No raw/download URL fallback, credential change, write retry, history truncation,
item-cap increase or transfer-budget increase. The 2-MiB queue, 4-MiB response,
32-MiB transfer, 160-request and existing time budgets are unchanged. Writes retain
child commits and nonforced ref updates. Consumer callers, App/apply/model gates
and the fixed synthetic checker are unchanged.

## Regression evidence

Two positive regressions failed against the previous reader with its exact
`invalid_queue_content` error. After correction, 73 controller/GitHub methods
pass, including a valid queue over 1 MiB retaining 1,800 charged records, the exact
2-MiB limit, pre-download oversized refusal, regular-leaf/tree/hash controls,
malformed/changed blob identities and sizes, strict JSON/state validation,
missing-object refusal, same-state idempotence and existing nonforced parent
preservation. The large fixture is synthetic; actual retained queue replay and
independent review are separate evidence.

- RED log SHA-256: `7f3b5cbb7157a344ea454f5e0612a53fad5fe3bdd6666cfc51057aec6ae2fe4f`
- Focused GREEN log SHA-256: `ff39838342454ed3601ef588e12050a97e286f886a452b77c37b3bee7f0210ae`

The initial full canonical command ran 1,471 tests in 49.590 seconds: 1,429
passed, 39 existing capability skips and the same two failures/one error from
unavailable AF_UNIX sockets. No socket test or skip policy changed. Log SHA-256:
`df01449783216380e519dfb4ca4380458814ccd9994d6b1966f4e6aa7816fe7c`.

The existing read-only discovery qualification now first exercises the actual
public queue reader, with a stricter 90-second read deadline and no save call.
Its separate compact receipt binds controller source, actual workflow revision,
run/attempt, queue commit, canonical state and every charged-record digest. No
raw queue or PR source is uploaded. The two original result files are retained in
the same bounded qualification artifact. A missing queue or read failure fails
qualification; it cannot become an empty successful receipt.

Independent exact-source review, final canonical tests, hosted checks and a real
receiving sweep remain acceptance requirements. Until a new receiving run loads,
reconciles and publishes the actual queue, no live cleanup result is claimed.

## Provider references

- [Repository content limits](https://docs.github.com/en/rest/repos/contents#get-repository-content)
- [Immutable Git blob API](https://docs.github.com/en/rest/git/blobs#get-a-blob)
