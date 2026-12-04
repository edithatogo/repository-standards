# Evidence-linked maintenance completion — 4 December 2026

Refs #19, #192, #283; F03/A02 and F04 verification. Reuse the existing estate reconciliation schedule and bounded native GET transport. The machine-readable [reviewed source criteria](completion-criteria.json) connect exact issue checklist wording to a reviewed PR head, specific source paths, named PR workflow jobs and receiving-main push workflow jobs. The initial scope is central source acceptance only; a merge alone is insufficient. Existing whole-issue, track, deployment, model, writer and operational gates remain independent. No new service, database, credential or schedule.

## Linked source-acceptance tasks

- [ ] Admit a reviewed registry entry using the existing schema and archetype (Rust plus research/data controls, proposed high-risk; keep unknown settings explicit). Do not infer active ruleset, coverage, or release.
- [ ] Receive completion-only conflict observer triggers with verified source checks; measure estate adoption and run savings separately.
- [ ] Receive the native CI recovery worker with verified source checks; actual retries, provider qualification and activation remain separate.

The unchecked track boxes are intentional: the first scheduled or receiving-run report must independently verify the evidence before proposing a change. The first two issue boxes record already verified receiving facts; the third remains open pending #286 reception. A report must not be interpreted as a whole-issue completion or a recommendation to close any issue. Record the specific acceptance criterion and retain all unmet criteria.

## Implementation and safety

`scripts/maintenance_completion.py` reads its fixed manifest and track from the exact checked-out main revision, confirms the native current main before and after collection, and holds unmerged, changed-head or non-ancestor PRs. It compares tracked regular-file Git object identities at the reviewed PR head, merge commit and current main. For each named workflow, it checks native repository ID, workflow ID and path, event, exact SHA, latest run and required jobs (including attempt and job SHA); it rejects missing, failed, skipped, ambiguous or changing evidence. A bounded complete listing is required; overflow holds. This is criterion-specific evidence, not a complete branch-protection, independent-review or operational qualification claim. The pilot deliberately holds if a squash-merged PR head is not present in local Git history or if an expected source file has subsequently changed; refresh reviewed criteria rather than weakening that check.

Only unique exact checkbox lines can become proposals. Proposals bind the observed issue identity, update timestamp and body SHA-256, or track revision and body digest. No raw issue body, provider logs, private repositories, external inference, source changes, issue mutation, closing or merge authority. An already recorded criterion is a no-op. The separate completion job in the existing six-hourly estate workflow has only read permissions; artifacts contain the explicit criterion disposition, evidence run IDs and bounded proposals. A successful observation job does not establish that every criterion is verified. Actual execution of an issue or track update must later use a qualified writer, fresh body/revision preconditions, exact-line change and independent readback; any ambiguous or stale outcome is held.

## Validation and receiving gates

TDD: initial missing-module RED, then 7 focused tests green; additional wrong job SHA, wrong job attempt and changing-run regressions reproduced three failures before correction. Final 10 focused tests passed locally (Python 3.13.5), including workflow permission and trusted-checkout boundaries. Exact tested blobs: source 8326dc160202b84f97de0229011c3c1ba9a1c1ff, tests 6f7f7e18f82b266834572cd656b7083b0b64ae38, workflow 02eee427947c6f5b668247cc0a751fb54648c764. Native REST response shapes and existing job identities were inspected on #284/#285; this is not live execution of the new adapter. Full pinned hosted policy, independent review and receiving-main report remain required. Next use the report to qualify a narrow evidence-bound checklist writer; do not grant arbitrary issue closure or claim full autonomy.

### Review correction

Removed unused Path import after automated review. All ten focused tests passed again on Python 3.13.5; exact corrected source blob f6e9a3eced8960b2e1303c70d2c3b047258c6497. No behavior changed. New exact-head hosted checks remain required.
