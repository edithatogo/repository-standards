# Best Practices application — 12 December 2026

Prepared against received source `ea335c0cead1a710bd6696f468538c7509ad277c`. This is an
evidence-backed application draft for [alert #9](https://github.com/edithatogo/repository-standards/security/code-scanning/9).
The [external project](https://www.bestpractices.dev/en/projects/18037) is now
created; reviewed-answer entry is not yet received and no passing badge is
claimed. Unknown answers remain
unknown; suggested criteria recorded as Unmet are preserved.

The canonical answers are in [the application JSON](evidence/best-practices-application-20261212.json).
This document is a generated readable view of that record.

## Current evidence

| Proposed answer | Criteria |
| --- | ---: |
| Met | 41 |
| Unknown | 23 |
| Unmet | 3 |

The owner confirmed secure-design and common-vulnerability knowledge and
reported no private vulnerability reports between 12 June and 12 December
2026. The public advisory overview had no triage, draft, published or closed
advisories. Public vulnerability findings still exist in issue/PR history;
those observations do not justify a blanket no-report answer. The
[complete received public timeline](evidence/public-vulnerability-timeline/public-vulnerability-timeline-summary.md)
adds 325 comments and the bounded PR investigation while preserving the
remaining applicability and channel-coverage limits.

The [public request census](evidence/public-request-response-20261212.json)
contains 73 issues, including one excluded Renovate dashboard. All four
functional-defect submissions received acknowledgements; including the 23
control assessments gives 18 acknowledged submissions out of 27. Deduplicating
legacy control topics yields 7 of 16 (43.75%), so no majority-of-distinct-topics
claim is made. Enhancement acknowledgements are 32 of 45 (71.1%). All 72
non-dashboard submissions and the 50 received first comments are maintainer
authored; they do not establish independent customer satisfaction or latency.

[Provider follow-up](evidence/badge-follow-up-findings.json) received two
actual Python receipt-boundary campaigns, including 94,997 and 93,640
executions in 91 seconds each. The required-builder identity mismatch is a
real source defect repaired in this package. Its former receipts, review
counterexamples, and current-source receiving requirement remain explicit.

The [interface/build index](../../../docs/delivered-interfaces-and-builds.md)
links the source contracts and preserves optional-image vulnerability review,
unqualified Rust-adapter and deployment gates.

The [security disposition](evidence/security-disposition-20261212.json)
records the accepted solo-maintainer review exception separately from the
open badge finding. Neither acceptance of a review exception nor a green
workflow supplies a passing badge or absence of scanner findings.

## Criterion answers

### description_good

**Proposed answer:** Met · **Requirement:** MUST.

README identifies the project as executable shared repository standards and explains its operating model.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.description_good).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md).

### interact

**Proposed answer:** Met · **Requirement:** MUST.

README installation, CONTRIBUTING and SUPPORT explain obtaining the source, issue feedback, focused branches and pull requests. The public issue tracker remains available; current repository metadata limits direct PR creation to collaborators, so issue participation is the open contribution route.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.interact).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md); [source 4](https://github.com/edithatogo/repository-standards/issues).

### contribution

**Proposed answer:** Met · **Requirement:** MUST.

README installation, CONTRIBUTING and SUPPORT explain obtaining the source, issue feedback, focused branches and pull requests. The public issue tracker remains available; current repository metadata limits direct PR creation to collaborators, so issue participation is the open contribution route.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.contribution).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md); [source 4](https://github.com/edithatogo/repository-standards/issues).

### contribution_requirements

**Proposed answer:** Met · **Requirement:** SHOULD.

CONTRIBUTING specifies ownership, validation, source scope, regression evidence, documentation and privacy constraints.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.contribution_requirements).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/AGENTS.md).

### floss_license

**Proposed answer:** Met · **Requirement:** MUST.

Current root LICENSE contains Apache-2.0 and live GitHub metadata detects that SPDX licence. The old missing-license observation is resolved.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.floss_license).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/LICENSE); [source 2](https://github.com/edithatogo/repository-standards).

### floss_license_osi

**Proposed answer:** Met · **Requirement:** SUGGESTED.

Current root LICENSE contains Apache-2.0 and live GitHub metadata detects that SPDX licence. The old missing-license observation is resolved.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.floss_license_osi).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/LICENSE); [source 2](https://github.com/edithatogo/repository-standards).

### license_location

**Proposed answer:** Met · **Requirement:** MUST.

Current root LICENSE contains Apache-2.0 and live GitHub metadata detects that SPDX licence. The old missing-license observation is resolved.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.license_location).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/LICENSE); [source 2](https://github.com/edithatogo/repository-standards).

### documentation_basics

**Proposed answer:** Met · **Requirement:** MUST.

README supplies Python3.15.2 setup, hash-verified dependencies, normal test invocation and linked secure-use/rollout guidance.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.documentation_basics).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/continuous-conformance-standard.md); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/privacy/local-hooks.md).

