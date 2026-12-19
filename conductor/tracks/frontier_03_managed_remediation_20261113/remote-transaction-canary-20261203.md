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


## Receiving failure and bounded readback correction — 4 December 2026

Refs #24 and #192. [Receiving run 47332082864](https://github.com/edithatogo/repository-standards/actions/runs/47332082864), source fa5fe5ca69d4746cdd3d2d6577b07d4d7881f33b, passed boundaries and read-token denial; write canary failed. Downloaded artifact 15838244825 independently matches SHA-256 203082b89bb4bd45560837629ae0ade49dc6fc03d6bb7130a206def18c190e16. The first acknowledged creation had indeterminate ref readback and incomplete cleanup. Later independent native GETs returned the exact requested base 69b77202a56fb0a7e9315cac1609be0fe521bb0e and head bd1dabac300b4b2cbc0578a5f33da7bf63a92403 in that run's synthetic namespace. Delayed/inconsistent read visibility is consistent with these observations, not independently established as the unique cause.

The existing mutation boundary now permits at most three additional read-only observations (1, 2, 4 second delay) when an acknowledged or partially observed mutation may be converging from before to target. A foreign value, definitive refusal or no-op terminates immediately; an unchanged ordinary unacknowledged refusal still does not qualify as a successful mutation or stale-precondition proof. Acknowledged but unchanged positive updates after the bounded window remain indeterminate. An unsettled mutation prevents cleanup, including readback failure; do not infer ownership from a known commit or repeat a mutation. Record the observation count. The original run's refs remain untouched; recovery of prior abandoned namespaces requires separately verified receipt ownership and CAS cleanup.

Local isolated helper tests: missing helper RED, three focused methods green (Python 3.13.5); exact helper Git blob fbaf02a952e60017e716d82e5e1c91f4bd6375c5. Added two native-Git-backed integration regressions for delayed initial visibility and persistent invisibility/cleanup refusal; actual repository dependency closure is unavailable locally due DNS. Hosted focused and complete gates are pending. A successful source test cannot qualify actual provider transaction behavior or consumer App writes; require new receiving canary evidence. No production writer or model activation.

### Review correction — 4 December

Codex reproduced an erroneous rejection after a partial target projection reverted to stale before-state reads. Retain any observed change throughout the bounded observation window; only convergence to the complete target admits application. Partial then stale cannot establish rejection, and the unsettled cleanup hold remains. Two red subcases reproduced locally; all four isolated helper methods passed after correction (Python 3.13.5; tested helper blob 3c32709c8f388f88e2e48e72a532d37507315d50). Prior six green workflow conclusions apply to the previous head; current-head qualification remains required. No mutation replay or old-ref cleanup.

## Receiving-main observation and provider diagnostic — 4 December 2026

