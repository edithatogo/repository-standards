# Post-integration reconciliation — 30 November 2026

Status: **central PR backlog cleared; operational qualification incomplete**.
Observed main: `37c733632899ee7d7269fbec432632c55b97800d`. At this readback all eight returned receiving-main
checks succeeded, no PR remained open, and exactly 55 issues remained open.
This dated checkpoint supplements the [programme roadmap](frontier-roadmap-20261113.md),
[execution reconciliation](estate-autonomous-engineering-20261129.md) and
[tracks registry](tracks.md). Existing track and issue owners remain authoritative.
It does not activate automation, grant a credential, register a runner, promote
a model, certify an estate or approve a release.

## What actually received

| PR | Receiving commit | Evidence/disposition |
| --- | --- | --- |
| [#126](https://github.com/edithatogo/repository-standards/pull/126), [#246](https://github.com/edithatogo/repository-standards/pull/246) | `6ddecb17fe1d1287e3bb48a23fac864228ba9214`; `4c0109ad019f1df03eb64403564576bd35e178ad` | Central offline profile and DLP corrections; source receipt only, not consumer or runner admission. |
| [#152](https://github.com/edithatogo/repository-standards/pull/152), [#159](https://github.com/edithatogo/repository-standards/pull/159) | `73a5aee92784a924cb8080b82f2765aa75dd2373`; `37c733632899ee7d7269fbec432632c55b97800d` | Historical experiment dispositions received; [Debian 13 record](tracks/offline_ai_security_rollout_20261111/debian13-reconciliation-20261130.md) preserves old source in history, newer runtime unchanged. |
| [#244](https://github.com/edithatogo/repository-standards/pull/244) | `e3e06a7505bec69b493159ca4fcda73bd05e8e41` | Actual rardecode v2.2.1 rebuild, 203 selected modules, 924/963 policy tests passed (39 declared skips); image controls and evidence collection passed. |
| [#154](https://github.com/edithatogo/repository-standards/pull/154) | `10b7d90677979485052575051b05bb958197e27e` | Pinned OpenGrep supplement and diagnostics/target correction received. Both entry points scanned 2/2 benign tracked files with 68 rules, zero errors/findings in [explicit-target job](https://github.com/edithatogo/repository-standards/actions/runs/46417124880/job/141842546737). No parser completeness or consumer deployment claim. |
| [#231](https://github.com/edithatogo/repository-standards/pull/231) | `e3ff1926406d798fab044017b216db9d362f7d89` | 33-path action update, 18 successful check records, two skipped, one neutral aggregate. Merged before final check completion at owner's direction; subsequent PR checks completed without failure. Actual postmerge estate/telemetry failures below are not erased by source checks. |
| [#222](https://github.com/edithatogo/repository-standards/pull/222), [#224](https://github.com/edithatogo/repository-standards/pull/224) | `52a7e9a8cf9c91c73026ef9ace091c520dd4b441`; `66f72c18a1b9f6f064ef0bfa812af8d8fbc9bbdf` | Consolidation and execution roadmaps received; no source migration, archive or operator activation implied. |
| [#199](https://github.com/edithatogo/repository-standards/pull/199), [#202](https://github.com/edithatogo/repository-standards/pull/202), [#243](https://github.com/edithatogo/repository-standards/pull/243) | `af84c5a0e32fae5632b162fa21d482e837c6ca23`; `b99a2cdc74a0159e95b379563db99e2cae9e3f5a`; `db274a8db0fdecb762ee41a0022003f2de8217ab` | Receipt consistency, synthetic lineage/metric contracts and advisory validation efficiency received. Actual producer/consumer evidence remains required. |
| [#196](https://github.com/edithatogo/repository-standards/pull/196), [#195](https://github.com/edithatogo/repository-standards/pull/195) | `33849dab733aa5826ec64d0e52ef13e300c1d866`; #195 closed unmerged | Replacement privacy/CPU benchmark checks passed; same public digest in SHA-256 manifest. The independently prepared timeout/hold correction did **not** receive. |
| [#155](https://github.com/edithatogo/repository-standards/pull/155), [#236](https://github.com/edithatogo/repository-standards/pull/236), [#169](https://github.com/edithatogo/repository-standards/pull/169) | `ebfc7631873b5545f59c419074519624be5e034f`; `90695c673d4f81e3091b0013ad30887106009fa1`; `5bae6aff4890312d4197344e3aaaad3c0b1cf13a` | Fuzz/Grype coordination and provisional FAIR registry receipts received; consumer acceptance separate. |

## First actionable work, ordered

1. **F06 / #192 — contain the received benchmark.** Receiving workflow still
   has plain timeout 180 and an enabled PR/dispatch model job. Its separate
   security receipt remains unavailable. Reuse existing review branch
   `review/f06-timeout-correction-20261129`, canonical
   [held correction](https://github.com/edithatogo/repository-standards/commit/2572c7b22b9fbd02a5c758e0bf90e59b5ce217c9).
   Reconcile current source with the validation-only hold, native timeout
   escalation and tests, then verify no model acquisition/inference on PR or
   dispatch while held. Do not automatically activate inference or perform
   another experiment. Distinct security, rights, runtime and held-out
   empirical evaluation remain separate.
2. **F01 / #16 / #24 — live inventory.**
   [Run 46426817332](https://github.com/edithatogo/repository-standards/actions/runs/46426817332/job/141876221931)
   passed source validation but failed at live collection with
   estate_credential_unavailable; publish-aggregate skipped. Securely supply
   dedicated read-only ESTATE_AUDIT_TOKEN in Actions settings, not chat; verify
   complete scope/pagination, unknowns, actual signed aggregate and publication.
3. **F07 / #69 / #192 — live telemetry.**
   [Run 46426817661](https://github.com/edithatogo/repository-standards/actions/runs/46426817661/job/141875793778)
   passed 29 focused tests, then provider metadata collection exited 2.
   It retained artifact 15383030340 (426-byte archive, metadata SHA-256
   `483a071fa79dc29c22681b4b884f1688534b29cd364a3e422799cb5ef318000e`).
   Contents not inspected in this checkpoint; recover and diagnose the actual
   bounded receipt rather than infer a particular failure or relax pagination.
   [Snapshot ingestion](https://github.com/edithatogo/repository-standards/actions/runs/46427059105)
   succeeded. [Scheduled catalogue run](https://github.com/edithatogo/repository-standards/actions/runs/46413799897)
   succeeded; [postmerge catalogue/attestation](https://github.com/edithatogo/repository-standards/actions/runs/46426817452)
   and [readiness](https://github.com/edithatogo/repository-standards/actions/runs/46426817694) succeeded.
   This establishes observed schedule execution, not recurring coverage,
   admitted models, or durable approved private storage/recovery.
4. **Offline security / #180.**
   [#244 image run](https://github.com/edithatogo/repository-standards/actions/runs/46423294515/job/141863700568)
   completed immutable source selection, actual image controls, SBOM and
   all-layer vulnerability evidence collection. Runtime/privacy inputs
   (111 leaves) matched receiving main at the #159 reconciliation. Retained
   artifact 15379329895 is not independently dispositioned here; qualify
   residual vulnerabilities and exact isolated host/runner, not just collection.
   Standards Check #131 merged (`cd3dcf0033494c6465d3f9400c2599c112367d8a`)
   with cancelled offline jobs; Paignia #78 merged
   (`646ea0048355b433e83fc21bf909173bed5612fa`) with successful offline jobs.
   rcagent #200 is open at `8dfd3f1cefc92070c8f8760bf8395c2023770b1f`,
   OpenGrep success, two offline jobs queued. Read back exact caller/runner
   contracts and never count merged-but-cancelled checks as passed.
5. **F02 then F03 / #17 / #24 / #192 — actual control-plane activation.**
   Native protection allow/deny and zero-human-approval canaries, then scoped
   App transaction, stale-base, idempotency, non-overwrite and compensating
   rollback on disposable repositories. Read-only inventory and local bare-Git
   transaction tests are received; apply remains fail-closed. No live writer
   before its prerequisite evidence.
6. **F04/F05 and consumer owners — verification and adoption.**
   Profile harnesses, actual release provenance, OpenGrep parser/consumer
   acceptance, Grype and fuzz campaigns, FAIR and scientific numerical/runtime
   qualification. Receive only exact applicable consumer receipts. Use
   existing tracks rather than launch another orchestration or scan service.
7. **F07 and estate hygiene — continuous improvement.**
   Approved private storage, recovery and retention, real maintenance outcomes,
   independent labels, measurable CI costs and false-green controls; refresh
   provider, product metadata, Scorecard and lifecycle backlogs after F01.
   Optional overlapping tooling pilots follow measured need, not a target count.

## Open issue reconciliation — all 55 identities

Disposition is deliberately conservative. Each row covers the listed actual
open issue identities; detailed acceptance is retained in each issue.
No issue is closed solely because source merged. Cross-repository observations
below are limited to checked public PR/head records and do not claim an
estate-wide audit. The Renovate-managed dashboard is not edited.

| Issues | Owner | Current disposition | Next evidence/action |
| --- | --- | --- | --- |
| [#1](https://github.com/edithatogo/repository-standards/issues/1), [#2](https://github.com/edithatogo/repository-standards/issues/2), [#3](https://github.com/edithatogo/repository-standards/issues/3), [#4](https://github.com/edithatogo/repository-standards/issues/4) | F01/F02 provider activation | Operator and live evidence | Read-only estate inventory; reconcile Renovate first runs, remove Dependabot only after proof, qualify actual Codecov ingestion and explicit N/A. |
| [#5](https://github.com/edithatogo/repository-standards/issues/5), [#6](https://github.com/edithatogo/repository-standards/issues/6), [#7](https://github.com/edithatogo/repository-standards/issues/7), [#8](https://github.com/edithatogo/repository-standards/issues/8) | Typesetting programme / F04/F05 | Partial source and consumer qualification | Both UniMelb compile lanes observed passing; Typst current-head privacy failure must be addressed. Verify publication/tag/compatibility controls and canonical registry status. |
| [#9](https://github.com/edithatogo/repository-standards/issues/9), [#10](https://github.com/edithatogo/repository-standards/issues/10), [#11](https://github.com/edithatogo/repository-standards/issues/11), [#12](https://github.com/edithatogo/repository-standards/issues/12), [#13](https://github.com/edithatogo/repository-standards/issues/13), [#14](https://github.com/edithatogo/repository-standards/issues/14), [#15](https://github.com/edithatogo/repository-standards/issues/15) | Product metadata / F01 / community bootstrap | Auditor and central/shared/starter source received; broader estate incomplete | Refresh authenticated metadata census, prioritize genuine gaps, distinguish rights/version/citation decisions and logging applicability; no invented metadata. |
| [#16](https://github.com/edithatogo/repository-standards/issues/16), [#23](https://github.com/edithatogo/repository-standards/issues/23) | F01 registry and profile inventory | Source qualified; live collection blocked | Supply scoped read credential through Actions settings; inspect complete census, unknowns and schema-valid signed receipt. |
| [#17](https://github.com/edithatogo/repository-standards/issues/17) | F02 enforcement | Central controls received; risk-tier canaries outstanding | Exercise native allow/deny, zero-approval and recovery behavior on disposable canaries; do not infer protection from YAML. |
| [#18](https://github.com/edithatogo/repository-standards/issues/18), [#40](https://github.com/edithatogo/repository-standards/issues/40) | Community bootstrap / F03 | Nine-repository source scope received | Verify effective inheritance and exact consumer adoption of managed files, not just template publication; keep estate-wide issue open. |
| [#19](https://github.com/edithatogo/repository-standards/issues/19) | F04 verification | Receipt consistency, attestation and efficiency increments received | Independent profile-specific harness and actual artifact/consumer acceptance; measure full vs incremental correctness. |
| [#20](https://github.com/edithatogo/repository-standards/issues/20) | F05 supply chain / Grype | Central source and bounded scanner controls received | Qualify each consumer's actual immutable release candidate, SBOM, provenance, residual vulnerabilities and rollback. |
| [#21](https://github.com/edithatogo/repository-standards/issues/21), [#65](https://github.com/edithatogo/repository-standards/issues/65), [#118](https://github.com/edithatogo/repository-standards/issues/118) | Scientific ecosystem / F04 | Central contracts; consumer qualification not established | Recheck owner-linked first-wave implementation and dependency/installed numerical evidence; FAIR/research publication remains separate. |
| [#22](https://github.com/edithatogo/repository-standards/issues/22) | F01 lifecycle / consolidation | Delivery map #222 received | Verify canonical status, actual consumers, rights, compatibility and restore; no automatic archive. |
| [#24](https://github.com/edithatogo/repository-standards/issues/24), [#192](https://github.com/edithatogo/repository-standards/issues/192) | F03/F06 | Read-only and synthetic source accepted; live write/model gates open | Receive existing benchmark containment correction without new inference; complete authenticated inventory, remote App transaction/rollback and risk canaries before enabling apply. |
| [#25](https://github.com/edithatogo/repository-standards/issues/25) | F04/F05/F07 innovation | Attestations, source contracts, coverage/fuzz and metrics increments received | Collect actual production receipts; prioritize failure recurrence, complete provenance and comparable resource evidence. |
| [#30](https://github.com/edithatogo/repository-standards/issues/30) | F07 / OpenSSF badge | External evidence required | Evaluate exact badge questionnaire and verifiable owner assertions; no badge award from source files. |
| [#54](https://github.com/edithatogo/repository-standards/issues/54), [#55](https://github.com/edithatogo/repository-standards/issues/55), [#56](https://github.com/edithatogo/repository-standards/issues/56), [#57](https://github.com/edithatogo/repository-standards/issues/57), [#58](https://github.com/edithatogo/repository-standards/issues/58), [#59](https://github.com/edithatogo/repository-standards/issues/59), [#60](https://github.com/edithatogo/repository-standards/issues/60), [#71](https://github.com/edithatogo/repository-standards/issues/71), [#72](https://github.com/edithatogo/repository-standards/issues/72), [#73](https://github.com/edithatogo/repository-standards/issues/73), [#74](https://github.com/edithatogo/repository-standards/issues/74), [#75](https://github.com/edithatogo/repository-standards/issues/75) | Scorecard parent and repository-specific children | Historical findings; per-repository remeasurement required | Central Scorecard workflow succeeded on current main. Refresh each child with actual latest report and accepted risk exceptions; check donor/lifecycle status for corpus-nz-hansard without archiving. |
| [#61](https://github.com/edithatogo/repository-standards/issues/61), [#62](https://github.com/edithatogo/repository-standards/issues/62), [#63](https://github.com/edithatogo/repository-standards/issues/63), [#64](https://github.com/edithatogo/repository-standards/issues/64) | Free tooling by archetype / F02/F04 | Baseline source and reusable workflows exist; consumer coverage not established | Map current profile controls and live canary evidence to each acceptance checklist; avoid duplicate tool rollout. |
| [#66](https://github.com/edithatogo/repository-standards/issues/66), [#67](https://github.com/edithatogo/repository-standards/issues/67), [#68](https://github.com/edithatogo/repository-standards/issues/68) | Optional public tooling canaries | Unqualified / low priority | Only pursue if a genuinely incremental, free, bounded signal is demonstrated; do not enrol or configure external services without owner approval. |
| [#69](https://github.com/edithatogo/repository-standards/issues/69) | F07 metrics | Synthetic aggregation and signed ingestion received; live telemetry failed | Recover exact failed coverage artifact and classify exit-2 cause; qualify approved private persistence, recovery and independently measured outcomes. |
| [#70](https://github.com/edithatogo/repository-standards/issues/70) | F02 tooling policy | Free-by-default policy; explicit exclusions not reverified | Reconcile current exclusions, sunset review dates and justified exceptions; avoid paid/trial adoption by default. |
| [#76](https://github.com/edithatogo/repository-standards/issues/76) | F01/F03 deduplication | Open; no verified closure guard | Use existing advisory ledger and issue identity; implement deterministic duplicate detection and dry-run review before any closure. |
| [#115](https://github.com/edithatogo/repository-standards/issues/115) | Renovate bot | Operational dashboard; not manually closed | Keep existing schedule and approval boundaries; review major upgrades separately from security fixes. |
| [#167](https://github.com/edithatogo/repository-standards/issues/167) | FAIR rollout | Central registry #169 merged; 12 consumer PRs still open | Resolve linked owner-specific source, security and rights holds. No optional FAIR score as release gate. |
| [#180](https://github.com/edithatogo/repository-standards/issues/180) | Offline AI security rollout | Central source and bounded image evidence accepted; runner/consumer holds | Review residual image findings; verify exact runtime/runner availability and actual per-consumer executions. |

### Consumer-specific readbacks

- FAIR #167: central #169 received; Voiage #1388, Kairos #416, Tobac #195 and
  Lifecourse #59 remain merged. Twelve originally held PRs are still open:
  Searchright #833, Rareburden #389, GFJD #272, Mars #252, Syspop #29,
  Atlas #878, NHRA #36, ee_trd #11, DNZ #72, Legislation #145,
  Healthpoint #115, microsim_oa #5. Existing issue-specific owners and access
  holds remain; no new per-PR run qualification asserted.
- Typesetting #6: historical UniMelb LaTeX run 30616910096 failed and Typst
  run 30616816535 passed. Current LaTeX main
  `7b074b88a2aaab1a67a77cfd1cbed9dbee2c34fd` has nine successful check
  records, including [compile](https://github.com/edithatogo/unimelb-thesis-template-latex/actions/runs/46314321644/job/141507597187).
  Typst main `5bad406d03a098e1002aee7cbe776a47158fb77e` has all four
  [compile jobs](https://github.com/edithatogo/unimelb-thesis-template-typst/actions/runs/45198605967)
  passed, but [privacy job](https://github.com/edithatogo/unimelb-thesis-template-typst/actions/runs/45409681784/job/138499775214)
  failed. Keep the full hosted CI criterion open.
- Community bootstrap: [publication receipt](tracks/community_bootstrap_20261115/publication-20261115.md)
  now records all nine merged PRs and successful observed head checks.
  Wider issue #10/#18/#40 coverage and effective inheritance stay open.

No track-wide exit is marked complete without its own actual evidence.