### documentation_interface

**Proposed answer:** Unknown · **Requirement:** MUST.

CLI and schema documentation exists, but this bounded review has not established coverage of all externally supported interfaces in the enlarged control plane. The new interface/build index links the scoped contracts and actual optional image build while retaining the unqualified Rust adapter. Complete project-wide qualification is still unestablished.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.documentation_interface).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/schemas/verification-receipt.schema.json); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/continuous-conformance-standard.md).

**Remaining evidence:** Declare the supported delivered interface set and link its input/output references; do not infer completeness from source comments.

### sites_https

**Proposed answer:** Met · **Requirement:** MUST.

The repository, public issue/archive URLs and documentation are accessible through HTTPS, are searchable and use English. A separate website or enabled Discussions service is not required.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.sites_https).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards); [source 3](https://github.com/edithatogo/repository-standards/issues).

### discussion

**Proposed answer:** Met · **Requirement:** MUST.

The repository, public issue/archive URLs and documentation are accessible through HTTPS, are searchable and use English. A separate website or enabled Discussions service is not required.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.discussion).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards); [source 3](https://github.com/edithatogo/repository-standards/issues).

### english

**Proposed answer:** Met · **Requirement:** SHOULD.

The repository, public issue/archive URLs and documentation are accessible through HTTPS, are searchable and use English. A separate website or enabled Discussions service is not required.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.english).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards); [source 3](https://github.com/edithatogo/repository-standards/issues).

### maintained

**Proposed answer:** Met · **Requirement:** MUST.

Current main has recent merged implementation/test changes and successful December12 source-bound security/privacy workflows; API marks the repository active and not archived.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.maintained).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md); [source 2](https://github.com/edithatogo/repository-standards/commit/5acf0b5363d5b2fab33b17ceb45272da1804f339); [source 3](https://github.com/edithatogo/repository-standards/actions/runs/48937725234).

### repo_public

**Proposed answer:** Met · **Requirement:** MUST.

The public Git repository preserves commit identity, authorship, chronology and intermediate source changes, including the recent #405/#420/#417 implementations and tests.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.repo_public).

Evidence: [source 1](https://github.com/edithatogo/repository-standards); [source 2](https://github.com/edithatogo/repository-standards/commits/main); [source 3](https://github.com/edithatogo/repository-standards/commit/480ae17e735a124526befa7d1d50f72a0258e354); [source 4](https://github.com/edithatogo/repository-standards/commit/d57861252f8256be16912dc27f4cf7c63f13203c).

### repo_track

**Proposed answer:** Met · **Requirement:** MUST.

The public Git repository preserves commit identity, authorship, chronology and intermediate source changes, including the recent #405/#420/#417 implementations and tests.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.repo_track).

Evidence: [source 1](https://github.com/edithatogo/repository-standards); [source 2](https://github.com/edithatogo/repository-standards/commits/main); [source 3](https://github.com/edithatogo/repository-standards/commit/480ae17e735a124526befa7d1d50f72a0258e354); [source 4](https://github.com/edithatogo/repository-standards/commit/d57861252f8256be16912dc27f4cf7c63f13203c).

### repo_interim

**Proposed answer:** Met · **Requirement:** MUST.

The public Git repository preserves commit identity, authorship, chronology and intermediate source changes, including the recent #405/#420/#417 implementations and tests.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.repo_interim).

Evidence: [source 1](https://github.com/edithatogo/repository-standards); [source 2](https://github.com/edithatogo/repository-standards/commits/main); [source 3](https://github.com/edithatogo/repository-standards/commit/480ae17e735a124526befa7d1d50f72a0258e354); [source 4](https://github.com/edithatogo/repository-standards/commit/d57861252f8256be16912dc27f4cf7c63f13203c).

### repo_distributed

**Proposed answer:** Met · **Requirement:** SUGGESTED.

The public Git repository preserves commit identity, authorship, chronology and intermediate source changes, including the recent #405/#420/#417 implementations and tests.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.repo_distributed).

Evidence: [source 1](https://github.com/edithatogo/repository-standards); [source 2](https://github.com/edithatogo/repository-standards/commits/main); [source 3](https://github.com/edithatogo/repository-standards/commit/480ae17e735a124526befa7d1d50f72a0258e354); [source 4](https://github.com/edithatogo/repository-standards/commit/d57861252f8256be16912dc27f4cf7c63f13203c).

### version_unique

**Proposed answer:** Met · **Requirement:** MUST.

Consumer use is pinned to unique immutable Git revisions. The official criterion explicitly permits commit identifiers; this does not require a fabricated release number.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.version_unique).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/managed-files/manifest.json).

### version_semver

**Proposed answer:** Unmet · **Requirement:** SUGGESTED.

Delivery primarily uses immutable source revisions. CITATION has a historical CalVer value, but a consistently applied project-wide SemVer/CalVer release scheme is not established by current evidence.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.version_semver).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CITATION.cff); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CHANGELOG.md).

