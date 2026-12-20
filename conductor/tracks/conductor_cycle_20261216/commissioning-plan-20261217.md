# Hosted commissioning plan qualification — 17 December 2026

## Observed failure and scope

The default manual `plan` request at received main
`6464bcf72b2af6f1dd012899fea166ada92e4079` failed in
[run 49901028333](https://github.com/edithatogo/repository-standards/actions/runs/49901028333),
job `153787762254`. The inline caller and authoritative workflow identity guard,
checkout, and Python 3.15.2 setup succeeded. The settings step returned
`cycle_not_enabled` with exit 2. Its opt-in was unset and both public path
declarations were false. The private runner job was skipped. This is native
evidence of a commissioning gate, not a model startup or controller-plan failure.

The central public checkout has no enrolled `conductor/cycle.json`,
`conductor/work-packages.json` or `conductor/dependencies.json`. The existing
controller requires an isolated candidate branch matching its work package.
The correction therefore does not fabricate a consumer enrollment or reinterpret
the private `config-path` selector as a public tooling file.

## Source behavior

The hosted `plan` path now produces a complete commissioning report from public
declarations. Every missing opt-in/path declaration is listed. Private runner
availability, Python, candidate checkout, durable state, configuration/work
package, model runtime and receiving acceptance remain unverified. The result
explicitly says `commissioning_report_completed`, `controller_plan_executed:
false`, `model_executed: false`, and `execution_readiness: unverified`.

Only when all existing declarations pass does the hosted job emit
`settings_ready=true`; the private job also retains its opt-in and trusted-caller
conditions. A real controller plan still uses the persistent consumer checkout.
`run` and `status` continue to fail before private runner selection when their
settings are missing. Both pre-checkout source guards and the controller itself
are unchanged. Actual path values remain inherited only by the private service.
At this 17 December checkpoint, the wrapper and hosted Python pin required
3.15.3, matching AGENTS.md at that time.

## Local qualification

The revised boundary tests failed against the earlier source. After the change,
the following command passed under the hash-locked Python 3.15.3 environment:

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -p test_conductor_cycle_workflow.py -v
```

Result: **32 tests passed**. Coverage includes all eight declaration combinations
for each of `plan`, `run` and `status`; the public report and explicit private-job
output; no private path disclosure or access; unchanged default-branch and exact
workflow identity guards; invalid requests even when opt-in is absent; and refusal
of the previous Python 3.15.2 wrapper runtime. `git diff --check` also passed.

At this pre-reception checkpoint, independent review, canonical full qualification,
hosted checks, source reception and a receiving manual plan had not yet been
established for this correction.
The original Phase 5 model/runner operational qualification remains open. No
runner, credential, provider, enrollment or execution flag was created or enabled
by this change.

## Reception reconciliation 2026-12-20

This correction was subsequently received through
[PR #553](https://github.com/edithatogo/repository-standards/pull/553). The
[dated reception checkpoint](qualification.md#commissioning-reception-checkpoint-2026-12-20)
records the final combined candidate, native hosted acceptance, the local socket
limitation, receiving-review chronology and actual public commissioning report.
The earlier Python versions and pending statements above remain historical
observations. The current interpreter follows [AGENTS.md](../../../AGENTS.md#development-and-validation)
and `prepare_ci_python.VERSION`. [Metadata](metadata.json) is the canonical
readiness record; the operational gates remain separate from source reception.
