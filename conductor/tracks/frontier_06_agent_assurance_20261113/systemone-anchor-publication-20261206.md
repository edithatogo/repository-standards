# Independent checkpoint publication rehearsal — 6 December 2026

Refs #192/#338/#340/#342/#345/#346. F03/F06/F07 synthetic-only.
Receiving #345 merged at a3e713707b64d5dbe0eb1815221c6876012753e4.
Actual main provenance canary [run 47628640827](https://github.com/edithatogo/repository-standards/actions/runs/47628640827)
succeeded prepare, attest and native verify (jobs 146015796821,
146015868277, 146015934532). Signed synthetic bundle SHA-256
13001287b57858230289fe159cda914689719c4577d2e209da8e652d2f50a62e.
Independently downloaded artifact 15978726528, 547 bytes, ZIP SHA-256
010d7f8ea41aee527d55fc0d7dbddff894406fb4df685f703015c28202d90f02
matches provider metadata; exact one-file report matches revision, run,
attempt and signed digest; positive verification, specifically wrong-attempt
rejection and positive recheck all true. Model executed, provider evidence,
owner approval, inference, admission and write flags all false. Actual
native verification is a hosted observation; independent artifact readback
is not a second local cryptographic verification. No production spend.

## Scope

Rehearse independent retention with a disposable bare Git SHA-1 object
store separate from the SQLite backup/restore file. This is a separate
fixture namespace, NOT independently protected production storage.
Reuse atomic checkpoint transitions and read-only checkpoint comparison.
Build exact one-file tree, sole-parent successor commit and proposal digest,
bound to prior checkpoint bytes, observed/expected predecessor commit,
ledger sequence and operation, and a unique caller-supplied attempt ID.
Verify predecessor commit bytes against its one-file tree and expected
object identity. Recompare local successor before proposing. Two restored
ledgers may produce identical checkpoints; distinct attempt IDs yield
distinct Git commit candidates. Fixture-native expected-old update-ref CAS
must allow only one claimant. Readback requires the exact own-attempt
acknowledgement, observed ref, commit and checkpoint bytes; missing/unknown
acknowledgement holds even if the candidate is current. No retry, rebasing
a failed candidate or release is inferred from this observation. No actual
Git writer in the implementation; mutation is confined to disposable
native Git tests. No claim of authenticated or latest external anchor.
Git SHA-1 is native object identity; independently retained SHA-256
checkpoint/plan digests still required. A caller-supplied attempt ID or
acknowledgement is not authenticated. The local readback and CAS rehearsal
cannot prove protection against malicious restoration of both domains.

## Validation and next gate

Hosted test-only head 38df266c948624cc0a56443828fe104053c39572 was submitted
before implementation; its policy run 47629371274 was still queued at
last observation. Local isolated pure-contract RED missing module, GREEN
three tests, compileall, Python 3.13.5. Exact local source/test blobs
0a0aa5cbfa64ee629a537d3676f5da567df2dbaf and
a064a91209237e729ca9911344d7ee369cb618ed. The five composed native Git/SQLite
integration tests and full Python 3.15.2 policy require hosted GREEN;
no local full checkout/integration pass asserted. Base receives disjoint
F02 #343 main 3302b98c7c2dda1355c5987b6639a11c0dc9749c.

Next: independently administered private anchor storage outside the
ledger backup/restore and credential domain; qualified monotonic
provider-side expected-old CAS through the existing F03 writer, protected
ref ownership, no deletion/rewind/bypass, authenticated attempt identity,
pre-dispatch revalidation, external acknowledgement and independent
latest-pointer proof. No second writer or public production checkpoint
publication. A lost acknowledgement or incomplete external publication
is a terminal hold. Provider terms, restricted credential, enforceable
spending ceiling and owner-approved fixed synthetic egress remain separate.
