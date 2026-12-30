# CF-D executor submission contract

This follow-through belongs to the existing [CF-D executor integration](https://github.com/edithatogo/repository-standards/pull/806).
It addresses an observed completion-contract failure. It does not open task,
runtime, worker, journal, publication or rollout admission.

## Original native evidence

Both first-attempt owner/manual runs used received source
`ed43062e03f87d1dfbbdd1e438d08a4a352d4350` and the same authored fixture.
Their original outcomes remain separate:

| Run | Observed integration outcome | Original native archive SHA-256 |
| --- | --- | --- |
| [52757120472](https://github.com/edithatogo/repository-standards/actions/runs/52757120472) | One real executor invocation and two model responses; retained candidate passed all three fixed independent predicates; duplicate held. | `caac8bea01f4d8f781d887a99297a1a411a01796dc006a9e71f67d4978a098d0` |
| [52757246295](https://github.com/edithatogo/repository-standards/actions/runs/52757246295) | One real executor invocation and two model responses; the second response submitted before writing `result.json`. The adapter refused the missing output before candidate assembly or receiving; duplicate held. | `a75e4c6aad56e92d63561e1c37e5ed7aa1fad34fbdcbf9899d031b83637101da` |

The separate twelve-response development collections do not contribute to
either integration model-call count. Each run uses a fresh authored provider
and journal. These runs do not establish cross-run deduplication against
commissioned durable storage or general conflict-task reliability.

## Correction and acceptance

The existing executor accepts an optional trusted submission predicate. It
intercepts the pinned framework's `Submitted` signal and, when the output is
missing or malformed, returns fixed feedback to the same invocation. The
original six-step limit, consumed claim, command guardrails and termination
accounting remain in force. Rejections have their own receipt counter.

The semantic adapter checks the private workspace, copied inputs, result
envelope and bounded JSON syntax before submission and again after return.
The predicate has no expected answer or receiving authority. The existing
independent semantic verifier still decides whether the candidate is correct.
Explicit abstention remains a completed output contract with a negative
proposal outcome. Budget exhaustion remains terminal failure of the consumed
attempt; a duplicate cannot invoke the executor again.

The ordinary contract suite uses explicit offline dependency fixtures. The
installed-package workflow additionally exercises the real pinned
mini-swe-agent 3.1.0 loop under Python 3.12.16 with scripted model actions:
correction after premature submission, and six rejected submissions without a
seventh query. Native completion is forbidden in those tests. Their evidence
must remain separate from the subsequent actual model qualification.

Protected source receiving, exact source-policy re-review and a new original
native archive are required before declaring this correction qualified. The
linked integration receiving record tracks these outcomes and retains the
earlier Python-compatibility failure and the two native outcomes above.

## Installed-package fixture correction

The first [installed contract job](https://github.com/edithatogo/repository-standards/actions/runs/52771420742/job/163336876160)
installed the locked packages successfully, but both tests failed before the
executor returned a receipt. No native inference occurred. Its original log
is preserved with SHA-256
`36f3e86f820dd24507728178e9565dc017c3c4a143755a6e884d63ff269bd85e`.

The stdlib fixture's minimal empty model configuration omitted the deployed
context window. In pinned mini-swe-agent 3.1.0, the default context manager
reads that window before invoking the scripted model query. An unregistered
local alias without an explicit window raises an exception. Installed checks
therefore use the tracked deployment YAML, including its 16,384-token window,
and renew their fixture runtime/model binding. A separate no-inference case
checks the missing-metadata refusal. The two original behavioral expectations
remain unchanged, and underlying installed-loop exceptions are now retained
in test diagnostics. This fixture correction changes no production executor,
model settings, step limit, admission or receiving oracle.
