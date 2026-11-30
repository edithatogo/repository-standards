# Receipt fuzz qualification — 29 November 2026

## Scope and ownership

This is the bounded implementation for
[code-scanning alert #4](https://github.com/edithatogo/repository-standards/security/code-scanning/4),
Scorecard FuzzingID. It follows the preceding workflow-alert remediation in
[PR #233](https://github.com/edithatogo/repository-standards/pull/233), while
remaining an independent draft until its own execution evidence is available.

Starting main: c37032841ad1a1ccc91b501ded6ca84e272492ab.
Review correction incorporates main d034f3b7d1743051af98068cc47fe995bf4c5364
through a two-parent merge, preserving its Python workflow change.
Owned paths are .clusterfuzzlite/, tests/fuzz/,
tests/test_receipt_fuzz_harness.py,
.github/workflows/receipt-boundary-fuzz.yml and this record.
The production verifier, evidence schema, PR #233 paths, shared Conductor
registry and independently owned [consumer ledger #155](https://github.com/edithatogo/repository-standards/pull/155)
are unchanged.

## Acceptance contract

- Exercise the existing offline receipt verifier with synthetic bytes.
- Preserve legitimate pass, failed-check and partial/skip behaviour.
- Prove the oracle catches a reject-all bundle, invented authority, false
  aggregates, duplicate keys, an increased target size limit and unexpected
  exceptions.
- Keep digest substitution, size, identity, freshness and required-check
  controls independent of the corpus generator.
- Package the real verifier and schema; a packaged known-good receipt must
  pass before fuzzing begins.
- Run a bounded real coverage-guided Atheris campaign and retain source and
  tool identities, locally observed image identities, corpus and any crash.
- Qualify timeout reporting with a separately scoped deliberate input hang:
  require a failing action and a retained timeout testcase with diagnostics.
- Require the complete policy suite, applicable hosted checks, independent
  automated review, sequential integration and receiving-main verification.
- Observe the subsequent Scorecard result and alert state before reporting
  the alert closed.

No model inference, consumer data, credentials beyond the read-only workflow
token, repository writer, additional service account or external corpus store
is introduced. No human-approval or second-maintainer requirement is added.

## Source and tool choices

The official ClusterFuzzLite v1 annotated tag dereferences to
[884713a6c30a92e5e8544c39945cd7cb630abcd1](https://github.com/google/clusterfuzzlite/commit/884713a6c30a92e5e8544c39945cd7cb630abcd1);
both wrapper actions use this immutable commit. Their action definitions still
refer to mutable build/run image tags. The workflow records locally observed
image identities before and after the actions; executed container identity is
not independently attested. The receipt explicitly records that limitation.
The toolchain is not fully immutable.

Builder candidate:
gcr.io/oss-fuzz-base/base-builder-python@sha256:21f6fab17ace4dc76e1c56de91ee95d3d03da021df94b41056ba036f6c6f55e9.
It was observed in the public
[DocsGPT build integration](https://github.com/arc53/DocsGPT/blob/main/.clusterfuzzlite/Dockerfile).
Availability and actual runtime remain hosted qualification gates until a real
pull/build succeeds. The existing hash-locked fastjsonschema 2.21.2 dependency is
reused. No product dependency is changed.

The [official Python integration guidance](https://google.github.io/clusterfuzzlite/build-integration/python-lang/)
uses Atheris and PyInstaller. The pure-Python wrapper deliberately omits native
sanitizer LD_PRELOAD. Source blob receipts and runtime versions distinguish
Python 3.15.2 corpus/policy execution from the image's native fuzz runtime.

## Current evidence and open gates

Implementation was prepared through GitHub file/Git-tree APIs after the local
executor became unavailable. **No local Python test, Docker build, native
fuzzer or coverage-guided campaign has been executed for these bytes.**
Source inspection and deterministic seed specification are not execution
evidence. This PR must remain draft until the following are actually observed:

1. Focused corpus/oracle controls and the full required policy suite pass,
   including the valid-at-limit, one-byte-over-limit and mutated-size-limit controls.
2. The pinned builder image is pulled and local image identities are retained.
3. The real packaged verifier finds its schema and passes the known-good,
   failed/partial and adversarial self-tests.
4. The bounded Atheris campaign completes with actual execution/coverage
   output; no crash is suppressed and no missing capability is counted as pass.
5. A separately scoped deliberate input hang makes the run action fail and
   retains a timeout testcase plus diagnostic summary. REPORT_TIMEOUTS=true is
   a source configuration, not evidence that the mutable runner image passes
   this calibration. Normal campaign failures must remain unsuppressed.
6. Required CodeQL/policy checks and independent review qualify the exact head.
7. Current-main integration and receiving-main checks pass.
8. Scorecard rescans the receiving branch and the alert's new state is verified.

Hosted run URLs, exact tested heads and observed outcomes belong in the PR
qualification receipt. A queued, skipped or cancelled job remains unqualified.
Changes to source or runtime invalidate earlier execution receipts.

## Observed initial workflow-definition failure

Initial head 87811ee95568d11f898a354bb78f96097bacb296 produced
[run 46269263444](https://github.com/edithatogo/repository-standards/actions/runs/46269263444),
a completed failure with zero jobs. No Python or native campaign execution is
inferred from that run. Source inspection found a plain YAML run scalar with
an unquoted colon-space sequence in the pip --only-binary argument. The follow-up
uses a block scalar. The corrected definition and all runtime gates require
fresh observed results; the failed run is retained as failure evidence.

## Independent source-review corrections

The initial size control used oversized whitespace, which invalid JSON rejection
could satisfy without enforcing the size limit. It now pads a known-valid
receipt to exactly the independent 1 MiB contract, requires acceptance there,
and checks that one extra byte fails specifically with receipt_size. A negative
control raises only the target limit and requires the oracle to detect the
bypass. These controls still require execution at the corrected head.

The official runner defaults to ignoring timeout inputs. The run action now
sets REPORT_TIMEOUTS=true; its deliberate-hang calibration remains unexecuted.
See the pinned upstream [configuration](https://github.com/google/oss-fuzz/blob/6ad0b6368700d5b7caad5584731463c0bf98db78/infra/cifuzz/config_utils.py)
and [timeout filtering](https://github.com/google/oss-fuzz/blob/6ad0b6368700d5b7caad5584731463c0bf98db78/infra/cifuzz/fuzz_target.py).
The latter also treats an outer process-watchdog timeout differently from a
libFuzzer input timeout. Completed campaign output remains required independently
of the workflow conclusion.
