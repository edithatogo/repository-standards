# Fixed external consumer-check canary

## Scope and source

This increment starts from receiving main
`5eb47ec40e930d6e8d63d8523e44ccce5dfdfeba` after PR #272. It advances F03's
consumer-check supervisor prerequisite using the existing installed batch,
assembly and trusted-callable contracts. It introduces no service, queue,
consumer command discovery, model runtime, credential or remote writer.

Owned implementation paths are `scripts/merge_conflict_external_check.py`,
`scripts/merge_conflict_external_probe.py`, their focused test file,
the existing canary and its tests, and the existing qualification workflow.
The workflow guide and this record describe the bounds. Controller, provider,
installer, model admission and F06 runtime policies are unchanged by this
increment. Concurrent queue/reporting changes are qualified separately before
the combined source is published.

## Implemented contract

The external supervisor accepts only a full standards commit and a new private
receipt path. Its input is the existing immutable invented fixture: one JSON
state and independent head-only/base-only text files. The installed launcher
still runs three batch and two assembly commands. The trusted verifier supplies
each exact assembled tree to the fixed external checker before the local
transaction can use it. A refusing callback prevents that transaction.

The host and checker independently bind the complete Git tree, file modes,
blob IDs, lengths, SHA-256 hashes, manifest and checker source. Source hashes
cover the complete existing installed-canary closure plus the new supervisor,
probe, test, workflow and base-image catalogue, and must match the declared
revision before and after execution. No consumer-supplied module is imported.

The runtime is the existing catalogue's digest-pinned Python 3.15.2 image.
It receives two read-only mounts, an explicit public environment and no host
credentials. The Docker client uses a new empty private configuration directory
and an explicit environment. Required controls are nonroot, network none,
read-only root, capabilities dropped, no-new-privileges, seccomp, private PID
namespace, one CPU, 256 MiB memory with no additional swap, 32 PIDs and bounded
non-executable temporary storage. Inspected controls are checked before start;
the fixed probe independently reports kernel/mount/cgroup observations.

The normal output is bounded at 64 KiB and execution at 30 seconds. An owned
two-second deadline probe and a type-confused negative fixture must behave as
specified. A nonce and container identity govern cleanup, including recovery
after a lost create response. A foreign container is never removed. Container
absence and temporary-view cleanup are necessary for success.

## Validation and evidence limits

Local observation date: **2026-12-02 UTC**. The filename follows the existing
3 December F03 increment sequence. Validation uses the already hash-installed
policy environment, Python **3.15.2**; no dependencies were added.

The tests were introduced before implementation. Retained failures demonstrate
the missing module/callback, duplicate JSON acceptance, unexpected receipt
fields, malformed runtime-inspection handling and the real verifier's immutable
mapping contract. Focused tests exercise
wrong or substituted trees, prohibited modes, lost files or branch intent,
exact report/check-source binding, actual-inspection refusals, credential
environment isolation, deadline versus immediate transport failure, lost create
responses, foreign ownership and failed cleanup. A real native Git canary
bridges the verifier's `MappingProxyType` inventory into the external snapshot;
both assembled trees must reach the independent oracle. Test Docker responses are
explicit protocol fakes, not native containment evidence.

