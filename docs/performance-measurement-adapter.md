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
