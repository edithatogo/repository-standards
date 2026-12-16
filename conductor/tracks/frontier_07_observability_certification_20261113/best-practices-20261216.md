# Best Practices application reconciliation — 16 December 2026

**Proposed status: 45 Met, 1 N/A, 18 unknown and 3 considered SUGGESTED Unmet. A passing badge is not yet supported.**

This source-bound review starts from the [12 December application](evidence/best-practices-application-20261212.json) and preserves all 67 questions. It reviews project-owned source at [`7a7eb98f4990025a811124fead870a51d6d165db`](https://github.com/edithatogo/repository-standards/commit/7a7eb98f4990025a811124fead870a51d6d165db) and the separately received native GitHub check observations. The [new machine-readable application](evidence/best-practices-application-20261216.json) is authoritative for the proposed answers below; the [historical report](best-practices-20261212.md) is unchanged.

## External record and receiving status

The integrating agent inspected [project 18037](https://www.bestpractices.dev/en/projects/18037) on 16 December. The public page remained at 0%, its name was Unknown, and its update reflected the 12 December creation. The previously reviewed 41 Met / 23 unknown / 3 Unmet answers were not saved. Form suggestions are not evidence of persistence. This report author did not repeat that authenticated browser observation.

Source integration, saving the answers and public readback are separate actions. At preparation time the new answers are proposed, `reviewed_answers_saved` is false, and no passing badge or alert closure is claimed. Historical owner knowledge and response evidence remains limited to its stated 12 December date and June–December interval; it has not been silently extended.

## Five changed answers

| Criterion | Previous | Proposed | New basis |
| --- | --- | --- | --- |
| `crypto_password_storage` | ? | **N/A** | Owned source and documented entrypoints contain no external-user password authentication store. |
| `crypto_random` | ? | **Met** | Secure APIs cover inventoried security-relevant nonce paths; non-cryptographic names and serials are separately classified. |
| `static_analysis` | ? | **Met** | Actual CodeQL execution on all 30 sampled PR heads; corrected FLOSS applicability interpretation. |
| `static_analysis_common_vulnerabilities` | ? | **Met** | Executed CodeQL plus documented Python security-query capability. |
| `static_analysis_often` | ? | **Met** | Actions and Python succeeded before every merge in the bounded 30-change sample. |

No other answer changes. Current source improves the interface/build inventory and narrows several unresolved questions; it does not establish every historical release or vulnerability response.

## Corrected criterion interpretation

The [official passing criteria](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true) and [criteria discussion](https://www.bestpractices.dev/en/criteria_discussion) govern these answers. Availability of FLOSS static-analysis tooling determines applicability; the actual analyzer may be proprietary. Running analysis and fixing its confirmed exploitable findings are separate claims. Dynamic execution, memory-unsafe-code applicability and timely correction also have separate criteria. Local deliberate-hang and image-attestation requirements remain local qualification requirements. Vulnerability release notes concern the project results rather than dependency-only vulnerabilities.

MUST answers need supported compliance or permitted N/A. SHOULD criteria can be unmet with their required justification, while SUGGESTED practices must be considered. The optional Unmet answers are retained honestly; changing them is not a prerequisite to resolve the actual mandatory unknowns.

## Received static-analysis evidence

The [native GitHub packet](../../evidence/code-scanning-20261216.json) records the 30 newest first-parent commits at the source revision, their distinct merged PR heads, check suites and individual language checks. The observed commit interval is `2026-12-15T11:30:05Z` to `2026-12-16T06:42:09Z`. The [code-scanning ledger](../../code-scanning-remediation-20261216.md) owns the separate Scorecard diagnosis and alert disposition.

| CodeQL language | Succeeded | Succeeded before merge |
| --- | ---: | ---: |
| actions | 30/30 | 30/30 |
| python | 30/30 | 30/30 |
| javascript-typescript | 30/30 | 30/30 |
| rust | 30/30 | 29/30 |

PR [#446](https://github.com/edithatogo/repository-standards/pull/446) merged at `2026-12-16T06:18:57Z`; Rust completed at `06:19:39Z`, 42 seconds later. Its recognized security suite had an accepted neutral conclusion before merge. The application relies on actual successful Actions/Python analysis before all sampled merges, and does not claim that every language completed before every merge.

The successful checks establish execution and observed frequency. They do not establish zero findings, every past production release, complete query coverage or remediation of all confirmed exploitable vulnerabilities. `static_analysis_fixed` therefore remains unknown. The packet retains the original provider URLs and timings; its complete collection digest is recorded in the new application.

## Owned cryptography and authentication scope

The census selects 497 tracked source files at the reviewed commit using the explicitly recorded language suffixes. Counts, the reproducible content-manifest digest, excluded gitlink commits and exact source-file identities are retained in the JSON application. Gitlinks and upstream packages were not recursively audited. The [interface/build index](../../../docs/delivered-interfaces-and-builds.md) links the credential, worker, local-socket, scanner and starter routes used to interpret that census.

The source and route review found no external-user account/password store. The [audit broker](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/estate_audit_credential.py) accepts an existing token or App key and requests an installation token; the [DLP broker](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/security/dlp_socket.py) uses a privately owned Unix socket. The [offline profile](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/docker/README.md) invokes bounded tools without network access. This basis supports password-storage N/A for the documented project-owned product, not every service an upstream dependency could expose in another configuration.

### Located secure random generators

| Source | Generator | Purpose |
| --- | --- | --- |
| [scripts/audit_community_bootstrap.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/audit_community_bootstrap.py) | `secrets.token_hex(8)` | private atomic report filename |
| [scripts/inventory_private_store.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/inventory_private_store.py) | `secrets.token_hex(12)` | private staging SQLite filename |
| [scripts/merge_conflict_external_check.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/merge_conflict_external_check.py) | `secrets.token_hex(16)` | owned isolated-check container identifier |
| [scripts/nli_model_load_canary.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/nli_model_load_canary.py) | `secrets.token_hex(16)` | owned canary container identifier |
| [scripts/merge_conflict_remote_transaction.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/merge_conflict_remote_transaction.py) | `secrets.token_hex(16)` | bounded transaction branch nonce |
| [scripts/nli_asset_snapshot.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/nli_asset_snapshot.py) | `secrets.token_hex(12)` | asset-snapshot temporary name |
| [scripts/issue_lifecycle_worker.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/issue_lifecycle_worker.py) | `uuid.uuid4().hex` | worker request identifiers |
| [scripts/conductor_cycle.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/conductor_cycle.py) | `uuid.uuid4().hex` | atomic cycle-state temporary filename |
| [scripts/decision_cpu_research.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/decision_cpu_research.py) | `uuid.uuid4().hex` | bounded research container name |
| [scripts/runtime_isolation_canary.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/runtime_isolation_canary.py) | `uuid.uuid4().hex` | runtime-isolation canary container name |
| [security/offline-ai/docker/qualify_image.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/docker/qualify_image.py) | `uuid.uuid4().hex` | offline qualification container name |

Python documents [secrets](https://docs.python.org/3/library/secrets.html) and [uuid4](https://docs.python.org/3/library/uuid.html#uuid.uuid4) as secure random mechanisms. Randomness does not replace file ownership, exclusive creation or container identity checks. The deterministic [property-test fixtures](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/tests/test_identifier_properties.py) and [Rust test-module timestamp](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/clients/rust/src/lib.rs) are test data. No project-owned cryptographic key generator was found; existing-key signing is delegated to OpenSSL.

### Other production identifiers

The census also contains the following naming mechanisms. They are explicitly retained in the inventory and are not represented as secure random generation:

| Source | Identifier | Why it is outside cryptographic key/nonce generation |
| --- | --- | --- |
| [qualify_hosted.sh](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/provision/qualify_hosted.sh) | Bash `$RANDOM` plus the shell process ID | A Docker registry lifecycle handle passed to start, stop and cleanup. `registry_created` is set only after successful creation; unpredictability is not an authentication or confidentiality control. The registry binds loopback. |
| [cargo_lock_sbom.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/cargo_lock_sbom.py) | Deterministic UUIDv5 | A reproducible SBOM `serialNumber` derived from the inventory name, source revision and lockfile hash. The exact source revision and SHA-256 lockfile digest remain separate metadata; the serial is not a signature or integrity proof. |

This classification does not qualify every Docker runtime threat or authorize consumers to trust an SBOM identifier as authenticated evidence. The proposed `crypto_random` answer concerns the reviewed cryptographic-generation purposes; it does not claim that every production name is random or unpredictable.

The crypto inventory does not settle effective RSA key sizes, provider key-agreement defaults or every Git SHA-1 trust boundary. The broker does not locally enforce a minimum RSA bit length. Some native object IDs participate in source admission comparisons, so it would be inaccurate to label every SHA-1 use nonsecurity. Those remaining crypto answers stay unknown.

## Documentation improved in this review

The index now includes the dependency-free Rust gate API and native build commands, the issue-lifecycle pipe contract and observation-only default, and the seven starter profiles with their native verification route. It retains the unqualified Rust socket adapter and separates a historical optional-image finding inventory from later consumer-specific qualification. These are linked construction/interface references, not new execution receipts or a claim that every exported interface has been enumerated.

## Remaining criteria and concrete next evidence

Twelve MUST criteria remain unknown. Three SHOULD and three SUGGESTED answers also remain unknown. The following are evidence tasks; they introduce no new human approval requirement.

| Strength | Criterion | Evidence still needed |
| --- | --- | --- |
| MUST | `documentation_interface` | Complete the supported-interface census and verify that every exported interface has an input/output reference. Existing documented interfaces cannot be excluded merely because they were absent from the index. |
| MUST | `release_notes` | Define the actual delivery/release set and map every applicable release to its change and upgrade summary. Reusable source delivery does not automatically qualify for the single-site continuous-delivery exception. |
| MUST | `release_notes_vulns` | Identify applicable own-project vulnerability fixes and their release notes, or establish the permitted absence-of-applicable-project-vulnerabilities basis. Keep dependency exposure and own-project release-note history distinct. |
| MUST | `vulnerability_report_response` | Resolve whether the owner-commissioned report/fix and immediate review-request events meet the initial-response criterion, and close the stated public-channel coverage limits. Keep the answer unknown until supported; no further private report content is requested. |
| MUST | `build` | Finish the produced-result inventory and verify an automated rebuild route from source for every applicable delivered artifact. Existing native workflow executions can support their exact source; no new native build was run for this documentation review. |
| MUST | `warnings` | Bind the actual applicable language linter execution and remaining-warning disposition for the intended delivery; do not alter warnings merely for the badge. |
| MUST | `warnings_fixed` | Bind the actual applicable language linter execution and remaining-warning disposition for the intended delivery; do not alter warnings merely for the badge. |
| MUST | `crypto_keylength` | Bind the effective RSA key requirements and classify each security-relevant digest or native Git identity comparison. Do not treat a supplied private key, an HTTPS URL or every Git SHA-1 use as proof of the minimum-strength criterion. |
| MUST | `crypto_working` | Complete the purpose-specific mechanism inventory, including Git identity trust boundaries and the actual supplied-key/transport configurations. Record a supported mechanism assessment; no algorithm replacement is implied merely by a badge unknown. |
| MUST | `vulnerabilities_fixed_60_days` | Bind each applicable unresolved finding to its affected project release/package, public disclosure, severity, current patch status and exact project-released correction or removal. |
| MUST | `static_analysis_fixed` | Reconcile each applicable confirmed medium-or-higher exploitable static-analysis finding with its confirmation and correction dates. Retain explicit false-positive, nonexploitable and unresolved classifications; do not require a new FLOSS scanner merely to satisfy the historical misreading. |
| MUST | `dynamic_analysis_fixed` | Classify actual received dynamic-analysis findings by exploitability and severity, then bind confirmation and correction dates for every applicable finding. If none qualifies, document that finding inventory rather than infer universal remediation from a successful campaign. |
| SHOULD | `crypto_weaknesses` | Assess known weaknesses against the actual mechanism purposes and effective settings; if this SHOULD criterion remains unmet, supply its criterion-specific justification rather than claiming unsupported compliance. |
| SHOULD | `crypto_pfs` | Identify which documented transports perform confidentiality key agreement and establish the applicable default forward-secrecy behavior, or document a criterion-permitted N/A basis. No private key values or new credentials are needed. |
| SHOULD | `vulnerabilities_critical_fixed` | Complete the advisory-specific applicability and report-to-project-released-fix timeline; retain the existing image/vendor runtime qualification gates. |
| SUGGESTED | `warnings_strict` | Bind the actual applicable language linter execution and remaining-warning disposition for the intended delivery; do not alter warnings merely for the badge. |
| SUGGESTED | `dynamic_analysis` | Map applicable major production deliveries to their actual varied-input dynamic-analysis runs, preserving source and timing limits. The current build/run source may need its own receiving evidence; do not substitute broad local qualification requirements for the badge definition. |
| SUGGESTED | `dynamic_analysis_unsafe` | Determine whether the produced-result scope contains applicable memory-unsafe code and retain a memory-safety-analysis receipt where relevant, or justify N/A under the criterion. Keep unrelated local runtime/image controls separate. |

The existing evidence cannot support a passing application through source edits alone. Historical release scope, own-project vulnerability disposition and response/correction timelines still need primary records or carefully bounded aggregate attestation where records cannot establish them. Previously received maintainer knowledge attestations already exist; they must not be requested again merely because a new report is dated later. No private report content or credential values are needed for this review.

## Complete proposed answer set

Each item below comes from the new JSON application. Inherited answers retain dated source and provider evidence from the 12 December review. A later source snapshot is not represented as a new owner attestation.

### description_good

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.description_good)

README identifies the project as executable shared repository standards and explains its operating model.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### interact

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.interact)

README installation, CONTRIBUTING and SUPPORT explain obtaining the source, issue feedback, focused branches and pull requests. The public issue tracker remains available; current repository metadata limits direct PR creation to collaborators, so issue participation is the open contribution route.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)
- [CONTRIBUTING.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md)
- [SUPPORT.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md)
- [issues](https://github.com/edithatogo/repository-standards/issues)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### contribution

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.contribution)

README installation, CONTRIBUTING and SUPPORT explain obtaining the source, issue feedback, focused branches and pull requests. The public issue tracker remains available; current repository metadata limits direct PR creation to collaborators, so issue participation is the open contribution route.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)
- [CONTRIBUTING.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md)
- [SUPPORT.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md)
- [issues](https://github.com/edithatogo/repository-standards/issues)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### contribution_requirements

**SHOULD · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.contribution_requirements)

CONTRIBUTING specifies ownership, validation, source scope, regression evidence, documentation and privacy constraints.

**Evidence:**

- [CONTRIBUTING.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md)
- [AGENTS.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/AGENTS.md)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### floss_license

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.floss_license)