The focused run passed **31 tests** (17 external boundaries and 14 canary
tests) in **3.122 seconds**. The required command was run with the already
qualified environment's absolute Python path in place of `.venv/bin/python`:

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
```

| Check | Observed result |
| --- | --- |
| Full policy suite | 1,449 tests in 48.561 seconds; 39 skips, two failures and one error. All three are the unchanged `test_offline_dlp_socket_contract` AF_UNIX capability failures: the host refuses socket creation with `EPERM`. This local run is not green. |
| Focused external/canary suite | 31 tests passed, including the real immutable-view bridge. |
| actionlint 1.7.12 | Changed workflow passed, exit 0. |
| zizmor 1.31.1, offline/pedantic | Exit 11; exactly one informational `anonymous-definition` finding for the existing `synthetic-repair` job. The receiving-base workflow has the same rule, severity and job location. No exemption or check-context rename was introduced. |
| Diff whitespace check | Passed. |

An earlier 1,448-test invocation inadvertently inherited a task-level umask of
077 while protecting its log, causing two additional asset-preflight failures.
That original failure log is retained. Repeating the unchanged implementation
under the normal 022 umask removed both asset failures; the final run above
also passes them. No asset guard or test was relaxed. Log files are instead
created privately without changing the test process's umask.

The final focused log is 6,398 bytes, SHA-256
`ff5f0250c9f1863db206ae61cf12ea9c0b36ef63d81b720fb811eb187517e524`.
The final full-policy log is 246,968 bytes, SHA-256
`99bd1071dd939252344f1b56260011a0a81960080a4b405a8c5a5375b4906298`.
The real-verifier bridge's retained failing regression is 1,067 bytes, SHA-256
`9362a8eda6611f158d41c2a3515b3e4b706b1ea53f295738a8fb372cd59ab6a0`.
The handoff manifest preserves these and the preceding failure/linter logs;
their local digests bind bytes and do not authenticate a hosted producer.

## Independent timeout-proof correction

Independent review reproduced a delayed nonzero CLI exit being mistaken for a
deadline: the initial supervisor accepted any generic process failure after
1.8 seconds. A real child exiting with status 7 after 1.85 seconds therefore
produced a false-positive timeout receipt through the Docker protocol seam.
The original receipt has SHA-256
`21abc61a67c10eabd941b87d503976cc6e7ad63812e94ba4db69750906660322`.

The shared bounded transport now exposes `ProcessTimeout`, a subtype of its
existing `ProcessError`, only when the monotonic deadline expires or the native
wait raises `TimeoutExpired`. Existing callers still catch the base error. The
external supervisor requires the distinct timeout outcome as well as elapsed
time, the still-running owned container and successful cleanup. Delayed nonzero
exits and output-cap failures cannot supply deadline evidence.

The corrected focused transport, inventory, attestation, external and canary
suite passes 57 tests in 3.564 seconds. Its log has SHA-256
`70df4cb0d495245c97dda4ffa69f57aa78ff07b8d5494de859b0a4e19fce15fd`.
Native transport regressions separately exercise a silent read timeout, an
output-closed child that times out while waiting, an ordinary delayed nonzero
exit and excess output; each child is reaped. The delayed-error external
regression fails against the initial supervisor and passes after correction.
The hosted job runs these transport tests and binds their source in its receipt.
Its PR and main-push path filters also cover the transport test itself.

The complete corrected suite first exposed the catalogue consumer's deliberate
exact-blob check for the shared transport. Its reviewed producer pin is updated
to the actual corrected transport blob
`920ce8ee81d9bd5c15dbb5fa73e95926884c48eb`; the other five producer pins and all
catalogue collection, admission and authority rules are unchanged. Existing
catalogue callers catch the base `ProcessError`, so timeout failures retain
their existing fixed refusal behavior. The stale-pin RED log is retained with
SHA-256 `8b7a9c60208b2468b622a45506da603cf4ea62573e49cf5d54c134a7e4d88a4a`.

The local environment has no Docker executable; no actual image pull,
container execution or hosted qualification has been claimed. Fresh hosted
execution of the committed source remains required and will upload a separate
external-check receipt alongside the existing native receipt. The source PR
records the combined source revision and actual hosted job/artifact identities;
earlier receipts cannot qualify changed bytes.

All receipts retain false general consumer-suite, sandbox, authenticated-evidence,
model-inference, write and merge authority flags. A passing fixed synthetic
receipt is bounded evidence about that execution. Producer authentication,
real consumer check selection and suites, runtime/model admission, scoped App
credentials, protections and remote rollback remain their existing gates.
