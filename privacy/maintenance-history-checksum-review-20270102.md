# Retained maintenance receipt: exact checksum review

## Observed failure and source role

[PR #955](https://github.com/edithatogo/repository-standards/pull/955) retains its
failed [privacy run](https://github.com/edithatogo/repository-standards/actions/runs/53275283578/job/164985201797).
The active producer was `7d5d0d663e6daaa0c18745991eafc2fc5a97f9d8`, using
Gitleaks 8.30.1. Its actual `c51867feab3673ab2a06bc753615661790ae3f77` to
`b058f7c0c555efa6cb9add89a0cdb8eeabfd377d` replay reported two detections,
zero reviewed nonsecrets and two blockers. That failure remains unchanged.

Both observations occur at line 37 of
`conductor/tracks/mini_swe_agent_consolidation_20261231/rollout-followthrough-evidence-20270102.json`.
The exact introducing commit is
`f2568e8ce55eb9b01260d7a8183e09235b2efc74`; the second is the observed test
merge `b058f7c0c555efa6cb9add89a0cdb8eeabfd377d`, whose parents are the
range base and PR head `29a258d70b7702e3e76416eb96b88c54019bf309`.

Independent native-match classification established that the value is the
SHA-256 content checksum of `.github/workflows/agent-secret-leak-detector.yml`.
The complete, regular workflow blob
[`32c5afbb38ee2e8e7154d1b565948c0b732f9808`](https://api.github.com/repos/edithatogo/repository-standards/git/blobs/32c5afbb38ee2e8e7154d1b565948c0b732f9808)
contains 13,289 bytes. Hashing those bytes reproduces the JSON value in both
immutable receipts. The field records source integrity and has no authentication
role. The original receipt blob is `91524b203a2ab42ed937ecd95b005a81bcae8c3c`,
with SHA-256 `90eafd70edef58ca088035e8a61a4fd29c0f0d680f4e68736cf7952c81e83d89`.
The matched-value digest used by the registry is
`22e1cfa1e62859145cc0cf5ea64140e749b21f928a77350fad6a5d2d3303f3d9`;
it hashes the checksum text, not the workflow bytes. Raw scanner reports are
private temporary inputs and are not published.

## Exact producer scope

The candidate starts from received main
`050156e2415e699220c54de628c1808843ba86c7`. It appends only the two observed
commit/path/rule/line/value-digest identities to `reviewed-findings.json`.
All 1,033 preceding records retain their serialized prefix and order. The
1,035-entry registry occupies 770,572 bytes, leaving 15,860 bytes under the
already-received 768-KiB cap. All 570 merge-copy records remain unchanged.
There is no scanner, detector, copy predicate, capacity, active consumer pin,
model budget or permission change.

The existing native privacy canary gains one bounded fetch/verify/retain group.
It uses the existing installed scanner and read-only job, fetches the immutable
range inputs without a shallow limit, requires all seven focused tests and nine
native observations without skips, and retains a safe source-bound summary.
The earlier steps, permissions, timeouts and acceptance conditions are unchanged.

## Local verification

The test-first run retained four failures among seven tests before the registry
append and canary wiring. On the candidate, all seven tests pass with zero skips.
The source test recomputes the checksum from complete immutable workflow bytes.
The nine native observations use Gitleaks 8.30.1 with binary SHA-256
`88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509`.

| Native control | Detected | Reviewed | Blocking |
| --- | ---: | ---: | ---: |
| Actual original range, both new entries withheld | 2 | 0 | 2 |
| Actual original range, candidate entries | 2 | 2 | 0 |
| Each of five identity coordinates changed in both entries | 2 each | 0 each | 2 each |
| Exact original receipt staged in a disposable repository | 1 | 0 | 1 |
| Original range plus an invented, unreviewed neighboring assignment | 3 | 2 | 1 |

These candidate-local results use the already-received current scanner wrapper.
They do not replace the original failed run from the older active producer.

## Receiving and recurrence boundaries

Normal independent candidate review, required hosted checks and protected producer
receiving remain required. A later consumer pin adoption is separate. Relative
to the active `7d5d0d` producer, received main already includes the
[synthetic PR-merge control transition](synthetic-pr-merge-control-review-20270102.json)
and earlier exact reviews. Future pin review must account for that transition;
it is not an unchanged active wrapper with only these two added entries.

The original PR955 branch and failed observations remain retained. A clean
successor's introduced-range result does not close scheduled recurrence:
full-history scanning uses all locally reachable refs in a complete clone.
The retained branch includes the introducing commit; inclusion of the historical
test merge depends on the runner's fetched refs. No repository-wide full-history
audit is claimed here. Its actual ref inventory, complete-clone scan and any
additional findings remain separate evidence after producer receiving and pin
adoption. There is no history deletion, force-push, global privacy readiness,
maintenance-publisher activation or scientific qualification in this change.