Current root LICENSE contains Apache-2.0 and live GitHub metadata detects that SPDX licence. The old missing-license observation is resolved.

**Evidence:**

- [LICENSE](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/LICENSE)
- [repository-standards](https://github.com/edithatogo/repository-standards)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### floss_license_osi

**SUGGESTED · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.floss_license_osi)

Current root LICENSE contains Apache-2.0 and live GitHub metadata detects that SPDX licence. The old missing-license observation is resolved.

**Evidence:**

- [LICENSE](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/LICENSE)
- [repository-standards](https://github.com/edithatogo/repository-standards)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### license_location

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.license_location)

Current root LICENSE contains Apache-2.0 and live GitHub metadata detects that SPDX licence. The old missing-license observation is resolved.

**Evidence:**

- [LICENSE](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/LICENSE)
- [repository-standards](https://github.com/edithatogo/repository-standards)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### documentation_basics

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.documentation_basics)

README supplies Python3.15.2 setup, hash-verified dependencies, normal test invocation and linked secure-use/rollout guidance.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)
- [continuous-conformance-standard.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/continuous-conformance-standard.md)
- [local-hooks.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/privacy/local-hooks.md)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### documentation_interface

**MUST · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.documentation_interface)

The interface/build index now covers the Rust evidence gate, issue lifecycle and all seven starter profiles, alongside existing policy, workflow, receipt and offline-scanner routes. The issue lifecycle remains observation-only by default and the Rust DLP adapter remains unqualified. This is a concrete improvement in linked API/input/output references; complete coverage of every externally supported interface has not been established.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/README.md)
- [README.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/crates/evidence-gate/README.md)
- [evidence-gate-input-v1.schema.json](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/schemas/evidence-gate-input-v1.schema.json)
- [issue-lifecycle.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/docs/issue-lifecycle.md)
- [issue-lifecycle.json](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/profiles/issue-lifecycle.json)
- [README.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/templates/README.md)
- [catalog.json](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/templates/catalog.json)
- [delivered-interfaces-and-builds.md](../../../docs/delivered-interfaces-and-builds.md)

