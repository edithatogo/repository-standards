# OpenSSF alert #9 follow-up — 16 December 2026

This follow-up resolves the implementation and evidence gaps in the saved 73% application for [project 18037](https://www.bestpractices.dev/en/projects/18037/passing). It is prepared against received source `ece689c342512afd7ab6bb92de06a99a2c073f65` and the accompanying changes. The application must be saved only after the source is received; this document does not claim that the external badge or alert has already changed.

## Result of the review

The [complete 67-answer proposal](evidence/best-practices-application-follow-up-20261216.json) contains **58 Met, 3 N/A and 6 Unmet** answers, with no unknowns. All 43 mandatory criteria are supported (41 Met and two N/A). Final review identified and repaired SHA-1-only source admission before this conclusion. Native Git SHA-1 interoperability is an explained SHOULD exception. The five Unmet suggestions concern universal SemVer, release tags for every delivery, whole-project branch, input and functionality coverage, maximum warning strictness and complete current-runtime dynamic-analysis delivery evidence. They are explicitly considered, without invented attestations.

## Changes made

- Added the [interface reference](../../../docs/interface-reference.md), including 8 Actions, 19 reusable workflows and 16 root schemas, and [release/source-delivery notes](../../../docs/release-notes.md) for both component tags and current received changes.
- Added read-only source-quality CI. The original 469-file Python census had 171 warnings; PR #517 added three Python files and two further warnings. PRs #520 and #518 each added one unused test import; #518 also added two Python files. PR #522 added one sort-key lambda warning. All 176 have been corrected; mechanical corrections bring default Ruff to zero without suppression. All 11 shell scripts pass ShellCheck. The [warning receipt](evidence/source-quality-20261216.json) records tools, hashes and negative controls.
- Enforced actual RSA modulus length of at least 2,048 bits and explicit RS256-compatible padding. All 25 credential tests passed. The [cryptographic reference](../../../docs/cryptographic-controls.md) documents TLS, hashes and Git interoperability honestly.
- Refreshed two npm evidence hashes and one current offline policy-input hash affected by the mechanical source edits. Historical source/runtime receipts and qualification flags remain unchanged.

## History and applicability

The [completed public-history receipt](evidence/public-vulnerability-history-follow-up-20261216.json) covers 511 issue/PR records, 1,400 discussion comments and 254 inline comments, with every discussion-comment count reconciled. It distinguishes owner-commissioned maintenance from external intake, retains late August integration dates, and records actual responses to automated update proposals. The current official private-report overview is empty; the earlier owner statement is dated, and no fresh private attestation is invented.

The [main-alert inventory](evidence/alert-dispositions-follow-up-20261216.json) records 38 fixed, six false positives, one mitigation and one solo-maintainer policy disposition. Only the Low badge alert remained open at the initial observation. A closed state is not automatically a fixed vulnerability; the ledger preserves each disposition. The stale PR-only URL-classification alert is distinguished from current main.

All 50 dependency findings were received in [PR #516](https://github.com/edithatogo/repository-standards/pull/516): 39 High and 11 Moderate, with no Critical entry. The [advisory-to-remedy ledger](../../../security/dependabot-remediation-20261216.json) binds their corrections. The held Debian image retains its 85-CVE review ledger and release restriction. The supported Dapane hosted route is a distinct immutable lineage with required installed-byte backport dispositions; zero Dependabot findings are not treated as proof of a vulnerability-free image.

Actual Atheris campaigns remain historical evidence. Five verifier/schema/harness/build sources match their packaged-source receipt, while the current builder and fastjsonschema lock differ. The optional dynamic-analysis answer stays Unmet pending complete applicable current-runtime delivery evidence. Confirmed dynamic findings and their corrections are evaluated separately.

## Changed answers

| Criterion | Previous | Proposed |
| --- | --- | --- |
| `documentation_interface` | ? | Met |
| `release_notes` | ? | Met |
| `release_notes_vulns` | ? | N/A |
| `vulnerability_report_response` | ? | Met |
| `build` | ? | Met |
| `warnings` | ? | Met |
| `warnings_fixed` | ? | Met |
| `warnings_strict` | ? | Unmet |
| `crypto_keylength` | ? | Met |
| `crypto_working` | ? | Met |
| `crypto_weaknesses` | ? | Unmet |
| `crypto_pfs` | ? | Met |
| `vulnerabilities_fixed_60_days` | ? | Met |
| `vulnerabilities_critical_fixed` | ? | Met |
| `static_analysis_fixed` | ? | Met |
| `dynamic_analysis` | ? | Unmet |
| `dynamic_analysis_unsafe` | ? | N/A |
| `dynamic_analysis_fixed` | ? | Met |

## Validation and receiving boundary

The initial complete local policy run executed 2,846 tests. It exposed one stale catalog hash (two tests), one uncommitted-source identity check, and seven failures/errors caused by this environment's denied Unix sockets or relocated isolated Python runtime. The catalog repair passes all 18 focused tests; the source-identity test passed after committing the candidate. No assertion, gate or historical receipt is weakened to make those checks pass. Hosted policy and CodeQL on the actual candidate remain required.

Independent reviews found no blocking issue in the signer, mechanical AST changes, exact source hashes, pinned workflow or documented interface census. The publication citation check passed; automatic approval review rejected the local PDF build when the compiler attempted an external asset download whose request had not been verified. The rejection is retained and was not bypassed. Prior exact-source hosted build successes establish existing build routes, not a new-candidate success.

The integrating PR body records the actual candidate, required check conclusions, receiving commit, public application readback and alert result. Existing F01/F03, offline image, model, credential, durable-runner and consumer-adoption gates remain separate.

## Concurrent integration

[PR #517](https://github.com/edithatogo/repository-standards/pull/517) was received at `fa66ebd53c18d3272e21f7f3481c1dafac09d3d3` during this work. The candidate was rebased onto it. The overlapping GitHub adapter retains its additive GET pagination behavior and our unused-import cleanup. Two further default Ruff findings in the newly received security-alert code/tests were corrected mechanically; all 16 focused native-security tests passed. The earlier full-history census is explicitly a dated observation at its recorded baseline, not a claim that no later PR exists.

## Final source-admission correction

Independent review rejected a broad minimum-hash claim and identified three real admission paths. Conductor now streams referenced Git blob content into SHA-256 and compares independently captured checkout and symlink bytes. Both conflict assemblers read back the actual bounded blob and require exact equality with their proposed bytes. Native IDs remain protocol locators; an interoperability explanation does not waive a mandatory minimum. The three modules pass 153 tests, including nine new controls and four controls that failed before the repair. The existing 128 MiB aggregate limit and a shared 30-second native-read deadline remain enforced. The actual 1,855-file committed source tree passed in 7.272 seconds at local checkpoint `46f58b54107c8773252cb1721146f79907ec33da`, within the unchanged 30-second native-read deadline. The clean detached checkout kept its interpreter outside the source tree. The development checkout containing its private virtual environment had correctly reached the pre-existing all-file snapshot limit; no limit was relaxed.

The subsequent [PR #519](https://github.com/edithatogo/repository-standards/pull/519) was received at `c94109daaf7cecf29c678c6184d954aa08aa47a6`; the candidate was cleanly rebased again, preserving its bounded native-status diagnostics. All 17 affected security-alert tests and the complete Ruff scope pass. The full local policy run on the reviewed source checkpoint executed 2,885 tests in 303.660 seconds, with 68 optional skips and only the seven stated executor limitations (six failures and one error). No non-environment failure remains. Fresh hosted full-suite qualification on the published PR head is still required.

## First hosted candidate and final reconciliation

[PR #524](https://github.com/edithatogo/repository-standards/pull/524) at `31cb6005674a00061f8aeafecdec889a60c72971` passed the hosted policy gate: 239 modules, 2,886 tests, zero failures, errors, crashes or timeouts, and 68 optional skips. Python/ShellCheck source quality, Actions/Python/JavaScript/Rust CodeQL, npm distribution security and the publication workflows passed. The exact-head Codex review reported no findings. These observations are bound to that candidate, not to a later head.

Its privacy scan reported four occurrences of two file hashes as generic API keys. Independent review recomputed both matched SHA-256 values and all 58 original source overrides. The receipt now labels its source identifiers with an explicit `sha256:` algorithm prefix, preserving every decoded value. Scanner configuration, rules, suppressions, trusted policy and action pins remain unchanged. The failed head and job are retained in the warning receipt; the unmerged PR is rebuilt with a branch lease so obsolete metadata formatting is not brought into the receiving history.

[PR #520](https://github.com/edithatogo/repository-standards/pull/520) subsequently landed at `401a34fa053f3766e99a7e64db928c0dcc02692d`. Its F05 workflow and template are preserved; all 40 focused supply-chain tests passed. The interface reference and source census are reconciled, and one unused test import is removed. Fresh hosted checks are required on the final published head before merge or external application submission.

The next received change, [PR #518](https://github.com/edithatogo/repository-standards/pull/518), landed at `bf60d09842daf88a7eaed8601d1c9e9cc1a9d0fe`. Its bounded-execution API, two-tier lineage schema and detailed contract are now indexed. The 19 central workflows still expose 55 inputs; the root schema census is 16 and tracked Python census is 474. All 29 focused bounded-execution/lineage tests passed, with one unused test import removed. The intermediate published head `9c7f9799f2d51ebf302981f1b7e75670a7837170` passed 2,893 hosted policy tests and the unchanged privacy scan (zero secret findings, 74/74 files examined with no identifier blockers), as recorded in the warning receipt. Those outcomes remain bound to that head; the integrating PR records the final-head and receiving results.

GitHub required another branch update after [PR #521](https://github.com/edithatogo/repository-standards/pull/521) landed at `15010236bfbdd7cc43628dbb823dea893a097b2c`. Its read-only innovation-boundary implementation and test logic are inherited unchanged. All 24 focused tests passed and default Ruff remained clean; the Python census is now 475. The intermediate head `9702586d9626ee98ac264ecbf9b96747201d95c6` passed 2,913 hosted policy tests, all four CodeQL analyses, privacy scanning of 75/75 files with no blockers, source quality and npm checks. The interface reference indexes the added boundary contracts while preserving their runtime-readiness limits. Final receiving and external-save evidence remain in PR #524.

The subsequent required update incorporates [PR #522](https://github.com/edithatogo/repository-standards/pull/522) at `4f35f01b43d916e3a5b6205d242b5988324cecbe`. Its expanded F02 enforcement contracts, schema, blockers and offline ruleset simulation are preserved, with one assigned lambda mechanically replaced by an equivalent local sort-key function. All 49 focused tests pass. The interface reference links the new enforcement-policy standard and documents its public contract without implying live ruleset activation.

[PR #523](https://github.com/edithatogo/repository-standards/pull/523) subsequently landed at `9551fb291a8b335848addee3ab5cdcd45b57e4a2`. Its starter maintenance is inherited unchanged. The focused module reports six tests: five passed and one explicitly skipped because pytest is absent from the hash-verified stdlib policy interpreter; native starter execution remains the catalogue workflow's responsibility. Default Ruff is clean across the resulting 476 Python files. The interface index now includes the optional local `make test-fast` target while retaining full verification and CI. The preceding candidate `de1297edc8bec64794e0f2ed4ebb050ffa0a6606` passed 2,942 hosted policy tests across 240 modules, with zero failures, errors, crashes or timeouts and 68 optional skips, together with all required, CodeQL, source-quality, privacy, npm and publication checks. Final receiving results remain bound to the integrating PR's actual head.

## Receiving npm failure and corrected verification contract

Candidate `a5fefe4a44b02595e5b9b8de852ce92e8145277d` passed 2,948 hosted policy tests across 241 modules with zero failures/errors and 69 explicit skips, all required and CodeQL checks, privacy, source quality, native starter catalogue and publication gates. Its [npm verification job](https://github.com/edithatogo/repository-standards/actions/runs/49775016185/job/153343238441) failed because an intentionally rejected installation left a package manifest behind. The preceding checks established exit status 1 and `EINTEGRITY`; the failure did not demonstrate acceptance of the corrupted integrity value. The verifier, lock, manifest and workflow at that point were byte-identical to the preceding successful candidate.

Independent inspection of pinned ssri 14.0.0, pacote 22.0.1 and Arborist 10.0.5 found streaming extraction before the final digest check and best-effort rollback. The exact filesystem cause in the failing hosted run remains unknown because its child-command receipt was not uploaded. One bounded local run of the unchanged verifier passed all 13 checks, confirming that the residue assertion was not a reliable contract. The corrected verifier retains exit-code and `EINTEGRITY` requirements, requires unchanged project inputs and absence of the successful-installation lock, and records residual files without executing or reusing them. It passes all 14 current native checks on Node 26.15.0. Sixteen focused distribution/generator tests and default Ruff pass. This is a substantive verification-contract correction, separate from the original lint cleanup; npm archives, dependencies and production runtime source remain unchanged. The workflow now retains the JSON command/observation receipt even on failure. The original failed run and historical successful receipts remain recorded, and fresh hosted qualification is required on the final integrating head.
