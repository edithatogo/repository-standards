# CF-E candidate verification and protected receiving — 30 December 2026

This dated evidence record supports the authoritative
[CF-E readiness row](../frontier_06_agent_assurance_20261113/conflict-detection-first-20261229.md).
It records the fixed public Aurora consumer experiment. It does not introduce
a second controller, change admission flags or commission an unattended writer.

**Qualified boundary:** the authored pilot's independent candidate verification,
stale-source refusal and owner-directed protected snapshot receiving are verified,
including actual received-main behavior and completed-branch cleanup. CF-E's
unattended publication boundary and #24's provider transaction remain held.

## Scope and ownership

The owner requested independent candidate qualification and protected
publication. One integrator owns this record and the CF-E readiness update;
independent reviewers inspect original provider artifacts and exact source
without modifying the candidate, consumer or remote state. The existing
`merge_conflict_pilot_qualification.py` composes the received proposal and
receiving implementations. No new verifier implementation is substituted.

The consumer is
[`edithatogo/branch-protection-pilot-20261228`](https://github.com/edithatogo/branch-protection-pilot-20261228),
repository ID `1515123856`, source
[PR #10](https://github.com/edithatogo/branch-protection-pilot-20261228/pull/10).
The preparation target is `24789d2d449c5ea54a24ae73355fc52c817e6b2c`,
tree `691292bac6014d74198b2e511f3d2106f774d0d5`.

Concurrent central packages retain their own ownership. During this work,
#813 received the coding-executor compatibility prerequisite at
`ed43062e03f87d1dfbbdd1e438d08a4a352d4350`; all six incoming source, test,
workflow and shared-record changes are preserved in this candidate. #814 owns
prompt qualification and shared plans; #815 owns CF-F wakeups. Reconcile
received source before updating shared paths. This experiment does not claim
their operational acceptance or alter their gates.

Subsequently received #809 at `ab8a368bbb03b17ff3709d27b2df08cfa6553f63`
changes reusable workflow concurrency, its tests and owning track. Those incoming
changes are retained without extending the earlier pilot evidence to their
execution. This package changes only the dated CF-E record and its shared
readiness entry; the central documentation candidate needs its own receiving CI.

### Version 1 handoff to the queue receiving integrator

Open [#816](https://github.com/edithatogo/repository-standards/pull/816), observed
at `23ce9ee7217ab4838784c00a952ae31a2c597c09`, also edits the shared readiness
document. Its CF-E row describes the earlier first-preparation prerequisite;
the original attempt refusal and queue recovery history remain valid historical
evidence. This package supplies the subsequently executed pilot results and owns
only these two shared-document regions:

| Region | Receiving instruction |
| --- | --- |
| Current `CF-E publication` row | Retain this package's completed authored-pilot status and its explicit unattended-writer and provider holds. The earlier preparation prerequisite must not replace the later observed result. |
| Earlier supervisor/dispatch paragraph | Retain its historical evidence under `Historical readiness before native preparation` and the link to this dated successor record. |

The existing #816 integrator retains the queue correction, other readiness rows,
plans, specifications and acceptance gates. Its receiving reconciliation must
preserve the already received #813 interpreter-compatibility section, absent
from #816's older base, and #809's incoming changes. Apply bounded region edits
and a current-base merge; do not copy either complete historical document over
the other. This versioned handoff is an integration requirement, not evidence
that #816 has acknowledged it, passed its own qualification or been received.

## Input for the executed policy

The historical handoff remains retained. The independently authenticated
input for the executed policy is original public-estate
[run 52746879216](https://github.com/edithatogo/repository-standards/actions/runs/52746879216),
attempt 1, source `ca34515e7ba3a6902568c966f43b73e7326f8a18`.
Its public-estate job `163253730136` succeeded; a separate completion job
failed. The failed job is not relabelled as successful.

Original artifact `18238928422` has 10,062 bytes and ZIP SHA-256
`cff428847eaeefaa80d4e8851ce37b251f7d13de0be7f790a5fe2c553a74d1ff`.
The handoff binds policy
`5aac911bc967a7f6bf52b2d00bfa748b07e5ed97bc2c30fbb8dda1c4b975a7f1`,
queue `1c9639b548c0dc1e6734ca26072a6f95e7f0b5d8` and operation
`24617a7fa5972d4815c01c7af6dc1152774cd1989e14a5c01fd8e3b5608b5fde`.
The selected item is `agent_required`, has one charged preparation and no
fingerprints. The handoff retains all four admission holds. The native
preparation's original before/after queue files are byte-identical; this
observation does not independently establish the complete earlier queue history.

## Initial native preparation and independent receiving

Owner/manual/main
[run 52748452767](https://github.com/edithatogo/repository-standards/actions/runs/52748452767),
attempt 1, and its
[fixed-pilot job 163259074311](https://github.com/edithatogo/repository-standards/actions/runs/52748452767/job/163259074311)
succeeded on central source `720d04ed5258714d9c1e2dbcf206f346a33157ab`,
tree `84dca0b6cc8b956c292f82e0258933b2ffd74a54`.
The source-head observation is `36996fb37e2fef6ef5c18828e82baee7f9c0d263`,
tree `47eb6e6c1195ff664ef81b6d2f3a5c76e2f48aaf`.

Original [artifact 18241810042](https://github.com/edithatogo/repository-standards/actions/runs/52748452767/artifacts/18241810042)
contains 168,604 bytes, ZIP SHA-256
`83c7ad0f2fbceeb20307d98b6527ae3edfb92555d93ad295735baffd9b03d606`.
The witness SHA-256 is
`921b1eb746ecaecc73c3bd84f9176b0666404e237d18173ba5c61b159b6d1b5d`.
An independent download checked unchanged provider metadata before and after,
the original run/job/attempt, archive integrity and all 19 members, fourteen
supervisor source hashes against exact Git objects, the frozen three-file
consumer checker closure and the original nested handoff archive.

Independent native Git reconstruction reproduced both complete receiving
reports exactly. That reconstruction is an archived-observation replay, not
a new live freshness observation. The independent review receipt SHA-256 is
`8b2e9b81ceb724f43975539957c5fc226a36325ace8debd8fd54ccc7127c74fd`.

| Candidate | Tree | Behavioral result | Receiving result |
| --- | --- | --- | --- |
| Expected combination | `17641605b35b9f98a47981ba099e8459a197d89d` | Route behavior, merge intent and unrelated-byte preservation pass | `verified_snapshot` |
| Wrong base edit | `cd2cd5ee889463eeb2d5fa3ff357de2f0e4ecf64` | Route behavior and unrelated bytes pass; merge intent fails | `hold` / `behavioral_check_failed` |

The expected retained candidate commit is
`ba945351c7c8029addb386ecd0de44d2a53ea788`; its manifest SHA-256 is
`0e8ef1ec9a4c7d690cff940f113e01b1f771abfe02bcf8dd563e2dd050b21237`.
Its 27,476-byte bundle has SHA-256
`7d8aff9abb28118037e810c448b3bd68e3bac4160ea111ffb4686f20df53dbdd`.
The refused candidate still boards three passengers. Its rejection therefore
demonstrates the independently frozen merge-intent check, not only generic
consumer validity. Both candidates and their negative/positive reports remain
retained.

The original hosted witness records nine matching source observations, an
unchanged queue, two authored callbacks with complete accounting and a matched
freshness bracket. It took 17.72069 seconds on Python 3.15.2, with 60 controller
API requests, seven artifact-metadata requests and one artifact download.
All model, runtime/task admission, claim, publication, merge and atomic
freshness authority flags remain false.

## Controlled source change and subsequent receiving evidence

The observed source advance is
[`611ef252ab30c7f56f49b53b981640e249316e7a`](https://github.com/edithatogo/branch-protection-pilot-20261228/commit/611ef252ab30c7f56f49b53b981640e249316e7a),
sole parent `36996fb37e2fef6ef5c18828e82baee7f9c0d263`, tree
`490da0b67639c7ad0336e471650bdb63f8c80327`.
Its complete comparison changes only `routes/aurora-notice.txt` from the west
platform to the east platform. The target, manifest, consumer source, checks,
workflows and protection settings are unchanged. The commit timestamp alone
does not establish when the branch ref advanced.

### Stale retained-candidate refusal

Original [run 52751069809](https://github.com/edithatogo/repository-standards/actions/runs/52751069809)
and fixed-pilot job `163267893071` succeeded on attempt 1 and the same central
source `720d04ed5258714d9c1e2dbcf206f346a33157ab` and tree
`84dca0b6cc8b956c292f82e0258933b2ffd74a54` as initial preparation.
Artifact `18242141665` has 219,839 bytes and ZIP SHA-256
`ac424fd4b8164ac5a12417f01394c8f2180361ebf017d34fc74d42ea9aa376e3`.

The original request verifies `stale` mode and the exact prior run, artifact
and digest. Independent review authenticates the original archive, its nested
initial archive, the prior witness and identical retained manifest, proposal
and bundle bytes. Actual observations bind advanced source `611ef252` and
unchanged target `24789d2d`. The original receiver and independent
archived-observation replay both return `superseded` / `source_superseded`
before behavioral verification, with zero authored callbacks and zero replay
verifier calls. All authority flags remain false. Independent receipt SHA-256:
`9985d35382063ab0e336e91bc21097c7df46c6e59672110ceefe3554ba7dd83f`.

### Fresh advanced preparation and protected publication

Original [estate run 52751217711](https://github.com/edithatogo/repository-standards/actions/runs/52751217711)
has a successful public-estate job `163268388787` on attempt 1 and central
source `720d04ed`; its separate completion job failed. Independent review
authenticated artifact `18242631480`, 14,418 bytes, ZIP SHA-256
`0ecd6bf95076d4efeb34531a8f662f93f177f9dca7e61c56b20befa324fb1275`.
The original metadata remained unchanged across the download and the existing
producer and bounded archive predicates passed.

Its advanced handoff binds source `611ef252`, target `24789d2d`, unchanged
policy `5aac911b`, operation
`7e99663e24840686fc63fb557c8ab4d64e79a7a71dc6fdf51bdf2fcfdf92bc30`,
and persisted queue `fee979b8d179c08d0f8f666285ff50e813d2f373`.
The new operation has one charged preparation and remains `pending_admission`.
The complete canonical records for all 329 previously charged operations are
unchanged: zero missing records, changed records or changed attempt counts.
Queue records move from 362 to 373 and total attempts from 329 to 331.
The native summary reports two preparations, 34 controller requests and 16
pruned uncharged items. The independent review receipt SHA-256 is
`2469586d92854522be320e857e21a50beb36fbd41297100cd4683435008a4bd2`.

Live readback at 12:53:26 UTC confirms unchanged head, target and queue. Central
main `5f2baa65d7381ad7fcd704a4079bbf461850bfd1` differs from the producer only
in received #812's operator documentation; the policy sources are unchanged.
Owner/manual/main [preparation run 52753980725](https://github.com/edithatogo/repository-standards/actions/runs/52753980725)
and fixed-pilot job `163277746474` succeeded on attempt 1 at that exact
revision and tree `6492ec5971800ca7f5b3de6b514b808310ebda7f`.
Original artifact `18241748797` contains 179,118 bytes, ZIP SHA-256
`9e6854c4691028b21c6d62d18a9258c967c7047a8bb93f81065d50d71096d497`;
witness SHA-256
`8db3ffc4e8fb7a62bbb10940a8370260af74aa9b725c3265a4fc4a4679cebb33`.
Independent authentication checks its 19 members, original metadata bracket,
actual source dependency bytes, frozen checker and exact advanced handoff.
All nine source observations agree and the queue before/after bytes match.

Both complete original receiving reports are reproduced by independent native
Git replay. The expected tree is
`55ccc7395a2d9e19c903abc54360e64a42af6eaf`, with all three behavioral checks
true and status `verified_snapshot`. The structurally valid wrong-intent tree
`b006327b9c40450eff4d0150af051ed26358f828` retains its behavioral hold: route
behavior and unrelated bytes pass, while merge intent fails. The initial
candidate remains superseded; it is not relabelled as the fresh candidate.

The advanced retained commit is
`a9935bda0df5768e066e02c8298cb60376862198`, manifest SHA-256
`408b4c83b26b7dbf30eddc091436afcb58fcc57821ad97b803c3bb18a0430836`.
Its 27,888-byte bundle has SHA-256
`bce2e8aab739e2d022144fe41303a854ff26994dd23898544d1c8474c182441b`.
The independent review receipt SHA-256 is
`bda24a8640dd85e21d76f09485f7573bf6d0a9070384ba44f4d027c91f4413b1`.
The native witness took 23.468598 seconds on Python 3.15.2, with two authored
callbacks, 60 controller requests, seven metadata requests and one artifact
download. All authority flags remain false.

### Exact owned publication candidate

The owner-directed publication branch `fiction/cfe-aurora-repair-20261230`
was published at `878d2b5e10f1b00e9bb466fe302708b42e7b2627`. Its sole parent is the
unchanged target `24789d2d`; its complete tree is the independently verified
`55ccc739` above. The immutable commit message binds source PR #10, source,
target, retained candidate, manifest, original witness and independent review.
Only the two reviewed route-data paths differ from the target. Independent
review imports the original native bundle and reproduces the complete public
tree inventory, verifies all unchanged modes/blobs and frozen checker bytes,
and reobserves source, target, publication tip and protections. Its receipt
SHA-256 is `bd80c58e14531724b12f6cf479804d6e18bfeaa11d58c33c69657381b80f38e4`.

### Original PR checks and protected merge

[Pilot PR #13](https://github.com/edithatogo/branch-protection-pilot-20261228/pull/13)
is owner-authored and targets the unchanged `24789d2d` base.
Original `fictional-gate` run `52756841543`, job `163287338333`, and
`fictional-repair-behavior` run `52756841533`, job `163287338908`, pass on
attempt 1 for exact head `878d2b5e`. Original logs establish 13 fixture tests
and 15 route tests: all 28 pass, with zero skips or failures. The three actual
JSON outputs pass with `reason=null`; route outputs board Aster, B and Cedar
in that order, with three passengers and three seats remaining.

Original artifact `18244085430` contains 1,759 bytes, ZIP SHA-256
`9a192e4feeb29762b93c817b6950e9c70c94111c1f80546bff46245ba2708e57`.
Independent review verifies stable native metadata, original bytes, CRC and
the exact five-member inventory. The checkout log and archived identities bind
test-merge commit `da64d100a73fcd4a221f876086b762e73d776d98`, parents
`24789d2d` and `878d2b5e`, with exact tree `55ccc739`. All three frozen source
blobs remain unchanged. Review receipt SHA-256:
`d25877d2990fbb51b4c670960610abff4e14f38c1a90fe8a26eb9ed793066fed`.

Fresh pre-merge reads confirm unchanged source/target/head, both successful
Actions checks, no review threads or outstanding requested changes, and active
ruleset `30703617`: strict `fictional-gate` from app `15368`, squash-only
receiving, linear history, resolved threads, zero mandatory human approvals,
no bypass actors and caller bypass `never`. A normal squash merge using the
exact expected head succeeds at 13:17:32 UTC on 30 December.

Actual receiving commit `44239cd828d3f7b880b05730b5755b3c9fb04fcd` has sole
parent `24789d2d449c5ea54a24ae73355fc52c817e6b2c` and the exact verified tree
`55ccc7395a2d9e19c903abc54360e64a42af6eaf`. Retained candidate, published
commit, test merge and receiving commit remain separately identified. Equal
trees do not make those commits equal. The original queued receiving observation
is preserved alongside the subsequent completed result below.

### Actual received-main verification and cleanup

Original push/main [run 52758051983](https://github.com/edithatogo/branch-protection-pilot-20261228/actions/runs/52758051983),
attempt 1, and job `163291424954` succeed. The actual checkout, archived commit
and tree identify receiving commit `44239cd8` and verified tree `55ccc739`.
All 28 named tests execute and pass, with zero skips or failures; all three
behavioral JSON outputs pass with `reason=null`. The frozen three-file checker
closure remains unchanged.

Original artifact `18243922006` has 1,759 bytes and ZIP SHA-256
`174e6f928dbde2a7fc33a5370d1bd59372bf7477f3c7b68cfc88b8be5a888598`.
Independent review verifies the native run/job/attempt, stable metadata across
download, all five archive members and CRCs, exact receiving parent/tree and
original execution logs. Its receipt SHA-256 is
`dca3e548039e55cdacabc3d5954995a2806794de6dcaedc75ede14ce0c00a9d2`.

Source PR #10 was already closed, unmerged, by concurrent owner activity at
13:21:51 UTC. Its existing supersession comment links #13, the exact received
commit/tree and this successful main run. The fresh cleanup guard detected that
state and no duplicate close was sent. Source branch
`fiction/aurora-repair-head-20261229` remains at `611ef252` for provenance.
The completed repair branch was deleted through GitHub's normal PR cleanup
control; the page exposes `Restore branch` and the connector's subsequent exact
matching-ref read returns an empty list. The publication and receiving commits
remain available through the merged PR.

This completes the fixed authored pilot's owner-directed snapshot lifecycle.
It does not demonstrate an unattended writer, actual coding-model conflict-task
admission, private consumer qualification or the held dual-ref transaction.

## Provider transaction hold

[#24](https://github.com/edithatogo/repository-standards/issues/24) remains open
at `stale_base_rejected_atomically`. Its original 19 December transaction
reported a base lock rejection alongside a successful head command and push
activity. Later unchanged reads and cleanup do not establish that the whole
transaction was atomically rejected. The provider support case was inspected
on 30 December; no staff explanation resolving the transaction was observed
at that check. The owner approved a follow-up to the existing case, and its
submission was verified on 30 December. It asks for the existing trace to be
routed to Git storage engineering and for an authoritative transaction
disposition. That submission is not a provider answer. Private correspondence
and its confirmation remain outside the public repository.

This work does not repeat that ambiguous live transaction, relax its predicate
or derive writer admission from issue state. The owned repair-PR snapshot
contract is separate from the failed dual-ref contract. A passed snapshot,
an ordinary protected merge and source checks cannot discharge that provider
hold or commission the App/consumer writer.

## Source verification and preserved limitations

The exact central baseline's original policy-test artifact from
[52747215753](https://github.com/edithatogo/repository-standards/actions/runs/52747215753)
reports 389 modules and 5,148 tests: 4,994 passed, 154 capability skips,
zero failures, errors, crashes or timeouts. Eleven static checks passed.
The `policy-gate` passed in run `52747215753`; the two required CodeQL contexts in
[run 52747214409](https://github.com/edithatogo/repository-standards/actions/runs/52747214409)
passed for the same source. Independent original-artifact review rehashed all
250 coverage source files against `720d04ed`. Coverage publication was queued
and CodeQL Rust remained in progress at that review; selected passing checks
do not establish that every workflow completed successfully.

Local focused receiving/pilot verification passed 42 tests. The full local
baseline ran 5,148 tests with 154 skips, two failures and one error; all three
are unchanged Unix-socket cases receiving `PermissionError: [Errno 1]
Operation not permitted` in this environment. Original local logs remain
retained, including the earlier unavailable-runtime attempt. No test or gate
was weakened. Separate Starter Node/Docs failures are not claimed green and
retain their existing owners.

After receiving #813, the reconciled executable baseline `ed43062e` completes
the required local full suite: 5,149 tests in 320.776 seconds, with 4,992 passed,
154 skips, two failures and one error. The remaining three outcomes are the
same Unix-socket restrictions. The original log SHA-256 is
`b4f27f30b1e5f5c865366034f776f21804facf709b25a44fdfd853981670f792`.
CF-E documentation was still being reconciled during this run; final document
preflight and exact-candidate hosted receiving remain separate evidence.
No qualification on the earlier supervisor revision is silently transferred
to the changed executable source.

The reconciled `ed43062e` source also has independent original hosted evidence:
[policy run 52756632326](https://github.com/edithatogo/repository-standards/actions/runs/52756632326),
attempt 1, job `163286639161`, completes all 389 modules and 5,149 tests with
154 capability skips and zero failures, errors, crashes or timeouts. Eleven
static checks pass. Artifact `18245045528` has 7,250 bytes and ZIP SHA-256
`be81d0759980560b5a8d7ffe11e135b4bccd19883d21b92e7fbe54fd4fdfd814`.
Original coverage artifact `18243918932` has 181,310 bytes and ZIP SHA-256
`aa236bfcb7a6267512e94cba9c1b175383960e0cc94ce69d0b61410c3055ae94`.
Independent review reconciles every module and all 250 measured source files
against the exact Git revision. Both required CodeQL contexts in
[run 52756630963](https://github.com/edithatogo/repository-standards/actions/runs/52756630963)
execute and pass. The independent review receipt SHA-256 is
`ea82278528ff5dcc3697698646353fa0c2828f45347a9d2bd97a2cb08e150202`.
The separate coverage-publication job was queued and Enrolled Python security
had failed at that observation. This is bounded source evidence, not an
all-workflows-green claim or proof of external coverage ingestion, and does not
substitute for the final documentation candidate's hosted checks.


## Protected snapshot publication: explicit contract and remaining qualification

This is the existing owner-directed repair-PR route, not a substitute for
the atomic two-reference update predicate in #24. The provider's documented
atomic-push contract does not separately specify a verification-only
unchanged-reference command. The observed mixed command status remains an
indeterminate transaction result. No second attempt is authorized here.

The fixed pilot qualifies publication of a **verified snapshot** under the
observed consumer configuration, not continuous equality of an unrelated
source branch at the instant of merge. A later source-branch movement must
not be represented as already included in the repair. The source is preserved
for audit and any subsequent reconciliation; the target's native protected
receiving checks govern the repair PR. A fresh observation or expected PR
head does not establish atomic equality of the unrelated source branch.

| Acceptance boundary | Disposition and evidence |
| --- | --- |
| Intended snapshot and independent behavior | Witnessed by the initial and advanced preparation archives above. |
| Wrong-intent rejection | Witnessed in the initial preparation; generic validity alone is insufficient. |
| Source advance before verification | Witnessed by stale-mode refusal before behavioral execution; original source and retained artifacts preserved. |
| Exact reviewed repair and protected target receiving | Witnessed by pilot PR #13, received tree and received-main behavior above; owner-directed, not unattended. |
| Source movement between final observation and target receiving | Not separately witnessed as an atomic guarantee. Snapshot semantics explicitly do not promise continuous source equality. |
| Live automatic proposal/publication, durable claim, restart and lost acknowledgement | Not qualified by the authored pilot. Retain existing admission, private-state, task/runtime and operational gates; no activation. |
| Independent target-advance, failure, duplicate and cleanup qualification for an unattended publisher | Not established by this pilot. Require separately admitted, bounded tests and source-bound evidence before commissioning. |
| Atomic stale-base refusal for the original writer | Externally held at #24; no replay, relaxation or retroactive credit. |

The existing repair-PR route therefore need not assert the original dual-ref
transaction guarantee to be useful for owner-directed snapshot publication.
Any operational change to this contract requires the existing F03/F04/F06
owners to receive reviewed implementation and actual native qualification.
Do not use this document to remove any admission dependency, enable a writer
or infer an independent holdout result.

### Current-base reconciliation after #816 and #825

The received shared record from #816 already records the authored CF-E pilot
outcome. This candidate retains that row, adds a link to this evidence and
places its superseded dispatch prerequisite in historical context. Preserve
all other current-main bytes and the original evidence above. Current
central base is `6e36c6625f44ea7da4313156b36c53cbe7f5ea97` (#825). The existing source-policy
and privacy packages #822, #826 and the receipt/consumer adoption #821 remain
their own receiving boundaries. No check is waived or treated as green
because a previous source passed. This documentation candidate needs
independent exact-tree review and fresh applicable hosted checks before
ordinary protected receiving. No native validation or provider answer is
asserted by this reconciliation itself.
