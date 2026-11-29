# Close fixture resources before later output-boundary checks

Refs #192, #219 and #220. During exact-head local policy validation for
#220 at `b29ee2ffa713526fab468556c1b4161aeb6cbd8e`, the required Python
3.15.2 suite failed `test_public_summary_drops_all_sensitive_metadata`:
garbage collection emitted an unrelated unclosed-SQLite `ResourceWarning`
inside its stderr capture. Preserve that failure as a real failed run.

Tracemalloc with explicit collection traced the live connections to three
fixture modules: inventory snapshot ledger, private inventory store and
remediation ledger. A SQLite connection's context manager ends a
transaction without closing the connection. Eight fixture scopes relied
on that context manager alone, leaving closure to garbage collection.
The inspected production connection owners already close explicitly.

Wrap those fixture connections in `contextlib.closing` outside their
existing transaction contexts. Preserve commit/rollback behavior and the
privacy test's empty-stderr requirement. Add one bounded ownership
regression that runs the eight affected scenarios while retaining real
connection references, then requires every connection to be closed when
the scenario returns. This detects the leak without garbage-collection
timing or warning-message matching and closes retained handles in its
own `finally` cleanup.

A second observed warning came from the policy-control fixture's expected
re-raised HTTP 403 response. The fixture owns that response and now
registers `error.close` with `addCleanup`. A second regression retains
the actual `HTTPError` object and checks closure after the scenario and
its cleanup finish. The estate-evidence transport already closes its
handled HTTP errors; no production transport behavior is changed.

At base `1b06285fc88cecc77d8a4b7aabb438d077c84414`, the new regression
failed all eight SQLite scenarios before the fix, then passed after it.
The HTTP-response regression also failed before its fixture cleanup and
passed after it. The full documented unittest discovery command passed
593 tests in 8.024 seconds on hash-verified policy dependencies and
CPython 3.15.2, with 38 existing optional-capability skips and no resource
warnings in the captured run. Hosted exact-head checks and
independent automated review remain merge gates; receiving-main checks
remain separate. No model, production-storage or write gate is changed.

After #219 merged to main at
`599951003b9cc66028be6807bdfe7e29b6fec87d`, merge that observed base
without rewriting the fixture branch. The integrated full policy suite
passes 599 tests in 7.026 seconds on the same qualified environment,
with 38 existing capability skips and no resource warnings.