### version_tags

**Proposed answer:** Unmet · **Requirement:** SUGGESTED.

The local fetched tag inventory contains one privacy component tag, not a general per-delivery tag scheme. The public tag-list connector route was unsupported, so this is a bounded local observation.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.version_tags).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CHANGELOG.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md).

### release_notes

**Proposed answer:** Unknown · **Requirement:** MUST.

Before this candidate, CHANGELOG had no dated entry later than 15 November; recent reusable changes are documented in separate Conductor tracks and PRs. This candidate adds an explicit Unreleased summary dated 12 December. The GitHub releases collection is empty, and a complete intended-release-to-human-summary mapping remains unestablished.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.release_notes).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CHANGELOG.md); [source 2](https://github.com/edithatogo/repository-standards/releases); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/conductor/tracks.md).

**Remaining evidence:** Define the user-facing delivery/release scope and map every applicable release to a readable change/upgrade summary. Repository-wide reuse means the single-site continuous-delivery exception cannot simply be assumed.

### release_notes_vulns

**Proposed answer:** Unknown · **Requirement:** MUST.

No complete inventory of publicly known runtime vulnerabilities fixed in applicable releases was established. Lack of a detected dependency or CodeQL alert is not that historical inventory.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.release_notes_vulns).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CHANGELOG.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SECURITY.md).

**Remaining evidence:** Provide an aggregate release/CVE history, or confirm the criterion-permitted no-applicable-vulnerability basis. Do not invent N/A from an empty releases collection.

### report_process

**Proposed answer:** Met · **Requirement:** MUST.

SUPPORT and CONTRIBUTING describe issue submission and the publicly searchable, URL-addressable GitHub issue archive.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.report_process).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md); [source 3](https://github.com/edithatogo/repository-standards/issues).

### report_tracker

**Proposed answer:** Met · **Requirement:** SHOULD.

SUPPORT and CONTRIBUTING describe issue submission and the publicly searchable, URL-addressable GitHub issue archive.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.report_tracker).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md); [source 3](https://github.com/edithatogo/repository-standards/issues).

### report_responses

**Proposed answer:** Met · **Requirement:** MUST.

Between 12 June and 12 December 2026, all four submitted functional-defect reports received substantive maintainer acknowledgements. Counting all 23 control-assessment/coordination reports as defects yields 18 of 27 acknowledged submissions (66.7%). Duplicate dispositions count as acknowledgements of submitted reports. Deduplicating the legacy control topics yields only 7 of 16 acknowledged topics (43.75%); no majority-of-distinct-topics claim is made. All 72 non-dashboard reports and all 50 observed first comments are maintainer-authored; this is not independent customer-response evidence.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.report_responses).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md); [source 2](https://github.com/edithatogo/repository-standards/issues); [source 3](https://github.com/edithatogo/repository-standards/issues/76); [source 4](https://github.com/edithatogo/repository-standards/issues/162); [source 5](https://github.com/edithatogo/repository-standards/issues/180); [source 6](https://github.com/edithatogo/repository-standards/issues/309).

### enhancement_responses

**Proposed answer:** Met · **Requirement:** SHOULD.

Between 12 June and 12 December 2026, 32 of 45 enhancement/adoption requests received substantive maintainer acknowledgements (71.1%). All are maintainer-owned work. The first comment for each of all 50 commented non-dashboard issues was received and checked. The Renovate dashboard is excluded. This does not establish response latency, completion or independent customer satisfaction.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.enhancement_responses).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md); [source 2](https://github.com/edithatogo/repository-standards/issues).

### report_archive

**Proposed answer:** Met · **Requirement:** MUST.

SUPPORT and CONTRIBUTING describe issue submission and the publicly searchable, URL-addressable GitHub issue archive.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.report_archive).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SUPPORT.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md); [source 3](https://github.com/edithatogo/repository-standards/issues).

### vulnerability_report_process

**Proposed answer:** Met · **Requirement:** MUST.

SECURITY publishes the affected-repository reporting process and a no-sensitive-details fallback for requesting a private channel.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.vulnerability_report_process).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SECURITY.md).