[#287](https://github.com/edithatogo/repository-standards/pull/287) received at `527ddef3b3a144d4ea87b4ef8cff6995351f1d15` with all six reviewed PR workflows green. Receiving [47344563244](https://github.com/edithatogo/repository-standards/actions/runs/47344563244) passed boundaries and read-token denial but the actual write canary stopped at `repeat_apply_rejected`. Independently downloaded artifact 15847014404 matches SHA-256 7e7b734558426a1cf22c2249d918c11dee99b1aa42e494ba6f8418f2ea46a3b8. Its initial creation and atomic candidate application both passed; stale repeat left refs unchanged, with unrecognized GraphQL refusal status 200, and owned cleanup passed. The stale-precondition proof is not qualified; later stale-base/compensation probes were not reached. Preserve all authority holds.

Capture a bounded diagnostic for unrecognized stale GraphQL errors in the existing synthetic receipt: fixed envelope shape, fixed error-type vocabulary, exact path equality and fixed message vocabulary plus synthetic identifier roles. Do not preserve raw message, unknown words, arbitrary properties or response bodies. Cap errors at two and message token count at 64. This diagnostic never changes the existing exact acceptance predicate, mutation count or cleanup boundary. Local missing-helper RED and four isolated helper tests passed (Python 3.13.5; exact helper blob e986f9b4b9d4580c82b55dd9ead237bd040918f7). Two repository regression methods added; actual native/hosted checks and receiving diagnostic are pending. No inference or production writer activation.

### Diagnostic review correction

The count is capped at two with an explicit `error_count_exceeds_limit` flag, distinguishing a two-error response from overflow without inspecting extra entries. The two changed assertions reproduced failure/error before correction; all four isolated helper tests passed again (Python 3.13.5; exact helper blob f2b46758fe3df9856b510f0d80624bf4f8b47096). Acceptance remains unchanged; fresh hosted checks required.

## Receiving trigger scope and unresolved provider refusal — 6 December 2026

Refs #24/#192/#351/#355. Verified receiving main 2a7088dc from #351:
[run 47637915853](https://github.com/edithatogo/repository-standards/actions/runs/47637915853)
read-only denial and native boundary tests passed. Downloaded write
artifact 15981874145 SHA-256
75badd8e941d736e5a64bf4b7fcb268a00db685f04acded17f5bba410fd7dfc4
matches published archive. Namespace creation and candidate application
passed, repeat-apply was rejected but unrecognised (HTTP 200, data shape
other, one unclassified error, not the updateRefs path); cleanup
verified. This does not qualify expected-OID rejection or subsequent
compensation/stale-base probes. The earlier failure remains unresolved.
No acceptance-predicate relaxation or raw provider response publication.

The old receiving trigger used all merge_conflict_*.py and test files,
so unrelated lockfile canaries could repeatedly run the held remote write
qualification. Restrict main-push paths to the exact existing
source-binding closure (23 paths), adding the controller fixture
imported by the provider tests and the new scope regression to that
receipt closure. Broad PR read-only regression testing, manual dispatch,
all repository/main/event guards, token scopes, immutable source binding,
single-attempt mutations and owned cleanup are preserved. No new write
path, no additional workflow or changes to remote mutation/classification
logic. The scope change itself is a relevant source change and may
trigger the existing synthetic canary on receiving main. Its result
remains a separate observed qualification, not production authorization.

Local static RED reproduced the broad trigger mismatch; GREEN two methods
with the exact workflow file and extracted SOURCE_PATHS declarations,
Python 3.13.5/PyYAML 6.0.3. Tested workflow and test Git blobs
573172cc3c1f0d99d59f9869477b4791bf2cff12 and
5f64f1d83d28c3310abf8abf57cd8722e3b08a3d. Actual repository import closure,
full policy, independent review and receiving qualification required.
No production writer, paid inference, or permission changes.


## Serial receiving result — 6 December

[#358](https://github.com/edithatogo/repository-standards/pull/358) received
`c77bd36fdfe8140f9c2ad080b872b368284c2d5c`. Exact-head policy job
[146073769487](https://github.com/edithatogo/repository-standards/actions/runs/47646891791/job/146073769487)
selected 1,986 tests (1,947 passed, 39 existing skips); both new scope
tests passed. Independent review passed; all four owned blobs matched
receiving main. [Native run 47647324030](https://github.com/edithatogo/repository-standards/actions/runs/47647324030)
passed transaction boundaries and read-token denial, but owned synthetic
refs failed at repeat_apply_rejected. Independently verified write
artifact 15986935959 (2,512 bytes, sole receipt.json, ZIP CRC passed),
SHA-256 `22f2accc6da6badfa2ea57a9f279904dfc0f1a3d933fc88b62202fc3b7215e4b`:
fresh namespace and atomic application passed, 75 API requests,
owned cleanup and source binding after true. No expected-OID proof;
later stale-base and compensation controls not reached. See
[#24](https://github.com/edithatogo/repository-standards/issues/24#issuecomment-7457123855).
Do not replay or loosen the classifier.

[#355](https://github.com/edithatogo/repository-standards/pull/355) then
received at `e6b2826a102e85d261967fe75f661f087eacfa6f`. All six observed
receiving push workflows passed; the unrelated uv change did not trigger
the remote transaction workflow. This is direct observed trigger-scope
evidence, not a successful remote write or general execution receipt.

## Refusal evidence correction — 12 December 2026

The existing #24 follow-up has one integrator/writer, the ordinary ChatGPT
#192 integrator, following Dylan's instruction to proceed with that unblock.
Expected base is `70ec952560dd7fec5dcf94e1ef9575256f281698`; the single review
branch is `ci/f03-transaction-diagnostics-20261212`. The reservation covers
only this note, the remote transaction module and its existing tests. Current
inspection found no open PR or transaction-path overlap across 50 development
branches. Newly observed ownership or ref drift stops publication; this
coordination record does not qualify the runtime writer lease. Shared F03
`plan.md` remains with its existing owners. The mutable current qualification
and exact candidate/native receipts remain in [#24](https://github.com/edithatogo/repository-standards/issues/24),
linked by the existing [#192 readiness record](https://github.com/edithatogo/repository-standards/issues/192).

[Native run 48977038145](https://github.com/edithatogo/repository-standards/actions/runs/48977038145),
attempt 1, push source/checkout `70ec952560dd7fec5dcf94e1ef9575256f281698`,
passed boundaries and read-token denial. Synthetic
[job 150640992011](https://github.com/edithatogo/repository-standards/actions/runs/48977038145/job/150640992011)
failed `repeat_apply_rejected` after successful namespace creation and atomic
candidate application. Write artifact 16617443226 is 2,510 bytes, independently
verified archive SHA-256
`f182b8e5dec8b855bdc1b891827c995ebadb69a181106c02a3b574c14c8e0a48`;
sole JSON SHA-256
`557cb78a6a9668d539e3151a4484b250c38f6e6252957647fe69ee9c2795b742`.
ZIP CRC, repository/run/attempt and all 23 source digests match. Cleanup and
source binding after execution passed; 75 API requests. Later stale-base and
compensation assertions were not reached. The unknown refusal retained no
recognized synthetic ref/OID tokens; its original message is unavailable.

The historical receipt's `refusal_status=200` was assigned by the GraphQL
adapter, not retained from an HTTP response. Its GraphQL FORBIDDEN path also
assigns 403. The remote receipt now preserves that legacy semantic field for
the existing denial predicate while adding `refusal_status_origin` and
`observed_http_status`. Only the existing transport's validated HTTP-error
constructors establish an observed status; GraphQL-assigned or unknown status
origins leave it null. Malformed status attributes are suppressed. Older
receipts without provenance fields cannot establish an observed HTTP status.

The existing diagnostic now also emits fixed `field_shapes` and at most two
`error_field_shapes`, distinguishing a non-object parent, missing/null value,
wrong type, expected type and oversized string. No raw messages, arbitrary
property names or provider values are emitted. The existing two-error,
1,024-character and 64-token limits remain. Shapes diagnose observation
failure only; they never authorize a stale update or change its acceptance.

Three new offline regression methods initially failed with 19 missing-evidence
subcase errors. The corrected focused transaction/provider/workflow-scope run
passed 81 tests on Python 3.15.2. It includes actual fake-opener HTTP-error
construction, semantic GraphQL refusals, malformed statuses, redaction and
the existing native bare-Git stale/refusal/cleanup controls. Full native policy
and independent current-head review are required before protected receiving.
Keep `expected_oid_rejection`, read-token denial, mutation count, readback and
cleanup unchanged. The shared transport, controller, continuation collector
and qualification workflow are byte-identical, preserving the accepted
continuation policy identity. No retry, additional dispatch, permission or
production activation is introduced. This diagnostic correction does not
qualify the provider's stale-precondition behavior or complete #24.

## Response-bound HTTP status — 16 December 2026

The continuation began from main
`d4a88d80f40ceb3c9221afc9eb3dbe0e6cf6f430` with no open overlapping PR.
Before publication, [PR #539](https://github.com/edithatogo/repository-standards/pull/539)
introduced the same transport evidence capability with additional bounded
request-ID and response-read/decode handling. Its integrator retains the shared
transport, qualifier and their tests. The duplicate unpublished implementation
was set aside. This follow-through owns only `scripts/local_reconcile.py`, its
direct test, this note and the separate code-scanning ledger. The shared F03
plan and the concurrent security-community record remain with their owners.

The preceding [native qualification](https://github.com/edithatogo/repository-standards/actions/runs/49778799971)
at `2e326c7de60f722a9e54fc0c8c009f0968097355` has the same 23 bound source
bytes as the initial preparation base. Boundary tests and read-token denial passed.
Initial atomic application and owned cleanup passed, but the repeated operation's
generic envelope lacked data, error type and error path. Expected-OID rejection
and subsequent compensation remain unqualified. This source comparison is not a
new execution or permission to retry an unchanged canary.

PR #539 captures actual HTTP status and one strictly bounded native request ID
from the same response object. Missing or malformed metadata remains unknown;
raw messages, arbitrary headers and credentials are not retained. It also replaces
the fabricated `MutationResponseError.status=200` with observed status or null,
while keeping the separate semantic FORBIDDEN 403 for denial qualification. The
response evidence does not add an expected-OID rejection predicate. Its actual
native receiving result belongs in the existing #24 readiness record.

Independent review found an inherited read-only API compatibility edge. The
shared mutation method now passes `include_trace=True`, which the narrower
`ReadOnlyAPI.request()` intentionally does not accept. Against PR #539 head
`12c8ab3ff72725b373ae6cafb8910f822f184414`, the added behavioral regression
reproduced a TypeError before the controlled writer refusal. The read-only
subclass now explicitly rejects its mutation entry point with the existing
`local_writer_refused` diagnostic before transport. The same regression confirms
that approved GET and read-only GraphQL calls still work. No accepted read
option, caller permission or transport request is added.

The earlier unpublished candidate passed 124 focused tests; that result belongs
to its superseded bytes. Its first full-policy attempt was interrupted for the
compatibility correction and its restarted suite exited 137 before completion.
Neither is a complete policy pass. Preserve those logs separately and require
fresh focused, preflight, independent and hosted acceptance for the reconciled
source. The integrating PR records the final counts and exact source identity.

HTTP status alone does not identify why a provider refused a transaction.
`expected_oid_rejection`, denial admission, mutation targets and counts, retry
budgets, readback and cleanup are unchanged. A generic response with HTTP 200
must remain held. Remote transaction, App/consumer admission and production
repair/receive acceptance remain false until their own native evidence passes.
Do not relabel historical source identities, reset spent history or treat old
receipts as qualification for different bytes. No workflow, additional dispatch,
permission, scheduler or runtime activation is introduced by this follow-through.

## Hold both remote probes — 19 December 2026

[Run 50450265666, attempt 1](https://github.com/edithatogo/repository-standards/actions/runs/50450265666/job/155666950607)
reported a stale-base lock failure **and** accepted the companion head advance.
The push activity and later unchanged observations do not prove atomic refusal.
[The denial and writer receipts](https://github.com/edithatogo/repository-standards/issues/24#issuecomment-7863979287)
are historical, not a basis to retry. Provider reconciliation, fresh authority
and an independently verified result remain outstanding.

Keep boundary tests automatic. Neither a source change nor a rerun should
repeat a remote command. [The dispatch gate](../../../docs/merge-conflict-automation.md#central-synthetic-transaction)
binds a single workflow number and exact main source; check both jobs on
receiving push for **skips**, not qualification. Preserve this stop when
rolling back other changes. No permission, variable or credential is issued here.
