# Remote synthetic transaction qualification

This F03 increment begins at receiving main
`57e4a2ef8ed8b0739ab9070d64bc7a41a400a6f8`. It qualifies the native GitHub
transaction prerequisite before any consumer publisher is admitted. It adds no
second controller, consumer enrollment, model execution or managed apply mode.

Owned paths are the new remote transaction module, its native-Git-backed
protocol tests, its dedicated qualification workflow and this record. The
existing GitHub transport receives an explicit read-query versus mutation
retry distinction and a bounded mutation-error envelope for exact classification.
The consumer-profile increment owns separate new paths.

The proposed canary uses only invented objects and two uniquely named branches
under `automation/conflict-canary/` in this central repository. It cannot select
a consumer, PR branch or default-branch write target. It must verify source,
repository, run and attempt identities, atomic stale head/base refusal, repeat
refusal, forward compensation, controlled response-loss readback, and ownership
checked cleanup. All mutations are single-attempt; ambiguous responses are
reconciled against observed refs. Public synthetic Git objects can remain
unreferenced after temporary branch cleanup.

The [native GitHub GraphQL contract](https://docs.github.com/en/graphql/reference/git#updaterefs)
provides atomic `beforeOid`/`afterOid` updates. Every update uses `force: false`.
A no-op update of the owned fixture base ref guards the same transaction that
updates its feature ref. This is stronger than a separate read followed by an
unconditional REST ref patch. Actual GitHub behavior remains to be observed.

An unchanged readback alone never proves that GitHub evaluated an expected-OID
guard. The negative probes additionally require a structured `UNPROCESSABLE`
error at `updateRefs` with an exact mismatch diagnostic naming the owned ref,
the observed current OID and the requested before OID. This is a narrowly
supported diagnostic format, not a claim that live GitHub emits that envelope.
The official contract does not document a stable mismatch-error format. Generic
GraphQL errors, permission failures, malformed responses and transport failures
leave the prerequisite unqualified. The same rule applies to repeat application
and stale compensation. Positive transitions can be reconciled by immutable
commit identity and exact ref readback after a lost response without retrying.

The hosted read-token denial and write-token canaries run only from reviewed
central main. PR qualification remains read-only. The workflow token can prove
only this repository's synthetic transaction behavior; it does not qualify the
cross-repository GitHub App, general consumer suite, authenticated consumer
evidence, real PR writer, protected-branch handling or model admission. These
authority flags remain false. Existing F01/F03/F04 gates retain their meaning.

## Validation status

The native Git-backed tests were introduced before the implementation. An
independent review reproduced a false-positive in the first stale-negative
classifier: all three stale probes could pass after an undelivered gateway
failure. The regression failed all nine probe/failure combinations before the
correction. It now covers gateway, permission and malformed-response failures,
and exact diagnostic binding rejects wrong refs, actual/expected OIDs, paths,
error types, mixed errors and generic messages. The native fake derives its
supported diagnostic from actual `git update-ref --stdin` CAS refusal; this does
not simulate or claim a live GitHub observation.

The initial corrected provider and transaction run passed 66 tests. Hosted
review then found an applied-mutation/invalid-JSON path that skipped ref readback
and retained the canary's own refs. The additional regression fails before the
fix and passes after it: all mutation-response controller errors now reconcile
against owned refs without retrying. Five response-loss positions, including
initial creation and cleanup, are exercised. Receipts preserve both the primary
failure and a separate cleanup failure. Git object SHA-1 explicitly uses
`usedforsecurity=False` to match the existing provider's FIPS-compatible use.
The corrected focused run passes 68 tests. Full policy
qualification, independent final review and actual published/receiving evidence
are recorded in the pull request. The source-bound hosted canary must qualify
the real provider separately. No live result is asserted in advance.
