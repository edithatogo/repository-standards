# Independent operational review: prompt qualification candidate

## Decision and scope

**No new operational source blocker was found in the inspected permission and authority boundaries. The package remains a source/evidence candidate, not a received, task-qualified, or deployment-ready implementation.** PR creation or a PR branch update remains held by the repository's explicit zero-spend review gate. Current-base integration, exact-head required checks and protected receiving also remain necessary.

This is a read-only operational review of the local Repository Standards (RS) candidate at `4c1b88264e91f63aa5bbf00896c5f1abe79ee483` and Models Lang (ML) base `8284121a5d3799e1cb4a7e7744a7d2eb3fa71fe2` with its working candidate changes. The parent integrator reported fresher RS main `ca34515...`; this review does not treat the old candidate's hosted run as evidence for a reconciled head. File references below are relative to `/workspace/scratch/68392748755f` and give exact starting line numbers.

Inspected repository instructions, public maintenance policy, workflow wiring, native admission controls, source metadata and retained receipts. Per the assignment, no model inference, actual annotation-agreement scoring, calibration fit, GitHub write, security exploit testing or source mutation was performed. Only this report was written. Mathematical and general software-method correctness belong to the other reviews.

## Open operational gates

### OP-1 — PR-event zero-spend control remains unknown

**Blocking PR events; not a defect newly introduced by this source package.** RS requires verification that automatic code/security reviews cannot consume paid credits before a PR event, including a branch update. Public Actions minutes and a repository ruleset do not establish this condition. ML's receiving-control observation explicitly records `automatic_paid_review_status: "unknown"`, `pr_event_allowed_by_repository_zero_spend_gate: false` and no native execution authority.

References:

- `repository-standards/docs/agentic-development.md:43` — verify repository identity/tips/open PRs and zero-spend automatic-review state; keep an unsubmitted branch when unknown.
- `models_lang/conductor/tracks/qualification-system_20261229/evidence/prompt-receiving-20261230/receiving-controls-20261230.json:173` — the unknown state and false authority flags.
- `models_lang/conductor/tracks/qualification-system_20261229/prompt-receiving-20261230.md:194` — correctly distinguishes ruleset observation from account-level paid-review controls and makes no PR/protected-merge claim.

Resolution: obtain an authorized, concrete observation of the relevant automatic-review/paid-credit controls before a PR event. Retain the existing hold if that observation remains unavailable. A source-only branch with no PR event is the documented interim boundary; this reviewer grants no publication authority.

### OP-2 — Old-head software success does not receive the reconciled candidate

**Blocking protected receiving.** The retained RS run is explicitly bound to source `4c1b882...`, tree `1561c0ca...`; its own receipt says `received_on_main: false` and `all_required_pr_checks_verified: false`. Reconciliation with fresher main and any subsequent source changes require applicable fresh checks and independent review of the resulting bytes. The F06 document already presents this run as bounded software evidence.

References:

- `repository-standards/conductor/tracks/frontier_06_agent_assurance_20261113/evidence/prompt-qualification-20261230/hosted-validation-52741679981.json:8` — source and tree binding.
- Same receipt at line 28 — native execution, task qualification, receiving and all-required-check flags are false.
- `repository-standards/conductor/tracks/frontier_06_agent_assurance_20261113/prompt-qualification-20261230.md:150` — historical hosted result and its limits.
- `repository-standards/docs/agentic-development.md:30` and line 62 — reviewed exact head, applicable hosted checks, remote comparison and fresh checks after a head change.

Resolution: reconcile the actual current base, review the final diff, run the prescribed RS and ML validation for those exact heads, verify all applicable hosted checks, and preserve resulting-tree receiving evidence. Preserve the original successful receipt as history rather than rebinding it to new bytes.

### OP-3 — The new corpus has no admitted native execution condition

**Blocking new model execution and scientific/deployment advancement; not blocking an additive source-only proposal.** ML's D03 workflow allows native execution only for an explicit first-attempt manual dispatch on public `edithatogo/models_lang` main with the fixed numeric repository ID. The executor additionally verifies that context and the frozen consumer revision/tree, and accepts only four exact ordered plan hashes. The candidate benchmark cannot be substituted into that old condition.

References:

