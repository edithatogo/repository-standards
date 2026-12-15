# Workbench Dictate Actions local-flow review — 15 December 2026

Status: frozen consumer source reviewed and bound; hosted policy/image and consumer receiving checks required.

The owner's T6 implementation/review instruction includes running the remaining
software qualification in GitHub Actions. Workbench PR 148 extends the existing
qualification helpers with a guarded disposable standard-user Windows profile
and a frozen public synthetic-audio diagnostic. It adds no interpretation,
clinical coding, EHR submission, agent, cloud transcription or runtime download.

## Ownership and receiving base

The root T6 integrator owns only the existing consumer-specific receipt, this
note, its index/plan links and the required immutable workflow reference.
The current central base is `4bd0dd3b5943c380df11553d6bf408ba4dde0367` from
PR 471; PR 446 owns unrelated Go dependencies. The preceding Workbench review
and private-export correction were received in PRs 470/471 before this proposal.
All 21 exact-head checks passed, the received tree equals the tested tree, and
the internal pin `02742b26abba7a9a7929bb37b47a85103be52c44` is its direct
parent. Preserve those reviews and their history. The central scanner, rules,
source normalizer, target binding and tests are unchanged.

Workbench PR 149 separately reached main at
`67f358eddfe25e241345767d6a492b6a498911e9`. T6 preserves that received history,
Python 3.15.3, manifest snapshots and completed beta tracks. The combined
candidate with reconciled evidence is `a2c953c3bb0e5cc7d7f862308e43e4e192b43ecb`,
tree `44b348fc5cc49176073c6d67aa2086d744e42735`. It also preserves the exact
staging correction at `e528d263bba3b9c829b71b46b8d69d269d6d4bc4` and its
history. That fix grants the disposable test account read/execute access on its
private controller copy; the exporter's private defaults stay unchanged.
Source is frozen apart from the one existing normalized consumer policy pin.

## Actual source review

The old receipt correctly refused the initial T6 source: the hosted scanner
reported `scope_changed`, 131 scanned targets, 20 findings and 20 blocking.
The fresh local strict OpenGrep 2.0.0 scan of the frozen combined source reports the
same counts with zero scanner errors. Exit 1 indicates retained findings.

All 19 latest central dispositions match their current coordinates. The 11
files containing those sinks are byte-identical to the accepted beta source
`5bafe08`. Earlier Dictate source coordinates are not substituted for the
received Workbench implementation. The sole additional finding is
`scripts/standard_user_preflight.py:78:5–78:40`.

That helper selects the fixed System32 `whoami` executable and parses its CSV
output into a validated SID and token-state fields. Raw command output,
usernames, group names and environment values do not enter its normal report.
Dictate's token-only mode imports no Workbench/document code. The default mode
adds local inventory/source-verification metadata and availability booleans.
It has no transcription input or network submission. The output is explicitly
requested local readiness JSON; the finding remains recorded rather than
suppressed. Operator-controlled manifest metadata and relative error paths are
not described as universally content-free.

The Windows qualifier reads DACLs, records trustee identifiers and recognizes
Owner Rights only when object ownership matches the verified disposable user.
It does not change application ACLs. Hosted artifact receipts contain ephemeral
runner identity and Windows trustee SIDs; they are not anonymous. The compact
public result and fixed-label failure record omit those identifiers. The
PowerShell/native path receives bounded manual source review and is outside
the stated OpenGrep rule coverage. Its new parent startup observations contain
only fixed stages, booleans, an entrypoint hash and exit code; they explicitly
do not prove effective access. Child execution, write refusal and cleanup remain
required. Actual parsing and the corrected ordinary platform jobs passed on
`36b43b1`; its manually dispatched standard-user path remains unverified.

The accepted manifest-snapshot fix and runtime changes do not introduce a new
data destination. Dictate retains local inventory/hash checks and attended
review/export. Browser storage, OS network isolation, complete effective
access, native dependency closure and clinic-device/accuracy acceptance retain
their separate limits.

