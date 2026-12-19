# Bounded short-command performance adapter

Status: F04 implementation candidate. Hosted receiving validation and actual
consumer qualification remain separate gates.

The standard-library-only [adapter](../scripts/performance_measurement.py)
collects raw wall times for trusted short CLI probes and feeds the existing
[paired evaluator](../scripts/paired_performance_budget.py). It reuses
[bounded stdout transport](../scripts/bounded_process.py) unchanged. It does
not install profilers, provision runners, dispatch work or authorize acceptance.

## Scope and limits

Use only trusted commands already known to run as a single process on a POSIX
host. The existing transport reaps its direct child but does not contain or
terminate descendants. Heavy suites, compilers, scientific workflows and
commands that spawn workers require the separately qualified
[process-group resource guard](bounded-execution-merkle-lineage.md).

Every attempt receives an explicit argv list, absolute executable and working
directory, and explicit environment dictionary. No shell or ambient environment
is added. Caller-approved commands can still access the network and filesystem:
this API supplies no security sandbox or egress enforcement. Do not put secrets
in a public plan or captured stdout artifact.

The frozen plan allows 3–15 odd measured repetitions per arm, 0–2 warmups,
1–5 seconds per child attempt and at most 64 KiB stdout per attempt. The sum
of reserved child deadlines must not exceed 60 seconds. This sum excludes
harness bookkeeping and direct-child cleanup; it is not a hard job deadline.
The host must provide its own bounded job/resource environment. Repetition
follows the predeclared schedule; there are no automatic failure retries.

The measured interval uses a monotonic nanosecond clock around the existing
transport and includes launch, capture, waiting and cleanup. It is appropriate
for command-level comparisons. It is not a kernel-only measurement. Hashing
and artifact encoding occur after the interval. CPU time, peak RSS and
process-tree memory are explicitly unavailable, not zero. Detected Python trace,
profile or monitoring hooks mark a block unusable for performance inference.
This check cannot prove absence of external instrumentation. A transport error
does not reveal the actual nonzero exit code or whether OOM occurred.

## API and frozen inputs

Call `measure_block(spec)` to produce a JSON-serializable raw receipt.
Call `summarize_block(spec, receipt)` to validate bindings and reduce its
measured repetitions to one matched runner-block pair.
Call `evaluate_blocks([(spec, receipt), ...], context_sha256=...,
budget_basis_points=..., expected_pairs=...)` to use the existing advisory
evaluator. These calls do not read JSON files or execute commands from receipts.

The closed version-1 spec requires these fields:

- `schema_version`: integer `1`.
- `run_id`: the existing research definition ID, `sha256:` plus its digest.
  Legitimate attempts can share this ID.
- `attempt_id`: a bounded identifier for this execution attempt.
- `block_id`: a SHA-256 identifier for one independently declared runner block.
  Reusing a block under a different attempt cannot supply another pair.
- `context_sha256`, `workload_sha256`, `protocol_sha256`: immutable caller-bound
  environment/comparison, input-workload and measurement-protocol identities.
- `expected_stdout_sha256`: the independent, byte-exact expected stdout digest.
  An empty expected output is rejected. Scientific tolerances, masking and
  method validity remain independent admission decisions.
- `repetitions`, `warmups`, `timeout_seconds`, `output_limit_bytes`:
  the explicit budgets above.
- `max_spread_basis_points`: an integer from 0 to 10,000. A block is stable only
  when each arm's measured maximum-minus-minimum is within this fraction of
  its median. Freeze this criterion before observing results; it is a
  conservative spread guard, not a statistical confidence interval.
- `first_arm`: `baseline` or `candidate`. Each subsequent repetition reverses
  the arm order. Warmups have negative iteration IDs and remain in the receipt.
- `arms`: exactly `baseline` and `candidate`. Each requires a full
  `source_revision`, `runtime_closure_sha256`, `argv` list, `env` dictionary
  and absolute `cwd`.