### vulnerability_report_private

**Proposed answer:** Met · **Requirement:** MUST.

Live GitHub Security overview shows private vulnerability reporting enabled; SECURITY.md documents the route.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.vulnerability_report_private).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SECURITY.md); [source 2](evidence/security-disposition-20261212.json).

**Remaining evidence:** None

### vulnerability_report_response

**Proposed answer:** Unknown · **Requirement:** MUST.

The owner reports zero private vulnerability reports from 12 June to 12 December 2026, and the advisory overview shows zero records. The public review screened all 73 issue bodies, received 325 complete comments in 51 threads and examined 56 keyword-selected PRs, including five complete August timelines. Those owner-commissioned automated report/fix PRs have immediate owner-attributed review requests but later substantive handling after 83 days. The official criterion does not resolve that initial-response applicability distinction. Complete received issue comments coexist with limits on older edited issues, inline reviews and other channels; neither universal compliance nor an unambiguous violation is established.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.vulnerability_report_response).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SECURITY.md); [source 2](https://github.com/edithatogo/repository-standards/issues/72); [source 3](https://github.com/edithatogo/repository-standards/issues/180); [source 4](https://github.com/edithatogo/repository-standards/issues/309); [source 5](https://github.com/edithatogo/repository-standards/security/advisories).

**Remaining evidence:** Resolve whether the owner-commissioned report/fix and immediate review-request events meet the initial-response criterion, and close the stated public-channel coverage limits. Keep the answer unknown until supported; no further private report content is requested.

### build

**Proposed answer:** Unknown · **Requirement:** MUST.

Core Python policy tools run directly; the repository also delivers reusable container/provisioning material. A whole-project N/A cannot be assigned until the produced-result scope is explicit. The new interface/build index links the scoped contracts and actual optional image build while retaining the unqualified Rust adapter. Complete project-wide qualification is still unestablished.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.build).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/security/offline-ai/provision/Base.Dockerfile).

**Remaining evidence:** Distinguish directly runnable Python from project-produced artifacts requiring construction, and attach the applicable source build instructions/receipt. No new build was launched.

### build_common_tools

**Proposed answer:** Met · **Requirement:** SUGGESTED.

Documented core setup uses Python venv/pip and open tooling; container/provisioning source uses common build tools. Proprietary hosted CI availability is not asserted as necessary for building the core source.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.build_common_tools).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/security/offline-ai/provision/Base.Dockerfile).

### build_floss_tools

**Proposed answer:** Met · **Requirement:** SHOULD.

Documented core setup uses Python venv/pip and open tooling; container/provisioning source uses common build tools. Proprietary hosted CI availability is not asserted as necessary for building the core source.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.build_floss_tools).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/security/offline-ai/provision/Base.Dockerfile).

### test

**Proposed answer:** Met · **Requirement:** MUST.

Public Apache-licensed unittest suites are documented with a standard python -m unittest discovery invocation. This is evidence of an available suite and instructions, not a newly executed full-suite result.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.test).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/LICENSE); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml).

### test_invocation

**Proposed answer:** Met · **Requirement:** SHOULD.

Public Apache-licensed unittest suites are documented with a standard python -m unittest discovery invocation. This is evidence of an available suite and instructions, not a newly executed full-suite result.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.test_invocation).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/LICENSE); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml).

### test_most

**Proposed answer:** Unmet · **Requirement:** SUGGESTED.

The repository contains many behavioral suites, but this review has no current whole-project branch/input/functionality coverage denominator. Test count is not a coverage proof.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.test_most).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/tests/); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md).

**Remaining evidence:** A measured coverage denominator would improve this optional answer; it is not invented from source-file presence.

### test_continuous_integration

**Proposed answer:** Met · **Requirement:** SUGGESTED.

Policy-gate runs on pull requests and invokes compile checks plus the automated policy suite. Current main also has successful privacy, workflow security and CodeQL observations.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.test_continuous_integration).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/privacy-secrets.yml); [source 3](https://github.com/edithatogo/repository-standards/actions/runs/48937725234).

### test_policy

**Proposed answer:** Met · **Requirement:** MUST.

CONTRIBUTING asks for a concrete counterexample and useful regression test when behavior changes.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.test_policy).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/AGENTS.md).