**Remaining evidence:** Complete the supported-interface census and verify that every exported interface has an input/output reference. Existing documented interfaces cannot be excluded merely because they were absent from the index.

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### sites_https

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.sites_https)

The repository, public issue/archive URLs and documentation are accessible through HTTPS, are searchable and use English. A separate website or enabled Discussions service is not required.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)
- [repository-standards](https://github.com/edithatogo/repository-standards)
- [issues](https://github.com/edithatogo/repository-standards/issues)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### discussion

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.discussion)

The repository, public issue/archive URLs and documentation are accessible through HTTPS, are searchable and use English. A separate website or enabled Discussions service is not required.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)
- [repository-standards](https://github.com/edithatogo/repository-standards)
- [issues](https://github.com/edithatogo/repository-standards/issues)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### english

**SHOULD · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.english)

The repository, public issue/archive URLs and documentation are accessible through HTTPS, are searchable and use English. A separate website or enabled Discussions service is not required.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)
- [repository-standards](https://github.com/edithatogo/repository-standards)
- [issues](https://github.com/edithatogo/repository-standards/issues)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### maintained

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.maintained)

Current main has recent merged implementation/test changes and successful December12 source-bound security/privacy workflows; API marks the repository active and not archived.

**Evidence:**

- [CONTRIBUTING.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md)
- [5acf0b5363d5b2fab33b17ceb45272da1804f339](https://github.com/edithatogo/repository-standards/commit/5acf0b5363d5b2fab33b17ceb45272da1804f339)
- [48937725234](https://github.com/edithatogo/repository-standards/actions/runs/48937725234)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### repo_public

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.repo_public)

The public Git repository preserves commit identity, authorship, chronology and intermediate source changes, including the recent #405/#420/#417 implementations and tests.

**Evidence:**

- [repository-standards](https://github.com/edithatogo/repository-standards)
- [main](https://github.com/edithatogo/repository-standards/commits/main)
- [480ae17e735a124526befa7d1d50f72a0258e354](https://github.com/edithatogo/repository-standards/commit/480ae17e735a124526befa7d1d50f72a0258e354)
- [d57861252f8256be16912dc27f4cf7c63f13203c](https://github.com/edithatogo/repository-standards/commit/d57861252f8256be16912dc27f4cf7c63f13203c)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### repo_track

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.repo_track)

The public Git repository preserves commit identity, authorship, chronology and intermediate source changes, including the recent #405/#420/#417 implementations and tests.

**Evidence:**

- [repository-standards](https://github.com/edithatogo/repository-standards)
- [main](https://github.com/edithatogo/repository-standards/commits/main)
- [480ae17e735a124526befa7d1d50f72a0258e354](https://github.com/edithatogo/repository-standards/commit/480ae17e735a124526befa7d1d50f72a0258e354)
- [d57861252f8256be16912dc27f4cf7c63f13203c](https://github.com/edithatogo/repository-standards/commit/d57861252f8256be16912dc27f4cf7c63f13203c)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### repo_interim

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.repo_interim)

The public Git repository preserves commit identity, authorship, chronology and intermediate source changes, including the recent #405/#420/#417 implementations and tests.

**Evidence:**

- [repository-standards](https://github.com/edithatogo/repository-standards)
- [main](https://github.com/edithatogo/repository-standards/commits/main)
- [480ae17e735a124526befa7d1d50f72a0258e354](https://github.com/edithatogo/repository-standards/commit/480ae17e735a124526befa7d1d50f72a0258e354)
- [d57861252f8256be16912dc27f4cf7c63f13203c](https://github.com/edithatogo/repository-standards/commit/d57861252f8256be16912dc27f4cf7c63f13203c)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### repo_distributed

**SUGGESTED · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.repo_distributed)

The public Git repository preserves commit identity, authorship, chronology and intermediate source changes, including the recent #405/#420/#417 implementations and tests.

**Evidence:**

- [repository-standards](https://github.com/edithatogo/repository-standards)
- [main](https://github.com/edithatogo/repository-standards/commits/main)
- [480ae17e735a124526befa7d1d50f72a0258e354](https://github.com/edithatogo/repository-standards/commit/480ae17e735a124526befa7d1d50f72a0258e354)
- [d57861252f8256be16912dc27f4cf7c63f13203c](https://github.com/edithatogo/repository-standards/commit/d57861252f8256be16912dc27f4cf7c63f13203c)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### version_unique

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.version_unique)

Consumer use is pinned to unique immutable Git revisions. The official criterion explicitly permits commit identifiers; this does not require a fabricated release number.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)
- [manifest.json](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/managed-files/manifest.json)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### version_semver

**SUGGESTED · Unmet** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.version_semver)

Delivery primarily uses immutable source revisions. CITATION has a historical CalVer value, but a consistently applied project-wide SemVer/CalVer release scheme is not established by current evidence.

**Evidence:**

- [CITATION.cff](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CITATION.cff)
- [CHANGELOG.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CHANGELOG.md)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### version_tags

**SUGGESTED · Unmet** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.version_tags)

The local fetched tag inventory contains one privacy component tag, not a general per-delivery tag scheme. The public tag-list connector route was unsupported, so this is a bounded local observation.

**Evidence:**

- [CHANGELOG.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CHANGELOG.md)
- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### release_notes

**MUST · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.release_notes)

The current CHANGELOG includes the 12 December Unreleased summary and earlier dated entries. Later source changes are distributed across PRs and Conductor tracks. A complete mapping of intended user-facing releases or reusable deliveries to readable change and upgrade summaries remains unestablished; the historical empty GitHub release collection does not by itself settle applicability.

**Evidence:**

- [CHANGELOG.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/CHANGELOG.md)
- [tracks.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/conductor/tracks.md)
- [releases](https://github.com/edithatogo/repository-standards/releases)

**Remaining evidence:** Define the actual delivery/release set and map every applicable release to its change and upgrade summary. Reusable source delivery does not automatically qualify for the single-site continuous-delivery exception.

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### release_notes_vulns

**MUST · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.release_notes_vulns)

This criterion concerns publicly known vulnerabilities fixed in the project results, not vulnerabilities solely in dependencies. The complete own-project vulnerability-to-release-note history is not established. Dependency GHSA matches alone do not prevent a criterion-permitted N/A, while an empty advisory or releases listing alone does not prove that no applicable project vulnerability existed.

**Evidence:**

- [CHANGELOG.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/CHANGELOG.md)
- [SECURITY.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/SECURITY.md)

**Remaining evidence:** Identify applicable own-project vulnerability fixes and their release notes, or establish the permitted absence-of-applicable-project-vulnerabilities basis. Keep dependency exposure and own-project release-note history distinct.

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### report_process

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.report_process)

SUPPORT and CONTRIBUTING describe issue submission and the publicly searchable, URL-addressable GitHub issue archive.

**Evidence:**

- [SUPPORT.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md)
- [CONTRIBUTING.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md)
- [issues](https://github.com/edithatogo/repository-standards/issues)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### report_tracker

**SHOULD · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.report_tracker)

SUPPORT and CONTRIBUTING describe issue submission and the publicly searchable, URL-addressable GitHub issue archive.

**Evidence:**

- [SUPPORT.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md)
- [CONTRIBUTING.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md)
- [issues](https://github.com/edithatogo/repository-standards/issues)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### report_responses

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.report_responses)

Between 12 June and 12 December 2026, all four submitted functional-defect reports received substantive maintainer acknowledgements. Counting all 23 control-assessment/coordination reports as defects yields 18 of 27 acknowledged submissions (66.7%). Duplicate dispositions count as acknowledgements of submitted reports. Deduplicating the legacy control topics yields only 7 of 16 acknowledged topics (43.75%); no majority-of-distinct-topics claim is made. All 72 non-dashboard reports and all 50 observed first comments are maintainer-authored; this is not independent customer-response evidence.

**Evidence:**

- [SUPPORT.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md)
- [issues](https://github.com/edithatogo/repository-standards/issues)
- [76](https://github.com/edithatogo/repository-standards/issues/76)
- [162](https://github.com/edithatogo/repository-standards/issues/162)
- [180](https://github.com/edithatogo/repository-standards/issues/180)
- [309](https://github.com/edithatogo/repository-standards/issues/309)
- [public-request-response-20261212.json](evidence/public-request-response-20261212.json)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### enhancement_responses

**SHOULD · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.enhancement_responses)

Between 12 June and 12 December 2026, 32 of 45 enhancement/adoption requests received substantive maintainer acknowledgements (71.1%). All are maintainer-owned work. The first comment for each of all 50 commented non-dashboard issues was received and checked. The Renovate dashboard is excluded. This does not establish response latency, completion or independent customer satisfaction.

**Evidence:**

- [SUPPORT.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md)
- [issues](https://github.com/edithatogo/repository-standards/issues)
- [public-request-response-20261212.json](evidence/public-request-response-20261212.json)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### report_archive

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.report_archive)

SUPPORT and CONTRIBUTING describe issue submission and the publicly searchable, URL-addressable GitHub issue archive.

**Evidence:**

- [SUPPORT.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md)
- [CONTRIBUTING.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md)
- [issues](https://github.com/edithatogo/repository-standards/issues)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### vulnerability_report_process

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.vulnerability_report_process)

SECURITY publishes the affected-repository reporting process and a no-sensitive-details fallback for requesting a private channel.

**Evidence:**

- [SECURITY.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SECURITY.md)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### vulnerability_report_private

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.vulnerability_report_private)

Live GitHub Security overview shows private vulnerability reporting enabled; SECURITY.md documents the route.

**Evidence:**

- [SECURITY.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SECURITY.md)
- [security-disposition-20261212.json](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/conductor/tracks/frontier_07_observability_certification_20261113/evidence/security-disposition-20261212.json)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### vulnerability_report_response

**MUST · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.vulnerability_report_response)

The owner reports zero private vulnerability reports from 12 June to 12 December 2026, and the advisory overview shows zero records. The public review screened all 73 issue bodies, received 325 complete comments in 51 threads and examined 56 keyword-selected PRs, including five complete August timelines. Those owner-commissioned automated report/fix PRs have immediate owner-attributed review requests but later substantive handling after 83 days. The official criterion does not resolve that initial-response applicability distinction. Complete received issue comments coexist with limits on older edited issues, inline reviews and other channels; neither universal compliance nor an unambiguous violation is established.

**Evidence:**

- [SECURITY.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SECURITY.md)
- [72](https://github.com/edithatogo/repository-standards/issues/72)
- [180](https://github.com/edithatogo/repository-standards/issues/180)
- [309](https://github.com/edithatogo/repository-standards/issues/309)
- [advisories](https://github.com/edithatogo/repository-standards/security/advisories)
- [public-vulnerability-timeline-summary.json](evidence/public-vulnerability-timeline/public-vulnerability-timeline-summary.json)

**Remaining evidence:** Resolve whether the owner-commissioned report/fix and immediate review-request events meet the initial-response criterion, and close the stated public-channel coverage limits. Keep the answer unknown until supported; no further private report content is requested.

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### build

**MUST · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.build)

Python policy commands run from source. The index now links the dependency-free Rust evidence gate native build/test route, starter-native harnesses, fuzz packaging and the optional offline image build. These source instructions establish concrete component routes without claiming that all project-produced artifacts or historical deliveries have a complete reviewed build mapping. The separate Rust socket adapter remains an unqualified draft.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/README.md)
- [README.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/crates/evidence-gate/README.md)
- [evidence-gate.yml](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/.github/workflows/evidence-gate.yml)
- [README.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/templates/README.md)
- [template-catalog.yml](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/.github/workflows/template-catalog.yml)
- [README.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/docker/README.md)
- [README.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/clients/rust/README.md)
- [delivered-interfaces-and-builds.md](../../../docs/delivered-interfaces-and-builds.md)

**Remaining evidence:** Finish the produced-result inventory and verify an automated rebuild route from source for every applicable delivered artifact. Existing native workflow executions can support their exact source; no new native build was run for this documentation review.

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### build_common_tools

**SUGGESTED · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.build_common_tools)

Documented core setup uses Python venv/pip and open tooling; container/provisioning source uses common build tools. Proprietary hosted CI availability is not asserted as necessary for building the core source.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)
- [policy-gate.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml)
- [Base.Dockerfile](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/security/offline-ai/provision/Base.Dockerfile)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### build_floss_tools

**SHOULD · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.build_floss_tools)

Documented core setup uses Python venv/pip and open tooling; container/provisioning source uses common build tools. Proprietary hosted CI availability is not asserted as necessary for building the core source.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)
- [policy-gate.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml)
- [Base.Dockerfile](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/security/offline-ai/provision/Base.Dockerfile)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### test

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.test)

Public Apache-licensed unittest suites are documented with a standard python -m unittest discovery invocation. This is evidence of an available suite and instructions, not a newly executed full-suite result.

**Evidence:**

- [LICENSE](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/LICENSE)
- [CONTRIBUTING.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md)
- [policy-gate.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### test_invocation

**SHOULD · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.test_invocation)

Public Apache-licensed unittest suites are documented with a standard python -m unittest discovery invocation. This is evidence of an available suite and instructions, not a newly executed full-suite result.

**Evidence:**

- [LICENSE](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/LICENSE)
- [CONTRIBUTING.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md)
- [policy-gate.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### test_most

**SUGGESTED · Unmet** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.test_most)

The repository contains many behavioral suites, but this review has no current whole-project branch/input/functionality coverage denominator. Test count is not a coverage proof.

**Evidence:**

- [source](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/tests/)
- [CONTRIBUTING.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md)

**Remaining evidence:** A measured coverage denominator would improve this optional answer; it is not invented from source-file presence.

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### test_continuous_integration

**SUGGESTED · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.test_continuous_integration)

Policy-gate runs on pull requests and invokes compile checks plus the automated policy suite. Current main also has successful privacy, workflow security and CodeQL observations.

**Evidence:**

- [policy-gate.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml)
- [privacy-secrets.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/privacy-secrets.yml)
- [48937725234](https://github.com/edithatogo/repository-standards/actions/runs/48937725234)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### test_policy

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.test_policy)

CONTRIBUTING asks for a concrete counterexample and useful regression test when behavior changes.

**Evidence:**

- [CONTRIBUTING.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md)
- [AGENTS.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/AGENTS.md)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### tests_are_added

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.tests_are_added)

Three recent substantive merged changes add or amend behavioral tests with their implementation: performance budgets #405, continuation readers #420 and CI intake #417.

**Evidence:**

- [480ae17e735a124526befa7d1d50f72a0258e354](https://github.com/edithatogo/repository-standards/commit/480ae17e735a124526befa7d1d50f72a0258e354)
- [d57861252f8256be16912dc27f4cf7c63f13203c](https://github.com/edithatogo/repository-standards/commit/d57861252f8256be16912dc27f4cf7c63f13203c)
- [17c31ac73b31524e33c99941c8204fb2b912cb64](https://github.com/edithatogo/repository-standards/commit/17c31ac73b31524e33c99941c8204fb2b912cb64)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### tests_documented_added

**SUGGESTED · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.tests_documented_added)

CONTRIBUTING asks for a concrete counterexample and useful regression test when behavior changes.

**Evidence:**

- [CONTRIBUTING.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md)
- [AGENTS.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/AGENTS.md)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### warnings

**MUST · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.warnings)

Current zizmor success covers workflows; reusable Python-quality source specifies Ruff. This review did not establish a current executed Python warning/lint census and its complete disposition. A reusable workflow definition alone is not execution evidence.

**Evidence:**

- [python-quality.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/python-quality.yml)
- [zizmor.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/zizmor.yml)
- [48937725232](https://github.com/edithatogo/repository-standards/actions/runs/48937725232)

**Remaining evidence:** Bind the actual applicable language linter execution and remaining-warning disposition for the intended delivery; do not alter warnings merely for the badge.

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### warnings_fixed

**MUST · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.warnings_fixed)

Current zizmor success covers workflows; reusable Python-quality source specifies Ruff. This review did not establish a current executed Python warning/lint census and its complete disposition. A reusable workflow definition alone is not execution evidence.

**Evidence:**

- [python-quality.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/python-quality.yml)
- [zizmor.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/zizmor.yml)
- [48937725232](https://github.com/edithatogo/repository-standards/actions/runs/48937725232)

**Remaining evidence:** Bind the actual applicable language linter execution and remaining-warning disposition for the intended delivery; do not alter warnings merely for the badge.

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### warnings_strict

**SUGGESTED · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.warnings_strict)

Current zizmor success covers workflows; reusable Python-quality source specifies Ruff. This review did not establish a current executed Python warning/lint census and its complete disposition. A reusable workflow definition alone is not execution evidence.

**Evidence:**

- [python-quality.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/python-quality.yml)
- [zizmor.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/zizmor.yml)
- [48937725232](https://github.com/edithatogo/repository-standards/actions/runs/48937725232)

**Remaining evidence:** Bind the actual applicable language linter execution and remaining-warning disposition for the intended delivery; do not alter warnings merely for the badge.

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### know_secure_design

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.know_secure_design)

The sole primary maintainer confirmed familiarity with the specific secure-design principles listed in the official criterion on12December2026.

**Evidence:**

- [AGENTS.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/AGENTS.md)
- [privacy-secrets-standard.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/privacy-secrets-standard.md)
- [merge-conflict-workflow.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/merge-conflict-workflow.md)
- [security-disposition-20261212.json](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/conductor/tracks/frontier_07_observability_certification_20261113/evidence/security-disposition-20261212.json)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### know_common_errors

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.know_common_errors)

The sole primary maintainer confirmed familiarity with common vulnerabilities and mitigations for this software on12December2026.

**Evidence:**

- [AGENTS.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/AGENTS.md)
- [privacy-secrets-standard.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/privacy-secrets-standard.md)
- [merge-conflict-workflow.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/merge-conflict-workflow.md)
- [security-disposition-20261212.json](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/conductor/tracks/frontier_07_observability_certification_20261113/evidence/security-disposition-20261212.json)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### crypto_published

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_published)

Reviewed project mechanisms call standard hashlib SHA-256, OpenSSL signing and standard provider transport rather than defining a new primitive. The underlying mechanisms are implementable with FLOSS. Scope is the project mechanisms, not every consumer deployment.

**Evidence:**

- [estate_audit_credential.py](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/estate_audit_credential.py)
- [inventory_private_store.py](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/inventory_private_store.py)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### crypto_call

**SHOULD · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_call)

Reviewed project mechanisms call standard hashlib SHA-256, OpenSSL signing and standard provider transport rather than defining a new primitive. The underlying mechanisms are implementable with FLOSS. Scope is the project mechanisms, not every consumer deployment.

**Evidence:**

- [estate_audit_credential.py](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/estate_audit_credential.py)
- [inventory_private_store.py](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/inventory_private_store.py)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### crypto_floss

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_floss)

Reviewed project mechanisms call standard hashlib SHA-256, OpenSSL signing and standard provider transport rather than defining a new primitive. The underlying mechanisms are implementable with FLOSS. Scope is the project mechanisms, not every consumer deployment.

**Evidence:**

- [estate_audit_credential.py](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/estate_audit_credential.py)
- [inventory_private_store.py](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/inventory_private_store.py)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### crypto_keylength

**MUST · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_keylength)

The reviewed credential broker supplies an existing RSA key to OpenSSL for an RS256 JWT but does not enforce a local minimum RSA bit length. SHA-256 artifact identities coexist with Git SHA-1 object IDs and source-admission comparisons. The scoped generator inventory does not establish every effective key/hash strength.

**Evidence:**

- [estate_audit_credential.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/estate_audit_credential.py)
- [merge_conflict_verify.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/merge_conflict_verify.py)
- [merge_conflict_tree.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/merge_conflict_tree.py)
- [conductor_cycle.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/conductor_cycle.py)
- [inventory_private_store.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/inventory_private_store.py)

**Remaining evidence:** Bind the effective RSA key requirements and classify each security-relevant digest or native Git identity comparison. Do not treat a supplied private key, an HTTPS URL or every Git SHA-1 use as proof of the minimum-strength criterion.

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### crypto_working

**MUST · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_working)

The owned source delegates cryptographic primitives to standard libraries and OpenSSL. Some native Git SHA-1 identities also participate in source/integrity comparisons. Whether each delivered security mechanism remains effective against its intended threat is not established by identifying the library or generating a secure random identifier.

**Evidence:**

- [estate_audit_credential.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/estate_audit_credential.py)
- [merge_conflict_verify.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/merge_conflict_verify.py)
- [merge_conflict_tree.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/merge_conflict_tree.py)
- [conductor_cycle.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/conductor_cycle.py)
- [inventory_private_store.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/inventory_private_store.py)

**Remaining evidence:** Complete the purpose-specific mechanism inventory, including Git identity trust boundaries and the actual supplied-key/transport configurations. Record a supported mechanism assessment; no algorithm replacement is implied merely by a badge unknown.

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### crypto_weaknesses

**SHOULD · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_weaknesses)

