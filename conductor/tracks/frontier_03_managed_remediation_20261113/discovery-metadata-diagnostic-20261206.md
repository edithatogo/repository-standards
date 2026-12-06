# Incomplete native provider metadata diagnostic — 6 December 2026

Refs #192 and #333. The discovery qualifier failed on runs 47604895018 and
47606287529 after eight API requests with incomplete_provider_metadata,
coverage_complete=false, no results and no queue publication. The earlier
artifact 15968364342 was downloaded and independently SHA-256 verified:
96aba19c23479da8a043fc7bc2bfe4f3185b7a6c4d49a6215f61aa66557d9ead
(4959 bytes). Its discovery progress identifies the repository page phase,
page size five, initial PR page size 25 and eight responses, with zero page
reductions. The separate queue load succeeded. These receipts do not identify
the deficient metadata field or establish the underlying provider cause.

Test-only head 970751224ed424e7eefddf8f2a50733b55a0b64a: policy run 47606454169
job 145946030887 reproduced six missing-diagnostic errors, 1725 tests total
and 39 existing skips. The change adds a fixed-field shape diagnostic only
when the existing normalizer refuses incomplete_provider_metadata. Missing,
null and wrong-shaped fields are distinct; nested initial PR rows and
continuation pages are distinguished. No raw values, repository identity,
PR numbers, labels or provider exception content are added to the diagnostic.
The original error, retry budget, all-pages requirement, no preparation,
no publication and incomplete-coverage semantics are unchanged.

A reported field describes an observed shape defect, not proof of its cause.
Do not skip an inaccessible or malformed row, manufacture a snapshot, or prune
an incomplete queue to clear the gate. Use the resulting bounded diagnostic to
decide the next verified remediation. Exact-head qualification and independent
review remain required. No new credentials, provider calls, permissions,
release, model execution or remote writer.

## Exact live finding and bounded readback

Diagnostic head daabb2c6051f6ec21cd5d8a9286aade289c9dcc4 passed all six
regressions and 1686 of 1725 policy tests (39 existing skips) in run
47606723224. Live run 47606723258 artifact 15969617615 was downloaded;
actual ZIP size 5008 and SHA-256
b53ab8c57d4e4d89f59805b12b91645512adc0e8fcbfce283e217baa79b7a9da
match provider metadata. It identifies baseRef=null in an initial nested PR
row, with eight repository responses, no page reduction, incomplete coverage,
no results, no rollout and no queue publication. The separate immutable
queue load succeeded. This establishes the deficient field, not branch deletion.

Test-only head dacf8eee4f54461c78a957c576e777e490d1c70d reproduced five
readback gaps (one failure, four errors; 1730 tests and 39 existing skips) in
policy run 47607121367 job 145948165367. Two bounded read-only point queries
now distinguish whether the exact open PR still has a null baseRef and
whether the qualified named target is visible, while rejecting changed
repository/PR/head/base metadata and changed confirmation. The shared API
request, byte and time budgets apply. This remains diagnostic only: an
unavailable named target does not prove deletion, a same-name ref does not
substitute for a missing native binding, and even a complete corroborated
point read does not admit the original incomplete inventory. No data values,
repository/PR identifiers, branch names or hashes are emitted by the recheck.
All existing refusal and publication gates remain unchanged.

## Separate enumeration from repair-snapshot coverage

The eleven diagnostic/recheck tests passed at 024de5248752fc4dade009bc147bf7adc9ed51d4
(policy 47607339070: 1730 tests, 1691 passed, 39 existing skips). The live
readback artifact 15969518917 (5050 bytes, SHA-256
969028a9bb8c96cf780746367c5ae48fa8d6fb0c015642171be23cd64ad95786) corroborates
native_ref_null_named_target_unavailable on the exact observed open PR,
not definitive deletion. Queue integrity was independent and passed.

