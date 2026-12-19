# Offline AI security estate rollout — 2026-11-11

Status: **central source received; bounded hosted image controls passed; residual vulnerability, isolated runner and consumer qualification open**.

Current Go dependency preparation: [#446 verified native resolution and hosted build](go-446-candidate-20261216.md).
The exact generated inputs are bound for preparation; current promotion and
receiving checks remain required. Existing operational gates remain open.

Current Dictate preparation source review: [G2 preparation — 15 December 2026](workbench-dictation-g2-review-20261215.md). Combined receiving source 381abc2 includes the actual received keyboard correction. Its fresh strict scan covers 133 targets and 20 reviewed local flows; the browser summary moves to lines 219–222 with unchanged span bytes. Prior 27e package evidence keeps its original source identity. Central and consumer qualification remain pending. Engineering closure and G2 remain open.

Current bounded Dictate follow-up: [Actions qualification source review — 15 December 2026](workbench-dictation-actions-review-20261215.md). Retains the received beta review and adds one explicitly local readiness flow; final source and receiving identities remain required.

Latest bounded receiving work: [Dapane/MCHS hosted scanner integration — 12 December 2026](dapane-hosted-receiving-20261212.md).

Earlier consumer review at #464 and #466: [Workbench attended dictation — 15 December 2026](workbench-dictation-review-20261215.md). Source-bound local-flow review only; hosted policy/image and consumer receiving gates remain required.

[Specification](spec.md) · [Implementation plan](plan.md)

Workbench #147 merged after the review of `836d0bc` in #465 and #467. The combined source at `5bafe08` has 19 reviewed locations in 130 scanned files. The additional location is the attended same-origin Dictate request from #464 and #466. Three terminal locations moved without a change to their matched code. Only the caller's policy SHA is normalized. Any other source change requires another review.

The [Windows standard-user run](https://github.com/edithatogo/aegisworkbench/actions/runs/49488078883) on Workbench #149 could not read the private export. The [focused check](https://github.com/edithatogo/aegisworkbench/actions/runs/49490117908) at `e528d26` exercised the staged copy with read and execute access for the disposable account. This changes the reviewed source digest only. The 130 targets, rules and all 19 reviewed locations are unchanged.

## Estate discovery and rollout receipts

GitHub search `user:edithatogo archived:false fork:false` returned 177 repositories on 2026-11-11, including `repository-standards`. An additional accessible repository (`academic-research-skills`) was included via owner-affiliation discovery. Search `is:pr is:open head:security/offline-ai-security-rollout-20261111` reported **175 open consumer PRs**. These are proposals, **not** active controls.

Two exceptions require separate remediation:
- `Budget_2026_MMH`: branch and workflow committed; creating a PR returned GitHub 403 `Resource not accessible by integration`.
- `nztaxmicrosim`: branch created; GitHub ruleset rejected file creation with 409 `Changes must be made through a pull request`. No executable caller committed.

No existing workflows were removed or replaced. Several existing repositories already deploy the independent Gitleaks/Presidio guard; this new strict-offline profile is additive.

## Requirements and MoSCoW

**Must**
- Immutable SHA reference for central workflow and immutable SHA-256 local security image.
- Runner checkout performed with no persisted credentials, scanner execution in `--network none` container, no runtime downloads or model fetches.
- Runner image includes independently verified Gitleaks, Opengrep, Presidio, anonymizer, GLiNER and Promptfoo with hashes/SBOM; local model weights only.
- Gitleaks complete git history plus changed-range scan; Opengrep taint rules; fail-closed runtime DLP; deterministic mock red-team cases.
- Repository and central implementation CI must be validated, including negative controls; evidence never contains raw secret/PII values.
- CI runner should enforce protected non-root execution, resource constraints, isolation, no workflow-token access in scanning container, and local-only caches.
- Exemptions are tracked with precise provenance, not blanket ignores.
- Protected repository exceptions remediated without bypassing branch rules.

**Should**
- Add real application ingress, retrieval, MCP, logging and egress DLP integrations; mock-only tests cannot substantiate live protection.
- Validate Rust and TS sanitizer implementations independently; a Python wrapper alone is not sufficient.
- Review source-to-sink reachability on real code bases; quantify false positive/false negative rates.
- Reconcile estate manifest, managed-files registry, privacy-secrets standard and Conductor requirement tests.
- Enforce code coverage against seeded adversarial datasets and observed boundary integrations.

**Could**
- Generate SARIF with value-free annotations; produce sealed local compliance receipts and a periodic attestation.
- Hardware-backed isolated runners and offline artifact mirror.

**Won't yet**
- Hosted LLM judges, live token verification, auto-downloads inside scanning, or claims of complete PII recall.

## Executable tracks

- [ ] 01. Qualify scanner container image and binary/model digests, generate SBOM and local SPDX record.
- [ ] 02. Provision self-hosted runner labels and network denial; verify no egress via test harness.
- [ ] 03. Integration-test exact Gitleaks and Opengrep CLI arguments against pinned binary versions (positive and negative fixtures).
- [ ] 04. Integration-test Presidio+GLiNER model loading, offsets, clinical and financial fixtures, failure-closed behavior and offline dependency enforcement.
- [ ] 05. Validate Promptfoo provider API against pinned CLI and add real, local agent providers.
- [ ] 06. Add per-language sanitizer contracts for Python, TypeScript and Rust and enforce genuine egress interception.
- [ ] 07. Resolve repository exceptions and audit PRs, checks, branch policies and merges.
- [ ] 08. Update caller workflow SHA only after qualified central merge; roll out merges one by one after checks pass.
- [ ] 09. Reconcile all managed-file and estate conformance contracts; publish no-sensitive-data aggregate outcomes.

## Known limitations

A GitHub-managed controller/checkout requires GitHub connectivity even when the scanner container cannot reach the network. Configuration labels such as `SECURITY_NO_EGRESS` are not sufficient proof; namespace/container/network tests must demonstrate denied egress. Regex/SAST/NER detectors are bounded, and 100% detection across arbitrary PII and unknown code is not establishable.

## Continuation evidence — 2026-11-11

- Added a tracked-content AI detector (`security/offline-ai/scripts/detect_ai.sh`), including generic filename imports. Its five local synthetic fixture tests passed using Python pytest; this is not proof of whole-estate classifier recall.
- Added dedicated regression fixtures for the AI detector, enabled on the offline runner for all repositories.
- Hardened container options with `--pull=never`, a non-root UID, a readonly workspace, a dedicated writable tmpfs and tool-specific offline cache environment variables. Scanner execution stays `--network none`.
- Added a **non-mocked Presidio/GLiNER integration smoke suite**, required when AI code is detected. No successful full-model run has yet been observed. This remains a blocking qualification gate.
- Scanner runtime policy checkout now points at the updated immutable commit `dc52f7b5364253d7ff94684a8c8a62d97e349d88`. Consumer reusable workflow calls are still pinned to `36362fa872e4ce747266a6e795fcefa3dd343f67`; these call the changing central draft only after their PRs are updated to the qualified final SHA.
- The two identified exceptions remain unresolved: `Budget_2026_MMH` (403 creating PR) and `nztaxmicrosim` (409 protected-branch write).
- GitHub Actions security lint, policy and existing privacy workflows were observed queued/pending during these commits, not passing. Do not merge based on these observations.

## Implementation tranche — offline contracts and source-to-sink assurance

Implemented in the central draft PR:

- `security/offline-ai/security/agent_boundary.py`: explicit DLP ingress and egress contracts, preventing tool invocation when sanitization fails and normalizing potentially sensitive exception text from transformations.
- `security/offline-ai/tests/test_agent_boundary.py`: five offline boundary regression tests, passed in a local isolated test environment using a minimal test-only DLP stub; production detector behavior was not tested by these five cases.
- `security/offline-ai/security/verify_assets.py`: SHA-256 verifier for a reviewed local asset manifest, trusted-root enforcement, duplicate and symlink rejection, required GLiNER config/weight verification.
- `security/offline-ai/tests/test_verify_assets.py`: seven positive/negative synthetic manifest cases passed locally (tampered weights, missing weights, duplicates, symlink, untrusted root, malformed manifest).
- `security/offline-ai/docker/Dockerfile`, `docker/build_offline.sh`, `docker/README.md`: offline build recipe requiring a preloaded digest-pinned base, local wheels, package hashes, binaries, Promptfoo and GLiNER files. Not built, qualified or deployed; provisioning assets are not present.
- `security/offline-ai/fixtures/taint/`: Python, TypeScript and Rust positive/negative fixtures; `scripts/verify_sast_fixtures.py` requires the real Opengrep executable to detect all three positive examples without flagging benign controls. Not yet executed against the binary.
- `security/offline-ai/run.sh`: asset verification and SAST rule qualification now execute before repository scan; locally runnable unit tests are invoked in scanner before conditional model tests.
- Central reusable workflow references scanner policy commit `06def09d9595bce33fc43fa390940a3c61fce125`. Consumer caller references are unchanged pending central qualification and merge.

The 12 locally executed unit cases are **not** a complete validation of the scanner stack. Requirements 01–09 remain open until independent asset/model verification, full real-tool tests, network-denial tests, cross-language runtime integrations and estate-wide reconciliation succeed.

**Design limitation:** explicit `guarded_invoke` and `guarded_transform` calls do not automatically interpose on unmodified application code. Product-level interception and Rust/TypeScript compatibility remain open, and Python `sanitize_context` must not be treated as proof of anonymization.

## Security engineering tranche — continuation

Additional centrally committed assets and status:

| Track | Implemented locally | Qualification remaining |
| --- | --- | --- |
| 01 Offline supply chain | Offline-only Dockerfile, vetted wheelhouse and binary contract, digest-locked base-image requirement, local manifest checksum verifier with 7 synthetic tests | Actual image build, complete dependency lock and signed release/SBOM |
| 02 Offline isolation | Loopback-only network namespace preflight with 5 synthetic tests | Real Docker network and ephemeral runner verification, host firewall policy |
| 03 Gitleaks | Ephemeral clean/secret synthetic Git-history qualification script; no test secrets committed | Execute against pinned Gitleaks binary and verify correct CLI flags |
| 04 Opengrep | 8 positive/negative language fixtures, including spoofed sanitizer tests; intrafile taint flag; no generic TypeScript sanitizer exemption | Execute against real Opengrep, qualify Rust coverage and all rule syntax |
| 05 DLP | Validated NHI and Medicare recognizers with 5 synthetic tests; model and checksum gates | Production Presidio/GLiNER integration, PHI recall and false-positive evidence |
| 06 Agent boundaries | Explicit input/result sanitization, normalized tool exceptions; regression first exposed an unsanitized tool response and exception and both were fixed | Integrate into actual agent ingress, retrieval, MCP, logs and egress |
| 07 Local red-team | Repo-scoped real-agent Python Promptfoo provider and integration configuration; 5 provider tests | Actual local agent adapters, adversarial corpus quality, pinned CLI |
| 08 Estate rollout | Retained 175 draft consumer PRs; central PR #126 updated, no merges | Two protected repository exceptions, repin after central qualification |
| 09 Evidence | Updated README and granular Conductor receipts | Publish value-free SARIF and audited aggregate receipt |

Local unit-testing evidence: 29 checks passed across asset integrity, network namespace, synthetic identifiers, agent-boundary behavior and constrained provider loading; three additional focused shell AI-detector tests passed locally. These tests use synthetic fixtures; they do **not** prove model PII recall, production agent boundary coverage or real scanner binary execution.

A negative TDD run caught two cases in `guarded_invoke`: returning raw tool output and propagating a tool exception with unmasked contents. The implementation now sanitizes the sink result and suppresses unsafe exception text. A separate AI-detector correction distinguishes an inspection error (exit 2) from a genuine absence of AI code (exit 1), preventing accidental skipping of conditional security checks.

**Remaining hard blockers:** preprovisioned vetted image/weights, real Opengrep/Gitleaks/Promptfoo and GLiNER qualification, end-to-end application interception, vulnerability review and branch-policy exceptions. The local image build recipe is not itself a built image or verified SBOM.

## Final local security hardening in this tranche

- Discovered and repaired an offline **data-leak channel via GitHub Actions logs**: Opengrep findings and Promptfoo outputs were previously emitted to standard output. The new `security/quiet_exec.py` executes scanner controls with stdout/stderr redirected to `DEVNULL`, emits fixed labels only on failure, and suppresses potentially sensitive exception/response text. Four synthetic local tests passed, including a failing child process that prints a synthetic canary.
- Required loopback-only namespace check, model asset hash verification and real Gitleaks positive/negative temporary Git-history qualification before repo scanning. No secret fixtures are committed for Gitleaks history testing.
- Strengthened Opengrep policy against **no-op sanitizer-name spoofing**. Only explicitly qualified Python sanitizer paths are accepted; TypeScript currently has **no approved sanitizer** pending a real implementation. Added two spoof fixtures and selected Opengrep `--taint-intrafile`.
- Fixed the fail-open AI-code classification path: detector now returns 2 on Git inspection error, and the orchestration aborts rather than silently skipping AI stages. Three additional local shell regression tests passed.
- Added tests and wiring for all new modules. In total **36 distinct local focused tests passed** in the development sandbox across the Python boundary, asset verifier, local agent provider, clinical identifiers, network isolation, quiet executor and shell AI detector. This excludes unverified real Opengrep/Gitleaks/GLiNER/Promptfoo integration and no whole-repository test-suite pass is claimed.
- Real-model GLiNER, Opengrep and Gitleaks fixture checks are **not verified** until the pinned scanner image and pre-provisioned model assets are made available to the self-hosted runner.

**Risk register:** CI logs must never contain raw findings, snippets, model responses, prompts, PII, PHI or plaintext secrets. The runtime intentionally returns only coarse control-failure labels. A privacy-safe count/receipt format can be added after integration, without exposing matched values.

## Cross-language DLP and regression evidence

Completed in this tranche:

- Added a local, private Unix socket `security/dlp_socket.py` broker, wrapping the Python sanitizer for other native runtimes, with 1 MiB payload limits, 0700 parent directory, 0600 socket, duplicate JSON-key rejection and fixed value-free error responses. Seven broker tests passed.
- Added Node.js + TypeScript-compatible, dependency-free `clients/node/dlp-client.mjs` / `.d.mts` with strict socket path, timeout, payload/response caps, transport failure and no HTTP. Five Node tests passed.
- Added Rust `clients/rust/` typed `serde_json` Unix client and tests, **not compiled in this environment**; exact dependency and Cargo.lock qualification remain open.
- Added an actual Python broker↔Node client process interoperability fixture, with two passing synthetic tests, including a value-free rejection response.
- Added deterministic seeded checksum metamorphic tests for AU Medicare and both NZ NHI formats (2,400 generated input cases plus mutations), all three pytest tests passed.
- The central scanner's `run.sh` includes Python broker tests, Python↔Node interop, standalone Node tests and identifier property tests as required controls.
- The isolated privacy wrapper `security.quiet_exec` removes raw findings, tool outputs and stack traces from GitHub CI logs; its four regression tests passed.
- The local focused regression run passed **48 Python tests and 5 Node tests**. It used a test-only DLP stub for socket/boundary checks. It does not establish real GLiNER/Presidio integration recall or prove Rust correctness.

Outstanding mandatory qualification:

1. Fully validated image, actual Gitleaks/Opengrep/Promptfoo CLI and Presidio/GLiNER model tests.
2. Real agent, retrieval and MCP adapters in each application; no automatic instrumentation is claimed.
3. Rust `cargo test --offline --locked` and TypeScript consumer integration with a live model-backed socket server.
4. Deployment on a hardened ephemeral, private, self-hosted runner with measured network isolation and log review.
5. Two GitHub repository policy exceptions, repinning 175 consumer callers to the final qualified central commit, and merging only after checks pass.

## Qualification tooling repairs — 2026-11-15

Follow-up for `unimelb-thesis-template-typst` PR #9:

- Replaced the partial manifest with schema 2, requiring complete inventories of
  supplied scanner binaries, locked wheels, Promptfoo files and model files.
  Verification runs against the vendor bundle before Docker, and against image
  paths before package installation. Unlisted files, tampering, path aliases and
  unsafe links fail closed. The manifest still requires independent approval.
- Added `docker/qualify_image.py` to execute eight real runtime, network,
  manifest, asset, Gitleaks, Opengrep, model and Promptfoo controls against a
  local digest-pinned image. All stages use one exported immutable policy
  snapshot and explicit container entrypoints. Private outcome receipts retain
  failed and unexecuted stages and container-cleanup results without raw output.
- Added `scripts/qualify_model.py`, which requires the three exact real-model
  tests and every setup/call/teardown phase to pass. Skipped, deselected, missing,
  extra or incomplete tests cannot qualify the model. Pytest configuration,
  plugin autoload and inherited options cannot alter the intended test set.
- Repaired consumer-directory Python import shadowing: the trusted quiet
  wrapper and its child controls use safe-path mode. Three process regressions
  reproduced false success before the fix and passed after it on Python 3.15.1
  and 3.15.2.
- The Python 3.15.2 policy command
  `PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v` completed
  with **186 tests: 151 passed and 35 existing capability-dependent skips**.
  This includes 7 asset-preflight, 11 image-orchestration, 12 model-orchestration
  and 3 trusted-Python regression tests. An additional 57 focused asset cases
  passed on both Python 3.15.1 and 3.15.2. Eight synthetic real-pytest protocol
  scenarios confirmed acceptance of complete passes and rejection of skipped,
  errored, incomplete or unexpected model-test execution.
- Restored the consumer's disabled Typst CI and executed it on PR #9 head
  `52b9ce77354183fcfe7c4a663a3901b6665e702c`.
  [Run 43608782761](https://github.com/edithatogo/unimelb-thesis-template-typst/actions/runs/43608782761)
  passed all four profiles (default, draft, print and screen), including
  formatting, compilation and PDF validation. Repository runner settings showed
  no configured self-hosted runners; this build does not qualify offline scanning.

The orchestration tests use fake Docker or synthetic pytest reports. No actual
scanner image was built or qualified, no approved asset bundle or model was
supplied, and no runner was registered. Steps 01–09 remain incomplete. The
central rollout and consumer PR #9 remain draft until their real qualification
gates pass; this tranche does not authorize a qualified-release claim or
consumer merge. Existing application-adapter and Rust qualification gaps remain.

## Runtime provisioning continuation — 2026-11-15

- Reconciled source repair PR #140: merged into the existing rollout branch at
  `0523a1d450476f5e49265f9ec1c888691e1b4884`, with successful source checks and
  the fix branch already pruned. Central PR #126 remains draft.
- No remote device was connected at this checkpoint. The development workspace
  had no container engine or writable cgroup controls and subsequently became
  unavailable. It was not registered as a security runner.
- Added independently pinned upstream acquisition and a separate metadata-only
  candidate-lock workflow. Missing reviewed locks fail preparation before any
  download. Generated candidates remain unreviewed until their complete hashes,
  versions and provenance are checked and committed.
- Repaired the native GLiNER model format and selected a built-in, local-only
  Deberta uni-encoder path. Preparation converts the verified tensor checkpoint
  to safetensors and supplies its complete local tokenizer/encoder configuration.
- Added actual container-state checks for non-root identity, zero capabilities,
  no privilege escalation, read-only policy/root mounts and finite cgroup-v2
  memory, process and CPU limits. Requested Docker flags alone are insufficient.
- Added hosted preparation followed by network-denied Docker build and the real
  image controls. Evidence retains exact source/image/manifest identities.
  Binary registry export was subsequently withheld pending the redistribution
  review recorded below. Hosted success cannot register a runner or qualify the
  central release by itself.

Eleven native-model contract tests passed on Python 3.15.2 before the workspace
connection was lost. The combined source and subsequent preparation/container
regressions require hosted verification; no image/model execution result is
claimed by this source checkpoint. Requirements 01–09 remain open, including
real self-hosted runner eligibility, host isolation, vulnerability review and
applicable application/language qualification. Consumer PR #9 remains draft.

## Reviewed preparation follow-up — 2026-11-15

The workspace recovered and Python 3.15.2 was restored. The combined policy
suite initially reproduced a stale image-test failure marker left after the
runtime check became `security.verify_container`; correcting the marker restored
the required failure-path coverage. The first hosted policy run reproduced that
same defect. Its privacy and Actions-security checks passed, and
[candidate run 43651617676](https://github.com/edithatogo/repository-standards/actions/runs/43651617676)
completed using Python 3.15.1. Its three public candidate files were reconstructed
from retained chunks and verified against their exact byte lengths, SHA256 and
Git blob identifiers.

The first image run reached the Docker host and failed at upstream preparation
with the expected unreviewed-lock catalog. Its retained execution receipt keeps
release, runner and application qualification false. No scanner execution is
inferred from that attempt.

The follow-up also requires byte equality between the selected policy workflow
and the calling commit after normalizing only the single immutable policy SHA.
Regression cases reproduced the old acceptance of changed container entrypoints
and network flags, then verified rejection. Model preparation now preserves
private fixed-stage failure receipts, pinned model cards and associated
source-code license texts, with exact attribution hashes and explicit scopes.

The reviewed dependency commit retains all 21 shared privacy pins/hash sets and
verifies all 18 additional Python releases and 603 unique npm releases against
upstream metadata. Four exact transitive npm overrides resolve the reported
advisories; the final npm audit reports zero known advisories. The committed
`security/offline-ai/provision/dependency-review.json` binds the reviewed lock
bytes and records the source checks, advisory dispositions and remaining real
execution gates. Native optional packages remain included without lifecycle
scripts, with a silent libsql/esbuild execution check during preparation.

The integrated Python 3.15.2 policy suite completed with **250 tests: 215 passed
and 35 existing capability-dependent skips**. It includes 19 container-control,
12 immutable-source, 13 vendor-preparation and 9 model-preparation cases. Shell
syntax and diff whitespace checks passed. These source tests do not substitute
for the required Python 3.15.1 model and image execution.

Central PR #145 contains this preparation work. Central PR #126 and consumer
PR #9 remain draft while real image execution, image vulnerability review,
isolated self-hosted runner eligibility and applicable integration gates remain
open. No runner has been registered and no consumer pin has been changed.


## First hosted preparation result — 2026-11-15

[Run 43653722717](https://github.com/edithatogo/repository-standards/actions/runs/43653722717)
passed the actual binary downloads, Python wheel installation and dependency
check, Promptfoo native SQLite/esbuild smoke, and model export on Python 3.15.1.
The retained model receipt records GLiNER 0.2.30, CPU Torch 2.15.0+cpu,
Transformers 5.22.2, safetensors 0.8.0, sentencepiece 0.2.3 and protobuf 7.36.2.
Its tokenizer export is 16,034,016 bytes, within the existing 16 MiB limit.
Model inference and scanner-image qualification remain separate unexecuted gates.

Preparation then failed during manifest finalization. The wheel builder puts
uv's one-byte build-only metadata beside its wheels, which the strict flat
wheelhouse verifier rejects. The follow-up stages the exact three expected
regular wheels from temporary build output. Unexpected and aliased outputs
remain rejected, and the complete manifest verifier is unchanged.

The same source increment adds a checksum-pinned Grype collector for the exact
qualified image, retaining the complete findings, internal suppressions,
database provenance and hashes with review and release qualification false.
Pin-only workflow changes now trigger image qualification. The repository permits
squash merges, so a receiving squash source requires a subsequent pin-only PR;
the ancestor and source-byte checks remain in force.

The Grype source increment completed the Python 3.15.2 policy suite with 265
tests and 35 existing capability skips. The three additional wheel-staging
regressions were published after the workspace disconnected; their final local
completion was not observed. The combined source requires hosted validation.
No runner or consumer has been activated.

## Actual controls and packaging correction — 2026-11-15

[Run 43655829149](https://github.com/edithatogo/repository-standards/actions/runs/43655829149)
passed complete preparation and the strict manifest check, built the image
without build network access, and passed seven actual controls: runtime
restrictions, network preflight, manifest binding, asset verification,
Gitleaks fixtures, Opengrep fixtures and the required real-model DLP tests.
The receipt binds policy `f44ec9e4c1e1fb28f70292b73ab3c6dd31469c22`, manifest
`f83008306612aeeb980cb6d6813c58639563ac9eb358539221c88c9ad8c5a25e` and image
`sha256:b460fc731abe0f09a7880e6bc726965e711bc67a4757d17132f9d4f86aa405a9`.
The artifact's full SHA256 was independently verified. Promptfoo mock evaluation
failed, while container cleanup passed; inventory and vulnerability collection
did not run after that failure.

The exact Promptfoo release and its Node/Commander parser confirmed that all
three eval invocations used an unsupported progress option. They now use
`--no-progress-bar`. The regression first failed on all three old calls, then
passed; full local Python 3.15.2 validation completed 269 tests with 234 passes
and 35 existing capability-dependent skips. The pinned Python wrapper also
executed all four configured mock cases successfully. Full image execution
remains required after the correction.

The subsequent bounded packaging review identified missing attributable license
notices for the pinned Gitleaks and Opengrep binaries. Their exact upstream
license texts and source records are retained in the policy and copied into the
image. This does not establish complete binary-redistribution qualification.
The optional image/registry archive is therefore no longer produced or uploaded;
the artifact retains execution receipts, the manifest, inventory and advisory
evidence. The approved host must build from the verified inputs, qualify its own
actual digest and manifest, and obtain SPDX and vulnerability review for those
bytes. Existing runner, release and applicable integration gates remain open.

The pinned SBOM action was also found to retrieve an installer from a mutable
upstream branch. A bounded collector now downloads the exact Syft 1.57.1 Linux
amd64 archive (31,432,061 bytes; SHA256
`bf52519eb57f675d47c07d43213cb6dff6449f3d6d1147ff6701ed91f44eef0c`),
verifies those bytes and runs no installer script. It records private SPDX,
configuration, version and provenance evidence, binds the described container
to the local digest, and retains the prior squashed-image inventory scope.
The existing Grype collector still inventories vulnerabilities across all
layers. Thirteen focused source tests passed; the full Python 3.15.2 source
suite completed 282 tests with 247 passes and 35 existing skips. These fixture
tests do not replace actual Syft execution, image review or runner qualification.


## Actual image qualification and image review — 2026-11-15

Runtime preparation PR #145 merged into this draft rollout branch at
`3c47f49719a7c862c4a4870955303db2f4b2b55d`; its receiving tree exactly matches
tested head `258b590d01506da42c7113fc17eac992fab803d5`. Its branch was deleted
and that deletion verified. All current source checks passed. Local and hosted
policy validation recorded **282 tests: 247 passes and 35 existing capability
skips**.

[Image run 43660592619](https://github.com/edithatogo/repository-standards/actions/runs/43660592619)
passed all eight actual image controls, including the required real model tests
and corrected full Promptfoo evaluation. Cleanup, checksum-pinned Syft inventory
and Grype evidence collection also passed. The complete 58,000,358-byte artifact
14140484647 was downloaded and independently verified against SHA256
`a6045446103e66dd410340342858b0c9366e8f4da83f5df20b1f53a67d1304c8`.
Independent read/hash checks confirmed policy, image, manifest and both report
identities. The database file itself is not included in the artifact; its hash
is a collector observation. Exact identities and findings are retained in
`security/offline-ai/provision/image-review-baseline.json`.

The full-image report contains **3,246 package/advisory matches** (748 distinct
advisory IDs) and 1,985 scanner-internal suppressions. It is not a passing
vulnerability disposition. The reviewed Promptfoo lock's zero-advisory npm
audit did not cover the global npm copied from the base image. The image review
identified concrete fixes for the full Debian base, unused global npm, Python
patch level and the released Gitleaks compiler/module closure.

The continuation preserves all-layer evidence, source ancestry/byte checks and
separate runner/release gates. Python 3.15.2 fixes two reported Python advisories;
its remaining socket and HTTP issues stay explicit. Any rebuilt Gitleaks module
candidate must be fully reviewed before use. The approved isolated host must
qualify and review its own actual image and manifest. Central #126 and consumer
#9 remain draft; no runner was registered and no consumer pin changed.

## Python dictionary key repair — 30 November 2026

The [open dictionary-key review](https://github.com/edithatogo/repository-standards/pull/126#discussion_r4634643635)
was reproduced on receiving source `e2027bca8516d6b58632fa0dd8b9b635ecaedba6`.
The in-process sanitizer copied non-string keys without inspecting their
contents; synthetic tuple and arbitrary-object keys reached guarded callbacks
and escaped guarded results without a model.

Dictionary keys now accept only exact built-in strings, booleans, integers,
floats and `None`. Other key types fail closed before value inspection. String
keys still require redaction, and redacted-key collisions remain rejected.
Tuple values retain their recursive contract. Eight standard-library policy
tests exercise the actual sanitizer and boundary functions, including rejected
keys in nested containers, blocked ingress and output, scalar compatibility,
redaction, collision and missing-model controls. The regressions failed before
the repair. The Python 3.15.2 policy suite completed 466 tests: 427 passed and
39 retained capability skips (26 isolated Presidio, 13 verified-Gitleaks).

These source checks do not qualify model recall, the scanner image, real
application interception or a release. The immutable policy source must be
rebound to the committed repair and fresh hosted checks must pass. Central #126
remains held from main, and its consumers remain held pending their existing
image, vulnerability, runner, application and release requirements. No consumer
pin changed.

## 30 November 2026 — receiving checkpoint

#126/#246 received source; #152/#159 received historical dispositions rather than older runtime overlays. #244's image controls, SBOM and all-layer scan completed in [run 46423294515](https://github.com/edithatogo/repository-standards/actions/runs/46423294515). See the [Debian reconciliation](debian13-reconciliation-20261130.md) and [Full issue and programme reconciliation](../../merge-reconciliation-20261130.md). Do not infer vulnerability acceptance or runner registration.

## 5 December — combined Promptfoo npm security candidate

Refs #180, #72, #291–#293. [Native generation and metadata review](https://github.com/edithatogo/repository-standards/actions/runs/47493095527) passed; artifact 15920678734 independently SHA-256 verified (`ae6dafd09202a4e272008ab2964af7c79dcf89695350fc8d0452cea50d2b8752`). Exact generated manifest and lock bytes match downloaded Git blobs and SHA-256 values. Native lock validator, script-disabled npm dry run (598 packages), eight changed release metadata checks and audit (exit 0, zero reported vulnerabilities) passed; 594 retained identities, 602 total. Three transitive major updates require runtime testing. Reviewed preparation inputs and immutable policy pin are separate commits. No Python lock change or security suppression; actual offline image/SBOM/Grype, vulnerability disposition, runner, model and consumer qualification remain held. Original bot PRs remain open pending receiving evidence; snapshot their observed source identities without relying on moving branches. Disposable candidate workflow/helper/test preserved at f8cb95d2951a692059b6e58a02e28e8dda7f57d9, not included in production PR.

### Exact target runtime reconciliation — 5 December

Refs #302 #180 #72. The earlier sibling-pin review finding was already corrected: `a1ada42f57d9b9c6ed65253f8eaf897140d75a00` has sole parent `ef139390fb70161e460f79a201af911057da6984`, the immutable workflow pin. [Actual image-controls job 145593814541](https://github.com/edithatogo/repository-standards/actions/runs/47494294121/job/145593814541) passed policy selection, preparation, inventory and vulnerability collection on Node 24.22.1. This is historical source/image evidence, not acceptance of the reusable pipeline's Node 24.22.3 target or all vulnerabilities. The first exact target probe 47513883473 failed at npm version resolution because the two empty config paths coincided; independently checksum-verified artifact 15930381015 preserves the failure and unchanged lock. No dependency check occurred. Correct only that configuration defect. [Corrected target probe 47514030006/job 145655446368](https://github.com/edithatogo/repository-standards/actions/runs/47514030006/job/145655446368) succeeded: Node 24.22.3/npm 11.19.1, 598 selected Linux packages, no node_modules or lifecycle scripts, exact unchanged manifest/lock SHA256, audit exit 0 and zero reported advisories. Downloaded artifact 15929508840 matched SHA256 935c071cf5a294ea829b56ca8eb39a6a599ac6b96ca84f502e34d3d42cc10654; receipt SHA256 6603062c6db7602eba59e81bd741df218b96bcb9f747efb761645a4b64556498. Preserve prior source review on 24.22.1; do not relabel its metadata observations. Bind the new target check and source review hash; align the image qualification workflow with existing reusable Node pin. Add a structural regression ensuring the two image preparation paths match the reviewed target. No new permanent workflow or schedule; the disposable probe branch is not integrated. The required current-source full image and vulnerability evidence must be collected again on Node 24.22.3. No suppression, release or consumer activation. Reconcile current main 76e91844da9eeeacd773c045b7b27b0989528cd6, construct the immutable source commit, then a separate descendant changing only its workflow pin; retain the strict existing policy selector.


## Reviewed Go dependency hold — 6 December 2026

Renovate [#368](https://github.com/edithatogo/repository-standards/pull/368)
proposes `golang.org/x/exp v0.0.0-20261204235906-32bfc6760be1` in
the reviewed Gitleaks inputs. Exact failed head
`95a67b72d4893ca9087dea13e517b574b2a17399` on main
`2ef661a26849c8eef0df808146a448542cf9cc32` failed
[policy 146092795590](https://github.com/edithatogo/repository-standards/actions/runs/47652926293/job/146092795590)
(two errors and one failed assertion in reviewed-build/catalog
binding; 2,009 selected, 40 existing skips) and
[image 146092795637](https://github.com/edithatogo/repository-standards/actions/runs/47652926322/job/146092795637)
at immutable runtime policy selection. This is intended fail-closed
behavior, not a reason to weaken the policy or rerun it unchanged.

The successful [unreviewed candidate workflow 47652926310](https://github.com/edithatogo/repository-standards/actions/runs/47652926310)
produced artifact 15989296459 (99,427 bytes), ZIP CRC checked and
SHA-256 `9674c1c6149a56110b639ecd806975c1c17af07c72d3423cd1846eb26a73007e`
independently verified. Its actual closure and binary still use
`golang.org/x/exp v0.0.0-20250218142911-aa4b98e5adaa`,
binary SHA-256 `c992bf7f0803564cc124ad8e1761f9ed67f5bc2b7587ff9cddf1338c83cb688f`.
The existing builder consumes its source catalog rather than the edited
reviewed go.mod. The unrelated Python/npm candidate archive 15989057038
also matched its API digest, but cannot qualify the Go update.
The bot change only adds a new go.mod checksum, not the module ZIP sum.

The [exact upstream revision](https://github.com/golang/exp/commit/32bfc6760be1e31a807892a8b1b87f87ce282a17)
is independently confirmed. Its [go.mod](https://github.com/golang/exp/blob/32bfc6760be1e31a807892a8b1b87f87ce282a17/go.mod)
requires Go 1.26, x/mod v0.43.0, x/tools
v0.53.1-0.20261126161324-9b1bd87ef490, and x/sync v0.25.0.
Exact module content checksum acquisition from the Go checksum database
was unavailable in the current environment. These requirements are
not a resolved Gitleaks module closure or a vulnerability disposition.
Retain #368 as a lead, not a qualified update. See its
[review note](https://github.com/edithatogo/repository-standards/pull/368#issuecomment-7458118645).
Use the existing source-catalog candidate process: independently
acquire exact module and go.mod sums, resolve the full selected
closure, review changed versions and dependency/source metadata,
verify the resulting binary and fixtures, and only then promote
the reviewed locks, catalog hashes, and immutable image source together
through protected CI. No broad Renovate policy change, exception,
or release authorization. The prior 200 vulnerability matches and
runner acceptance remain separate #180 holds.

## Reviewed npm updates — 7 December 2026

[#376 recovery and receiving evidence](reviewed-npm-recovery-20261207.md); [#378 exact cross-spawn review](reviewed-cross-spawn-20261207.md). No automatic admission or release. Go candidate remains separately held.

## Reviewed Go candidate — 7 December 2026

[Exact #377 resolution/build and proposed reception](reviewed-go-candidate-20261207.md). Separate from the npm update; no image or release admission.

## Received Go scanner and image applicability — 7 December 2026

[#379 receiving evidence](reviewed-go-candidate-20261207.md); [image vulnerability triage and static file inventory](image-vulnerability-triage-20261207.md). Runtime observation separate; all vulnerability dispositions, release and runner registration remain held.

## Runtime applicability and receiving ancestry — 7 December 2026

[Actual SQLite runtime observation and #380 receiving correction](sqlite-runtime-applicability-20261207.md). No release or VEX authorization.

## Workbench PRs 139 through 144 on 15 December 2026

The combined candidate 16d7373d7a696987a7981fea98362d9c1c4bd966 integrates support guidance, the read-only observer,
builder and dependency updates after Workbench #148. Its normalized source
fingerprint is d704ab2f6332518bddf7e366321178bd613d82f0b3020a0f1a67a7d0113a3a0f.
Strict OpenGrep 2.0.0 checked the same 131 targets. All 20 reviewed flows
matched their original code spans, locations and rules. The previous receipt
blocked all 20. Seven negative controls rejected mismatched source, targets
and rules, missing, duplicated and additional results, and scanner errors.
Keep earlier consumers pinned. Receive the policy and verify its permanent
source before the Workbench caller advances. No release or deployment.

## Workbench PRs 139 through 144 and 150 on 15 December 2026

The combined candidate 8043040d99e357d022cccc79e974352683473e4e integrates support guidance, the read-only observer,
builder, dependency updates and the Dictate engineering archive after #148.
Deployment acceptance remains open. The archive-only proposal in #474 and
the #476 receipt are both superseded for this candidate. Its normalized source
fingerprint is 420d8aaeeb05235a7afa1085efb0b45b5e1da047d0e2307fbb1639a69fbcaa71.
Strict OpenGrep 2.0.0 checked the same 131 targets. All 20 reviewed flows
matched their original code spans, locations and rules. The previous receipt
blocked all 20. Seven negative controls rejected mismatched source, targets
and rules, missing, duplicated and additional results, and scanner errors.
Keep earlier consumers pinned. Receive the policy and verify its permanent
source before the Workbench caller advances. No release or deployment.

## Workbench beta export review, 15 December 2026

Candidate 35617f2a3bfb2804fdd6fd98074ac135ad7972b8 removes local identifiers from
handoff text, labels Git-only evidence, excludes machine records in both
Git export roots and checks
the frozen evaluation inputs. The normalized source digest is
a20c4bfbe1ab57f5ff699f5ffcb21579a4c30829d1bb3b1f66ea0807f8bd7e1f.
Strict OpenGrep 2.0.0 scanned the same 131 targets. All 20 reviewed spans,
locations and rules matched the prior assessment. The old receipt blocked
the new tree. Seven controls rejected changes to source, rules, targets,
result coverage or scanner status. Existing consumers keep their pins
until this policy is received. No publication or provider promotion.

## Windows export correction, 15 December 2026

[Workbench #153](https://github.com/edithatogo/aegisworkbench/pull/153)
caught byte changes in the Archive subtree with Windows line endings.
Commit 395f9e352011ab9cdda54ef399cce761b7a82901 adds Archive-local LF rules
and compares the licence, lock and two frozen inputs against Git blobs.
All 24 comparisons passed across both roots and three Git modes.

The normalized source digest is
2c20bd00a4a04d0b161e07ef94a4fea5820a8a7dc0fde68b205421a66a71528b.
The old receipt rejected the tree. OpenGrep 2.0.0 matched all 20 reviewed
spans on the same 131 targets. Seven negative controls rejected changes.
Only the source digest changed. Publication remains on hold.

The initial policy tests also exposed five failed identity checks under
macOS Bash 3.2.57. A false standalone double-bracket comparison continued
despite errexit. Explicitly reject a wrong repository, path or digest before
emitting or using the policy revision. Keep the selector tied to these exact
commands. Exercise a malformed digest even when the workflow ref matches it.