### tests_are_added

**Proposed answer:** Met · **Requirement:** MUST.

Three recent substantive merged changes add or amend behavioral tests with their implementation: performance budgets #405, continuation readers #420 and CI intake #417.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.tests_are_added).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/commit/480ae17e735a124526befa7d1d50f72a0258e354); [source 2](https://github.com/edithatogo/repository-standards/commit/d57861252f8256be16912dc27f4cf7c63f13203c); [source 3](https://github.com/edithatogo/repository-standards/commit/17c31ac73b31524e33c99941c8204fb2b912cb64).

### tests_documented_added

**Proposed answer:** Met · **Requirement:** SUGGESTED.

CONTRIBUTING asks for a concrete counterexample and useful regression test when behavior changes.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.tests_documented_added).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/CONTRIBUTING.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/AGENTS.md).

### warnings

**Proposed answer:** Unknown · **Requirement:** MUST.

Current zizmor success covers workflows; reusable Python-quality source specifies Ruff. This review did not establish a current executed Python warning/lint census and its complete disposition. A reusable workflow definition alone is not execution evidence.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.warnings).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/python-quality.yml); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/zizmor.yml); [source 3](https://github.com/edithatogo/repository-standards/actions/runs/48937725232).

**Remaining evidence:** Bind the actual applicable language linter execution and remaining-warning disposition for the intended delivery; do not alter warnings merely for the badge.

### warnings_fixed

**Proposed answer:** Unknown · **Requirement:** MUST.

Current zizmor success covers workflows; reusable Python-quality source specifies Ruff. This review did not establish a current executed Python warning/lint census and its complete disposition. A reusable workflow definition alone is not execution evidence.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.warnings_fixed).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/python-quality.yml); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/zizmor.yml); [source 3](https://github.com/edithatogo/repository-standards/actions/runs/48937725232).

**Remaining evidence:** Bind the actual applicable language linter execution and remaining-warning disposition for the intended delivery; do not alter warnings merely for the badge.

### warnings_strict

**Proposed answer:** Unknown · **Requirement:** SUGGESTED.

Current zizmor success covers workflows; reusable Python-quality source specifies Ruff. This review did not establish a current executed Python warning/lint census and its complete disposition. A reusable workflow definition alone is not execution evidence.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.warnings_strict).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/python-quality.yml); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/zizmor.yml); [source 3](https://github.com/edithatogo/repository-standards/actions/runs/48937725232).

**Remaining evidence:** Bind the actual applicable language linter execution and remaining-warning disposition for the intended delivery; do not alter warnings merely for the badge.

### know_secure_design

**Proposed answer:** Met · **Requirement:** MUST.

The sole primary maintainer confirmed familiarity with the specific secure-design principles listed in the official criterion on12December2026.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.know_secure_design).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/AGENTS.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/privacy-secrets-standard.md); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/merge-conflict-workflow.md); [source 4](evidence/security-disposition-20261212.json).

**Remaining evidence:** None

### know_common_errors

**Proposed answer:** Met · **Requirement:** MUST.

The sole primary maintainer confirmed familiarity with common vulnerabilities and mitigations for this software on12December2026.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.know_common_errors).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/AGENTS.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/privacy-secrets-standard.md); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/merge-conflict-workflow.md); [source 4](evidence/security-disposition-20261212.json).

**Remaining evidence:** None

### crypto_published

**Proposed answer:** Met · **Requirement:** MUST.

Reviewed project mechanisms call standard hashlib SHA-256, OpenSSL signing and standard provider transport rather than defining a new primitive. The underlying mechanisms are implementable with FLOSS. Scope is the project mechanisms, not every consumer deployment.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_published).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/estate_audit_credential.py); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/inventory_private_store.py).

### crypto_call

**Proposed answer:** Met · **Requirement:** SHOULD.

Reviewed project mechanisms call standard hashlib SHA-256, OpenSSL signing and standard provider transport rather than defining a new primitive. The underlying mechanisms are implementable with FLOSS. Scope is the project mechanisms, not every consumer deployment.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_call).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/estate_audit_credential.py); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/inventory_private_store.py).

### crypto_floss

**Proposed answer:** Met · **Requirement:** MUST.

Reviewed project mechanisms call standard hashlib SHA-256, OpenSSL signing and standard provider transport rather than defining a new primitive. The underlying mechanisms are implementable with FLOSS. Scope is the project mechanisms, not every consumer deployment.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_floss).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/estate_audit_credential.py); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/inventory_private_store.py).