An explicitly null native base ref, stable exact point reads and absent
named target are now the sole exceptional census disposition. Require
valid remaining metadata, complete labels, exact head readback and a valid
historic base SHA; never synthesize a current base, operation identity or
repair snapshot. A separate held record retains only scoped repository
identity, PR number, fixed reason and corroboration code. Public owner
reports contain only public owned repository identifiers; diagnostics remain
source-free. The duplicate and PR budgets count both observations and held
records. A later unknown/malformed row still refuses the entire inventory.
Strict discover callers retain their original refusal. No base restoration,
retargeting, closing, preparation, model call or queue mutation follows.

The existing CLI can finish the scoped census (public active-repository PRs,
archived repositories still excluded from that PR census) and distinguish
enumeration_complete from coverage_complete. Record total enumerated PRs,
complete repair snapshots and explicit unavailable targets separately.
Any unavailable target still returns exit 2, coverage_complete=false,
repair_snapshot_coverage_incomplete before reconciliation, pruning or
publication. This is read-only diagnostic progress, not a relaxed existing
repair gate or proof of independent authentication. Preserve every previous
queue item even if uncharged. A failure elsewhere cannot report a partial
inventory as complete.

Test-only head 28db9edbd37dd849b1f515efc8306090c341088d first stopped at
a generated continuation syntax error (47607883477). Corrected test-only
head f343357003da3789a62846d6ffbf7d9dbb6484fc reproduced sixteen expected
behavioral/subtest errors in policy 47607992752 (1745 tests, 39 existing
skips). Receive the disjoint F06 changes through main
0fc2e08667bc69a803da5edcc0121b39ea1cc462 and qualify current exact bytes.
No change to workflow permissions, trust, remote transaction or existing
coverage-required exit code. #333 remains held pending its own receiving
qualification and the operational coverage gate.

## Live census evidence and scoped advisory isolation

Exact head f53b08ff847dbe3f066ae84995bb5876a3f6d88b passed policy run
47608248838 (1754 tests, 1715 passed, 39 existing skips; all eight census
tests). Independent review completed without findings. Live discovery run
47608248808 artifact 15970815581 was downloaded and independently rehashed:
5150 bytes, SHA-256
8b7f4a5b37ba17246275891dd1bbc65c1503de2f7b191a4f599fcab400dfbfc4.
Complete scoped public enumeration: 204 repositories, 1397 open PRs,
1396 complete repair snapshots, one unavailable target, 63 API requests,
no queue commit. The only unavailable target is edithatogo/CallTrack #213,
whose parent #210 is merged and whose former base branch returned 404 on
an independent connector read. Its owner lane was notified on #213
(issuecomment-7451687066); no retarget, branch restoration, closure or
change to CallTrack qualification was attempted.

The explicit --isolate-complete-targets option is **plan only**, requires
public-owner mode and --prepare-limit 0, and cannot combine with persistence.
It begins only after complete scoped enumeration, with a full initial
identity and normalized metadata check. Conservatively exclude the entire
repository containing an unavailable target. Reuse existing priority order,
eligibility and global four-slot bound: attempt a fresh strict complete
repository enumeration for at most four other eligible repositories and
propose at most one candidate each only if the exact repository identity,
visibility, default-ref declaration and entire normalized PR inventory
match. Changed/inaccessible/malformed observations hold that repository;
global rate/credential/transport-budget refusals stop subsequent reads.
No raw provider errors or newly private metadata enter the plan. An
unavailable reference never enters the operation-key function.

This is repeated same-provider observation, not independent authentication,
atomic snapshot isolation, durable attempt accounting, reservation or
verified repair. The mode never invokes reconciliation, preparation, a
model, QueueStore load/save or any mutation. It leaves the existing full
coverage gate, exit status and queue preservation intact. No workflow uses
the new opt-in flag. Only a separate future qualification of existing
scoped deterministic preparation and durable arbitration may consume the
advisory plan; no production activation here.

Test-only head 4869c7f2e1e6bd828f947cc4fe16e98449eecdeb reproduced 15
expected errors on missing CLI option (policy 47609549268, 1776 tests,
39 existing skips). The current main advanced with disjoint F06 changes;
retain the existing branch base for this correction and require fresh
current-base qualification before integration. #333 and #24 gates remain.
