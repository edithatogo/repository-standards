# GL-KVM producer receiving: PR #794, 30 December 2026

The bounded producer source-review and self-scan adoption was received through
[PR #794](https://github.com/edithatogo/repository-standards/pull/794) at
`dc1e1c1a673b05ea7fbf5dfb07c62a309b0553e0`. The
[machine-readable record](glkvm-source-receiving-20261230.json) binds original
provider evidence and preserves the earlier dated candidate states. The separate
GL-KVM consumer adoption remains subject to its own qualification and receiving.

## Source and protected receiving

| Identity | Verified value |
| --- | --- |
| Reviewed candidate | `0e72739767d6140168ce806aa7737d7999f7a5ae` |
| Actual tested merge | `55722abbcffa05ee3b05a2bec2a703a22c4affd6` |
| Received commit | `dc1e1c1a673b05ea7fbf5dfb07c62a309b0553e0` |
| Shared tree | `f37759c54c883b6fbb63ec7bf971d1c3796b0bc8` |
| Received parent and maintained prerequisite | `28ce70a9c7a89667e36181a13911ef3fac4e0dfc` (PR #798) |
| Independently received privacy action pin | `a4e9b02632aab16a77fdea5474c763414588099a` (PR #797) |
| Source and original packet bindings | 13 received changed blobs; 249 original candidate files; 217 receiving files |

The original provider records bind the published candidate and actual tested
merge. Direct local Git comparison verifies the received tree and all 13 changed
blobs against the exact frozen candidate source inventory. Published candidate
commit objects were unavailable in the local object database; no local query of
those objects is claimed. The initial local preparation failure is retained in
the reconciliation packet.

All times below are 30 December 2026 UTC. Readiness was recorded at `00:09:11Z`,
the PR/timeline merge event at `00:09:55Z`, and branch deletion at `00:09:58Z`.
The commit's `00:09:54Z` timestamp is a separate observation. The deleted branch
subsequently returned a missing-ref response. Ruleset `29688322` remained active,
strict on the current base, with no bypass actors; required policy and both
CodeQL contexts passed. Zero mandatory human approvals remained the repository
policy. No branch-protection or admission exception was used.

## Actual hosted results

| Observation | Original result |
| --- | --- |
| Final draft workflows | 21 total: 19 successful, two startup failures |
| Final draft jobs | 42 total: 33 successful, nine skipped |
| Final draft checks | 43 total: 34 successful, nine skipped; one check is not a workflow job |
| Later candidate snapshot after readiness/body edit | 23 workflows: 19 successful, four startup failures; the two additional failures have zero jobs/artifacts and an uninvestigated cause |
| Receiving-main workflows | 22 total: 20 successful, one skipped, one failed |
| Receiving-main jobs/checks | 47 total: 38 successful, seven skipped, two failed |
| Full policy, each candidate and receiving execution | 5,060 selected tests across 384 modules, including 154 explicit skips; zero failures/errors/crashes/timeouts, Python 3.15.1 |
| Native Renovate, each candidate and receiving execution | 27 passed, no failures/skips; unchanged low-threshold audit reports zero vulnerabilities |
| Conductor/APM, each execution | 16 runtime tests, 12 derived-view tests, 15 APM checks and five APM regression tests |
| Original receiving artifacts/logs | 19 provider-size/digest-bound ZIPs; 40 original job logs |

The candidate and receiving policy runs overlap and are not added together.
The candidate behavioral fixture jobs selected 109 and 139 tests with seven and
25 explicit skips respectively; skipped source mirrors were not replayed by
those jobs. Original provider timestamp anomalies and the legacy pending status
with zero contexts remain recorded without normalization.

The external
[receiving privacy job](https://github.com/edithatogo/repository-standards/actions/runs/52643224811/job/162909939388)
and the
[candidate-local action canary](https://github.com/edithatogo/repository-standards/actions/runs/52643224754/job/162909938847)
both ran Python 3.15.1. Each original draft Gitleaks result was **1 detected /
1 reviewed / 0 blocking**. Each receiving commit-range result was **0 / 0 / 0**.
Each Presidio execution selected and scanned all 13 changed text files with one
advisory, zero blockers and zero skipped files. The different Gitleaks counts
describe the different actual submitted/receiving ranges. The unrelated F01
complete-history finding remains unadmitted; these results do not extend scan
coverage to runtime data, binary documents or all reachable history.

Receiving coverage has 247 verified source bindings and validated original XML
bytes/counters. External coverage-service ingestion and eventual processing
remain independently unobserved. The passing upload step does not close that
separate evidence requirement.

## Preserved failures and remaining owners

The [original qualification record](../../evidence/privacy-review-qualification-20261230.json)
and [source-review history](../../../privacy/glkvm-source-identity-review-20261229.md)
retain the cca/c442 external privacy failures, candidate-local differences,
the 663c candidate's failed unchanged Renovate audit, two expected local test-first
failures, earlier capacity failure, capability skips and cancellations. Original
lost-local-log limitations and PR #797's merge-before-later-check chronology are
unchanged. PR #798 independently received the maintained validation prerequisite;
its passing audit did not fix the separate Starter distribution.

Receiving-main's failure was the
[Starter workflow](https://github.com/edithatogo/repository-standards/actions/runs/52643224866),
with two failed Node/docs monitor jobs. The
[six-ID observation](../template_consolidation_20261212/starter-advisory-pr794-receiving-20261230.md)
preserves the earlier two-ID/four-ID snapshots, unchanged source and rejected
tar8 override. No all-main-green or dependency-fixed claim is made.

The two inspected draft PR-target refusals have live provider annotations
confirming the public-repository event-policy block. The
[existing F03/F06 record](../frontier_06_agent_assurance_20261113/conflict-detection-first-20261229.md#additional-pr-target-policy-observations--30-december-2026)
keeps `actions_policy_verified=false`, the separate owner decision, actual
policy readback and permitted native PR-event receipt prerequisites. Later
uninspected startup failures remain unclassified.

Separate GL-KVM consumer/native/MCP receiving, estate rollout, physical recovery,
runtime, scientific, release and production-support gates remain with their
existing owners. The original inventory and rollout totals are historical inputs,
not newly collected counts. This receiving-documentation candidate requires its
own independent review, applicable hosted checks and protected receiving.

## Subsequent GL consumer privacy adoption — 30 December 2026

The preceding producer-only observation is retained as a dated checkpoint.
The original consumer packet, cut off at `2026-12-30T00:41:16Z`, now verifies
ordinary protected receiving of
[GL PR #79](https://github.com/edithatogo/glkvm-8021x/pull/79) at
`375078f73b76c0c49707aec463b60b5c8948c7b7`. Its reviewed head
`13002ff5e3795afb9ba986696a1a3baf85ea5d80`, actual tested merge
`e07a5de288ec80196b902a45d72a1025512555bb` and received commit share tree
`5c7a36c5ae683926df6aeb56995c63b186897aea`. The received parent is
`e51b1cbc32897c55e0cef298d4f29d6c1a28c152`.

The original receiving
[privacy job 162921616338](https://github.com/edithatogo/glkvm-8021x/actions/runs/52646692737/job/162921616338)
executed the exact `dc1e1c1a673b05ea7fbf5dfb07c62a309b0553e0` action on
Python 3.15.1. Gitleaks full-history mode reported one detected, one reviewed
non-secret and zero blocking matches. Presidio scanned 387 of 388 selected
files, with 18 advisories, zero blockers and one Conductor-submodule skip;
coverage is explicitly incomplete. These are original consumer observations,
distinct from the producer commit-range counts above.

All 12 receiving workflows succeeded. Jobs and checks each total 34: 32
successes and two conditional skips. No failure, cancellation or startup failure
was observed in that receiving scope. The provider PR merge time is
`00:32:48Z`, distinct from the commit's `00:32:47Z` time; the branch deletion
was recorded at `00:32:50Z`. These UTC observations do not change earlier failed
or cancelled candidate history. The 94-file receiving packet and its 19 external
bindings were rehashed for this correction; its manifest SHA-256 is
`8ef2d6dc2e58a1bbdd9a044da33cda3fdb2eed106e244034eda2e665eece9d65`.

Current metadata therefore records this one consumer's privacy-action adoption
as verified. Its preceding false checkpoint is preserved in metadata history
and the structured producer-only checkpoint. Estate-wide execution remains
unverified and the historical inventory/rollout counts are unchanged. The
subsequent maintained-client and native-transport consumer increment requires
its own qualification and receiving. Physical recovery, scientific benchmarks,
minimum runtime, package lifecycle, complete built inventories/provenance,
publication and production support remain held. The inherited consumer audit
exception remains unresolved; passing workflow status does not adjudicate it.
No receiving native archive was downloaded or compared for this observation,
and no new binary-repeatability claim is made.