The source inventory distinguishes secure random identifiers and supplied service credentials, while some Git SHA-1 use and effective RSA/transport settings remain incompletely classified. That is insufficient for a complete known-weakness assessment of the delivered cryptographic mechanisms.

**Evidence:**

- [estate_audit_credential.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/estate_audit_credential.py)
- [merge_conflict_verify.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/merge_conflict_verify.py)
- [merge_conflict_tree.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/merge_conflict_tree.py)
- [conductor_cycle.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/conductor_cycle.py)
- [inventory_private_store.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/inventory_private_store.py)

**Remaining evidence:** Assess known weaknesses against the actual mechanism purposes and effective settings; if this SHOULD criterion remains unmet, supply its criterion-specific justification rather than claiming unsupported compliance.

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### crypto_pfs

**SHOULD · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_pfs)

The audit broker uses provider HTTPS transport and RSA signing; signing alone is not a key-agreement protocol. The owned source census did not identify a new project-defined key-exchange algorithm. The applicable provider-backed confidentiality/key-agreement defaults have not been bound to complete delivered transport scope.

**Evidence:**

- [estate_audit_credential.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/estate_audit_credential.py)
- [dlp_socket.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/security/dlp_socket.py)

**Remaining evidence:** Identify which documented transports perform confidentiality key agreement and establish the applicable default forward-secrecy behavior, or document a criterion-permitted N/A basis. No private key values or new credentials are needed.

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### crypto_password_storage