## Bound identities

| Item | SHA-256 |
| --- | --- |
| OpenGrep 2.0.0 executable | `37e93f4da5fd04a18c5c1febbdd12f7e98dfccd4d0c9cf2593bcb25eeb462da0` |
| Unchanged rules | `06e57369245d8895b85feabb8b936151c4233071edc81a5f9f47d193592636c0` |
| Unchanged checker | `3e7bdfd95947f5ab244fa8c9b3572142dd95499549a4d48d875e57d27580c9d4` |
| Reviewed frozen consumer source | `2e67f8d3e4aecbde355dc8de0b42f8fd5791f4f152d04f80ae68e57b4beb4f38` |
| Complete target set | `9d581d3d1e2f566ffe44017ace17e054a638665eae1a4986120b2cba09f1d63a` |
| Private strict scanner report | `7ee6f4f4d9a5bd28e69485b2d46c7b0e2786e2afa65c276349a27c9bc0acfe70` |

The unchanged checker returns `reviewed_local`: all 20 findings are explicitly
reviewed and zero are blocking for this exact source/rules/target combination.
An independent reviewer recomputed every binding and inspected the added flow,
Owner Rights correction and received shared-loader semantics. Raw reports stay
outside Git. Source changes require a new binding and applicable validation.

## Local verification

The earlier required command `PYTHONPATH=scripts .venv/bin/python -m unittest discover
-s tests -v` ran on the existing pinned Python 3.15.2 with bytecode disabled.
It completed 2,393 tests in 86.841 seconds: 8 failures, 21 errors and 66
capability skips. This is not a full-suite pass. The retained log has SHA-256
`b7e294f9acd4b9452e744b53b87f3460706b7a78767077a2087d1cf81758e506`.

All failure/error families match the previously documented local environment
limits: the available 84,265,616-byte standalone executable exceeds the
unchanged 64 MiB runtime-identity/preparation ceiling, and this executor refuses
Unix-socket creation with `EPERM`. Native installation/recovery contributes
20 errors and 3 failures; runtime preparation contributes 3 failures; socket
contracts contribute 1 error and 2 failures. The missing-manifest and
failure-injection assertions follow the earlier runtime refusal. No bound,
test, socket check or interpreter identity control was relaxed.

The command was repeated after final consumer binding and received-base
reconciliation: 2,393 tests in 85.352 seconds, again 8 failures, 21 errors and
66 capability skips. All 29 failing/error test identifiers exactly match the
retained earlier run and the unchanged runtime-size/socket constraints above.
This remains a failed local full-suite result, not a waived test. The new log
has SHA-256 `b2e091d0f64371d8469d3f12ad07df7255360978ec30f743b654fa0df041ecae`.

The five existing Archive SAST tests and selected-track Conductor check pass.
An independent reviewer also checked the written receipt and note. Altered
source, rules or targets each leave all 20 findings blocking. The earlier real
scanner positive/negative fixture verification passed on these unchanged
rules. Fresh full hosted policy validation and actual image controls remain
mandatory before reception.

## Required receiving evidence

- Keep the frozen consumer source and revalidate every binding without changing
  rules, scanner behavior or normalizing additional files.
- Run the required complete local policy command and preserve its actual
  environment-specific failures. Full hosted policy tests remain mandatory.
- Publish central source S, then a descendant changing only the reusable
  workflow's internal source SHA. The existing ancestor/byte-identity selector
  must pass, followed by both existing hosted image-control jobs.
- This repository receives by squash. Rebind a separate pin-only descendant to
  the actual received source identity, qualify it and verify permanent ancestry.
- Repin only Workbench's normalized central workflow SHA. Require the final
  consumer's actual checks and verify the received tree.

No finding is removed, no protection is bypassed and no binary/model release,
image vulnerability acceptance, isolated-runner registration or clinical
deployment is granted. The central rollout and consumer G2 gates remain open.
