# Execution plan — Archetype-based verification and scientific reproducibility

## 28 December 2026 — receiving checks

The [public push results](../frontier_02_enforcement_20261113/merge-reconciliation-20261228.md#receiving-checks)
separate successful checks from failed, queued, cancelled and missing runs.
Collect fresh evidence on each affected head before closing its receiving gate.

## 20 December — typesetting receiving reconciliation

Central #555 received as `b1fbd86cbc62b0181ce3f5edd4b79a47009d1660`;
receiver #50 received as `aa9d3ee46570af9f33c8f3fa2f86aee01dbe43d3`.
The [current readiness record](../../../docs/typesetting-acceptance.md) and
[compact receiving evidence](typesetting-receiving-20261220.json) bind the
implementation, exact hosted source trees, current native bundles and remaining
F05/F07 gates. This is the existing F04 package; one integrator owns reception,
bounded writers update its records and fresh reviewers remain read-only.
Consumer implementation retains its separate thesis receiving boundary.

- [x] Reconcile mixed document/Python applicability, measured helper scope and
  actual provider observations while preserving document profiles and unknowns.
- [x] Resolve the seven maintenance/release/canonical classifications and
  published-artifact applicability through their maintained successors.
- [x] Preserve qualified compiler floors and exact build pins; current central
  Typst 0.15.1 and TeX Live 2026 native starter checks passed.
- [x] Re-observe the maintained receiver's thirteen required contexts, strict
  base and conversation checks, zero mandatory approvals and owner recovery.
  All thirteen contexts passed at `e8b3ddb`; historical donors remain separately
  scoped and are not all protected.
- [x] Qualify both schema-v1 native receipt paths at receiver revision
  `e8b3ddb98b334169e37d86593c427f81cdd5d6d5` using central `21c97b2` on
  Python 3.15.1. LaTeX consumes the hosted wrapper directly. Typst uses the
  unchanged producer's local re-export over 1,395 byte-identical hosted native
  inputs and the independently supplied 24-hour window. Producer exit 0 and
  consumer exit 1 preserve a consistent partial result: 1,397 linked artifacts,
  15 blocked and 36 unexecuted requirements. No renderer was re-executed.
  LaTeX retains sixteen linked artifacts, eighteen canonical cases and an
  uncollected metadata specimen. The original Typst invocation remains
  diagnostic, and the earlier interrupted export remains unsuccessful history.
- [x] Record native evidence under F04/F05/F07 and actual hosted reception:
  final/receiving central implementation jobs passed 3,402 tests with 79 skips;
  observed central `21c97b2` passed 3,703 tests with 87 skips on Python 3.15.1.
  Preserve the historical 3,335-test failed local result and its causal controls.

All six central governance conditions have evidence. Keep #5 open until this
reconciliation passes final candidate checks and is received through the
protected PR lane, then verify its final issue state. F04 and consumer UMTHESIS
#13/#22 remain open for the full
shared contract, institutional approval, accessibility, rights, independent
replay and artifact-bound published-release assurance. The observed same-toolchain
LaTeX PDF replay is byte-equal; it does not complete those broader gates. No
whole-track completion, donor retirement or frontier certification is recorded.

## 17 December — macOS policy verification

Reproduce the 21 failing modules on a clean commit with a private temporary
directory, a copied CPython 3.15.3 environment, Bash 5, GNU timeout and dpkg
on PATH. Isolate host Git defaults for synthetic fixtures. The recovery canary
compares installed source bytes with HEAD. Run the full gate from the repository
root after committing the candidate.

```sh
GIT_CONFIG_GLOBAL=/dev/null .venv/bin/python -B scripts/run_policy_gate.py --full --workers 4 --timeout 1200
```

The local budget accommodates 114 Conductor tests that took 481 seconds on
macOS. Keep the hosted timeout and full module selection unchanged. Verify
backup and restore through an aliased temporary root, reject foreign directory
identities and test both sides of the builder identifier length limit. Simulated
Linux collector inputs must still reject unsupported hosts. These checks confer
no native image qualification or release authority. Roll back the policy repair
as a unit if installed source, runtime or recovery checks regress.

## 16 December — F03 issue lifecycle verification

The [F03 delivery package](../frontier_03_managed_remediation_20261113/issue-lifecycle-20261216.md)
owns intake, worker and closure implementation. F04 verifies positive and
negative state transitions, durable replay prevention, whole-issue acceptance,
exact native receiving evidence and uncertain-write reconciliation. Retain the
existing completion-oracle tests. Fixture subprocesses do not qualify live
inference or unattended operation.

## Incremental deliverables
1. Define one-command verifier interface plus receipt schema versioning, exact commit/toolchain/dependency locks, command exits, test inventory, seeds, timeout/resource budgets, retries/quarantine expiry and artifacts.
2. Implement profile canaries: Python (ruff, basedpyright, pytest/hypothesis, bandit, pip-audit, vulture/scalene when justified); Rust (fmt, clippy, nextest, cargo-audit/deny, proptest, fuzz, sanitizer/Miri as applicable); Node, data, docs, LaTeX and Typst analogues.
3. Add property/metamorphic/mutation tests and non-circular Merkle evidence under existing track; use reproducible fixtures, golden references and numerical regression budgets for scientific consumers.
4. Establish tiered mandatory vs advisory status and CI cost ceilings, with no unbounded fuzz or expensive profiler in every PR.
5. Add known-failing/known-passing fixtures proving that a fabricated, malformed, stale or cross-commit receipt cannot pass.

## Implementation loop and review
For every numbered increment: define fixtures and negative controls, demonstrate failing tests, implement the minimum coherent change, run focused and full policy checks, perform independent automated security/behavioral review, fix findings, then verify hosted canary and exact-commit evidence. Update track status only after evidence; archive only after documented acceptance. Use scoped PRs, never force-push or bypass required checks.

## Owned paths (initial candidates; reconcile before edits)
- `schemas/verification-receipt.schema.json`
- `profiles/archetype-profiles.json`
- `conductor/tracks/bounded_execution_merkle_lineage_20261110/`

## Release gate
For each canary profile the same revision yields valid repeatable receipts; mutated/failing fixtures fail; resource/cost budgets are bounded; scientific correctness is not inferred from green infrastructure tests.

## Blockers and recovery
API forbidden, unsupported entitlement, unstarted runners, stale branch, unmerged consumer PR and nondeterministic test are explicit unresolved states. Maintain retry bounds and no-false-green accounting. Do not claim estate deployment when only central code passes.

## First bounded increment — 27 November 2026

Refs [#19](https://github.com/edithatogo/repository-standards/issues/19) and
[#192](https://github.com/edithatogo/repository-standards/issues/192).
Independent F04 source development is permitted alongside the held F03/F06
integration candidate. Do not alter #196 or enable live writes, automatic merges,
model-generated code execution, real PR replay, or estate rollout.

Add `scripts/verify_receipt.py` and `tests/test_verification_receipt.py` only
for the first semantic verification slice. Preserve the existing v1 schema and
producers. The opt-in offline verifier uses the already pinned fastjsonschema
dependency; it expects a receipt digest, exact repository and full commit SHA,
nonempty required-check inventory and explicit freshness cutoff independently
supplied by the caller from a trusted route.

```sh
python scripts/verify_receipt.py "$RECEIPT" \
  --sha256 "$TRUSTED_RECEIPT_DIGEST" --repository "$EXPECTED_REPOSITORY" \
  --revision "$EXPECTED_COMMIT" --require-check tests --require-check security \
  --not-before "$TRUSTED_FRESHNESS_CUTOFF"
```

Exit 0 means only that the receipt is structurally and semantically consistent,
matches its expected digest and context, and all listed checks passed. Exit 1
means a coherent nonpassing result; any failed check yields fail, otherwise any
skip yields partial. Exit 2 means invalid, unavailable, incomplete, stale or
inconsistent evidence. Duplicate keys and check names, missing required checks,
nonfinite numbers and substituted bytes fail closed. A passing result does not
authenticate a producer, independently verify underlying CI runs/artifacts or
grant any write/merge authority. A digest calculated from the same untrusted
receipt is not independent evidence. Artifact paths and evidence strings are
never opened or executed. Keep profile-specific gate discovery and signed
provenance/actual artifact verification separate.

Local TDD at main 7e4dcadc02130c79aa974927fd672b52c34e3aeb: missing-module
failure then ten focused synthetic tests passed, Python 3.13.5 and installed
fastjsonschema 2.21.2. The original schema blob
730561b4ffd2ab8790905f76b648eefcfc8c328f was independently reproduced.
Full repository clone was unavailable due to DNS; full pinned Python 3.15.2
policy suite and independent code/security review remain hosted gates.
Source qualification is not a consumer canary or estate deployment.
No change to the shared tracks registry in this increment: #155 already owns
that path. Track-local index and metadata carry the bounded status.

### Freshness-boundary refinement

The first #199 head f8fda810e9990f282de71d041c18fbf9f4c9c7d1 passed all eight
observed CI checks, [policy run 45987175880, job 140465668064](https://github.com/edithatogo/repository-standards/actions/runs/45987175880/job/140465668064)
reported 377 tests, 339 passed, 38 existing capability skips, and the exact-head
code review completed without findings. Additional local adverse cases revealed
three false accepts: sub-microsecond future evidence and unsupported precision
or invalid offset-minute notation passed the timestamp parser. Python datetime
must not silently truncate or normalize them. Require seconds with at most six
fractional digits and an offset bounded to valid hour/minute ranges. Exact
microsecond boundaries remain supported. Three red subcases became green;
all ten focused tests pass locally at the corrected bytes. The prior hosted
checks/review are historical; rerun the full policy suite and independent review
on the new head. Do not merge until current qualification is complete.

## 30 November 2026 — receiving checkpoint

#199 and #201 are merged; #202 synthetic lineage/metrics and #243 advisory validation efficiency are received. Prior pending-source descriptions above are historical. Actual consumer/profile and artifact qualification remain open.

[Full issue and programme reconciliation](../../merge-reconciliation-20261130.md).

## 4 December — avoid redundant validation before enabling affected-test selection

Refs [#19](https://github.com/edithatogo/repository-standards/issues/19), #192 and [F06 free-router extension](../frontier_06_agent_assurance_20261113/free-router-fallback-20261204.md). Initial measured-scope change retires the temporary catalogue qualification workflow after its successful earlier runner canaries and consolidation into the existing main-only surveillance producer. The ordinary PR policy gate remains unconditional, with full unittest discovery, community, privacy and security checks. The new producer runs only its focused free-router tests and public metadata observation alongside the existing Hub lane on the existing schedule/manual dispatch or relevant receiving-main changes. No new periodic test run or selective acceptance authority.

The F01 estate workflow currently repeats full policy unittest discovery on overlapping PRs. Do not delete that validation yet: branch-protection settings could not be read (403), and required-check enforcement and same-revision reuse have not been qualified. Measure exact job timings and required-check inventory; next qualify deduplication by proving the complete policy gate remains required for the same tested revision and the F01-specific schema acceptance remains independently required. Use the received advisory classifier for focused development and shadow comparisons, not to silently skip protected checks. Unknown, shared-resource, added/deleted, dependency, security, workflow or scope-ambiguous changes default to full validation. Compare selected/full outcomes on frozen negative controls, record coverage and actual savings, and require a reviewed promotion before changing mandatory acceptance.

**18 December candidate:** [required contexts, matching merge ref, timings and
negative control](../../../docs/advisory-validation-scope.md#18-december-2026--overlapping-f01-prs)
resolve the readback gap above. Retain independent PR schema execution and
full discovery before live collection. Review and hosted verification still
gate promotion; no general selective acceptance.
[CI diagnosis assessment](../../../docs/language-maintenance-assurance.md#ci-failure-diagnosis-keep-the-existing-recovery-path):
retain native recovery and compare any future diagnosis-only pilot against
existing failure intake. No agent installation, scheduler or write access.

## 4 December — actual native recovery boundary

See [F03 A02 native recovery](../frontier_03_managed_remediation_20261113/native-ci-recovery-20261204.md), #19/#192. #285 received; retain all mandatory gates. Restart a reviewed central startup failure only when independent provider metadata confirms no jobs were created. Actual failed tests and transaction/cleanup failures are not retried. One native request and fresh readback; distinguish a retry request, observed attempt and verified durable repair. No full-suite deduplication claimed.

## 6 December — research experiment evidence contract

Owner requests versioned experiment inputs, analysis pipelines, attempts and outputs for later papers, with BPMN 2.0, Mermaid and ER source diagrams. Reuse OncoReg-NLP T15 at 2f809f7da3286ce1f4dc257bd75d337543ea5bec and existing F04/two-tier lineage and research governance; no competing local experiment engine. [Standard](../../../docs/research-experiment-evidence-standard.md), [schema](../../../schemas/research-evidence-run.schema.json), [offline renderer/verifier](../../../scripts/research_evidence.py) and focused tests are a bounded central increment. Local Python 3.13.5 / fastjsonschema 2.21.2 RED import failure then 6/6 test methods passed, including tamper/withheld/missing diagram/duplicate JSON and graph cycle/identity cases. Exact tested blobs schema 2ff1768199004e1eed3ec912cf796f32fe82ea83, verifier 30895c12141120b407f42a925e98475a9b8499d8, tests 4829bb8368263dabdea8dc9f23995be5f5b81964. Full central hosted policy/receiving gate pending. Consumer rollout starts with Rare Venomics, OncoReg-NLP, Iatonoesis and map-racma-hhs; preserve their existing registries, versioned run histories, rights and scientific gates. No blanket enforcement or remote-writer activation; no claims of rollout or scientific acceptance. Refs #21 and #65. Exact pin and observed receiving evidence for every consumer remain outstanding.

## 6 December — duplicate-work reconciliation and preservation requirement

Historical coordination [issue #370](https://github.com/edithatogo/repository-standards/issues/370)
was identified at that readback; its later duplicate disposition is recorded below.
[#371](https://github.com/edithatogo/repository-standards/pull/371)
merged at `ac97bd72f449b82c1b9b8f82e6ce9f16d0bede92`; exact policy/schema/
verifier/test blobs remain present on current main `4bb0d01e413b74e9b60a61d2964e4ab5cbe81c9e`. Its hosted
policy, privacy, zizmor and CodeQL checks passed; unrelated estate publication
was skipped on the PR as intended. Inspect open PR #372 and recently merged
#365/#367/#368/#369: no overlapping standard paths. Retention work #365/#367
is complementary operational coverage evidence, not a second research standard.
Reuse the received F04 v1 envelope; retain the outstanding requirements under
#21, #65 and #118.
The owner additionally requires preservation of eligible input AND output
datasets on Hugging Face with immutable object revisions, hashes and verified
read-back. Extend the existing standard by reference from the scientific/native
and result-contract docs. Existing source/rights/identity/attempt controls apply;
no new writer, schema, workflow or dependency. The Rare Venomics canonical Hub
parent remains `3f1cb8e64d8e31e7e40773441ba6266714569d05`; prior write attempt
was denied, and the rechecked file inventory shows no new release. Keep this
consumer's transfer explicitly held, not published. The transferred requirements
remain open under #21 for
render/export qualification, claim-to-result mapping, exact archived witnesses,
consumer PR/receiving evidence and broader applicability. No blanket rollout
or claim of completed preservation. This is a documentation-only follow-up;
require current-base policy/privacy checks and normal protected integration.

12 December reconciliation: #370 is closed as a duplicate of #21, with research
tooling adoption retained in #65 and scientific consumer coordination in #118.
This administrative closure grants no consumer, preservation, provider or
publication acceptance; the historical receipts and remaining gates above stand.

## 9 December — language-aware maintenance and assurance

Refs #19, #63, #69 and #192. [Adoption standard](../../../docs/language-maintenance-assurance.md) consolidates earlier library assessments with the owner preference for pytest-gremlins, native/Hypothesis metamorphic relations, Scalene diagnostics and unprofiled pyperf regression measurement. Existing F04/F07 receipt, research evidence and scientific/native contracts remain authoritative. Initial executable scope is a new dependency-free synthetic metamorphic test module; preserve existing pinned producer and tests. Runtime/library, resource, independent review and consumer canaries remain open. No changes to existing required checks, write authority, dependency locks or scheduling. See the standard for acceptance sequence.

## 9 December — parsimonious pytest and plugin qualification

Extend the existing language-aware assurance standard in PR #400, refs #19/#63/#69/#192, with the [test selection and plugin policy](../../../docs/language-maintenance-assurance.md#parsimonious-python-test-execution). Reuse the received advisory scope classifier and rcagent testmon shadow runner; no second scheduler, test selector implementation, cloud cache or full-suite gate relaxation. Testmon is the preferred local candidate, pytest-impacted the static cold-CI challenger, native last-failed/failed-first the minimal debugging tools. Full-oracle negative controls and paired timing precede promotion. The preceding exact head 0ac509caec4469058b571532a69579de1b685718 passed all 10 hosted checks; policy job 148329461422 recorded 2,064 tests, 2,023 passed, 41 existing skips, including five metamorphic tests. New head requires fresh qualification. Disposable Python 3.13.5/pytest 9.0.2 native CLI negative controls passed; no third-party runtime or protected acceptance selection claimed. The prior plugin recommendations are recorded by capability; qualify only applicable locked consumers.

## 10 December AEST — observed selector, mutation and performance qualification

Refs #19/#63/#69/#192 and rcagent #125. PR #400 received at a396ba8926889e76471e4938ce382d394c28a20e; all 10 checks and five central metamorphic tests passed. See the [observed consumer evidence](../../../docs/language-maintenance-assurance.md#observed-rcagent-qualification-9-december-2026-utc) for actual synthetic selector misses, the earlier 3,320-test Testmon comparison, pyperf repeated unprofiled baseline, and the Docling mutation improvement from 21/25 to 24/25 kills with one unresolved instrumentation error. [rcagent #260](https://github.com/edithatogo/rcagent/pull/260) owns the receiving tests; its 19 focused hosted cases passed, but its protected full checks and review remain separate. Actual-suite expansion remains a separate branch-only job pending final readback. The corrected per-test branch/mutant-signature canary passed in rcagent run 48324805162: 13 nodes, one equal-arc group of three cases, all identical observed 25-mutant verdicts (three kills each, one entrypoint error); preserve each distinct invalid input shape. Diagnostic pytrace resolved the coverage 7.15.2 sysmon context limitation without changing ordinary coverage. No selector-only acceptance, deletion, provider activation, dependency rollout, or performance threshold. Preserve raw evidence references, distinguish expired artifact availability from source receipts, and use existing F07 measurement contracts.

## 10 December AEST — representative cohort and independent-runner assurance

Refs #19/#63/#69 and rcagent #125. PR #401 received at 50b76eca49a459139e2c2e2c9ef9dd90a01906e3 with all ten checks green. The previous whole-suite instrumented seed failed a Hypothesis deadline; keep negative evidence and ordinary deadlines. The fixed 104-test representative cohort completed with valid baselines and two independently witnessed source-edit regressions detected by both selectors; Testmon returned invalid empty success on static receipt change. New pyperf replicas on different CPU models warn against universal latency thresholds. Evidence-core 65/72 kills and seven survivors informed test-only rcagent #261. The exact receiving test follow-up at run 48328662567 passed 58 focused tests and killed all 72 mutants, with zero survivors/errors; exact-head full protected integration remains separate. Docling import-guard error independently reproduced, not relabelled killed. See updated [consumer evidence](../../../docs/language-maintenance-assurance.md#observed-rcagent-qualification-9-december-2026-utc). No new mandatory dependencies, selection authority, test deletion or weakened gate.

## 10 December AEST — paired performance policy and cross-language propagation

Refs #19/#63/#69 and consumer Voiage #1028/#1450/#1451, rcagent #125/#260/#261, MCHS #428/#435/#436. Add the small advisory paired latency evaluator with nine locally passing synthetic tests (Python 3.13.5); no mandatory workflow, gate or dependency change. Source-bound independent matched-runner cohort and external receipt/provenance verification remain required. Record observed mutation-guidance parity (20/20 identities), distinct Mutmut/Gremlins fault-class inventories and the native ED Julia relations. Voiage checks passed but GitHub reports blocked; rcagent dedicated offline-security still queued; MCHS parent conflict resolved with separate pending security patch. Reconcile using [the updated assurance standard](../../../docs/language-maintenance-assurance.md). Do not mark protected integration or estate-wide qualification complete.

## 19 December — comprehensive performance engineering

The [performance engineering work package](performance-engineering-20261219.md)
extends the existing profiling, research evidence and advisory paired-budget
components through actual consumer inheritance and sustained maturity. The
[shared standard](../../../docs/performance-engineering-standard.md) defines
measurement, correctness, resource and provenance boundaries. PE01-PE09 remain
open; this planning increment supplies no benchmark execution, numerical
acceptance, consumer rollout or frontier certification.

## 19 December — bounded runtime adapter implementation

Implementation extends WP-F04-PERFORMANCE-01 with
[scripts/performance_measurement.py](../../../scripts/performance_measurement.py)
and its failure-oriented tests. The adapter reuses the existing bounded process
transport and paired evaluator unchanged. It retains raw observations and exact
stdout artifacts, binds command/source/workload/attempt/block identities, detects
known parent Python instrumentation and reduces one runner block to one pair.
CPU/RSS, descendant containment, external instrumentation and provenance
authentication are explicitly outside this bounded adapter.

The first native exercise runs eight fixed short Python commands. It tests
receipt integrity without asserting a speedup. Full hosted policy, independent
review and receiving-main remain required on the final combined candidate.
The [usage contract](../../../docs/performance-measurement-adapter.md) identifies
scope and limitations. No profiler, mandatory performance threshold, new runner,
scientific admission or consumer pin is activated by this increment. PE02/PE07
receive only this bounded capability after observed gates; remaining PE01–PE09
work stays open.

- *26 December 2026 hardening receipt:* `#679` (`86f6a642`) PE02 `parse_pyperf_benchmark` / `validate_stage_coverage` / `assert_comparable_environment` helpers received independent review and Codex hardening fixes in [#686](https://github.com/edithatogo/repository-standards/pull/686) (`e039110f7c27d25cefc6933f58a1917d44af8589`, all PR checks green, WP3 re-review 0 High/Medium).
