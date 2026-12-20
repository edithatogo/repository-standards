# Preserve the qualified interpreter in executable test fixtures

This bounded verification-harness maintenance unit repairs four observed local
qualification failures at received main
`cde1264b18dcac210b2325ede9e5531349e01285`. The source tests retain their
existing ownership in the [offline AI security track](../offline_ai_security_rollout_20261111/plan.md)
and [F07 builder-provenance work](../frontier_07_observability_certification_20261113/plan.md).
The current integrator owns this two-file repair; it does not create a competing
security, fuzz-rollout or operational Conductor work package.

## Failure and implementation

The two fixtures placed a temporary symlink to `sys.executable` on `PATH`.
With the qualified portable CPython 3.15.1 virtual environment created using
copied executables, invoking that alias lost the adjacent `pyvenv.cfg` context.
Python looked for its standard library under `/install/lib/python3.15` and
failed to import `encodings` before the intended behavioral checks ran.
Resolving the symlink target alone would still select the same copied binary.

`tests/test_offline_trusted_python.py` and
`tests/test_receipt_fuzz_environment.py` now create small executable shell
launchers that `exec` the shell-quoted exact `sys.executable` and forward
`"$@"`. The interpreter therefore starts through its original virtual-environment
path. Existing flags, exit-status and output assertions, subprocess environments,
production scanner functions and workflow steps remain unchanged.

## Qualification and receiving requirements

Before the change, the three trusted-Python tests and the affected receipt test
reproduced **four failures in four tests** in 0.088 seconds. After the change,
both complete modules passed **15 tests in 1.276 seconds**, with zero failures,
errors or skips on CPython 3.15.1 using `-B -Werror`. The original assertions
provide the regression coverage; no extra skip, expected failure, alternate
interpreter, `PYTHONHOME` override or production change was introduced.

Independent read-only review of the frozen two-file diff and retained logs found
no material issue. The patch SHA-256 is
`939338810a284c491e053b88d39a6614164dd46155443e0645fe6657c9ad34d3`.
Full candidate qualification, native PR checks and receiving-main verification
remain separately recorded by the delivery lane. The independent executor
restriction on Unix-socket creation remains visible and is not addressed here.

This maintenance unit establishes fixture compatibility. It does not qualify
the offline scanner service, an actual model, a fuzz campaign, a persistent
consumer runner, Conductor Phase 5 or estate deployment. Existing operational
and receiving requirements retain their own evidence and owners.