### crypto_keylength

**Proposed answer:** Unknown · **Requirement:** MUST.

SHA-256 source identities and upstream signing mechanisms are present. Git SHA-1 object identifiers also appear for native interoperability. This bounded review has not classified every value as a nonsecurity object ID versus an authorization/integrity mechanism or verified all effective key settings.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_keylength).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/estate_audit_credential.py); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/merge_conflict_verify.py); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/merge_conflict_tree.py).

**Remaining evidence:** Document the delivered security-mechanism/key inventory and distinguish native Git object identity from stronger authenticated integrity evidence. Do not mark all crypto criteria N/A or silently treat SHA-1 as a modern security hash.

### crypto_working

**Proposed answer:** Unknown · **Requirement:** MUST.

SHA-256 source identities and upstream signing mechanisms are present. Git SHA-1 object identifiers also appear for native interoperability. This bounded review has not classified every value as a nonsecurity object ID versus an authorization/integrity mechanism or verified all effective key settings.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_working).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/estate_audit_credential.py); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/merge_conflict_verify.py); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/merge_conflict_tree.py).

**Remaining evidence:** Document the delivered security-mechanism/key inventory and distinguish native Git object identity from stronger authenticated integrity evidence. Do not mark all crypto criteria N/A or silently treat SHA-1 as a modern security hash.

### crypto_weaknesses

**Proposed answer:** Unknown · **Requirement:** SHOULD.

SHA-256 source identities and upstream signing mechanisms are present. Git SHA-1 object identifiers also appear for native interoperability. This bounded review has not classified every value as a nonsecurity object ID versus an authorization/integrity mechanism or verified all effective key settings.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_weaknesses).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/estate_audit_credential.py); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/merge_conflict_verify.py); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/merge_conflict_tree.py).

**Remaining evidence:** Document the delivered security-mechanism/key inventory and distinguish native Git object identity from stronger authenticated integrity evidence. Do not mark all crypto criteria N/A or silently treat SHA-1 as a modern security hash.

### crypto_pfs

**Proposed answer:** Unknown · **Requirement:** SHOULD.

The project uses HTTPS and signing, but this review has not established whether it implements a project-level key-agreement mechanism or solely delegates transport to providers.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_pfs).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/estate_audit_credential.py).

**Remaining evidence:** Confirm the applicable mechanism and default behavior; choose N/A only if the official scope condition holds.

### crypto_password_storage

**Proposed answer:** Unknown · **Requirement:** MUST.

Core tooling accepts supplied credentials and does not advertise an end-user password database. A limited source search is insufficient to self-attest the absence of relevant storage across the delivered scope.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_password_storage).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/estate_audit_credential.py); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md).

**Remaining evidence:** Confirm that project-produced software does not store passwords for external-user authentication before proposing N/A; otherwise identify the actual storage scheme.

### crypto_random

**Proposed answer:** Unknown · **Requirement:** MUST.

A reviewed private-store helper uses Python secrets for temporary names. That alone does not inventory all cryptographic key or nonce generation in delivered mechanisms.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.crypto_random).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/scripts/inventory_private_store.py).

**Remaining evidence:** Confirm which keys/nonces the project generates and bind the appropriate secure-generator implementation, or justify N/A where no generation occurs.

### delivery_mitm

**Proposed answer:** Met · **Requirement:** MUST.

Source delivery and documented dependency acquisitions use HTTPS with pinned hashes; official actions are revision-pinned. No HTTP-only integrity hash was used as delivery authority in the reviewed setup.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.delivery_mitm).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/opengrep-explicit-targets-canary.yml).

### delivery_unsigned

**Proposed answer:** Met · **Requirement:** MUST.

Source delivery and documented dependency acquisitions use HTTPS with pinned hashes; official actions are revision-pinned. No HTTP-only integrity hash was used as delivery authority in the reviewed setup.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.delivery_unsigned).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/README.md); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/policy-gate.yml); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/opengrep-explicit-targets-canary.yml).

### vulnerabilities_fixed_60_days

**Proposed answer:** Unknown · **Requirement:** MUST.

