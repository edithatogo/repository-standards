# Offline D03 native collection boundary

`scripts/systemone_issue_collection.py` exports the existing D03 requests and
imports bounded saved bytes for decision-only and decision-plus-reranker replay.
It reuses `build_cohort`, `requests_for_native`, `evaluate_native` and the existing
native reranker preparation boundary. It does not invoke a model, acquire assets,
install a runtime, dispatch a workflow or change an execution condition.

## Fixed diagnostic and exact input bytes

The authoritative fixture remains `scripts/systemone_issue_benchmark.py`, with
fixture SHA-256
`ab233f9d9ca6819c9509e9d4c2e66b1cb62059caef0b2d2a2501d1e160363456`.
There is no second copy of its reference labels or snapshots to maintain.

| Inventory | Count |
| --- | ---: |
| Underlying cases | 14 |
| Native requests | 10 |
| Native questions | 111 |
| Deterministic zero-request controls | 4 |
| Candidate-bearing requests / candidate pairs | 1 / 1 |

The controls are `bug_missing`, `native_duplicate`, `stale` and `privacy_hold`.
Each exported request contains its exact `request_utf8` wire string and digest,
snapshot/policy/native-identity bindings, and question/candidate counts. Only
`request_utf8.encode("utf-8")` is native model input. Case keys and collection
metadata stay outside that payload. The existing state projection contains
title, body and candidates; labels, truth, family and split are excluded.

The wire string preserves question/option insertion order even if an outer JSON
serializer sorts keys. Do not sort decoded request keys and serialize a new
replacement payload. Validation recomputes the exact prepared requests and
listed local source-file hashes. `collection_sha256` hashes canonical collection
metadata before that digest field is added; `request_sha256` hashes the original
order-preserving UTF-8 wire. The supplied `source_revision` remains a declaration,
with `source_revision_verified: false`. Changed bound source files require a
fresh export; historical exports require their bound source files for replay.
This consumer manifest is not a producer execution bundle.

## API and CLI

| API | Result |
| --- | --- |
| `export_collection(identity, source_revision=...)` | Exact fixed request inventory with source-byte bindings |
| `validate_collection(collection)` | Recomputed collection after strict binding comparison |
| `import_records(collection, index, artifact_root, stage="decision")` | Existing benchmark `records` plus a separate import `receipt` |
| `prepare_reranks(collection, decision_records)` | Eligible requests, blocked reasons and per-case status |
| `replay_collection(collection, decision_records, rerank_records)` | Existing paired evaluation with offline collection bindings |

For reranker import set `stage="reranker"` and supply `decision_records`. The
importer recomputes eligibility; an external plan cannot declare eligibility.
Use a native identity accepted by `issue_triage_native.prepare`, including the
explicit score semantics required by a version-2 saved native envelope. Its
runtime digest is an expected identity declaration, not runtime attestation.

```sh
PYTHONPATH=scripts .venv/bin/python scripts/systemone_issue_collection.py export \
  --identity /path/to/identity.json \
  --source-revision "$(git rev-parse HEAD)" > /path/to/collection.json

PYTHONPATH=scripts .venv/bin/python scripts/systemone_issue_collection.py prepare-reranks \
  --collection /path/to/collection.json --decision-index /path/to/decision-index.json \
  --artifacts /path/to/saved-files > /path/to/rerank-plan.json

PYTHONPATH=scripts .venv/bin/python scripts/systemone_issue_collection.py replay \
  --collection /path/to/collection.json --decision-index /path/to/decision-index.json \
  --rerank-index /path/to/rerank-index.json --artifacts /path/to/saved-files \
  > /path/to/replay.json
```

Omit `--rerank-index` to preserve eligible second-stage observations as missing.
An empty decision index leaves ten missing decisions and zero reranker requests.
Commands print JSON; invalid input returns a fixed diagnostic and nonzero exit.
They do not write source, indexes or artifacts themselves.

## Saved-record index

Both stages use this shape. Replace placeholder digests and the illustrative
byte count with exact exported/file values.

```json
{
  "schema_version": 1,
  "evidence_kind": "d03_saved_record_index",
  "collection_sha256": "<collection digest>",
  "stage": "decision",
  "record_origin": "caller_supplied_unverified",
  "execution_receipt": null,
  "records": {
    "doc_complete": {
      "status": "response",
      "request_sha256": "<case request digest>",
      "artifact": {
        "path": "decision-doc-complete.json",
        "bytes": 1234,
        "sha256": "<original file digest>"
      }
    },
    "exemption": {
      "status": "refused",
      "request_sha256": "<case request digest>"
    }
  }
}
```

Native artifacts contain original saved-envelope bytes accepted by
`issue_triage_native.recommend`, including identity/request/snapshot/policy
bindings. Native HTTP bodies alone are not consumer envelopes. Reranker artifacts
contain the existing six-field score response accepted by
`issue_triage_rerank.evaluate_native`.

Artifacts are read unchanged and must match both declared byte length and digest.
Only flat relative filenames under the supplied directory are accepted; symlinks,
nonregular files, repeated paths and paths outside that directory are rejected.
Limits are 2 MiB per collection, 256 KiB per index, the existing native-envelope
limit per native response, 8 KiB per reranker response and 1 MiB per execution
receipt. The fixed inventory also bounds total response files.

Absent records stay missing. Explicit `invalid`, `unavailable` and `refused`
records contain only `status` and `request_sha256`. A byte-bound but malformed
response is counted invalid by the existing evaluator. A referenced artifact
that is absent, changed or oversized invalidates the import; it does not become
a missing response. Foreign cases, controls and ineligible reranker records are
rejected. Blocked preparation remains blocked. Explicit second-stage failures
preserve the original advisory disposition. The authored Qwen functional-canary
request cannot substitute for a recomputed D03 request.

## Claims and remaining work

`record_origin` is `authored_test_fixture`, `caller_supplied_unverified` or
`claimed_native_execution`. A claimed execution requires an `execution_receipt`
binding with the same `path`, `bytes` and `sha256` fields as a response artifact.
Other origins require null. The importer verifies receipt bytes, without
interpreting or authenticating its source, execution, runner, resource, timing
or cleanup claims.

The separate import receipt records verified artifact bindings/counts,
present/absent counts and declared origin. `index_sha256` hashes the canonical
index object, not its original file serialization. `records_sha256` hashes
canonical status/request bindings plus each original response-byte digest.
The CLI includes these import receipts beside the plan or evaluation.

All operations retain `model_executed: false`, zero local model calls,
`execution_provenance_verified: false`, and unqualified/no-promotion/no-write
flags. Successful import proves association with listed bytes. It does not
convert authored test data into an observed run.

The producer Liquid condition remains frozen to its separate eight-request,
100-answer canary, and the Qwen condition to its authored three-candidate fixture.
Actual D03 collection needs its own reviewed producer bundle, execution condition,
tokenization/resource bounds and execution receipts. This module changes neither
condition. D03 labels remain `author_constructed_not_independently_adjudicated`;
its sole candidate-bearing case remains `single_candidate_unqualified` even with
an actual valid ranking. Equal advisory dispositions cannot establish benefit.
Independent multi-candidate labels, retrieval-recall measures, family-grouped
development/calibration/locked-evaluation splits and predeclared task/error/resource
criteria remain separate SM03/SM08 work.

Focused offline verification:

```sh
PYTHONPATH=scripts:tests .venv/bin/python -B -m unittest test_systemone_issue_collection -v
```

Tests use fabricated envelopes and patch model/transport entry points to fail if
invoked. They cover exact wire roundtrip, byte imports, failure accounting,
declared origin, eligible-only preparation and paired replay.
