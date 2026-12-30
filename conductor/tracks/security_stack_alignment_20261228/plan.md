# Plan — deterministic security stack alignment

## Delivery and receiving boundary

The initial coherent package is **SEC-00**, a Conductor planning update based
on main `a5f4bb000798775117aa7d6b9354da4fbdaf5738`, observed 28 December 2026
(Australia/Brisbane). The assigned session integrator owns only this track's
five files plus the new links in `conductor/index.md` and `conductor/tracks.md`.
Independent agents review read-only; each implementation surface keeps the
incumbent owner in [the specification](spec.md).

The initial observation of open PRs #722 and #723 found no overlap with these
seven planning files. PR #723 subsequently merged into
`06cbb4d763719f0ef00ea22b519c9f496482b8de`; its five F03/maintenance files are
preserved unchanged in this candidate's integration base. PR #722 remains a
separate privacy correction. The audit retains its original source revision.
Re-observe main, candidate and open PR paths before each publication or
integration step. Do not copy unfinished historical checkboxes into new
success claims.

The checklist below records coordination and handoff acceptance. Linked
capability metadata owns source and operational readiness; this track does
not independently promote it. Related tasks share a candidate when their
ownership, acceptance and rollback boundaries permit it.

## SEC-00 — incorporate the accepted audit

- [x] Receive the source-bound gap analysis, ownership contract and three-phase
  plan after local Conductor checks, independent review, applicable hosted
  checks and protected receiving. Record the receiving commit before changing
  `received_on_main`; the full track remains in progress.

Received with producer PR #734 at
`367159d31d912fcb034ee1bd8387b00f7dee035a`; the source-bound hosted receipt
records the passing required policy and CodeQL checks. Historical local socket
failures below remain unchanged.

Validate the seven planning files with the qualified Python 3.15.1 runtime and
the installed locked Conductor submodule. Preserve the existing registry
narrative rather than replacing it with a full canonical render.

```sh
.venv/bin/python scripts/conductor_runtime.py check --track security_stack_alignment_20261228
.venv/bin/python scripts/sync_conductor_views.py --root . --check --format json
.venv/bin/python scripts/agent_preflight.py --changed-only
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
```

Before any PR event, follow the existing public-write procedure: verify that
automatic code/security reviews cannot spend paid credits. If provider
settings cannot be observed, retain the reviewed candidate branch without a
PR. This is separate from public Actions eligibility and zero required human
approvals. Source preparation and independent review can proceed meanwhile.

The 28 December live read also found CodeQL workflow `456482806` manually
disabled while default-branch ruleset `29688322` still requires
`Analyze (actions)` and `Analyze (python)`, alongside `policy-gate`.
F02 must reconcile actual check production and eligibility before protected
reception; do not use the owner's bypass or delete required checks to accept
this planning package. A source-only pass cannot resolve that live mismatch.
The subsequent [receiving observation](phase1-receiving-20261228.md) identifies
the active dynamic/default CodeQL producer and successful required contexts;
the earlier disabled-workflow observation does not establish absent protection.

### Planning validation observation — 28 December 2026

The locked Conductor installation and selected context passed, and the native
view audit found 24 tracks, zero malformed metadata and zero registry drift.
Independent review identified a privacy-retention ambiguity; the corrected
specification explicitly preserves raw-report deletion and path sensitivity.

The broad policy run using Python 3.15.1 and the original audit-base runtime
executed 4,250 tests in 250.048 seconds: 4,124 passed, 123 capability skips,
two failures and one error. All three unsuccessful cases are in
`test_offline_dlp_socket_contract`; a separate unbound AF_UNIX socket creation
returned `PermissionError` / `EPERM` before any bind. Preserve those failures;
do not weaken the tests. Planning text was finalized during that run, and
the integration base then advanced through #723. That local gate run did not
pass and does not attest the final candidate or hosted reception. Rerun
the complete gate on the final source in an environment supporting the
required socket behavior; current-base focused/preflight results are separate.

## Phase 1 — deterministic static baseline

### Implementation candidate — 28 December 2026

The owner's subsequent instruction, **Implement the first phase**, authorizes
the existing integrator to extend this candidate with the producer and root
integration paths described in
[`docs/security-static-standard.md`](../../../docs/security-static-standard.md).
This supersedes the initial planning-only path reservation for this package.
No consumer is automatically repinned or marked received.