**MUST · N/A** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_password_storage)

The documented project-owned commands and starter skeletons do not implement external-user password authentication or a password database. The credential broker accepts supplied GitHub tokens or an App private key, signs in memory and obtains a scoped installation token. The DLP broker is a private local Unix socket; the documented offline tools run without network access. The source census found credential handling, URL-credential rejection, secret-detection patterns and GitHub identity metadata, but no external-user password store. Upstream software used in other configurations and future consumer applications are outside this statement.

**Evidence:**

- [estate_audit_credential.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/estate_audit_credential.py)
- [issue_lifecycle_worker.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/issue_lifecycle_worker.py)
- [dlp_socket.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/security/dlp_socket.py)
- [README.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/README.md)
- [README.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/docker/README.md)
- [issue-lifecycle.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/docs/issue-lifecycle.md)
- [README.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/templates/README.md)
- [delivered-interfaces-and-builds.md](../../../docs/delivered-interfaces-and-builds.md)

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### crypto_random

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_random)

The owned-source inventory distinguishes secure generation from non-cryptographic identifiers. Inventoried security-relevant nonce paths use Python secrets.token_hex or uuid.uuid4; several temporary names and request identifiers also use those secure APIs. The hosted image script uses Bash RANDOM plus a process ID only for a local Docker lifecycle name, and the Cargo SBOM generator uses deterministic uuid5 only for its serialNumber. Neither is a cryptographic key, authentication secret or cryptographic nonce. The GitHub App path receives an existing key and delegates RSA/SHA-256 signing to OpenSSL; no project-owned key generator was found. Seeded random.Random fixtures and the Rust timestamp nonce are test-only. This scoped generator assessment does not qualify every upstream package, effective key strength or runtime ownership boundary.

