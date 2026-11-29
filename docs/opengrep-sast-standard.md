# OpenGrep SAST pilot standard (20 November 2026)

This is a **provisional reusable GitHub Actions workflow**, not a universal mandatory check. It supports Python only at present. The tested standalone OpenGrep v1.33.1 Linux binary is pinned by upstream published SHA-256. The workflow checks that the scan directory is inside the checkout, runs synthetic positive and safe controls, and scans the complete selected tracked source directory using `--strict --error --config p/python --severity WARNING`.

## Usage

Consumers should pin the **full accepted commit SHA** of `.github/workflows/reusable-opengrep-sast.yml` in `edithatogo/repository-standards`. The caller uses `workflow_call` with `source_path` pointing at a relative directory; for example `tools` in a Python CLI repository. No external tokens or additional source uploads are needed. The workflow runs in the caller's read-only GitHub runner, retains findings locally in an ephemeral temp file, and prints only aggregate scan counts on success.

## Qualification limitations

The `p/python` alias remains a dynamic remote rule pack, exactly as in the prior Semgrep configurations. It is *not* a cryptographically frozen ruleset. Before making this a required check, independently reconcile rule IDs, parser/skip inventory, findings and rule redistribution rights. Scanner exit status, nonempty file inventory and JSON errors fail closed; it cannot establish that every semantic data-flow vulnerability is detected. Maintain CodeQL, Bandit, Gitleaks, dependency security and privacy gates. Do not treat this reusable workflow alone as evidence of runtime execution or full repository coverage.

Full-estate adoption, branch-protection changes and Rust/JS/TS profiles require separate qualified PRs. Existing CareOps and Neocam implementations are not overwritten. Semgrep migrations in `aegisarchive` PR #93 and `nlp-policy-nz` PR #368 remain independent until their exact-head checks and source provenance have been accepted.

## 30 November 2026 provenance and receiving-evidence reconciliation

**This is a read-only evidence reconciliation, not scanner requalification or
permission to enforce the pilot.** The reusable workflow, scan targets, rules,
permissions, controls and severity policy are unchanged.

### Engine, parser and rule identity

- The GitHub upstream `v1.33.1` tag points to commit
  `092c80faa0817840228349f93eff12a50fb9cf6b`. The published Linux
  `opengrep_manylinux_x86` release asset has SHA-256
  `46e8133cc490f9f50518061590ce2f6be5a08afaeda034471c0ceda4b3899808`.
  The shared workflow checks the downloaded executable against this digest and
  checks its version before execution. The upstream release also publishes
  detached signature/certificate assets, but **no independent signature
  verification, reproducible-build receipt, source-to-binary equivalence or
  separate Python-parser grammar/commit attestation was inspected** here.
  Immutable *executable bytes* are therefore supported; independent parser
  provenance is not.
- The configured `--config p/python` is a **remote, mutable registry alias**,
  not a pinned content digest or immutable rule-ID manifest. Successful
  execution cannot prove that a rerun would load identical rules; it also
  cannot establish one-to-one finding parity with Semgrep. Neither the
  effective rule-ID inventory nor a complete scanned/skipped-file manifest is
  retained in the repository's public receipts. These gaps remain held.
- OpenGrep's documented compatibility with Semgrep-format rules concerns rule
  syntax; it is not a demonstrated semantic, parser or finding-level
  equivalence for these particular source and rule revisions.

### Reuse-rights boundary

- The OpenGrep engine repository identifies **LGPL-2.1** as its software
  licence. This does not automatically license third-party rules bundled,
  referenced or retrieved separately.
- The [Semgrep Rules License v1.0](https://semgrep.dev/legal/rules-license/)
  permits internal use subject to its terms but does **not** permit
  redistribution or making those rules available as a service. The public
  `opengrep/opengrep-rules` archival licence also carries a Commons Clause
  condition. The effective origin and rights for **each resolved `p/python`
  rule** were not independently inventoried: these general documents must
  not be treated as proof that every fetched rule has identical terms.
- Do not copy registry rules into this public repository, package them for
  downstream consumers, publish rule contents or raw scanner findings, or
  claim a redistribution/service right without a per-asset provenance and
  licence determination. A future immutable snapshot requires a separate
  rights-cleared, independently reviewed change; none is authorised here.

### Existing execution and receiving compatibility

- The unmodified #154 workflow at commit
  `59a82e66216601bd07409aaeb0871a46753d6996` was called by
  [rcagent PR #200](https://github.com/edithatogo/rcagent/pull/200) at
  `287b94fce2fe2f7a860461db3e3d5e92954ec5a1`.
  [Retained hosted job 135855553779](https://github.com/edithatogo/rcagent/actions/runs/44607662431/job/135855553779)
  recorded **78 Python files scanned, 0 findings and 0 analysis errors**, with
  its existing synthetic scanner controls passing. This is successful
  *selected-source execution*, not evidence of whole-repository coverage or
  an immutable rule bundle. No new scanner runs, test fixtures or third-party
  scans were commissioned for this reconciliation.
- The original #154 head had eight successful checks and two expected skips;
  these are historical exact-head results, not new acceptance on current
  `main`. The receiving #200 head had 13 successful checks and two
  **cancelled** offline-security jobs; cancellation is not a pass.
- On 30 November the #154 PR remained open/draft, based on
  `4264e4056c3f7236e136edc05731d6017c28b09a`; current `main` was
  `586252ddf7e4b2ed46a3e0bf6f0f7796f5e3105a` (57 commits
  ahead of that historical base). No rebase, protected-check change,
  deployment or integration was performed. The current source branches
  do not include this workflow on `main`.
- No submitted independent PR review or receiving-owner acknowledgement was
  observed on #154 or #200. Actual acceptance remains blocked on that review,
  rights provenance, comparison with current base, and rule/parser inventory.
  Existing separate [T4/Archive #229](https://github.com/edithatogo/repository-standards/pull/229)
  and Aegis workstreams retain their own branches and owners; they are not
  modified or evaluated by this document.

Sources:
[OpenGrep v1.33.1 release](https://github.com/opengrep/opengrep/releases/tag/v1.33.1),
[engine licence](https://github.com/opengrep/opengrep/blob/v1.33.1/LICENSE),
[rule-archive licence](https://github.com/opengrep/opengrep-rules/blob/main/LICENSE),
and [Semgrep rules terms](https://semgrep.dev/legal/rules-license/).
