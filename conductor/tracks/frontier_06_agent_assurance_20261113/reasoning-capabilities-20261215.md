# Source-aware evidence and explainable reasoning

Date: 15 December 2026. Owner: existing F06 and each existing consumer track.
Coordination: [#451](https://github.com/edithatogo/repository-standards/issues/451).
This continues the owner's accepted Rust-first recommendations, including useful
capability extensions. It does not admit a general solver, model, clinical rule,
scientific result or deployment. Archived repositories remain excluded.

## Shared provider received

[Provider #452](https://github.com/edithatogo/repository-standards/pull/452) adds
`explain_disposition` with contract `evidence-gate-explanation.v1`. Ordered reasons
come from the tier that determines the existing disposition; lower-priority
conditions may still be active. The original v1 function, eight inputs and all
256 outcomes are retained. No new dependency is used.

Qualified PR head: `db751d73411055673e2a9943208c7305ad01ea88`.
Received commit: `0de3d897364a89a327e19085e9a33e0cc588f3ec`.
Exact tree: `52b791fc41f27ec4d261bf8a9178e75a9d84138e`.
All six PR and eight receiving workflows passed. Native Rust 1.100.1 tests,
formatting and Clippy passed. The hosted Python 3.15.2 policy run completed
2,382 tests in 116.579 seconds: 2,321 passed, 61 capability skips, zero failures.
The local AF_UNIX EPERM failures were retained and resolved by the supported
hosted runner; no assertions were relaxed. Primary checks:
[PR native](https://github.com/edithatogo/repository-standards/actions/runs/49399228327),
[PR policy](https://github.com/edithatogo/repository-standards/actions/runs/49399228612),
[receiving native](https://github.com/edithatogo/repository-standards/actions/runs/49400072840),
[receiving privacy](https://github.com/edithatogo/repository-standards/actions/runs/49400072904),
[receiving catalogue](https://github.com/edithatogo/repository-standards/actions/runs/49400072925).

## Oncoreg scoped candidate received

[Oncoreg #25](https://github.com/edithatogo/oncoreg-nlp/pull/25) is received at
`c481de8e6b400d9723c0bb1e48b98c8e4134e3e5`, tree
`076c05f22ed3e633a91e88dd49e977503bf037e3`. The existing Rust module and actual
synthetic caller now validate exact subject/specimen/document revision/profile/time
binding, complete evidence replay and named fictional prerequisites. Conflicting
or invalid reported fields and unknown/missing prerequisites abstain. Source
size checks precede comparisons. The existing Python bronze boundary verifies
source bytes and SHA-256; Rust checks declared binding and parser replay.

The [red run](https://github.com/edithatogo/oncoreg-nlp/actions/runs/49399325697)
at `ffea2640fc74b248abd68e13ace1b5bf7941c45d` passed 13 prior tests, then failed
the new actual-CLI assertion because the legacy output did not abstain. Corrected
head `71805be30ae1d6bad5b81ce27ae89cf18e7c7aca` passed all 25 native tests and the
independent Python caller oracle/replay using Rust 1.99.1. All five PR and seven
receiving workflows passed. Primary checks:
[PR native](https://github.com/edithatogo/oncoreg-nlp/actions/runs/49400314802),
[receiving native](https://github.com/edithatogo/oncoreg-nlp/actions/runs/49400848870),
[receiving source](https://github.com/edithatogo/oncoreg-nlp/actions/runs/49400848821),
[receiving privacy](https://github.com/edithatogo/oncoreg-nlp/actions/runs/49400849096),
[receiving health](https://github.com/edithatogo/oncoreg-nlp/actions/runs/49400848909).

The inherited ALint installer failed after upstream moved repositories. The
repair uses upstream's immutable bundled installer, keeps binary v0.22.1 and
requires its original release signature; the hosted job verified both. Frozen v1
source, semantics and artifacts remain intact beside the separate v2 gold result.
T24 stays partial; clinical rules, data/model admission, neural/hybrid comparisons,
staging and independent scientific acceptance remain open. The [owning issue](https://github.com/edithatogo/oncoreg-nlp/issues/9)
records receipt without closing its wider programme.

## Additional consumer implementations

### rcagent explanation implementation received

[rcagent #275](https://github.com/edithatogo/rcagent/pull/275) qualified exact head
`94ef16ce6ffeaf4178677bacfa16ed12c0a0f76a` and is received at
`4208e77be9eb0a23b2c4d6e0123f5b0d43b6d1b7`, with reviewed tree
`1868b8c5e52e96af3fab236d5fa21318d759e2a1`. It pins the received provider
`0de3d897364a89a327e19085e9a33e0cc588f3ec`. One internal inspection supplies both
the original `validate_result` and additive `explain_result`. Actual request
admission vetoes still stop before native evaluation. A labelled hypothetical
allows at most eight Boolean changes and two native assessments; it never mutates
the accepted state or confers authority. Every disposition must match the frozen
Python oracle; missing or failed selected native execution remains explicit.

The D3 explanation replays the existing recipient/cutoff packet before exposing
visible source-version/span bindings and clock bounds. Missing, future and
unentitled queried IDs share an identical generic answer. Unknown and conflicting
clock states remain explicit. Existing visibility and temporal filtering are
unchanged; no source text crosses the small native gate boundary.

Local Rust 1.100.1 checks and 228 focused Python tests passed. The full local run
reported 6,479 passes, 11 skips and 53 failures with 94.65% coverage. One failure
passed after fetching its exact historical Git object; the other 52 were unchanged
socket tests blocked by local AF_UNIX EPERM. The full local gate remains recorded
as failed. No assertion or capability skip was weakened.

The [hosted native run](https://github.com/edithatogo/rcagent/actions/runs/49402124494)
passed both protocols across all 256 inputs and 12 independent reason cases, plus
three native unit tests. Its actual artifact binds the unchanged oracle digest
`sha256:171f198b334bdf54f510e9131362620503669c67e0b0e5694cd211751b38d8e0`
and Linux x64 binary
`sha256:ace70e80ed68f19e8d865787aee3602db0224cbb6351cd6e03fecf03810414db`.
The artifact's provider identity matches the received commit. This is a bounded
synthetic policy measurement, not device-wide deployment or clinical qualification.

The [hosted Quality matrix](https://github.com/edithatogo/rcagent/actions/runs/49402124298)
passed all required platform contexts and the combined branch-coverage gate:

| Hosted path | Tests | Coverage |
|---|---|---|
| Ubuntu, Python 3.15.2 | 6,543 passed; zero failures/skips | 95.20% |
| Ubuntu, Python 3.11 | 6,543 passed; zero failures/skips | 95.20% |
| macOS | 6,524 passed; 19 platform skips; zero failures | 94.72% |
| Windows | 6,208 passed; 335 platform skips; zero failures | Included in combined gate |

The combined job merged all four coverage files and passed the unchanged 90%
threshold: 23,621/24,496 lines and 8,347/9,068 branches, or 95.24% combined. Supported hosted runners resolved the local socket
failures without weakening tests. Python 3.15/macOS reported an upstream pydicom
ByteString deprecation; Windows also reported its existing NumPy MinGW build as
experimental/testing-only. This source qualification does not qualify that binary
for production. All six ordinary PR workflows passed; CodeQL language checks also
passed. The existing offline AI security workflow remained queued, and the
unchanged merge-conflict reconciliation `pull_request_target` observer had a
pre-existing startup failure also observed on unrelated dependency heads. Its
separate receiving [push observer](https://github.com/edithatogo/rcagent/actions/runs/49405397243)
passed. The queued scanner and failed observer are not passed checks,
and neither was altered or bypassed. The normal server-protected merge succeeded.

The received tree exactly matches the reviewed tree. All eight ordinary receiving
push workflows passed, including [Quality](https://github.com/edithatogo/rcagent/actions/runs/49405395467),
[native parity](https://github.com/edithatogo/rcagent/actions/runs/49405395554),
[privacy](https://github.com/edithatogo/rcagent/actions/runs/49405395389) and
[Skill Conformance](https://github.com/edithatogo/rcagent/actions/runs/49405395258).
The receiving Quality run passed all four platform suites, combined coverage and
the stable Ubuntu status; receiving CodeQL checks also passed. The separate
[offline AI run](https://github.com/edithatogo/rcagent/actions/runs/49405396524)
remained queued and is not counted as completed.

### Sourceright revision implementation received

[Sourceright #171](https://github.com/edithatogo/sourceright/pull/171) qualified exact
head `6b9c2c34255db2d03a168e551abb5c0290c180bb` and is received at
`7bcf88b88e1eb2422b9fdcc9a5c3835e29af779b`, with the identical reviewed tree
`43b8830f85e4f430ce339551a51e137f01b0e171`. The existing CLI and read-only MCP tool
gain a full-snapshot revision mode. All premises of an observation must remain
current, while separately retained observations provide alternatives. Withdrawal,
source replacement, changed manuscript/claim/view/policy and late evidence update
attributed observation lists and retain stale records with reasons. Opposed current
assessments remain visible together. No current support means unknown support.

Existing SHA-256, serde, citation parsing and the v2 graph are reused. Claim hashes
bind the existing extracted `ClaimNode.text`; the full manuscript hash binds the
original bytes. Currentness does not establish entailment, assessor authenticity,
view authorisation or truth. The caller supplies its complete current source view
and owns durable history. No event store, inference engine or dependency is added;
v1/v2 outputs and the existing CiteWeft pin are retained.

Independent review found that counting extracted citations could itself allocate
before a graph limit, especially when one LaTeX command contained many keys and
no claims were extracted. The corrected shared parser reserves cumulative limits
before copies: 1,024 intermediate occurrences and 1 MiB of copied citation surfaces.
The new path passes those bounded parsed parts directly into the existing v2
builder, capped at 100,000 claim-by-citation comparisons. Compact regressions prove
early rejection without executing a large allocation case. Legacy entry points
retain their semantics; the parser is not copied.

Rust 1.94.1 local qualification passed: 409 tests, zero failures, one existing
credential-gated Zotero smoke ignored; formatting, all-target Clippy with warnings
denied and locked check passed. Fifteen new revision integration tests and two
shared-parser boundary tests cover actual CLI/MCP behavior, source changes,
contradictions, missing evidence, UTF-8/CRLF/overflow spans, redacted errors and
resource bounds. Input/report schemas, actual CLI example and all MCP cards agree.
The [hosted CI](https://github.com/edithatogo/sourceright/actions/runs/49402075695)
passed native jobs on Linux, macOS and Windows, docs and dependency policy.
All nine PR workflows passed, including security and the packaging compatibility
dry run. No release was published. The receiving
[CI](https://github.com/edithatogo/sourceright/actions/runs/49403807453) also passed
all three native platforms and the documentation/dependency checks. All ten
ordinary receiving push workflows passed, including
[Quality](https://github.com/edithatogo/sourceright/actions/runs/49403807567),
[Security](https://github.com/edithatogo/sourceright/actions/runs/49403807474) and
[privacy](https://github.com/edithatogo/sourceright/actions/runs/49403807530).
The separate CI Learning Candidates run was conditionally skipped; it is not a
passed check or part of the ten ordinary receiving workflows.

## Central record validation

The final record preflight repeated the prescribed Python 3.15.2 policy suite
against the received provider base and current documentation/profile changes:
2,382 tests in 98.673 seconds, with 2,318 passed, 61 capability skips, two failures
and one error. All three unsuccessful cases are unchanged
`test_offline_dlp_socket_contract` tests where this local workspace rejects
AF_UNIX creation with EPERM. This is a recorded failed local gate; the submitted
record head requires its own hosted policy qualification. No assertion, skip,
security check or runtime policy was changed to obtain a pass.

Independent record review confirmed that all 17 original source-review snapshots
and previous delivery records are retained, the reviewed receiving trees match,
and no general engine, clinical rule or deployment is admitted. JSON/history
preservation, Conductor context and diff hygiene are checked with the final source.

## Shared scope and rollback

No archived repository, private dataset or historical scientific result was
modified. All newly outgoing fixtures are original synthetic examples. Installed
pinned Gitleaks/Presidio scanned exact changed source before transfer; real
recognizer canaries passed. Scanning and passing software tests do not establish
clinical-data admission or source truth.

Rollback is an ordinary revert of the owning consumer increment or its previous
provider pin. v1 formats and independent reference functions remain available.
The earlier Lemmalog experiment, including all four source-freshness failures,
remains byte-preserved. Scallop learning, Kolibrie streaming and a Lemmalog
full-recompute profile require a demonstrated workload and independent semantic
qualification before adoption. The larger F06 programme is not complete.