**Evidence:**

- [audit_community_bootstrap.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/audit_community_bootstrap.py)
- [inventory_private_store.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/inventory_private_store.py)
- [merge_conflict_external_check.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/merge_conflict_external_check.py)
- [nli_model_load_canary.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/nli_model_load_canary.py)
- [merge_conflict_remote_transaction.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/merge_conflict_remote_transaction.py)
- [nli_asset_snapshot.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/nli_asset_snapshot.py)
- [issue_lifecycle_worker.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/issue_lifecycle_worker.py)
- [conductor_cycle.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/conductor_cycle.py)
- [decision_cpu_research.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/decision_cpu_research.py)
- [runtime_isolation_canary.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/runtime_isolation_canary.py)
- [qualify_image.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/docker/qualify_image.py)
- [estate_audit_credential.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/estate_audit_credential.py)
- [secrets.html](https://docs.python.org/3/library/secrets.html)
- [uuid.html](https://docs.python.org/3/library/uuid.html)
- [qualify_hosted.sh](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/provision/qualify_hosted.sh)
- [cargo_lock_sbom.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/scripts/cargo_lock_sbom.py)

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### delivery_mitm

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.delivery_mitm)

Source delivery and documented dependency acquisitions use HTTPS with pinned hashes; official actions are revision-pinned. No HTTP-only integrity hash was used as delivery authority in the reviewed setup.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)
- [policy-gate.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml)
- [opengrep-explicit-targets-canary.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/opengrep-explicit-targets-canary.yml)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### delivery_unsigned

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.delivery_unsigned)