The received public timeline identifies older automated injection-fix proposals and later central image/dependency findings. PR age alone does not establish a current unpatched medium-or-higher vulnerability; the relevant applicability, CVSS severity, earliest public disclosure, current patch status and exact project-released correction are not fully bound. A recent scan date does not reset an advisory clock, and an upstream fix or source merge does not establish a released correction.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.vulnerabilities_fixed_60_days).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SECURITY.md); [source 2](https://github.com/edithatogo/repository-standards/security).

**Remaining evidence:** Bind each applicable unresolved finding to its affected project release/package, public disclosure, severity, current patch status and exact project-released correction or removal.

### vulnerabilities_critical_fixed

**Proposed answer:** Unknown · **Requirement:** SHOULD.

Historical candidate-image records contain critical ImageMagick and libcurl matches. The received public timeline does not establish the complete applicable report-to-released-fix history. The official criterion asks for rapid fixing without a numeric deadline. Candidate image restrictions, scanner results and source merges cannot establish a zero-critical or rapid-remediation claim.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.vulnerabilities_critical_fixed).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/SECURITY.md); [source 2](https://github.com/edithatogo/repository-standards/security).

**Remaining evidence:** Complete the advisory-specific applicability and report-to-project-released-fix timeline; retain the existing image/vendor runtime qualification gates.

### no_leaked_credentials

**Proposed answer:** Met · **Requirement:** MUST.

At exact main5acf, Privacy and secrets run48937725234 and job150514993546 completed successfully, including the explicit scan and full-history checkout steps. Source has no capability-skip success path asserted here. This supports the proposed answer without claiming mathematical absence of all secrets or attempting credential use.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.no_leaked_credentials).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/privacy-secrets.yml); [source 2](https://github.com/edithatogo/repository-standards/actions/runs/48937725234).

**Remaining evidence:** Before external attestation, retain the current scan report/coverage and account for any known exposure or revocation history; do not publish secret values.

### static_analysis

**Proposed answer:** Unknown · **Requirement:** MUST.

Current zizmor and CodeQL runs are observed. Zizmor is source-appropriate for workflow files; broader Python/OpenGrep definitions and canaries do not alone prove execution for each applicable major delivery or complete finding disposition.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.static_analysis).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/zizmor.yml); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/reusable-opengrep-sast.yml); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/opengrep-sast-standard.md); [source 4](https://github.com/edithatogo/repository-standards/actions/runs/48937725232); [source 5](https://github.com/edithatogo/repository-standards/actions/runs/48937724515).

**Remaining evidence:** Bind an applicable FLOSS static-analysis result to the declared delivered source and retain disposition/timeliness evidence. CodeQL availability alone does not establish the FLOSS-tool criterion.

### static_analysis_common_vulnerabilities

**Proposed answer:** Unknown · **Requirement:** SUGGESTED.

Current zizmor and CodeQL runs are observed. Zizmor is source-appropriate for workflow files; broader Python/OpenGrep definitions and canaries do not alone prove execution for each applicable major delivery or complete finding disposition.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.static_analysis_common_vulnerabilities).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/zizmor.yml); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/reusable-opengrep-sast.yml); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/opengrep-sast-standard.md); [source 4](https://github.com/edithatogo/repository-standards/actions/runs/48937725232); [source 5](https://github.com/edithatogo/repository-standards/actions/runs/48937724515).

**Remaining evidence:** Bind an applicable FLOSS static-analysis result to the declared delivered source and retain disposition/timeliness evidence. CodeQL availability alone does not establish the FLOSS-tool criterion.

### static_analysis_fixed

**Proposed answer:** Unknown · **Requirement:** MUST.

Current zizmor and CodeQL runs are observed. Zizmor is source-appropriate for workflow files; broader Python/OpenGrep definitions and canaries do not alone prove execution for each applicable major delivery or complete finding disposition.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.static_analysis_fixed).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/zizmor.yml); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/reusable-opengrep-sast.yml); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/opengrep-sast-standard.md); [source 4](https://github.com/edithatogo/repository-standards/actions/runs/48937725232); [source 5](https://github.com/edithatogo/repository-standards/actions/runs/48937724515).

**Remaining evidence:** Bind an applicable FLOSS static-analysis result to the declared delivered source and retain disposition/timeliness evidence. CodeQL availability alone does not establish the FLOSS-tool criterion.

### static_analysis_often

**Proposed answer:** Unknown · **Requirement:** SUGGESTED.

Current zizmor and CodeQL runs are observed. Zizmor is source-appropriate for workflow files; broader Python/OpenGrep definitions and canaries do not alone prove execution for each applicable major delivery or complete finding disposition.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.static_analysis_often).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/zizmor.yml); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/reusable-opengrep-sast.yml); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/docs/opengrep-sast-standard.md); [source 4](https://github.com/edithatogo/repository-standards/actions/runs/48937725232); [source 5](https://github.com/edithatogo/repository-standards/actions/runs/48937724515).

**Remaining evidence:** Bind an applicable FLOSS static-analysis result to the declared delivered source and retain disposition/timeliness evidence. CodeQL availability alone does not establish the FLOSS-tool criterion.

### dynamic_analysis

**Proposed answer:** Unknown · **Requirement:** SUGGESTED.

Two actual receipt-boundary Atheris campaigns were recovered: 94,997 and 93,640 executions in 91 seconds each, with ten oracle controls and 35 deterministic seeds. Exact provider archives and seven packaged source identities were independently checked. This establishes selected Python-logic execution, not whole-delivery/native-memory-safety coverage, the separate deliberate-hang calibration or universal remediation timing. The original required-builder observation mismatch is preserved and repaired in this package; a new source change still needs its own hosted observation.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.dynamic_analysis).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/receipt-boundary-fuzz.yml); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/tests/fuzz/receipt_boundary.py); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/conductor/receipt-fuzz-qualification-20261129.md).

