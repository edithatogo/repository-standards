# Implementation plan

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