Source delivery and documented dependency acquisitions use HTTPS with pinned hashes; official actions are revision-pinned. No HTTP-only integrity hash was used as delivery authority in the reviewed setup.

**Evidence:**

- [README.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md)
- [policy-gate.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml)
- [opengrep-explicit-targets-canary.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/opengrep-explicit-targets-canary.yml)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### vulnerabilities_fixed_60_days

**MUST · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.vulnerabilities_fixed_60_days)

The received public timeline identifies older automated injection-fix proposals and later central image/dependency findings. PR age alone does not establish a current unpatched medium-or-higher vulnerability; the relevant applicability, CVSS severity, earliest public disclosure, current patch status and exact project-released correction are not fully bound. A recent scan date does not reset an advisory clock, and an upstream fix or source merge does not establish a released correction.

**Evidence:**

- [SECURITY.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SECURITY.md)
- [security](https://github.com/edithatogo/repository-standards/security)
- [public-vulnerability-timeline-summary.json](evidence/public-vulnerability-timeline/public-vulnerability-timeline-summary.json)

**Remaining evidence:** Bind each applicable unresolved finding to its affected project release/package, public disclosure, severity, current patch status and exact project-released correction or removal.

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### vulnerabilities_critical_fixed

**SHOULD · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.vulnerabilities_critical_fixed)

Historical candidate-image records contain critical ImageMagick and libcurl matches. The received public timeline does not establish the complete applicable report-to-released-fix history. The official criterion asks for rapid fixing without a numeric deadline. Candidate image restrictions, scanner results and source merges cannot establish a zero-critical or rapid-remediation claim.

**Evidence:**

- [SECURITY.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SECURITY.md)
- [security](https://github.com/edithatogo/repository-standards/security)
- [public-vulnerability-timeline-summary.json](evidence/public-vulnerability-timeline/public-vulnerability-timeline-summary.json)

**Remaining evidence:** Complete the advisory-specific applicability and report-to-project-released-fix timeline; retain the existing image/vendor runtime qualification gates.

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### no_leaked_credentials

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.no_leaked_credentials)

At exact main5acf, Privacy and secrets run48937725234 and job150514993546 completed successfully, including the explicit scan and full-history checkout steps. Source has no capability-skip success path asserted here. This supports the proposed answer without claiming mathematical absence of all secrets or attempting credential use.

**Evidence:**

- [privacy-secrets.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/privacy-secrets.yml)
- [48937725234](https://github.com/edithatogo/repository-standards/actions/runs/48937725234)

**Remaining evidence:** Before external attestation, retain the current scan report/coverage and account for any known exposure or revocation history; do not publish secret values.

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### static_analysis

**MUST · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.static_analysis)

CodeQL static analysis is actually applied to the project source. The 30 newest main commits at the reviewed revision map to 30 merged PR heads. Actual CodeQL Actions, Python and JavaScript/TypeScript checks succeeded before all 30 merges; Rust succeeded before 29 and 42 seconds after PR #446, with all 30 Rust checks eventually successful. This evidence covers the observed 15–16 December interval, not every past release or all possible analysis coverage. The official rule makes available FLOSS tooling an applicability condition; it does not require the tool actually used to be FLOSS. Successful execution does not establish that every finding was corrected.

**Evidence:**

- [commits](https://api.github.com/repos/edithatogo/repository-standards/commits?sha=7a7eb98f4990025a811124fead870a51d6d165db&per_page=30)
- [153215083162](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215083162)
- [153215083145](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215083145)
- [153215083112](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215083112)
- [153215082674](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215082674)
- [code-scanning-20261216.json](../../evidence/code-scanning-20261216.json)

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### static_analysis_common_vulnerabilities

**SUGGESTED · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.static_analysis_common_vulnerabilities)

The executed CodeQL Python analysis uses security analysis that includes common vulnerability queries. GitHub documents Python query coverage including code/command injection, SQL injection, path injection and unsafe deserialization. The claim is tool capability plus actual execution in the bounded 30-merge sample, not a claim that all vulnerabilities were detected or resolved.

**Evidence:**

- [commits](https://api.github.com/repos/edithatogo/repository-standards/commits?sha=7a7eb98f4990025a811124fead870a51d6d165db&per_page=30)
- [153215083162](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215083162)
- [153215083145](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215083145)
- [153215083112](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215083112)
- [153215082674](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215082674)
- [python-built-in-queries](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-queries/python-built-in-queries)
- [code-scanning-20261216.json](../../evidence/code-scanning-20261216.json)

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### static_analysis_fixed

**MUST · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.static_analysis_fixed)

Current CodeQL execution is established. This separate criterion concerns timely correction of confirmed medium-or-higher exploitable vulnerabilities found by static analysis. The historical and current alert inventories have not all been classified by applicability, exploitability, severity, confirmation date and released correction. An accepted check conclusion is not that classification.

**Evidence:**