The receipt binds the complete plan and each command using canonical JSON
SHA-256, and retains declared source/workload/runtime identities. Those hashes
do not attest actual checkout contents, dependencies, hardware identity or
absence of a profiler. The caller must establish those facts in the existing
research evidence and hosted provenance. `provenance_verified` and
`acceptance_authorized` remain false.

Across blocks, the full comparison definition must agree, except attempt ID,
block ID and the counterbalanced first arm. In particular, commands,
environment, working directories, source revisions, workload, protocol,
thresholds and runtime closure cannot silently change between blocks. An
adapter for a different treatment or host layout needs an explicitly frozen
protocol; this collector does not normalize such differences.

## Raw evidence and failure handling

The receipt retains every scheduled observation, including warmups, with its
attempt/block/arm/iteration identity, exact order, wall time and status. Identical
stdout byte artifacts are retained once as base64, keyed by their SHA-256.
Output hashes, byte counts, status, schedule and uniqueness are revalidated
before reduction. Duplicate observations, duplicate blocks, truncation,
reordering, stale bindings, unknown fields and tampered artifacts are rejected.

Successful transport with incorrect or empty stdout is an oracle mismatch,
even if exit status is zero. Timeout and generic transport failure retain
their wall observation but have no claimed exit code or output artifact.
The underlying helper discards partial stdout and stderr on those paths;
the receipt states that limitation. A block with an execution failure yields
no pair, and the predeclared expected cohort is not shortened to compensate.

Warmups are excluded from the median and spread calculation but their failures
and wrong output still invalidate the block. Repetitions on one runner produce
one pair. Separate block identifiers cannot prove statistical independence:
the caller must retain actual independent-runner evidence. The six-pair lower
bound in the evaluator is not permission to invent six blocks from one job.

Keep this payload and frozen spec as immutable artifacts referenced through
the existing `definition.protocol`, `attempt.evidence` and `attempt.outputs`
reference fields. Do not add fields to the closed
[research envelope](../schemas/research-evidence-run.schema.json).
Use the existing strict `research_evidence.load_json` when loading JSON files;
hash the retained raw bytes separately from canonical plan identities.

## Hosted validation and bounded exercise

The existing unittest discovery includes
[the adapter tests](../tests/test_performance_measurement.py). The focused
command, using the repository's pinned Python runtime, is:

`PYTHONPATH=scripts python -m unittest discover -s tests -p 'test_performance_measurement.py' -v`

The native exercise runs eight fixed tiny Python probes and validates actual
wall observations, artifact digests, exact stdout and an inconclusive
one-block result. Its plan identities are synthetic fixture labels, not
authenticated repository or hardware provenance. It makes no speed or RSS
claim and has no network dependency. The policy gate may instrument the parent
collector for coverage; such fixture timings are held and are not performance
baselines. Deterministic mocked blocks separately
test the known-slowdown path and failure cases; they are not runtime evidence.

Receiving must also run the documented full policy unittest suite and normal
preflight on the exact combined candidate. Hosted test success qualifies this
bounded adapter only. Multilanguage profiling, process-group memory receipts,
independent performance cohorts, scientific acceptance and consumer rollout
remain the later F04 work described in the
[shared standard](performance-engineering-standard.md).

## Receiving record and consumer execution