**Remaining evidence:** Receive the changed helper on the actual current source and retain executed-image/mutable-wrapper limits. Establish the applicable complete delivery scope, deliberate-hang calibration and any relevant remediation timeline before broader attestation.

### dynamic_analysis_unsafe

**Proposed answer:** Unknown · **Requirement:** SUGGESTED.

Two actual receipt-boundary Atheris campaigns were recovered: 94,997 and 93,640 executions in 91 seconds each, with ten oracle controls and 35 deterministic seeds. Exact provider archives and seven packaged source identities were independently checked. This establishes selected Python-logic execution, not whole-delivery/native-memory-safety coverage, the separate deliberate-hang calibration or universal remediation timing. The original required-builder observation mismatch is preserved and repaired in this package; a new source change still needs its own hosted observation.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.dynamic_analysis_unsafe).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/receipt-boundary-fuzz.yml); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/tests/fuzz/receipt_boundary.py); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/conductor/receipt-fuzz-qualification-20261129.md).

**Remaining evidence:** Receive the changed helper on the actual current source and retain executed-image/mutable-wrapper limits. Establish the applicable complete delivery scope, deliberate-hang calibration and any relevant remediation timeline before broader attestation.

### dynamic_analysis_enable_assertions

**Proposed answer:** Met · **Requirement:** SUGGESTED.

Two received native fuzz/corpus jobs executed ten assertion and adversarial oracle controls; the current source retains optimization-independent checks.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.dynamic_analysis_enable_assertions).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/receipt-boundary-fuzz.yml); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/tests/fuzz/receipt_boundary.py); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/conductor/receipt-fuzz-qualification-20261129.md); [source 4](evidence/badge-follow-up-findings.json).

**Remaining evidence:** None

### dynamic_analysis_fixed

**Proposed answer:** Unknown · **Requirement:** MUST.

Two actual receipt-boundary Atheris campaigns were recovered: 94,997 and 93,640 executions in 91 seconds each, with ten oracle controls and 35 deterministic seeds. Exact provider archives and seven packaged source identities were independently checked. This establishes selected Python-logic execution, not whole-delivery/native-memory-safety coverage, the separate deliberate-hang calibration or universal remediation timing. The original required-builder observation mismatch is preserved and repaired in this package; a new source change still needs its own hosted observation.

[Official criterion](https://www.bestpractices.dev/en/criteria/0?details=true&rationale=true#0.dynamic_analysis_fixed).

Evidence: [source 1](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/.github/workflows/receipt-boundary-fuzz.yml); [source 2](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/tests/fuzz/receipt_boundary.py); [source 3](https://github.com/edithatogo/repository-standards/blob/5acf0b5363d5b2fab33b17ceb45272da1804f339/conductor/receipt-fuzz-qualification-20261129.md).

**Remaining evidence:** Receive the changed helper on the actual current source and retain executed-image/mutable-wrapper limits. Establish the applicable complete delivery scope, deliberate-hang calibration and any relevant remediation timeline before broader attestation.

## Enrolment and remaining work

The existing account authenticated without a new authorization prompt, and
project 18037 was created for the exact repository URL. A truthful in-progress
application retains unknown answers. Creation does not establish that the
reviewed answers are saved, that Scorecard has reread the record, or that
alert #9 has closed.

Remaining security criteria require their actual scoped evidence. No detector
suppression, branch-protection weakening, invented response date, false N/A,
or automatic upgrade of release maturity is part of this application.