- [commits](https://api.github.com/repos/edithatogo/repository-standards/commits?sha=7a7eb98f4990025a811124fead870a51d6d165db&per_page=30)
- [153215083162](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215083162)
- [153215083145](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215083145)
- [153215083112](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215083112)
- [153215082674](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215082674)
- [SECURITY.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/SECURITY.md)
- [code-scanning](https://github.com/edithatogo/repository-standards/security/code-scanning)
- [code-scanning-20261216.json](../../evidence/code-scanning-20261216.json)

**Remaining evidence:** Reconcile each applicable confirmed medium-or-higher exploitable static-analysis finding with its confirmation and correction dates. Retain explicit false-positive, nonexploitable and unresolved classifications; do not require a new FLOSS scanner merely to satisfy the historical misreading.

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### static_analysis_often

**SUGGESTED · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.static_analysis_often)

All 30 sampled merged PR heads have successful CodeQL Actions and Python checks before merge, establishing per-change analysis during the observed interval from 2026-12-15T11:30:05Z through 2026-12-16T06:42:09Z. JavaScript/TypeScript also passed before all 30 merges. Rust passed before 29 merges and after PR #446; no stronger all-language or all-history claim is made.

**Evidence:**

- [commits](https://api.github.com/repos/edithatogo/repository-standards/commits?sha=7a7eb98f4990025a811124fead870a51d6d165db&per_page=30)
- [153215083162](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215083162)
- [153215083145](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215083145)
- [153215083112](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215083112)
- [153215082674](https://github.com/edithatogo/repository-standards/actions/runs/49736600252/job/153215082674)
- [code-scanning-20261216.json](../../evidence/code-scanning-20261216.json)

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### dynamic_analysis

**SUGGESTED · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.dynamic_analysis)

The preserved evidence contains two real Atheris receipt-boundary campaigns, with 94,997 and 93,640 executions and ten oracle controls. Those are dynamic analysis of selected Python logic. The remaining criterion question is whether applicable proposed major production releases receive qualifying varied-input analysis before delivery. Complete project-wide fuzz coverage, deliberate-hang calibration and executed-image attestation are separate local qualification concerns, not additional wording in this criterion.

**Evidence:**

- [receipt-boundary-fuzz.yml](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/.github/workflows/receipt-boundary-fuzz.yml)
- [receipt_boundary.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/tests/fuzz/receipt_boundary.py)
- [receipt-fuzz-qualification-20261129.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/conductor/receipt-fuzz-qualification-20261129.md)
- [badge-follow-up-findings.json](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/conductor/tracks/frontier_07_observability_certification_20261113/evidence/badge-follow-up-findings.json)
- [badge-follow-up-findings.json](evidence/badge-follow-up-findings.json)

**Remaining evidence:** Map applicable major production deliveries to their actual varied-input dynamic-analysis runs, preserving source and timing limits. The current build/run source may need its own receiving evidence; do not substitute broad local qualification requirements for the badge definition.

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### dynamic_analysis_unsafe

**SUGGESTED · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.dynamic_analysis_unsafe)

The new dependency-free Rust evidence gate forbids unsafe code. Existing Python fuzz execution alone does not establish applicability or memory-safety-tool execution for any project-produced memory-unsafe result; native upstream dependencies and the optional bundled profile need explicit scope classification. The official suggestion is specific to memory-unsafe produced software, not universal Python branch coverage.

**Evidence:**

- [receipt-boundary-fuzz.yml](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/.github/workflows/receipt-boundary-fuzz.yml)
- [receipt_boundary.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/tests/fuzz/receipt_boundary.py)
- [receipt-fuzz-qualification-20261129.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/conductor/receipt-fuzz-qualification-20261129.md)
- [badge-follow-up-findings.json](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/conductor/tracks/frontier_07_observability_certification_20261113/evidence/badge-follow-up-findings.json)
- [lib.rs](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/crates/evidence-gate/src/lib.rs)
- [README.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/security/offline-ai/docker/README.md)
- [badge-follow-up-findings.json](evidence/badge-follow-up-findings.json)

**Remaining evidence:** Determine whether the produced-result scope contains applicable memory-unsafe code and retain a memory-safety-analysis receipt where relevant, or justify N/A under the criterion. Keep unrelated local runtime/image controls separate.

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

### dynamic_analysis_enable_assertions

**SUGGESTED · Met** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.dynamic_analysis_enable_assertions)

Two received native fuzz/corpus jobs executed ten assertion and adversarial oracle controls; the current source retains optimization-independent checks.

**Evidence:**

- [receipt-boundary-fuzz.yml](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/receipt-boundary-fuzz.yml)
- [receipt_boundary.py](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/tests/fuzz/receipt_boundary.py)
- [receipt-fuzz-qualification-20261129.md](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/conductor/receipt-fuzz-qualification-20261129.md)
- [badge-follow-up-findings.json](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/conductor/tracks/frontier_07_observability_certification_20261113/evidence/badge-follow-up-findings.json)

**Review basis:** Inherited dated evidence; no new owner attestation or extended historical observation is implied.

### dynamic_analysis_fixed

**MUST · ?** — [official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.dynamic_analysis_fixed)

This criterion asks for timely correction of confirmed medium-or-higher exploitable vulnerabilities actually found through dynamic analysis. The preserved Atheris runs and assertion controls show execution, not a complete historical finding-and-fix inventory. The historical builder-observation mismatch is a source/evidence defect; it is not automatically an exploitable runtime vulnerability. Memory-safety coverage, deliberate-hang calibration and container attestation are separate local requirements.

**Evidence:**

- [receipt-boundary-fuzz.yml](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/.github/workflows/receipt-boundary-fuzz.yml)
- [receipt_boundary.py](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/tests/fuzz/receipt_boundary.py)
- [receipt-fuzz-qualification-20261129.md](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/conductor/receipt-fuzz-qualification-20261129.md)
- [badge-follow-up-findings.json](https://github.com/edithatogo/repository-standards/blob/7a7eb98f4990025a811124fead870a51d6d165db/conductor/tracks/frontier_07_observability_certification_20261113/evidence/badge-follow-up-findings.json)
- [badge-follow-up-findings.json](evidence/badge-follow-up-findings.json)

**Remaining evidence:** Classify actual received dynamic-analysis findings by exploitability and severity, then bind confirmation and correction dates for every applicable finding. If none qualifies, document that finding inventory rather than infer universal remediation from a successful campaign.

**Review basis:** Reconciled on 2026-12-16 against the stated source or provider observation; scope limits are retained.

## Integrity and scope

The preserved 12 December JSON is 81,041 bytes with SHA-256 `6fda98fa5e954b49d2b103c018a26ff6a3e676556a75dfddd3a18dea1b333235`. The new JSON records selected source hashes and the candidate index/provider-packet identities. These hashes identify the reviewed bytes; they are not signatures or permission to act.

The 67 criterion IDs and order are preserved; five status changes are explicit. No scanner, fuzzer, native build, new credential, operational worker or upstream service was enabled for this documentation review. Source receiving and public application readback remain the integrator’s next steps. The external state must be updated from an actual observation, and the open badge limitation must remain visible until the applicable criteria are supported.