- `models_lang/.github/workflows/d03-paired-development.yml:59` — native-job condition.
- `models_lang/training/decision_models/d03_wave.py:24` — frozen consumer source, runtime condition and expected context.
- Same module at line 35 — four immutable plan hashes; line 46 — context checks; line 65 — source checks; line 115 — plan checks.
- `models_lang/conductor/tracks/qualification-system_20261229/prompt-receiving-20261230.md:169` — same limitation is correctly stated.

Resolution: separately review and receive an exact new experiment condition, with its prompts, source/model/runtime identity, input population, token/resource limits and original receipts. Existing admission must remain unchanged.

### OP-4 — Agreement receipt and natural advisory delivery remain pending

**Blocking their corresponding acceptance claims.** The new agreement reporter is wired to Actions, but this inspection does not establish a successful hosted report for the final candidate. No actual corpus agreement metrics were computed locally. Natural scheduled dispatch has been observed for RS, while semantic execution/publication were skipped; ML's maintenance caller remains manual-only. Four successful schedule events cannot close the both-schedules advisory-delivery gate.

References:

- `models_lang/.github/workflows/offline-tests.yml:38` — hosted agreement invocation and artifact preservation.
- `models_lang/conductor/tracks/qualification-system_20261229/prompt-receiving-20261230.md:159` — hosted measurement/local-fixture separation.
- `repository-standards/conductor/tracks/frontier_06_agent_assurance_20261113/prompt-qualification-20261230.md:158` — bounded natural-dispatch claim and explicitly open delivery gate.
- `repository-standards/conductor/tracks/frontier_06_agent_assurance_20261113/evidence/prompt-qualification-20261230/cadence-observation.json:1012` — ML manual-only observation and false semantic/integration/mutation qualification flags.
- `models_lang/.github/workflows/local-agent-maintenance.yml:7` — only `workflow_dispatch`; default dry-run/write-branch inputs at lines 20 and 25.

Resolution: retain a report bound to the final Actions source and exact annotation bytes; separately observe eligible advisory workloads at both natural schedule opportunities, reporting skips, delivered work and resource use distinctly. The current prose is appropriately cautious.

## Controls that passed inspection

### Logical renderer and advisory calibration retain bounded authority

`repository-standards/scripts/issue_prompt_registry.py:60` requires the registry's execution flag to be false, binds implementation/historical compiler identities and rejects qualified variant states. `render_variant` at line 226 checks model-family compatibility; its result at line 279 declares logical rendering only and sets native-token verification, model execution, execution authorization, promotion authorization, policy application and write authorization to false. Adapter-required model families cannot silently use a supported renderer.

`repository-standards/scripts/issue_prompt_calibration.py:215` accepts a supplied model/checkpoint/runtime/task identity but does not authenticate it. Its artifact flags at line 249 remain experimental, unauthenticated and unauthorized for policy changes. Artifact validation enforces those values at line 266; evaluation returns `task_qualified: false` and `operational_policy_change_authorized: false` at line 388. These are advisory statistical interfaces, not model admission or operational-threshold installation. `repository-standards/docs/issue-prompt-calibration.md:74` correctly reserves empirical evaluation for a reviewed Actions condition.

### Offline workflow does not expand native or publication permissions

`models_lang/.github/workflows/offline-tests.yml:3` retains pull-request, main-push and manual source-validation triggers, with only `contents: read` at line 9, a public-visibility job condition at line 15, a bounded ten-minute standard runner, and credential persistence disabled at line 22. The added step invokes the local deterministic annotation reporter and uploads its output. It adds no model API, model asset download, inference runtime, schedule, repository writer or policy change.

The real annotation report is now recalculated on each normal offline-workflow event; it is descriptive evidence attached to the engineering gate, not a newly admitted native experiment or model-quality threshold. `models_lang/tools/prompt_reference_agreement.py:252` expressly reports self-declared independence limitations, no human validation, no task qualification, no native execution and zero model calls. The ordinary check command validates manifests and inert tests; it does not itself invoke actual-corpus agreement scoring (`models_lang/tools/check.py:121`).

### Receiving controls are present and correctly bounded

