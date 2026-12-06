# Signed inventory provenance — 29 November 2026

Refs #19, #69 and #192. This F04/F07 increment follows receiving main
`9c6a646dc5e69c7289b069d6831974d14ffda9ef`, the qualified merge of
[#206](https://github.com/edithatogo/repository-standards/pull/206). It adds
producer attestation to the [verified inventory ingestion](verified-inventory-ingestion.md)
path. Qualification of the new signed path requires fresh exact-source hosted
evidence; the preceding unsigned canary cannot satisfy that requirement.

## Receiving evidence and current scope

The #206 closeout records corrected head
`daef1041ca6d8414f7deb9ff7f981fa0a5a2ecd6` and receiving tree
`c511a58bf07beb46c3c5d5fa7fd8929741c7f2b6`. Its complete policy suite discovered
461 tests: 423 passed, 38 existing capability skips, zero failures. The
[receiving canary](https://github.com/edithatogo/repository-standards/actions/runs/46234198905/job/141256456334)
used Python 3.15.2, acquired four actual inventory archives, verified and recorded
all four, and passed close/reopen, backup and restore checks. Its downloaded
aggregate report archive had SHA-256
`9d7a969acc6755bff09a2c4d89bebc4411836dca436cf9b0b79c60c0a031ee55`.
`attestation_verified` was false. Those observations close the earlier note's
pending acquisition/recovery qualification only; they are historical evidence
for the preceding bytes.

This new increment changes the inventory producer and consumer workflows, the
F04 attestation adapter, shared bounded CLI transport, ingestion source-pin
handling, focused regression tests and this note. It preserves the v1 inventory
payload and SQLite schema. The shared track registry and held candidates #196
and #202 remain under their existing ownership and gates.

The narrow publication capability introduced here is explicit: the main-branch
producer may publish provenance for its uploaded inventory archive. The F04
plan's earlier prohibition on live publication described its first bounded
offline slice. This subsequent increment authorizes only the scoped signing
job below. It grants no remediation App branch/PR writer, F03 apply mode, model
execution, repair replay, automatic promotion or estate rollout.

## Exact signed subject and separated permissions

The existing `plan` job uploads `pr-integration-plan.json` through the pinned
upload-artifact action. Its `artifact-digest` output is the SHA-256 of the
uploaded ZIP. The separate `attest` job receives that digest as a job output
and signs that exact ZIP subject. The subject name includes the producer run
and attempt:

```text
pr-integration-plan-<run-id>-<run-attempt>.zip
```

The signer uses
[`actions/attest-build-provenance@0f67c3f4856b2e3261c31976d6725780e5e4c373`](https://github.com/actions/attest-build-provenance/blob/0f67c3f4856b2e3261c31976d6725780e5e4c373/action.yml)
with `subject-digest`, `subject-name` and `create-storage-record: false`.
This pinned action supports a digest subject and delegates to its pinned
attestation action. There is no new package dependency or custom cryptography.

| Job | Token permissions | Execution boundary |
|---|---|---|
| Producer `plan` | Contents, pull requests, checks and statuses read | Existing main-only collection, validation and upload |
| Producer `attest` | Contents read; OIDC token and attestations write | Main-only, depends on successful `plan`; pinned attestation action only, with no checkout or arbitrary command step |
| Consumer `snapshot-canary` | Contents, Actions and attestations read | Trusted default-branch verifier code; no signing token or App token |

The producer's existing schedule, manual dispatch and relevant main-push
triggers remain. A consumer inside the producer run could not truthfully
require that entire run to have completed. The consumer therefore replaces
its independent push trigger with `workflow_run` completion for `Pull request
integration plan` on main, plus manual dispatch with a required explicit
`run-id`. The job refuses an unsuccessful producer completion. It never checks
out the event's producer revision or PR code to execute the verifier. Event
values cross through environment variables and quoted command arguments.

This automatically exercises an ephemeral qualification after producer
completion. It does not create a scheduled persistent ingestion service.

## Admission contract for one selected run

`inventory_signed_ingestion.py` selects one explicitly identified run. It uses
fixed GitHub API paths and independently retrieves provider metadata. Before
downloading, the run must have the expected numeric repository, workflow and
run identities, same-repository main source, an allowed producer event, a valid
revision and attempt, and successful completion. The bounded complete artifact
listing must identify the expected attempt's available archive.

The consumer checks the reviewed workflow, producer script and producer-test
Git blob identities at that run's exact source revision. The authoritative
values remain in `inventory_ingestion.py`; the signed consumer accepts only
the signed workflow pin. A regression compares that pin with the actual Git
blob of the producer YAML. Pin changes require review and fresh qualification.
These three component identities are not a complete execution dependency
closure.

The existing metadata-only ingestion path accepts its reviewed legacy and new
workflow pins so its observations remain usable across the transition. Its
report still has `attestation_verified: false`. It does not retroactively
upgrade an unsigned snapshot or use signature absence as permission to fall
back from the signed path.

The signed consumer downloads the exact artifact-ID endpoint with the existing
256 KiB archive limit. It validates the provider digest, archive size and layout,
v1 payload, repository, revision, attempt and observation timestamps before
requesting signature verification. Provider-supplied download URLs and payload
claims cannot replace those independently retrieved identities.

The F04 adapter invokes the installed trusted
[`gh attestation verify`](https://cli.github.com/manual/gh_attestation_verify)
with exact source and signer revisions, expected main workflow, GitHub OIDC
issuer, SLSA v1 predicate, SHA-256 and GitHub-hosted runner requirements. The
new paired `expected_run_id` and `expected_run_attempt` arguments additionally
require this value from the verified certificate:

```text
verificationResult.signature.certificate.runInvocationURI
https://github.com/<repository>/actions/runs/<run-id>/attempts/<run-attempt>
```

The certificate invocation and matching SHA-256 subject must occur within the
same verified result. The field and URL form follow the
[Sigstore verification result](https://github.com/sigstore/sigstore-go/blob/main/docs/verification.md).
The adapter does not trust a workflow-controlled predicate's invocation claim
or combine an identity from one result with a digest from another. Run-bound
verification accepts at most ten results, rejects malformed or duplicate-key
JSON, caps native stdout at 256 KiB and enforces a 120-second deadline per call.
The shared transport kills and reaps failed or over-budget processes and never
prints raw native output or credential-bearing arguments.

## Native controls before recording

The canary makes four bounded verification calls before admitting its selected
snapshot:

| Control | Required observation |
|---|---|
| Original ZIP and exact producer context | Signature, subject and certificate run/attempt binding pass |
| Original signed ZIP, deliberately wrong expected attempt | Verified output is rejected specifically as `attestation_run_mismatch` |
| Altered ZIP with a recomputed supplied digest | Native verification does not succeed; its failure cause remains unclassified |
| Original ZIP and exact context again | Positive verification still passes after both negative probes |

Recomputing the changed bytes' supplied digest ensures the altered-byte probe
reaches the native verifier instead of merely failing the adapter's local hash
check. A generic native outage is not accepted as the wrong-attempt control.
The altered-byte failure is bracketed by successful positive calls. That does
not exclude a transient outage confined to the altered lookup, so the report
sets `altered_bytes_not_verified: true` and
`altered_bytes_failure_classified: false`. It does not count that unknown cause
as proven cryptographic rejection. The certificate's wrong-attempt rejection
is the qualified native negative control. Acceptance of altered bytes or a
failed positive recheck prevents insertion. Missing signatures and unavailable
positive verification remain failures.

After all four calls, the consumer rereads run and artifact metadata. Any
changed attempt, status, revision, digest, size, expiry or other bound metadata
prevents recording. The refreshed metadata must also pass the snapshot
validator. Only then may the ledger insert an aggregate snapshot or recognize
an exact repeat. Conflicting logical identities remain errors.

The single-run report may claim successful attestation and run binding only
for that admitted snapshot. `all_target_snapshots_recorded` refers to this one
selected run; it does not establish complete repository history or coverage of
missing producer attempts. The existing ledger schema records aggregate
snapshot identities and counts, without adding durable per-row attestation
evidence. Its standalone metadata validator retains its unsigned contract.

## Private recovery and reproduction

The consumer reuses #206's private temporary store lifecycle: private directories,
bounded SQLite admission, close/reopen, consistent backup, checksum verification,
restore into a fresh directory and aggregate history comparison. All private
temporary data is then removed. The consumer uploads only its aggregate JSON
report with 30-day retention. It does not reupload the producer archive, per-PR
payload, provider metadata, database or backup.

With independently selected `PRODUCER_RUN_ID` and a read-only trusted GitHub CLI
context, run the signed canary from the repository root:

```sh
python scripts/inventory_signed_ingestion.py \
  --repository edithatogo/repository-standards \
  --repository-id 1318044577 \
  --workflow-id 431362678 \
  --run-id "$PRODUCER_RUN_ID"
```

Exit zero requires the signed selected snapshot and successful local recovery.
The report keeps `production_persistence_verified`,
`historical_attempts_complete` and `write_authorized` false. Recovery remains
scoped to `ephemeral_runner`.

The installed CLI, its configuration and the hosted runner are trusted
dependencies. A valid producer certificate binds an identity and exact subject;
it does not independently prove the truth of inventory contents, repair
outcomes, scientific validity, complete dependencies or deployment authority.

## Qualification and gates still open

Initial missing-API/module and missing-workflow RED receipts were preserved for
the run-binding adapter, signed consumer and workflow permission/ordering
boundaries. Local Python 3.13.5 evidence is supplementary; the required runtime
is Python 3.15.2. Local `gh` 2.46.0 lacks the attestation command, so local mocked
verifier results are not evidence of actual signature verification.

The complete local policy suite initially discovered 491 tests: 453 passed, 38 existing
capability skips, zero failures, on Python 3.13.5 with the existing hash-verified
dependencies. It includes 74 inventory tests and 16 attestation adapter tests.
These results include the finalized signed workflow blob
`d0bdf2318a9baa85ed1a957b20569aac11edafb4`. The failing RED receipts and full
local log are retained for this working session; the exact submitted source
identity and hosted results belong in the durable PR receipt.

Independent review then identified an ambiguous negative-control flag: an
altered lookup's generic native failure was labelled as rejection. A regression
now injects an outage confined to that lookup and requires an explicitly
unclassified failure cause. The corrected source requires fresh full-suite and
hosted qualification; the earlier 491-test result is not relabelled as current.
The corrected full local run discovered 492 tests: 454 passed, 38 existing
capability skips, zero failures, including 75 inventory tests and 16 adapter
tests. Independent automated reviews covered the adapter, caller, transport,
workflow permissions and source-pin transition. Hosted qualification remains
pending and these supplementary reviews are not submitted GitHub approvals.

The exact final candidate still requires hosted checks on Python 3.15.2, protected
integration, a completed signed producer run and native consumer verification.
Record source commits, actual CLI version, job URLs,
test totals and skips, producer run/attempt, and independently downloaded
aggregate artifact digest in the PR qualification receipt. Requalify changed
source bytes; a previous head's green checks are historical.

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
```

Operational and unrelated activation gates remain separate:

1. An approved private persistent destination, retention that preserves replay
   identities, capacity monitoring, off-host backups and operational recovery
   must be provisioned and observed. This runner canary supplies none of those
   deployment receipts.
2. The estate collector still needs its dedicated available read credential;
   repository-local ephemeral signing identity does not satisfy F01 estate
   collection or acceptance.
3. #196 retains its separate security-review hold. #202 retains its submitted
   exact-head approval hold. A supplementary agent review for this increment
   satisfies neither candidate's specific missing evidence.
4. Outcome-event acquisition, delayed follow-up, missing-data semantics and
   independent correctness/safety labels remain necessary for maintenance
   impact estimates. Signed inventory counts do not establish those outcomes.
5. F01/F02/F03/F04/F06/F07 activation and frontier certification remain bounded
   by their own observed acceptance evidence. No unknown is recorded as passed.


## 6 December 2026 — run-bound coverage observation provenance (#69)

[#359](https://github.com/edithatogo/repository-standards/pull/359) received
`a2145d41b35b3f05ac3187310903ffb7a75bde5e`, with 1,955 hosted tests
(1,916 passed, 39 existing capability skips). The actual receiving
[coverage run 47644533275](https://github.com/edithatogo/repository-standards/actions/runs/47644533275)
succeeded. Downloaded artifact 15985557372 (652 bytes) matched SHA-256
`387ff50e56bbc34f99c08947ef32652a3a37c4f5312c105df741b0399efec59f`
and the sole member/CRC checks. The completed 00:00–05:59:59 UTC slot
contains 15/15 available artifact metadata observations, two run-list
requests, no unavailable reasons, zero scheduled observations and no
whole-repository denominator. Both this report and the earlier incomplete
#354 report for the same slot remain historical observations; #357 must
not silently select the later favourable receipt. The earlier failure
cause remains unknown. See [#69](https://github.com/edithatogo/repository-standards/issues/69#issuecomment-7456717861).

PR #362 extends the existing signed-producer pattern to the coverage
archive, preserving the existing schedule and collector permissions.
The isolated main-only signer has only the existing pinned attestation
action, receives the actual uploaded ZIP digest, and can sign an available
incomplete receipt without converting the collector's failure to success.
It has no checkout or command step. The independently invoked verifier
never executes producer-revision code and uses contents/actions/attestations
read only. The initial workflow_run trigger was rejected by Zizmor; no
suppression. The corrected workflow is main-only explicit dispatch or
path-limited push of one reviewed selection under this F07 track. No
additional periodic scheduler, automatic dispatch or mutation authority.
Both modes independently bind the selected run ID, exact attempt and ZIP
digest before any download or signature verification. The reviewed selection
file is deliberately absent until the first actual signed producer receipt
can be independently retrieved; its eventual addition requires a separate
protected evidence PR.

The verifier binds one explicitly selected completed coverage run to
repository ID/name, workflow ID/path, exact attempt, revision, main source,
artifact name/digest/size and independently read timestamps. The reviewed
producer workflow, collector, transport and focused tests are pinned by
Git blob. Validate the bounded single ZIP member and aligned completed
six-hour interval using #357's existing validation; require the observed
collection-completeness state to agree with the producer conclusion.
Reuse the existing native certificate run/attempt and subject verifier,
wrong-attempt/altered-byte controls and positive recheck. Reread provider
metadata after the probes. No unsigned fallback, public per-run identities,
private payload publication, replay dispatch, database migration or new
storage service. A verified incomplete report is authenticated evidence of
an incomplete observation, not successful coverage or actual verification
of the target archive bytes.

Source tests and native receiving qualification are necessary before
claiming this capability. Historical unsigned reports are not upgraded
retroactively. Persistent approved private storage, independently retained
anchors, actual scheduled recurrence and outcome measurement remain open.


## 6 December 2026 — first receiving signed coverage selection

[#362](https://github.com/edithatogo/repository-standards/pull/362) merged at
`d6c1c3195603d91883cd024e7d9abb6974555317`; the exact receiving
[policy job 146070664911](https://github.com/edithatogo/repository-standards/actions/runs/47645907250/job/146070664911)
selected 1,984 tests: 1,945 passed, 39 existing capability skips, zero
failures. Ten observed head checks and independent review passed.
The actual [producer run 47646827269](https://github.com/edithatogo/repository-standards/actions/runs/47646827269)
completed both the coverage and isolated signing jobs successfully.
Separate provider observations confirm repository ID 1318044577,
workflow ID 434279363, attempt 1, exact receiving revision and main
source, completed success. All four approved producer blob pins match
the exact receiving source. Downloaded artifact 15986781074 (655 bytes)
contains only `inventory-coverage.json`; independent SHA-256
`64fa2eecbfbf75a988d5fdb0ed0443c63c360814d112411c443d1d3f37f617e1`
matches metadata and the ZIP CRC passed. Upload time 12:00:58 UTC
is inside the completed producer run, after the interval end.

The receipt is for 06:00:00–11:59:59 UTC: 25 producer runs, one
scheduled, 23 available artifacts, two failed runs, zero unavailable
listings; both listing-completeness flags true, all-target artifact flag
false. It is an artifact hold, not complete target-archive coverage.
The two earlier unsigned conflicting receipts for 00:00–05:59:59 UTC
remain retained and are not upgraded retroactively.

The reviewed [coverage-receipt-selection.json](coverage-receipt-selection.json)
contains only the independently observed run ID, attempt and archive
digest. This one evidence PR activates the already merged path-limited
read-only verifier when received; no workflow, signer, source pin,
credential, scheduler or dispatch change. Require actual native signature
verification, run-bound negative control, positive recheck and metadata
readback. No native verification, durable persistence, full-history,
recurrence or operational impact acceptance is claimed by this selection.

Integration ordering: receive #353 before this evidence-only PR to avoid
invalidating the final current-base offline-image qualification. The
completed [#358](https://github.com/edithatogo/repository-standards/pull/358)
and [#355](https://github.com/edithatogo/repository-standards/pull/355)
source integrations do not change this producer selection. The native
remote stale-OID gate remains held; actual isolated uv fixture passed
but not generalized consumer execution. No new implementation lane.


## Independent native receiving verification — 6 December 2026

[#363](https://github.com/edithatogo/repository-standards/pull/363) merged
at `e2bdb1f63b84ede5b1c8049d7b9bbc4ce008a84d`; exact candidate
`ce6c0605581238108430e01c8c5b16b535963858` passed independent
review, ten observed checks and [policy job 146079776357](https://github.com/edithatogo/repository-standards/actions/runs/47648758575/job/146079776357)
(2,001 selected; 1,961 passed; 40 existing capability skips).
All six receiving push workflows passed. The actual path-limited
[read-only verifier 47649096073](https://github.com/edithatogo/repository-standards/actions/runs/47649096073)
completed successfully; its artifact 15987122914 is 492 bytes,
sole member coverage-receipt-verification.json, independently verified
ZIP CRC and SHA-256
`0ef2657403406354e6d7da72fd6a999a1bea533b97f516b808b4aaf91f030d69`.
The selected archive was producer run 47646827269 attempt 1,
digest 64fa2eecbfbf75a988d5fdb0ed0443c63c360814d112411c443d1d3f37f617e1.

| Exact receipt control | Observed |
| --- | --- |
| producer_attestation_verified / producer_run_verified | true / true |
| wrong_attempt_rejected | true |
| altered_bytes_not_verified | true |
| altered_bytes_failure_classified | false |
| positive_recheck_passed | true |
| artifact_metadata_complete | true |
| interval_status | artifact_hold |
| target_archive_bytes_verified / durable_storage_verified | false / false |
| backfill_dispatch_authorized / write_authorized | false / false |

This is independent authentication of one actual bounded aggregate
coverage receipt and its producer run/attempt. It is not a proof of
all target archive bytes, historical completeness, successful all-target
coverage, durable private persistence, actual recurrence or production
authority. Two failed target runs remain counted, earlier conflicting
unsigned observations remain held. See [#69](https://github.com/edithatogo/repository-standards/issues/69#issuecomment-7457367627).


## 6 December — private coverage archive retention candidate (#365)

Receiving [#364](https://github.com/edithatogo/repository-standards/pull/364)
at `6d098b91bd0e3810f95b0d727220c2278e45bdfb` closes the documentation
reconciliation, with all five observed receiving workflows successful.
Native #363 verification is the starting evidence, not storage
qualification. The existing owner-only Linux SQLite inventory store
gains a deliberately explicit v1-to-v2 migration: a committed managed v1
connection is validated and backed up to an absent destination under
the existing exclusive lock before an atomic additive schema change.
Opening an old store does not migrate it. Existing snapshot rows, v1
schema/backup/restore, file modes, sidecar refusal and 16 MiB maximum
remain; the v2 archive table has an independent 1,000-row ceiling.
Unknown schemas and failed backup/migration remain holds. No competing
database, silent pruning or storage-service provisioning.

The existing native run-bound verifier is reused in the ingestion call;
no externally supplied success boolean or unsigned fallback is admitted.
Only after positive, negative and refreshed metadata controls can the
same verified ZIP be committed, keyed by exact repository/workflow/run/
attempt, with artifact ID, producer revision, archive/member digests
and interval projection. Exact repeat is idempotent; changed identity
or reused artifact is refused; distinct conflicting observations remain
retained. Existing public verification API/CLI and producer pins are
unchanged. The existing interval assessor reads bounded stored ZIPs,
revalidates hashes and projection, and preserves conflict/duplicate/
missing distinctions. The returned aggregate history does not expose
private bytes or identities or claim fresh signature verification or
rollback-resistant storage.

Test-first hosted regression covers real local private SQLite migration,
backup, reopen, conflict, tamper, replay and restore using synthetic
provider/verifier replies. A separate native actual-input retention
rehearsal and operator-approved persistent directory/independent
backup digest, off-host recovery and protected anchor remain required.
The pre-migration backup is never replaced or automatically deleted.
Old binaries cannot open v2; all store clients must upgrade before
operator activation. The existing native read-only canary does not
migrate or retain anything. No additional scheduler or authority.


## 6 December — receiving storage and actual-input rehearsal

[#365](https://github.com/edithatogo/repository-standards/pull/365)
received at `69ac5dc0815f119b3a36ab12dcbe1ac6dd5b8159`. The hosted
test-only [RED](https://github.com/edithatogo/repository-standards/actions/runs/47651854517/job/146089483553)
selected 2,009 methods with eight intended missing API errors and 40
existing skips. [GREEN](https://github.com/edithatogo/repository-standards/actions/runs/47652051388/job/146090106531)
on exact head `4e2e4f2ae8176ba0ff36ec7c1c7a13781ea951f2`: 2,009
selected, 1,969 passed, 40 existing skips, all eight new real local
SQLite methods passed with synthetic provider/verifier replies. All ten
head checks and independent review passed; all four owned blobs read
back unchanged on receiving main; all five observed receiving push
workflows succeeded.

[#367](https://github.com/edithatogo/repository-standards/pull/367)
qualifies actual-input ephemeral retention through the existing
selected-run native verifier. An explicit CLI rehearsal flag creates
only owner-only temporary directories; backup v1, atomically upgrade,
verify the already reviewed selected ZIP and native signature/run
binding, then ingest and record the exact identity. Restore the
pre-upgrade v1 backup separately, close/reopen v2, back up and restore
v2 using the existing digest-bound no-replace path. Require exact
stored row bytes/identity and aggregate history equality after reopen
and restoration. No additional network signature calls beyond the
original four-control verification. Errors refuse success and do not
publish paths or private data; temporary directories are removed.

The existing main-only workflow retains its read-only permissions,
manual explicit selection and reviewed selection-file trigger. Add
only the verifier workflow's own path to its existing push filter for
this qualification and invoke the explicit rehearsal flag. The sole
uploaded artifact remains the aggregate verification JSON; no database,
backup or ZIP is published. No new scheduler or automatic migration
of an actual private store. Native receiving execution remains
required. An ephemeral runner backup/recovery pass will not establish
operator-approved durable storage, external anti-rollback anchoring,
off-host recovery, full history, measured outcomes or writer authority.


## Native retention and recovery receiving result — 6 December

[#367](https://github.com/edithatogo/repository-standards/pull/367)
merged at `ee21698627c4d138fc5aad7032a15cc9a09d12fa`.
The test-only [RED 47652600215](https://github.com/edithatogo/repository-standards/actions/runs/47652600215/job/146091790445)
selected 2,013 tests, with two intended workflow assertion failures,
three missing rehearsal API errors and 40 existing skips.
Candidate `cca02efe7826e9cedafd0da29e702f6bc2d91a98` passed
1,973 tests and 40 skips. Renovate #366 received a disjoint fuzz
Docker digest; all five source/test/workflow/note blobs were carried
forward unchanged. Final exact head `4f5a4bcdbd976b81d7bfe311f6b5bff40d1a9648`
passed independent review, ten checks and
[policy job 146097363571](https://github.com/edithatogo/repository-standards/actions/runs/47654388368/job/146097363571)
(2,013 selected, 1,973 passed, 40 existing skips, no failures).
All five owned blobs matched receiving main. All six observed
receiving push workflows passed.

Actual [native rehearsal 47654624692](https://github.com/edithatogo/repository-standards/actions/runs/47654624692/job/146098088386)
succeeded. Downloaded verification artifact 15989567223 (578 bytes,
sole member coverage-receipt-verification.json) independently matched
ZIP CRC and SHA-256
`9d12bb304d02bb970349432767319db29c9095ade3a1863f8920cc592e4c94d5`.

| Receipt control | Observed |
| --- | --- |
| producer_attestation_verified / producer_run_verified | true / true |
| wrong_attempt_rejected / positive_recheck_passed | true / true |
| altered_bytes_not_verified / altered_bytes_failure_classified | true / false |
| inserted / local_retention_recorded | true / true |
| migration_verified / pre_upgrade_restore_verified | true / true |
| reopen_verified / backup_restore_verified | true / true |
| retained_observations / recovery scope | 1 / ephemeral_runner |
| interval_status / artifact_metadata_complete | artifact_hold / true |
| durable_storage_verified / target_archive_bytes_verified | false / false |
| backfill_dispatch_authorized / write_authorized | false / false |

The actual selected signed interval is 06:00–11:59:59 UTC on 6 December;
no historical unsigned observation is promoted. This qualifies the
existing storage mechanism with one actual signed archive, not an
operational persistence service or independently protected anchor.
See [#69](https://github.com/edithatogo/repository-standards/issues/69#issuecomment-7458131611).

### Operator boundary

The existing managed private store now supports v1 and explicitly
upgraded v2. Deployment must use an operator-approved existing absolute
owner-only Linux directory; no path is provisioned or assumed here.
Preserve separate absent backup and recovery destinations; retain
the pre-upgrade backup digest outside the store's trust domain.
All store clients must be on compatible reviewed code. Use the existing
`open_store`, `enable_coverage_history`, `ingest_coverage_run`,
`coverage_history`, `backup_store` and `restore_store` interfaces;
do not initialize a competing store. A local rehearsal's in-process
expected digest cannot prove off-host independent retention or resist
rollback of both data and digest. A receiving deployment needs approved
retention/capacity monitoring, independently held expected backup
identity/digest, and actual restoration from that external source
into a fresh private destination. No automatic migration, scheduler,
writer or dispatch is enabled by this record.
