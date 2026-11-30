# Synthetic receipt fuzzing

This campaign exercises the real offline verifier in
[scripts/verify_receipt.py](../../scripts/verify_receipt.py). The input is
synthetic JSON and malformed bytes. It does not open receipt-owned artifact
paths, contact consumers, authenticate a producer or authorize repository writes.

## Oracle and corpus

The harness interface without a fuzz-engine dependency is in
[receipt_boundary.py](receipt_boundary.py). It accepts only the verifier's
documented rejection type; unexpected exceptions fail. Every accepted input is
independently checked for identity, timestamp representation and freshness,
unique required checks, aggregate result, counts, and false provenance/write
authority. The oracle does not reuse the verifier's validation helpers.

The 35 deterministic seeds include valid pass/fail/partial receipts, duplicate
keys and checks, missing checks, malformed UTF-8/JSON, nonfinite numbers,
timestamp boundaries, and harmless artifact-path text. Separate controls require
a valid receipt padded to exactly 1 MiB to pass, the same receipt plus one byte
to fail specifically with receipt_size, and fixed-original-digest substitution
to fail specifically with digest_mismatch. Every packaged fuzzer first
replays known-valid and invalid controls: a missing schema or reject-all target
cannot count as a successful campaign.

The digest is recomputed for mutated bytes solely to reach parser and semantic
validation in this synthetic harness. That is not an independently trusted
digest or a provenance claim.

With the repository's documented dependencies installed:

~~~sh
PYTHONPATH=. .venv/bin/python tests/fuzz/receipt_boundary.py
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -p test_receipt_fuzz_harness.py -v
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
~~~

The focused tests deliberately substitute broken target results to prove that
reject-all bundles, granted authority, false aggregates, duplicate-key acceptance
and a raised target size limit are caught. Corpus ZIP timestamps and entry order are deterministic.

## Native coverage-guided campaign

[receipt_boundary_fuzzer.py](receipt_boundary_fuzzer.py) instruments the imported
Python target with Atheris. ClusterFuzzLite builds a PyInstaller executable,
bundles the schema, replays the packaged self-test, and fuzzes for a total of
90 seconds. Inputs are bounded to 16 KiB, with a per-input timeout and memory
ceiling. This is Python logic qualification, not native memory-safety proof.

The policy/corpus job uses Python 3.15.2. The fuzz image supplies its own Python,
Atheris and PyInstaller versions; the build records the observed versions and
the actual packaged source SHA-256 and Git blob IDs. These runtime scopes are
reported separately.

The builder image is pinned by digest. The official ClusterFuzzLite wrappers
are pinned to the verified v1 commit, but their transitive build/run images use
mutable v1 tags. Locally observed image identities before and after the actions
are retained; the executed container identity is not independently attested.
This records the local Docker image inventory without making upstream mutable
tags immutable.

No additional corpus repository, personal token, external account or write
permission is used. Only synthetic seeds and crash inputs are retained.
The campaign preserves normal failure propagation and disables dry-run mode.
REPORT_TIMEOUTS is explicitly true because the official runner otherwise filters
libFuzzer timeout inputs. Actual timeout handling remains a qualification gate:
a separately scoped deliberate input hang must produce a failing action and a
retained timeout testcase with its diagnostic summary. An outer process watchdog
timeout is a different upstream path; a job without completed fuzz execution is
not evidence of a successful campaign.

## Reproduction

Use a reviewed, pinned checkout of the official OSS-Fuzz tooling and Docker:

~~~sh
python infra/helper.py build_fuzzers --external /path/to/repository-standards --sanitizer address
python infra/helper.py check_build --external /path/to/repository-standards --sanitizer address
python infra/helper.py run_fuzzer --external /path/to/repository-standards receipt_boundary -- -max_total_time=90
~~~

Check the selected helper's command-line help before replaying with a different
tool revision. Preserve the workflow run, source identity, source blob receipts,
image identities, corpus and crashing input when reporting a failure.

A configured workflow, successful corpus replay, completed fuzz campaign and
Scorecard alert closure are distinct observations. See the
[qualification record](../../conductor/receipt-fuzz-qualification-20261129.md).
