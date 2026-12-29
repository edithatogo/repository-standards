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
This collection export remains a consumer inventory. The separate adapter below
prepares a native bundle and nonexecuting preflight from that inventory.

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

## Offline native bundle preparation

`scripts/systemone_issue_execution_bundle.py` adds
`prepare_execution_bundle(collection)`, a pure offline adapter returning five
fixed filename-to-bytes artifacts. It calls `validate_collection` first, then
uses the recomputed request order. The adapter requires the existing explicit
Liquid `liquid_lfm3_median` identity; a legacy or expectation profile cannot
silently inherit this protocol. The runtime digest remains the collection's
caller declaration, without an observation of that runtime.

The distinct protocol is `d03-liquid-native-collection-preflight-v1`. It binds
the ten planned requests, 111 planned questions, four excluded controls and the
single candidate pair. It retains `execution_enabled: false`, unqualified and
no-promotion/no-write flags, unverified tokenization, null complete-input token
counts and unknown resource fit. It does not extend either existing functional
execution condition.

| Artifact | Binding and meaning |
| --- | --- |
| `collection.json` | Validated collection serialized as canonical metadata plus a newline; every `request_utf8` string is unchanged |
| `protocol.json` | Binds the logical collection digest, actual collection-file digest, original consumer cohort digest, request order and offline holds |
| `bundle.json` | Native schema-2 bundle binding the exact protocol-file digest and the exact collection-file digest as its native `fixture_sha256` |
| `preflight.json` | Shared native recorder output, obtained only with `execution_mode="preflight"` and no invoker |
| `manifest.json` | Exact byte counts and SHA-256 digests of the other four files, plus adapter/native-contract identity and the separate logical/file digest names |

The digest chain has no cycle. `collection_sha256` retains the collection's
logical metadata digest; `collection_file_sha256` hashes the actual frozen file,
including its newline. `consumer_fixture_sha256` remains the original D03 cohort
digest. Native `fixture_sha256` instead binds the frozen `collection.json` file.
`protocol_file_sha256` and `bundle_file_sha256` likewise hash saved file bytes.
The manifest excludes its own digest; the CLI reports that final file digest
separately.

Before building each native row, the adapter decodes its exact wire string and
requires `request_bytes(decoded) == wire`. It serializes `bundle.json` with the
native order-preserving encoder, then checks the saved roundtrip again. Sorting
decoded bundle keys would change question/option order and invalidate request
bindings. Case IDs and snapshot/policy/native-identity hashes remain row metadata
outside each model request; the adapter adds no labels or cohort copy.

The adapter uses the received `models-lang-decisions` 0.2.0 contract. It verifies
the bytes of the four loaded Python modules against the reviewed module hashes
and binds its own source bytes. The upstream commit, tree and canonical-package
digest remain reference metadata: it does not authenticate a Git checkout or
claim complete installed-package verification. These checks provide no evidence
of trained execution or task correctness.

Preflight preserves all ten native `status="error", error="preflight_only"`
records, with zero attempted requests and zero valid responses. The 111 figure
counts planned questions. No response, latency, token count or quality result is
fabricated. The native recorder's `recorded_at` is preserved as an offline
recording timestamp, so separately prepared preflight files and their manifest
digests can differ even when the request bundle is identical.

```sh
PYTHONPATH=scripts .venv/bin/python scripts/systemone_issue_execution_bundle.py \
  --collection /path/to/collection.json \
  --output-directory /path/to/new-d03-bundle
```

The output directory must be new and its parent must already exist. The command
writes only the five fixed filenames, exclusively, with `manifest.json` last.
It accepts no command, endpoint, invoker, admission or live-mode argument.
Each artifact is limited to 2 MiB and the complete set to 8 MiB. Invalid input
creates no output directory; a failed write may leave a partial new directory
without a completed manifest. Existing output directories are never reused or
overwritten. The original input file's outer whitespace is not copied into the
frozen collection file; the exact request wire strings are preserved.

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
The offline adapter supplies a separately identified native preflight bundle.
Actual D03 collection still needs receiving review of the frozen artifacts, its
own execution condition, tokenization/resource bounds and execution receipts.
Neither module changes an execution condition. D03 labels remain
`author_constructed_not_independently_adjudicated`;
its sole candidate-bearing case remains `single_candidate_unqualified` even with
an actual valid ranking. Equal advisory dispositions cannot establish benefit.
Independent multi-candidate labels, retrieval-recall measures, family-grouped
development/calibration/locked-evaluation splits and predeclared task/error/resource
criteria remain separate SM03/SM08 work.

Focused offline verification:

```sh
PYTHONPATH=scripts:tests .venv/bin/python -B -m unittest test_systemone_issue_collection -v
PYTHONPATH=scripts:tests .venv/bin/python -B -m unittest test_systemone_issue_execution_bundle -v
```

Tests use fabricated envelopes and patch model/transport entry points to fail if
invoked. They cover exact wire roundtrip, byte imports, failure accounting,
declared origin, eligible-only preparation and paired replay.
Bundle tests also cover exact ten-request/111-question inventory, exclusion of
controls, native serialization, acyclic file bindings, genuine zero-invocation
preflight, changed-wire rejection, bounded input and exclusive output integrity.
