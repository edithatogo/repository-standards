# Native artifact transport prerequisite — 30 December 2026

Status: local implementation and focused validation complete; independent panel,
hosted qualification, final current-base integration and protected receiving
remain pending. This is a bounded central transport prerequisite under F05 and
[issue #761](https://github.com/edithatogo/repository-standards/issues/761).
It does not complete the native release profile or authorize publication.

## Baseline, ownership and acceptance boundary

The implementation starts at verified main
`a4e9b02632aab16a77fdea5474c763414588099a`. The initial provider observation
found existing privacy PR #794. A subsequent observation also found draft
Renovate PR #798 at `17048deb2746ff3836c6edd5588601ec97bdd5a8`; its twelve
dependency/skill-track paths and #794's privacy paths are disjoint from this
increment. The integration owner retains all remote writes and final receiving.
This candidate must reconcile any later protected-main advancement before
receiving. No competing native transport candidate was observed.

One writer owns nine paths: the existing SEC-21 transport helper, its new
native-specific test module, the existing reusable supply-chain workflow and
artifact canary, native-profile and central interface documentation, and this
F05 track's metadata, plan and dated record. The integrator added the disjoint
interface-reference path to keep its input table coherent with the two new
optional workflow inputs. Existing wheel tests, wheel inventory, native profile/
intake implementations and schemas remain unchanged. No generated track index,
scanner, privacy admission, dependency lock or release-build path is modified.

Acceptance is one explicit native transport mode using the received wheel
mode's bounded identity/ZIP primitives. It must bind an independent original
native payload byte count and digest to an exact same-run numeric provider
artifact, repository/head identity, attempt-specific name and provider archive
digest. It must preserve the default wheel API/workflow, reject mixed wheel
inventory/profile inputs, and retain a held result. Source comparison alone
does not establish actual provider retrieval.

## Small implementation

`artifact-kind: python_wheel` remains the reusable default. The optional closed
`native_binary_archive` route accepts one bounded flat tar.gz/ZIP basename and
requires `artifact-size`. The common receiver performs the existing read-only
download once and passes the independent size and digest to the same verifier.
It validates the outer provider ZIP and copies the verified inner archive as
opaque bytes, without native member parsing, extraction, execution or rebuild.

Native receipts add explicit held/member-unverified/inventory-unverified/support-
unapproved fields. Existing false publication, write and hosted-attestation
flags and `slsa_level_claim: none` remain. The native route cannot consume a
wheel F05 contract or request retained inventory. It skips the unchanged wheel
inventory/Syft commands and uploads one held transport receipt. Existing wheel
canary jobs remain intact; two additive jobs produce and receive a tiny tar.gz
containing a non-executable `inert.txt` fixture through the same reusable workflow.

The [profile documentation](../../../docs/native-binary-release-profile.md#explicit-native-transport-prerequisite)
maps provider ZIP digest/size separately from the contained native archive's
digest/size. Actual profile/aggregate consumption remains a separate prerequisite.

## Original local evidence

The private integration packet is
`evidence/rs-native-artifact-transport-20261230/`; its frozen manifest binds
actual source bytes and original logs. It contains synthetic fixtures and
local execution receipts, not GitHub artifact receipts or release evidence.

| Attempt | Actual result | Scope |
| --- | --- | --- |
| Test-first red, Python 3.15.1 | 31 tests, two failures and 46 errors, no skips | Eighteen new methods exposed the absent native API/CLI/workflow; subcase errors are not 46 independent test methods. Thirteen existing wheel tests passed. |
| First implementation | 31 tests passed, no failures/errors/skips | Native and existing wheel transport tests. |
| Focused regression after workflow-binding/fixture checks | 124 tests passed, no failures/errors/skips | Nineteen new methods plus unchanged SEC-21, wheel transport/inventory, native intake/profile and F05 suites. |
| Initial exact-base preflight | Failed isolated import of the new test module | The new test used the package import while the isolated runner supplies `scripts` directly. Other preflight groups passed; this was a test harness import failure. |
| Corrected focused suite and preflight | 124 tests passed, no failures/errors/skips; all five preflight groups passed | Changed only the new test's import to the documented `scripts` path. No assertion, production behavior, gate or threshold changed. |
| Focused suite after received #798 integration | 124 tests passed, no failures/errors/skips | Python 3.15.1, actual base `28ce70a9c7a89667e36181a13911ef3fac4e0dfc`; candidate implementation/test bytes preserved. |

The preserved red log has SHA-256
`sha256:873e0fa14c20e09c0c3fcddf137ce0c53ea857a5b87e65ca197c618b498f918a`.
The focused log has SHA-256
`sha256:f7245b6ef76538f3548380e79d2a9bc52157cb0279cbe26e677317dc79f9f908`.
The corrected focused log on the initial base has SHA-256
`sha256:0a668003566326de5710bc443e9b444a21f8cfaa7960941a7e3a276c74f0c3f0`.
The failed preflight log is retained with SHA-256
`sha256:2f943a7ad7379c8f9053ad12f48ef6da918fb2631fc932271dc456870589a643`;
the corrected preflight passed on the exact base in 6.535 seconds. Its isolated
native test module, 17 producer-pin/integrity checks, four workflow-hygiene,
four Conductor and four compile/diff checks passed. This is local preparation;
the full authoritative hosted policy and native canary remain pending.
The received-base focused log has SHA-256
`sha256:f084f1a387f9e37139aa23633eaefa54a7e28937c28b07540826b40bc5208a5e`.
The actual native fixture-producing workflow step was executed locally by the
focused suite. Its independently computed digest/size matched the produced
small archive, whose sole member was ordinary text. No artifact member was
executed. Size-bound tests reduce the configured bound around small fixtures;
no large compressed input or vulnerability reproduction is used.

Static source comparison also preserved 25 scoped controls, both original
wheel canary jobs, existing action steps/permissions, wheel inventory commands,
the offline wheel-contract step and the exact historical F05 plan prefix. The
separate comparison helper initially assumed every existing action step had
a name; its failure and correction are retained as inspection-tool history,
not product test failures. Its captured local archive was 151 bytes, SHA-256
`sha256:060d70b190db88c4883b4d5bd9a699bcc772afc001951ed7a01b2cd2b5668941`.

All measurements are deterministic functional/contract observations. They do
not estimate platform reliability, throughput, independence of builds or
production artifact distribution. The received wheel #758, intake #774/#779
and native offline profile #783 receipts and their failures/cancellations remain
in the historical plan and are not reclassified as native transport evidence.

## Remaining independent acceptance

- Review the actual nine-path diff, original logs and preserved controls.
- Run the required hosted checks and same-run inert native/wheel canary against
  the exact current-base candidate; retain failures, skips and cancellations.
- Independently retrieve the native canary's provider metadata and original
  artifact bytes by numeric ID. Match provider ZIP byte length/digest, original
  payload digest/size, source/run/attempt and the held receipt; do not infer
  those matches from job success alone. This proposed hosted canary covers
  tar.gz; ZIP remains locally tested until separately observed.
- Receive normally through branch protection and verify identical reviewed,
  tested and received source identities, then reconcile this record.
- Qualify an actual consumer's per-target transport/profile/aggregate binding,
  complete built inventories/licences, authenticated provenance, independent
  rebuilds, minimum runtime/package lifecycle and owner-controlled support/
  publication acceptance before promoting real native releases.

The earlier provider read at `2026-12-29T23:36:33.822Z` still observed
main `a4e9b02632aab16a77fdea5474c763414588099a`, open PRs #794/#798 and 43
branches. Their actual changed-path lists do not overlap the selected paths.
This observation is dated; it does not grant a lease on a later main revision.

Before freezing, ordinary protected receiving of #798 advanced main to
`28ce70a9c7a89667e36181a13911ef3fac4e0dfc`. The provider read at
`2026-12-29T23:39:19.623Z` independently confirmed that commit and tree
`3449d1d28e139176eb2463fe14ebc7f10bcbadc6`. The isolated candidate adopted that
actual base, preserved all twelve received paths byte for byte and retained
all nine owned candidate files unchanged during base integration. The earlier
source/test/preflight receipts remain dated initial-base observations. Further
main advancement, including #794, requires fresh final integration by the owner.

F05, SEC-21's wider release-trust requirements and issue #761 remain open. The
native profile's nine real-release gates stay held; local transport machinery
does not satisfy them by itself. No operational device, binary execution,
signing, publishing, permission expansion or scanner/admission change occurred.
