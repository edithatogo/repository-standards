# Signed model catalogue and monthly readiness monitor

F06/F07, refs #192, #213, #216, #217. Separate assurance slice, not inference,
admission or promotion. Existing #196 security-review and #202 independent
submitted-approval holds remain. F01 credential and private durable storage
remain operator-controlled. No new model download, experiment, privilege or
repository writer.

## Implementation

The existing weekly/main-push public metadata producer signs the exact ZIP
digest returned by its pinned upload action in a separate minimal signer job
only after successful collection. The existing 14-role catalogue remains
canonical; failed collection is preserved but not signed as successful.
The signer has OIDC/attestations write only in its isolated job; acquisition
retains read-only permissions and anonymous bounded Hub requests.

A separate main-only read-only consumer runs independently on producer-path
pushes to main, Mondays at 04:43 UTC, monthly on day 1 at 03:43 UTC, and on
manual dispatch. It deliberately does not use workflow_run. A trusted push
selects the exact receiving-main head and waits at most twelve bounded
provider queries with eleven ten-second sleeps for the producer to complete.
A missing, ambiguous, failed or substituted producer is held. Selection
binds run ID, attempt and revision; no implicit older or rerun substitution.
The monthly selection requires a scheduled observation in a bounded preceding
eight-day window and never silently chooses an older successful run over the
latest failure. This is a cadence/readiness check, not a completed monthly
model benchmark. It fails on missing/incomplete listing and unavailable or
unreviewed evidence. It does not prove exhaustive history, guarantee schedule
delivery or replace independently monitored freshness.

The consumer binds the exact repository/workflow/run/attempt/revision and
archive to separately retrieved provider metadata; uses the existing bounded
GitHub transport and native attested_evidence verifier; checks six explicitly
reviewed producer Git blob pins; validates bounded single-member ZIP, strict
JSON and the schema-v3 canonical role/seed/authority contract; requires signature
and run binding and refreshes mutable metadata afterward. Source pins are
reviewed component identities, not full execution dependency closure. No
unsigned fallback. Role-level output records candidate counts, screening
counts, baseline, canonical metric and cadence with explicit hold_missing_admission
or hold_no_candidates. All authority and actual benchmark flags remain false.
No candidate identifier, model bytes, private source, raw provider output or
credentials in the readiness report. The current registry has no champion.
Neither screening-clear metadata nor a successful signed producer run admits
any model. Both artifacts still expire after 30 days; durable retention,
authenticated outcome and benchmark evidence remain separate gates.

## Evidence

Base 1c1415f48489b26cc2bff4a6b449780a6fc90698 includes #217 actual
candidate wheel acquisition/resolution with all six receiving checks passed.
The catalogue producer source and paired evaluator dependencies are exact
merged blobs. Local Python 3.13.5: missing-module RED followed by all 13
focused unittest methods GREEN. Compilation passed. Tested exact source/test
blobs 5cf857bb2abd5a25bc4a98b9f9673c31d8274af1 and
0eca16c3a5d111f12c3ccf5796193e7f012bf2c5. Producer and consumer workflow blobs
f4545ac8bcf4c0b0f5d8445786020034590f42b5 and
31751c2217c3aa85558f64049f019ffc2774dcd2; producer pin checked locally.
The previously verified unsigned #216 archive (SHA-256
5a13473c7b8094419f3be7269781466fb392387d352c1c5ee77238e571deb024)
also passed the new content validator with 321 distinct candidates, 14
roles and experimental revision_changed. This was content validation only,
not a signed receipt or current scheduled success.

Hosted policy, current-head independent review, receiving-main producer
and independent consumer canaries and actual verified aggregate artifact
remain required. Monthly cadence and failed-run behavior require operational
readback. No expansion of model execution or promotion authority.

## Review and security corrections

The original submitted head 2376ffb967b7d073de231e7e46cdcee5d62ca28a had
a hosted zizmor code-scanning failure for the workflow_run trigger and an
independent P1 finding for a mistyped paired evaluator blob pin. Both are
corrected without suppression or reduced acceptance requirements. The new
independent push and scheduled observer is read-only, checks exact producer
completion and rejects changed attempt or revision. The actual checkout
files are hashed in a new regression, which reproduced the incorrect
38-character pin before correcting it to the verified merged 40-character
blob 439044bfb1be025ecc52f6c8178a07388385ecfa. Six producer pins match
actual bytes, not mock constants. Added three push/selection controls and
one pin regression. Local Python 3.13.5: 17 readiness and 24 existing
catalogue tests passed (41 total), compilation passed; exact corrected blobs:

- script: 3768a9e99be2bbf5840ebecc2234ea3029d9f614
- tests: d7e57d5e7d15cf250e5c1b65985ba7459fc49832
- readiness workflow: 992c378ba8c22d6976df59db6bc0669768102154

The producer workflow and its signing job are unchanged from initial #218.
Fresh exact-head checks, review and actual independent producer/consumer
canaries remain necessary. Recurrence and durable storage are not qualified.
