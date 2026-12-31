# Implementation plan

## npm distribution and generated starters after PR 854

[The receiving record](npm-receiving-854.json) covers [main `f136eaed`](https://github.com/edithatogo/repository-standards/commit/f136eaedbb8fd46b53afa6798f35213c9a8f6f45).
The historical failures below remain evidence for their original revisions.

- [x] Receive the maintained tar 7 correction from [#827](https://github.com/edithatogo/repository-standards/pull/827) through
  [#846](https://github.com/edithatogo/repository-standards/pull/846). Keep the tar 8 compatibility decision and no-init restriction.
- [x] Resolve the later [glob failure](https://github.com/edithatogo/repository-standards/actions/runs/52859516771) through
  [#854](https://github.com/edithatogo/repository-standards/pull/854), which retained all 11 files from [#851](https://github.com/edithatogo/repository-standards/pull/851).
  npm, reconstruction and Renovate now resolve glob 15.0.20.
  The rebuild limits each package to its expected HTTPS location, refuses redirects,
  caps downloads at 32 MiB and verifies the digest before extraction. Both archives
  reproduced byte for byte. The [#851 enrolled job](https://github.com/edithatogo/repository-standards/actions/runs/52860753722/job/163641372233)
  passed before #854 updated the manifest and catalogue digests. The earlier
  review remains bound to the old downloader source and cannot match this version.
- [x] Verify [Node](https://github.com/edithatogo/repository-standards/actions/runs/52862543976/job/163647472748), [Docs](https://github.com/edithatogo/repository-standards/actions/runs/52862543976/job/163647471814) and
  [the locked distribution](https://github.com/edithatogo/repository-standards/actions/runs/52862543877/job/163647466795) on the received commit. Both npm
  audits returned zero and the original tar monitor matched all 33 records.
  This result covers the observed graph and advisory set. The monitor stays active.

## CI-only npm distribution repair, 26 December 2026

One integrator owns the [locked distribution](../../../tooling/npm-cli/README.md),
its starter copy checks and CLI exercises for the npm portion of
[issue #663](https://github.com/edithatogo/repository-standards/issues/663).
The separate offline image preparation issue retains its own acceptance gate.

- [x] Remove the interactive package-initialization graph from the isolated CI
  distribution, retain both upstream archives and enforce explicit failure for
  built-in package initialization. Preserve all audit gates and issue tracking.
- [x] Verify byte-bound adapter delivery, clean installs with lifecycle scripts
  disabled, actual CLI operations, native generated Node and docs runs, and
  the runtime and reconstruction audits.
- [x] Independent review confirmed the two archives and the evidence hashes.
  Both freshly generated projects passed native verification with Node 26.15.0,
  npm 12.2.3 and the runtime and reconstruction audits.
- [x] Verify the full policy checks and hosted reception.
  Remove the restriction only after reviewing and qualifying a fixed graph.
  - *Observed evidence (26 December 2026):* PR `#670` merged at
    `09d010bed106929d6f48c802b5607f38a254007a`. Hosted push runs passed:
    `npm-tooling-security.yml`
    [run 51923729524](https://github.com/edithatogo/repository-standards/actions/runs/51923729524)
    (job `160536813594`) and `publication-tools.yml`
    [run 51923729498](https://github.com/edithatogo/repository-standards/actions/runs/51923729498)
    (all 8 jobs, IDs `160536813029`–`160537567798`). Subsequent `main` runs
    passed: `policy-gate.yml`
    [run 51923784696](https://github.com/edithatogo/repository-standards/actions/runs/51923784696)
    on `03f6838` (3/3 jobs) and
    [run 51924892800](https://github.com/edithatogo/repository-standards/actions/runs/51924892800)
    on `7ab6f26` (3/3 jobs), plus `template-catalog.yml`
    [run 51924892795](https://github.com/edithatogo/repository-standards/actions/runs/51924892795)
    on `7ab6f26` (8/8 jobs including `Native starter (node)` `160540506106` and
    `Native starter (docs)` `160540506076`). Built-in package initialization
    remains disabled until an upstream fixed `init-package-json`/`promzard`
    graph is qualified. All `[!]` donor and retirement blockers remain unchanged.

## Source reception

- [x] Audit the fifteen named template repositories and their receiving boundaries.
- [x] Receive eleven ordinary PRs in the seven public code starters; record exact commits.
- [x] Repair and receive public paper and thesis source PRs with native checks; separate two private source donors remain held below.
- [x] Repair and receive the later paper dependency PR #39 at `7a657c3a861c5f5e1dad69e322b665be05f8bf59` after all seven fresh checks; receive its three-file delta without replacing the original provenance.
- [!] Receive two private code donors after GitHub's account billing restriction is resolved.
- [x] Publish the offline handoff and close all seven code-starter donor drafts as expressly superseded; source PR lists were rechecked empty.

## Receiving implementation

- [x] Install official pinned Conductor commands; native CLI registration, six command prompts and context validation passed locally. Hosted reception remains below.
- [x] Establish the agentic sole-maintainer profile and documented development workflow.
- [x] Import eligible final source snapshots with licences and provenance; seven code starters and three publication components are in the central candidate. Thesis engine reception is tracked in the thesis receiver.
- [x] Implement non-overwriting starter creation, locked Conductor initialization and seven behavioral checks. Actual generated Python installation/build passed.
- [x] Install current qualified dependencies and build/test generated projects; all seven generated native starter jobs passed at 539f273.
- [x] Receive paper tooling into the candidate; all seven relocated publication checks passed at 539f273. Merge and main-only attestation remain below.

## Integration and retirement

- [x] Receive central PR #437 at `c8ca38b069c7388303863fdc2d80080303dca2f9`; the received tree equals the exact PR head's tree and remains an ancestor of current main.
- [x] Recheck the existing Conductor repair and immutable policy-source selection on received main; do not replay already received fixes.
- [x] Independently review the local Conductor update protection and receiving reconciliation; preserve the failed full-suite result and capability limits.
- [x] Apply Ponytail review to the existing standards continuation; retain the minimal update guard and reconcile the owner's sequential-integration authorization.
- [~] Complete the existing integrations sequentially: standards source and the policy binding owned by #485/#487, received thesis engines, then remaining optional consumers. Read current heads and candidate ownership before each integration.
- [x] Verify original receiving-main starter/publication/Conductor results and the latest protected-branch contexts through the existing GitHub connection; record #478's exact image controls separately.
- [ ] Verify this continuation's own exact-head protected checks and the final policy-source/image qualification through its existing owners; do not substitute baseline checks or create a duplicate pin integrator.
- [x] Receive thesis PR #44 at `173e178cf6b01c06fde78ed8d8cc3497826edb28`: 19 applicable candidate and 17 applicable receiving-main checks passed, with source trees, history, releases and engine boundaries preserved.
- [ ] Reconcile donor issues, documentation references and active workflow consumers.
- [x] Reconcile active central starter ownership pointers; retain transferred Python/data backlog and disclosed docs dependency residuals.
- [!] Reserve any eligible donor retirement for the owner on the Mac after the documented go/no-go gates pass. No visibility, archive or deletion operation is authorized in this continuation.
- [ ] Reconcile this plan against actual sequential reception and deliver the completion report; no package, release or manuscript publication.

The [current receiving record](receiving-reconciliation.md) separates Git-proven
reception from actual hosted checks. Historical successful runs at `539f273`
remain evidence for those historical bytes. The public project-page fork
relationship and both canonical receivers must be preserved.

The [offline handoff](offline-security-handoff.md) remains an open deployment
dependency even when obsolete donor drafts close. It does not prevent importing
reviewed source under the owner's explicit supersession decision. Failed or
unavailable native build checks are not converted into passes by that decision.

## 26 December 2026 reconciliation

- Preserved `#675` CI-only npm evidence above intact. Merged public consumer PR: [unimelb-thesis-template-typst#44](https://github.com/edithatogo/unimelb-thesis-template-typst/pull/44) (`173e178cf6b01c06fde78ed8d8cc3497826edb28`, `2026-12-15T11:26:25Z`).
- Closed central issues: [#5](https://github.com/edithatogo/repository-standards/issues/5) (`completed`, `2026-12-22T12:00:36Z`) and [#663](https://github.com/edithatogo/repository-standards/issues/663) (`completed`, `2026-12-26T09:53:54Z`).
- Open issues retained: [unimelb-thesis-template-typst#15](https://github.com/edithatogo/unimelb-thesis-template-typst/issues/15) (`open`, reopened) and central [#7](https://github.com/edithatogo/repository-standards/issues/7), [#8](https://github.com/edithatogo/repository-standards/issues/8), [#18](https://github.com/edithatogo/repository-standards/issues/18), [#22](https://github.com/edithatogo/repository-standards/issues/22), [#23](https://github.com/edithatogo/repository-standards/issues/23), [#65](https://github.com/edithatogo/repository-standards/issues/65), and [#115](https://github.com/edithatogo/repository-standards/issues/115).
- All `[!]` private code donor billing holds, Mac-only eligible donor retirement, and `offline_deployment_accepted: false` remain explicitly open.

## Locked npm maintenance assessment, 30 December 2026

The existing distribution integrator owns this bounded follow-up to the received
Node/docs Starter monitor failure. A single contributor reserved an isolated
local worktree from `a4e9b02632aab16a77fdea5474c763414588099a`, after fresh
main/open-PR/branch/dashboard inspection. Open privacy PR #794 and its owned
paths remain separate. See the
[source-bound compatibility assessment](tar8-compatibility-20261230.md).

- [x] Verify the original 48-file ownership/failure packet. Retain receiving
  run 52615738107's two failed original-identity monitor jobs and both new
  unreviewed upstream records; ordinary npm audit success does not resolve them.
- [x] Verify official tar 8.2.3 archive integrity, immutable source 25e6983,
  all 382 archive file identities and 44 source/document/licence byte bindings.
  Use the required official checksum-verified Node 26.15.0 runtime.
- [x] Install the existing frozen npm 12.2.3 graph with scripts disabled;
  verify its unchanged lock and 416 upstream npm source-file hashes. Preserve
  the existing source reconstruction and no-init boundary.
- [x] Reject a blind tar8 major override through actual benign contracts:
  both received 18-case stream matrices pass, while both tar8 entry points fail
  before codec cases. The same ordinary offline npm pack succeeds with received
  tar and fails with tar8 (`source.once is not a function`). Keep these failures.
- [x] Qualify a maintained npm/pacote graph supporting tar8, or a separately
  reviewed compatible correction through the existing reconstruction owner.
  See the [compatible correction and qualification](#npm-distribution-and-generated-starters-after-pr-854).
- [x] After an actual supported correction, complete the unchanged graph audit,
  original-identity monitoring, ordinary CLI/stream/generated Starter checks,
  independent review, exact hosted qualification and protected receiving.

Generated Starter qualification with tar8 was not attempted after the failed
dependency gate. No vulnerability reproductions, security-target fixtures,
upstream defect submissions or package publication were performed. Both new
advisory records were open at that point. The no-init retirement prerequisite remains open.

## Additional receiving observation, 30 December 2026

The [separate PR #798 receiving observation](starter-advisory-receiving-20261230.md)
preserves the earlier two-ID assessment above and records the later 26-record
response: all 24 previous records are unchanged, two additional records appear,
and four remain unreviewed. Both ordinary npm audits still report zero before
the separate monitor fails. All 22 reviewed record hashes and the entire npm CLI
source subtree remain unchanged. The supported-correction and qualification
tasks were open at this checkpoint. No dependency, monitor, admission, workflow or test changes
are part of this Conductor-only reconciliation. Independent review accepted the
original four-file compatibility assessment; this combined documentation
candidate retains its own review, hosted-check and protected-receiving gates.


## PR #794 receiving observation — 30 December 2026

The [later six-ID receiving observation](starter-advisory-pr794-receiving-20261230.md)
binds both original archives from run `52643224866` at received `dc1e1c1a`.
Both contain the same 28-record response: all 26 records from the four-ID
checkpoint remain unchanged, two records are added, and six remain unreviewed.
All 22 reviewed canonical hashes still match. The npm CLI subtree, source lock,
private distribution, monitor, no-init boundary and all original two/four-ID
records are preserved. Ordinary npm audit zero still does not clear this monitor.

- [x] Verify provider artifact IDs, sizes, digests, run/source bindings and both
  original failed logs; read the small JSON members without extraction or
  execution. No package or audit campaign was repeated for this observation.
- [x] Complete the existing supported-correction and exact qualification gates
  above for all six unreviewed records. The failed tar8 compatibility experiment,
  disabled init path, private donor and owner-operated retirement requirements
  remain separate. The [later result](npm-receiving-854.json) covers the compatible correction.


## PR #799 receiving observation — 30 December 2026

The [separate nine-ID observation](starter-advisory-pr799-receiving-20261230.md)
binds original receiving run `52645980771` at source
`4350153a8f0fb264da1c17a428c4b3610b6d1ec4`. Both Node/docs jobs failed the
same unchanged monitor on a 31-record response. All 28 previous records remain
unchanged, three are added, and nine are unreviewed at that collection time.
Both 2,661-byte provider archives and their identical 9,802-byte JSON member
are independently bound to the original run/source/digests; all 22 reviewed
canonical hashes still match. The original two/four/six-ID files are unchanged.

At this checkpoint the monitor was unresolved. The source correction and
ordinary qualification gates remained open for all observed records. No fixed advisory
total, private-backport fix, new admission, new package execution or F05
transport-receiving conclusion follows from this documentation observation.