The retained ML ruleset observation specifies an active main-branch rule, PR requirement, zero ordinary required approvals, resolved threads and strict required `Offline validation`, `privacy-and-secrets`, `Analyze (python)` and `Analyze (actions)` checks. It also discloses that the owner can bypass. The RS observation has no bypass actors and says the current user can never bypass. Neither receipt asserts that the present candidate has been merged. See `models_lang/conductor/tracks/qualification-system_20261229/evidence/prompt-receiving-20261230/receiving-controls-20261230.json:22`, line 47, line 75 and line 160.

A direct file inventory and byte-binding check found **74 manifest entries, zero missing files, zero size/hash mismatches and no unlisted evidence files other than the manifest itself**. The manifest includes the receiving-control snapshot, local-validation receipt and preserved independent reviews (`models_lang/conductor/tracks/qualification-system_20261229/evidence/prompt-receiving-20261230/receiving-manifest.json:33`, line 45 and line 53). This verifies local receipt consistency, not live provider freshness, account billing controls or completed protected reception.

### Relevant models retain exact source pins without new admission

The seven decision-model entries named by the F06 matrix have full publisher revision pins and false qualification/licence-review flags in ML's catalogue. Qwen's existing RS manifest is also source-pinned and explicitly not admitted. This inspection verified stored pins and authority semantics, not fresh publisher authenticity or legal acceptance.

| Model | Stored revision | Exact file reference |
| --- | --- | --- |
| Liquid d1-2B BF16 | `8d1a2371d74692795ed438fef5c425f2978c80f0` | `models_lang/catalog/candidates.json:54` |
| Liquid d1-2B GGUF | `4a181094d1b6addfaa3a0956f78e7ab2aa406a0c` | `models_lang/catalog/candidates.json:198` |
| BaseLabs Bison | `bf8350b2c59eb6c36e95d02a2af870aec18724a7` | `models_lang/catalog/candidates.json:168` |
| BaseLabs Joey | `87eb48acc94c1ed7ebc7bff6c66ca326ce578bf9` | `models_lang/catalog/candidates.json:183` |
| BaseLabs Mammoth | `858aab610d4d124315ebf72d2f36c5e7341f758f` | `models_lang/catalog/candidates.json:212` |
| BaseLabs Elephant | `2e80345f1e41b2c1eaff8ae2538c0ac657210c44` | `models_lang/catalog/candidates.json:262` |
| Nemotron 3.5 Decision BF16 | `23d5cfcfa6df559b92b1d4be81c7d980055f829e` | `models_lang/catalog/candidates.json:312` |
| Qwen3-Reranker-0.6B | `e61197ed45024b0ed8a2d74b80b4d909f1255473` | `repository-standards/profiles/qwen-reranker-06b-manifest.json:4` |

The F06 compatibility matrix appropriately keeps checkpoints, hardware/runtime requirements and native score semantics separate (`repository-standards/conductor/tracks/frontier_06_agent_assurance_20261113/prompt-qualification-20261230.md:109`). Broad catalogue availability is not an execution queue or task-qualified cohort.

## Reviewed-byte snapshot

These digests identify the local files reviewed before any final integration refresh:

| File | SHA-256 |
| --- | --- |
| `repository-standards/scripts/issue_prompt_registry.py` | `5abcf852cb922179f0adc06b5e27ee3d7fd1d32373bc0b93fb970a9eb01adcfb` |
| `repository-standards/scripts/issue_prompt_calibration.py` | `d06fc925cdf5fd86a5c445eb3d0d2bb424e4fb9c277372e174db89353b71caa3` |
| `repository-standards/conductor/tracks/frontier_06_agent_assurance_20261113/prompt-qualification-20261230.md` | `5a7c1f1229a785e7e225d8c6b9d0e3edac3b45cd7983084600ddccf5e4d7074c` |
| `models_lang/.github/workflows/offline-tests.yml` | `fa0fd54eec2145e93ff2a645917b5c7c70a2c4424a99ffa7709e5efb0ea86e0b` |
| `models_lang/conductor/tracks/qualification-system_20261229/prompt-receiving-20261230.md` | `0bb1a93a14a287004f30a305647993547bf3936cea5b1e20c985b72fac2b28b7` |
| `models_lang/conductor/tracks/qualification-system_20261229/evidence/prompt-receiving-20261230/receiving-manifest.json` | `7029dc0629a46ff224e4344b600fb261a035df488e46c9b3a10c01a2de60d1a2` |

No change to scientific status, public write authority, paid-provider settings, required checks or native admission is recommended by this review.