Main advanced through privacy PR #722 and the separate maintenance planning
PR #724; both are preserved. Consolidated PR #730 now owns the former
#725–#729 maintenance changes, including root `.pre-commit-config.yaml` SHA
pins, managed zizmor delivery, `source-quality.yml`, and the existing reusable
OpenGrep workflow. Those paths remain incumbent-owned. The new frozen Python supplement
uses a separate profile and the new root `security-python.yml` caller;
it does not replace the legacy registry gate or assert equivalent coverage.

The producer now supplies locked acquisition, offline profile execution,
bounded native output, qualified target coverage, a shared normalized report
and SARIF adapter, a local composite, root workflow wiring, and CodeQL merge
group scope. Gitleaks/Presidio retain their existing scanner and pin ownership.
The shared adapter accepts only qualified value-free summaries; it does not
invent Gitleaks coverage or expose private scanner results.

Source implementation and independent review are distinct from full native
policy acceptance, the live disabled-CodeQL setting, protected reception,
automatic-review billing verification, and downstream producer-pin admission.
SARIF upload is an explicit public-repository adoption switch after alert-owner
migration review; local policy and report artifacts do not depend on upload.

See the [Phase 1 implementation receipt](phase1-implementation.md) for the
source-bound network-denied native runs, resource observations, 59 passing new
security tests, passing preflight and retained full-suite socket failures.

### Current receiving increment — 28 December 2026