PR #590 received the bounded collector at
`a08203278f0dc82dd7d1c4ccab71dff56b45c97b`; the receiving policy run was
[50442159729](https://github.com/edithatogo/repository-standards/actions/runs/50442159729).
Rare Venomics PR #424 inherited that producer in its existing T07 consumer at
`ff44489bd3746b5c1d309917ae843317ded02a13`. That first hosted exercise is an
A/A sensitivity canary, not an optimization, independent-runner cohort or
scientific qualification. Its original record explicitly did not execute the
central research-envelope verifier. The extension below closes that execution
capability; it does not rewrite the earlier observation.

## Execute the inherited schema and artifact verifier

Keep the accepted central files in their original relative layout:

- `scripts/research_evidence.py`
- `schemas/research-evidence-run.schema.json`
- `tooling/estate-evidence-requirements.txt`

Pin the accepted producer commit and verify every downloaded blob and SHA-256
against the consumer's inherited manifest before invoking it. The schema is
always the bundled authoritative schema; a consumer cannot supply a weaker
schema override. Install only the hash-locked schema dependency into an
isolated tooling environment, using the consumer's qualified Python runtime:

```sh
python -m venv /tmp/evidence-tools
/tmp/evidence-tools/bin/python -m pip install --disable-pip-version-check --only-binary=:all: --require-hashes -r tooling/estate-evidence-requirements.txt
/tmp/evidence-tools/bin/python scripts/research_evidence.py verify /path/to/bundle/research-run.json --artifact-root /path/to/bundle
```

The existing `verify RECORD` interface remains the schema/definition-identity
check. Adding `--artifact-root` performs that same check and verifies every
local materialized reference against the retained bytes, emitting a
machine-readable report. The existing envelope remains version 1 without new
fields. Consumers retain the verification report as a sibling evidence file,
not as an output reference inside the envelope being verified, which would
create a circular hash dependency.

Local locators must be relative paths below the supplied root. The verifier
opens every directory and file without following symbolic links; hard-linked,
nonregular, missing, altered, conflicting or changing files fail. It accepts
at most 128 local files, 16 MiB per file and 64 MiB total, with at most 512
references. These are bounds for a reviewable evidence bundle, not permission
to copy datasets into it. The existing 4 MiB envelope-input limit, duplicate-key
rejection and finite JSON requirements also apply. No artifact is executed.

Explicitly external references and URI locators, including retained publisher
URIs, are reported as `external_references_unverified` and never fetched.
Held/withheld/not-applicable references remain explicit. The report always
leaves producer authentication, durable retention and scientific status
unverified: local byte equality cannot establish those facts. A consumer must
also check its expected role/source/attempt/workload identities before
publication. The existing trusted Rare Venomics publisher owns authenticated
retention, immutable revision and read-back receipts; this tool introduces no
upload path, credential or publisher.

The failure-oriented tests in `tests/test_research_evidence.py` exercise the
actual CLI, missing/modified artifacts, conflicting references, path traversal,
symlinked roots and ancestors, final symlinks/hard links/FIFOs/directories,
resource ceilings and concurrent mutation. Run them through the existing
pinned hosted policy suite. POSIX no-follow support is required for artifact
verification; an unsupported host fails explicitly rather than silently
relaxing the boundary.

## Independent second-consumer boundary

The independently owned `limma-core` consumer in `edithatogo/limma-rust` uses
the same collector and evaluator against its existing named-contrast contract
and independently generated R fixtures. Its predeclared matrix assigns one
runner block per hosted job, fixes the expected cohort before execution,
retains failed/missing jobs and balances the first arm. Repetitions within a
job still contribute only one pair. Actual hardware contexts remain separate;
fewer than six comparable usable blocks remain inconclusive. Neither A/A
measurements, deliberately slowed controls nor a schema-verification receipt
can authorize retrospective scientific or performance acceptance.

The verification report binds both the attempt ID and the canonical complete
envelope SHA-256, in addition to the definition's run ID. Two attempts may
legitimately share a run ID; their verification reports are not interchangeable.
After reading a file, the verifier re-opens its path without following links
and compares the inode and file identity; after all reads, it similarly checks
the root. Deterministic ancestor/root replacement tests cover this boundary.
These checks do not create an atomic filesystem snapshot or prevent later
changes. A publisher must freeze the received archive or immutable bundle,
verify it, and upload those same bytes; the report explicitly leaves atomic
snapshot verification false.