The [F06 receiving record](../frontier_06_agent_assurance_20261113/plan.md#30-december--reconcile-received-source-and-queue-receiving)
records the verified root Python caller update from #837, received through
[#838](https://github.com/edithatogo/repository-standards/pull/838) on `df3b5b84`.
The existing SEC-11 review scope and enforcement settings are unchanged.

The owner's instruction to proceed with the remaining work continues the same
package. Main `7cdbc4c4f70373f30a456c1395487bf3a6c62e47` contains received #730
and #731. A native three-way merge into the published Phase 1 candidate preserves
both maintenance and security Conductor entries; no implementation path conflicts
were present. Existing root hooks and managed-template changes are now received.

Authenticated settings inspection established no automatic Copilot review
rulesets and all displayed credit-consuming code/security review features Off.
CodeQL default setup is active and supplies the required checks; the advanced
workflow remains disabled. The [current record](phase1-receiving-20261228.md)
binds these observations and separates local failures from hosted acceptance.
Neither branch protections nor review settings were changed.

The producer is now received through PR #734 at
`367159d31d912fcb034ee1bd8387b00f7dee035a`, with all 31 reviewed changed files
byte-identical on main. Its hosted policy gate ran 4,331 tests: 4,206 passed,
125 skipped and no failures or errors, including all six unchanged socket tests.
The subsequent main scan covered 133 workflow and 658 Python files; the PR
merge scan covered 133 and 654 respectively. These source inventories are
recorded separately in the [hosted receipt](phase1-hosted-qualification-20261228.json).

Actual consumer `edithatogo/.github` is received through PR #21 at
`99483b2f0b115efd4159716118772520dcda62c5`, pinned to the received producer.
All five hosted checks passed; verified reports covered 7/7 workflow and 1/1
Python targets with aggregate-only output. Its received tree matches the
reviewed candidate. Managed/starter delivery is received through PR #737 at
`b77851470729891974eff7c8d11f18d86f6fba5b`. Its reviewed head and tested merge tree
match the received tree, and all 26 changed files retain their reviewed bytes
and modes. The final hosted policy gate ran 4,407 tests: 4,282 passed, 125 skipped
and no failures or errors. Both static profiles, required CodeQL contexts and
all seven native starter jobs passed. The [receiving record](phase1-receiving-20261228.md)
binds these exact-source checks and verified report archives.

Separately, the final seven generated starters passed all 28 network-denied component evaluations with
complete coverage and repeatable JSON/SARIF. This is component evidence only;
see the [starter receipt](phase1-starter-qualification-20261228.json). Keep
optional SARIF publication off until alert ownership and category migration are
qualified; sanitized artifacts and the local gate remain usable meanwhile.

**SEC-10 is the first implementation package.** Complete the ownership and
input contract before changing scanner behavior. SEC-11 and SEC-12 depend on
SEC-10; starter adoption depends on their qualified producer and consumer
evidence. F02 integrates policy changes with the relevant tool owner.

- [x] **SEC-10 — scanner ownership and input identities.** Reuse existing
  profiles and pin validation; add only a compact shared ownership/profile
  contract and lock where they remove duplicated facts. Declare target
  selection, exclusions, rule rights, tools/rules/configuration digests,
  acquisition/evaluation separation, report contract and resource budgets.
  Demonstrate coverage and missing-input behavior with inert fixtures.
- [x] **SEC-11 — align existing checks.** Pin the actual zizmor executable and
  disable online audits for the offline profile. Freeze and qualify OpenGrep
  rule bytes and wire a root caller only after coverage and finding disposition
  review. Keep Gitleaks/Presidio as the secret/PII owners. Wire bounded ast-grep
  rules; reconcile the Harden-Runner ban and existing exception before rollout.
  Treat pinact as maintenance assistance under existing pin validation.

  **Completed for the selected scoped route on 29 December 2026.** Producer
  [#745](https://github.com/edithatogo/repository-standards/pull/745), actual
  [pilot #22](https://github.com/edithatogo/.github/pull/22), and protected root
  [#748](https://github.com/edithatogo/repository-standards/pull/748) are received.
  Root receiving commit `ecabd8845a35d7e42a0f9b131dbbd5e6f03758fb` preserves the
  reviewed/tested tree. Its hosted full policy gate passed 4,357 tests with
  125 skips and no failures or errors; the enrolled scan retained all 150
  observations, with 97 exact reviewed WARNING/ERROR occurrences and zero
  unresolved WARNING/ERROR findings. The [receiving receipt](phase1-admission-receiving-20261229.json)
  binds both consumers, their immutable producer and their actual hosted
  evidence. The earlier checkpoints below retain their historical prerequisites;
  legacy registry replacement, optional alert publication and broader adoption
  remain separate work.

  The deterministic baseline, root callers, ast-grep enforcement, optional
  pinact and preserved privacy ownership are received in PR #734. SEC-11
  remains open for the legacy `p/python` coverage comparison and finding
  disposition needed before its replacement or the frozen supplement's
  promotion. Advisory qualification does not disposition individual findings.

  The [29 December follow-through](phase1-followthrough-20261229.md) supplies
  a source-bound prospective comparison and specific triage. Both rule sets
  completed the same 663-file inventory offline, but the 151-rule current
  registry capture and 68-rule MIT supplement are not equivalent. The new
  capture is restricted-licence comparison input, not an admitted open-source
  replacement. Retained artifacts did not recover historical registry bytes.
  Nine optimization-sensitive verification checks are corrected; exact
  dispositions, an admissible replacement and consumer qualification remain
  required. Preserve this open marker and the incumbent blocking gate.

  The [exact-review continuation](phase1-exact-review-20261229.md) adds opt-in
  evidence validation without filtering findings or changing policy. A complete
  immutable GitLab/Qodana source comparison establishes an MIT upstream reference:
  all 68 detection projections match, with metadata-only differences in 66 files.
  This supplies neither additional coverage nor transferable native dispositions.
  The [native reference qualification](../opengrep_sast_20261120/evidence/native-reference-qualification-20261229.json)
  subsequently completed both immutable sources on 666 Python files with all
  68 rules and no errors or skips. The reference repeated its complete native
  finding inventory; the two sources agree only after excluding metadata from
  151 of 154 native identities. The legacy coverage decision, independently
  admitted exact findings and receiving-consumer qualification remain required
  before promotion or replacement.

  PR #743 is received at `be560f40014cc32f41c1f798d3c9074213bddea0`.
  The [admission continuation](phase1-admitted-python-20261229.md) carries the
  remaining scoped promotion work: an independently reviewed producer catalogue,
  explicit finding policy, complete observations and actual consumer receiving.
  The existing advisory defaults and legacy callers remain unchanged until
  their own enrollment is qualified.

  The selected Phase 1 completion route is explicit enrollment of the root and
  existing `.github` pilot in the qualified MIT Python policy. This is a bounded
  prospective coverage decision. Historical registry parity and replacement of
  the existing `p/python` gate remain held with the OpenGrep owner; they are not
  prerequisites for the independently qualified scoped supplement. Close SEC-11
  only after producer receiving and both actual enrollment receipts, with that
  distinction preserved. Other languages, optional alert publication and broader
  rollout retain their own acceptance gates.
- [x] **SEC-12 — common reporting and pilot reception.** Extend existing
  evidence helpers with the smallest shared report/SARIF adapter needed.
  Distinguish findings from execution/coverage failures, redact secret/PII
  material, and evaluate policy independently of upload or scanner exit quirks.
  Qualify one consumer and then managed starter pins; retain old pins until
  receiving evidence supports replacement.

  The report contract, root hosted artifacts, actual consumer and managed/starter
  reception are qualified and recorded in the current receiving record. Optional
  code-scanning publication is a separate adoption condition and is not needed
  for the artifact/local reporting route.

### Concrete Phase 1 file plan

Paths marked **new** are proposed implementation files, not delivered controls.
Use an existing equivalent if the incumbent confirms it already satisfies the
contract. Every implementation PR reserves only its actual files.

| Unit / owner | Create or update | Result and acceptance evidence |
| --- | --- | --- |
| SEC-10 / F02, scanner owners | **New** `profiles/security-scanners.json`, `tooling/security-scanners.lock.json`; existing scanner profiles and manifests | One explicit owner per surface; immutable executable/rule/configuration identities and reviewed licence groups; offline missing-input failure |
| SEC-11 / F02 | `.github/workflows/zizmor.yml`, `managed-files/templates/zizmor.yml` | Exact analyzer version, explicit offline mode and qualified rule/target scope; workflow/action/starter YAML covered |
| OpenGrep owner / held legacy replacement | `.github/workflows/reusable-opengrep-sast.yml`, `profiles/opengrep-sast-pilot.json`, selected `opengrep/` manifests | Replace dynamic `p/python` resolution only after its separate coverage/disposition admission; preserve the legacy gate while Phase 1 qualifies the scoped MIT supplement |
| SEC-11 / F02 with OpenGrep | `.github/workflows/security-python.yml` | Root callable scan with explicit workflow-YAML exclusions and stable check identity; preserve separate privacy and workflow owners |
| SEC-11 / F03, F05 | `tests/test_workflow_pin_coherence.py`, `.pre-commit-config.yaml`, selected starter hook configs | Check binary/container/rule identity beyond SHA-shaped action references; pinact supplies reviewable maintenance diffs without another alert source |
| SEC-11 / F02, F03, offline owner | `ast-grep/sgconfig.yml`, selected `ast-grep/rules/`, `.github/workflows/searchright-workbench-privacy-qualification.yml` | Invoke applicable repository rules; resolve the existing Harden-Runner policy conflict through one reviewed decision |
| SEC-11 / F02 | `.github/workflows/codeql.yml`, relevant existing enforcement profile | Reconcile disabled workflow state and required check applicability; establish an eligible optional profile without silently removing required protection |
| SEC-12 / F07 with scanner owners | **New if needed** `scripts/security_reports.py`, `schemas/security-scan.schema.json`, `.github/actions/security-report/action.yml`; focused report tests | Bounded, versioned, value-free report plus SARIF projection; stable identities, invocation/coverage status and independent gate |
| SEC-12 / Privacy | `scripts/privacy_guard.py`, `scripts/privacy_scan.py`, `scripts/secrets_scan.py`, `privacy/local-hooks.md` where interface changes are necessary | Preserve source-bound reviewed exceptions; no matched values, snippets or low-entropy hashes in public output; same policy in local and CI entry points |
| SEC-12 / template owners | `managed-files/manifest.json`, affected `managed-files/templates/`, `templates/*/.pre-commit-config.yaml`, affected starter caller files and documentation | Producer pin first, then observed pilot and starter reception; local hook installation instructions; rollback to last qualified pin |

### Phase 1 acceptance

Identical verified source/tool/rule/configuration inputs must produce identical
normalized results with evaluation network access unavailable. Fixtures must
distinguish clean results, findings, malformed/missing reports, unsupported
languages, parser skips and acquisition failures. Verify redaction with inert
secret/PII markers, including sensitive path names, and ensure sensitive input
never reaches public SARIF. Preserve temporary raw-report deletion.

Measure cold/warm elapsed time, peak RSS and peak disk against the specification.
Retain `contents: read` for scanning; upload permission belongs to an eligible
separate presentation step. Do not create duplicate CodeQL/Opengrep or
Gitleaks/TruffleHog blocking rules without a reviewed coverage boundary.
Resolve CodeQL's observed disabled state with live enforcement/readback;
source YAML alone cannot establish that the required check runs.

## Phase 2 — supply chain and reachability

Start after the shared identity/report contract is qualified. The Grype and
F05 owners can prepare their separate input and release contracts in parallel.

- [x] **SEC-20 — dependency snapshots and scope.** Select one primary source
  dependency owner per ecosystem; enable OSV only where it adds coverage.
  Freeze OSV/Grype database identities, freshness policy and archives; preserve
  original results. Record lockfile and built-inventory differences explicitly.
  Do not claim call-analysis reachability in strict OSV offline mode. Unknown
  reachability remains unknown; OpenVEX requires source/artifact-bound evidence,
  an owner, review and expiry/reassessment before suppression.
  The [29 December implementation record](phase2-dependency-snapshots-20261229.md)
  records the additive Grype acquisition/offline evaluation package, received
  through PR #756 at `a824946529fa8974674e766c24b847bfa9bcc821`. The
  [receiving receipt](phase2-dependency-receiving-20261229.json) binds the reviewed,
  hosted-tested and received tree, two network-denied evaluations, verified
  compact evidence and the passing 4,614-test full policy gate. Existing source
  audits retain ownership; conditional OSV activation, consumer rollout and
  release acceptance remain separate. Completion is for this selected central
  capability, with reachability/completeness unknown and no VEX suppression.
- [ ] **SEC-21 — artifact transport and release trust.** F05 first fixes the
  missing cross-job build-artifact transport: immutable artifact ID, digest,
  download verification and no rebuild after scan. Produce one canonical Syft
  inventory and qualified SPDX/CycloneDX outputs, with duplicate uploads removed.
  Verify signature bundles against explicit signer/builder/trust identities.
  Migrate the legacy SLSA template through the current upstream migration
  contract; do not claim a SLSA level merely because an attestation exists.
- [ ] **SEC-22 — connected governance and consumer reception.** Keep full
  Scorecard collection in its connected metadata job, with reviewed publication
  settings and category-specific action. Retain offline local report/gate use
  without paid GitHub code-scanning entitlement. Qualify release consumers and
  signing permissions separately from source acceptance.

Public keyless Cosign signing depends on online identity/signing services.
Strict offline signing needs a separately managed local key and release trust
profile; pre-fetched trusted bundles can support offline verification. Do not
make gitsign, cloud signing, a signing secret or `id-token: write` mandatory
for ordinary PR scans. Keep F05's existing held release gates intact.

## Phase 3 — specialized, applicable profiles

- [ ] **SEC-30 — configuration scanning.** Qualify Trivy configuration checks
  on the three observed Dockerfiles; select Checkov only when an actual IaC
  framework and additional rule coverage justify it. Disable overlapping
  secret/package/workflow frameworks in these profiles.
- [ ] **SEC-31 — existing test and PII qualification.** Preserve the bounded
  receipt-replay lane and record retained corpus/builder/input identities;
  distinguish repeatable replay from nondeterministic exploration. Optional
  local Presidio NLP models need locked assets, measured coverage and separate
  resources. General Nuclei deployment and new fuzz campaigns are outside this
  planning package and require a separate scoped decision.
- [ ] **SEC-32 — runtime applicability and runner ownership.** Evaluate
  Tetragon or Falco only for maintained runtime/host templates with an actual
  operator. Assess kernel/privilege compatibility and operational cost before
  deployment. Harden-Runner remains conditional on the reconciled repository
  policy, supported runner and a verified no-paid-service profile.

## Downstream impact and rollback

| Addition | Secrets / permissions | Runner and expected impact | Rollout boundary |
| --- | --- | --- | --- |
| Phase 1 CLI static tools and local hooks | No new user secret; CI `contents: read` | Linux x64 baseline; separately qualify other platforms. Target warm aggregate <=5 min, <=4 GB RSS, <=2 GB added disk | One consumer before seven starters; installation and actual execution recorded |
| Common reports and optional SARIF upload | Add `security-events: write` only for eligible upload | Small report processing; artifact/local fallback for forks or unavailable entitlement | Preserve existing check names and one alert owner; reject incomplete scan receipts |
| OSV/Grype and Syft | No scanning secret; acquisition access depends on inventory/DB source | Separate jobs and frozen verified caches; pilot target <=10 min with measured DB/image disk cost | Ecosystem/artifact-specific adoption; archive old snapshots for replay |
| Signature/provenance job | Trusted release OIDC or separately provisioned signing key | Separate connected signer; offline verification only with qualified trust material | No PR signing credentials; release qualification remains F05-owned |
| Scorecard | Read metadata; existing optional upload/publication permissions | Connected scheduled job; never counted as offline source scanning | Native metadata observer, no aggregate score as sole merge gate |
| Trivy/Checkov or model/runtime profiles | Conditional; host sensors need operator privileges | Separate measured job/host; config target <=3 min; models/sensors not default starter overhead | Enable only for an applicable surface and a qualified operator |

All timings above are planning targets, not observations. Preserve the overall
4 CPU / 16 GB / ~10 GB envelope, including unpacked caches and images. Roll back
implementation through the same owned candidate or protected revert, restore
the last qualified consumer pin and retain failure evidence. Never turn an
unavailable scanner or missing report into a passing required check.
