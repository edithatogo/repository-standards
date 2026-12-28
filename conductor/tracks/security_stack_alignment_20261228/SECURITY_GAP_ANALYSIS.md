# Security stack gap analysis

Audit date: **28 December 2026 (Australia/Brisbane)**. Source revision:
[`a5f4bb000798775117aa7d6b9354da4fbdaf5738`](https://github.com/edithatogo/repository-standards/tree/a5f4bb000798775117aa7d6b9354da4fbdaf5738).
All repository paths and versions below refer to that revision unless an
effective pinned dependency or separately observed GitHub setting is identified.

This table preserves the original audit boundary. Subsequent implementation and
live-provider observations are recorded in the [receiving record](phase1-receiving-20261228.md).
In particular, the disabled advanced CodeQL workflow coexists with an active
default-setup producer that supplies the required checks; it does not establish
absent CodeQL protection. Use the track metadata for current delivery readiness.

This is a source/configuration audit, not a scanner execution receipt. It covers
89 root workflows, including 25 reusable workflows, 10 composite actions,
pre-commit configuration, scanner scripts, policy, managed files and seven
starter profiles: Python, data, Node, Rust, docs, LaTeX and Typst. No production
target was tested and no vulnerability reproduction or runtime campaign ran.
The [specification](spec.md) defines the accepted architecture; the
[implementation plan](plan.md) assigns phases, owners, paths and acceptance.

## Executive summary

Priority expresses rollout order and leverage, not finding severity or CVSS.
**Partial** means useful controls exist but the complete layer or its required
deterministic execution and delivery contract has not been established.

| Layer | Existing tools | Status | Key gap | Priority |
| --- | --- | --- | --- | --- |
| 1. Secrets and PII | Gitleaks, Presidio-based recognizers | Partial | Preserve sanitization; qualify offline installation and declared PII coverage; no TruffleHog | P1 |
| 2. First-party SAST | OpenGrep, CodeQL configuration, ast-grep rules, Ruff, ShellCheck | Partial | Mutable primary rules; no root OpenGrep caller; CodeQL observed disabled; ast-grep not wired | P1 |
| 3. CI/CD hardening | zizmor, actionlint, SHA checks; one Harden-Runner use | Partial | Analyzer version floats; online defaults; Harden-Runner policy conflict; pinact not integrated | P1 |
| 4. SCA and reachability | OSV reusable workflow, Grype, native dependency audits | Partial | No frozen DB input contract or qualified reachability; OSV has no root caller; no OpenVEX | P2 |
| 5. SBOM and provenance | Syft/Anchore SBOM action, GitHub attestations, F05 contracts | Partial | Built artifact transfer is missing; duplicate SBOM work; legacy SLSA verification dependency | P2 |
| 6. IaC and container posture | Isolated container controls; no general posture scanner | Missing | Trivy is proposed only; Checkov absent; actual Dockerfiles justify a scoped config check | P3 |
| 7. Dynamic and fuzz testing | Narrow ClusterFuzzLite receipt-boundary workflow | Partial | Helper-image identity/replay qualification; Nuclei not applicable to current non-service scope | P3 |
| 8. Runtime/kernel defense | Optional offline container isolation | Partial for specialized runtime; Not Applicable to ordinary starters | No Falco/Tetragon; only consider on an owned, supported runtime host | P3, conditional |
| Architectural glue | Some SARIF uploads, Scorecard, pin validators, native alert observer | Partial | Common invocation/coverage/error contract and explicit ownership are missing | P1 |

## 1. Secrets and PII hygiene

`.github/workflows/privacy-secrets.yml` runs on PRs,
main pushes, merge groups, manual dispatch and Monday 02:17 UTC. It uses
Ubuntu 24.04, a 30-minute timeout, full Git history, read-only contents and
checkout without persisted credentials. Its privacy composite is pinned to
`c8ca38b069c7388303863fdc2d80080303dca2f9`.

The **effective pinned composite** uses Python **3.15.2**, uv **0.13.10**,
Gitleaks **8.30.1** and Presidio **2.2.366+python315.2**. The composite and
`privacy/install.sh` at the audited main revision instead use Python **3.15.1**
and compatibility build **2.2.366+python315.1**. These are distinct source
identities, not evidence of an automatically updated caller.

`privacy/install.sh` verifies installation hashes but acquires inputs online.
`scripts/privacy_scan.py`, `scripts/secrets_scan.py`, `scripts/privacy_guard.py`
and `privacy/gitleaks.toml` provide local scanning and reviewed exceptions.
The default Presidio path uses direct pattern/checksum recognizers, including
selected AU/NZ identifiers, email and phone patterns. It is not a qualified
general NLP de-identification service for names, addresses, binaries or history.
The larger local model profile under `security/offline-ai/` remains separate.

Root `.pre-commit-config.yaml` uses the mutable Gitleaks tag `v8.30.1`; starter
Gitleaks hooks use immutable commits. All seven starter privacy workflows use
the older producer commit `a23be110d7fe8212a118db76b70dabf4d39707e7`, whose
effective Python is 3.15.2 despite stale Python 3.12 comments.
TruffleHog is absent. Add it only after demonstrating unique coverage; do not
add a second blanket secret gate. Preserve value-free public reports and
private/deleted raw scanner output. A low-entropy value hash is not sufficient
redaction. Existing reviewed findings must retain their source bindings.

## 2. First-party SAST and linting

`.github/workflows/reusable-opengrep-sast.yml` is `workflow_call` only, with no
root caller. It pins OpenGrep **1.33.1** and its Linux x64 asset SHA-256
`46e8133cc490f9f50518061590ce2f6be5a08afaeda034471c0ceda4b3899808`, runs on
Python 3.15.1 and has a 15-minute timeout. The main gate fetches **`p/python`**,
blocks WARNING and ERROR findings and retains local JSON, not standardized SARIF.
`profiles/opengrep-sast-pilot.json` explicitly records `immutable: false` for
that rule source and qualifies only Python.

The supplementary `.github/actions/opengrep-qodana` and
`opengrep/scan_qodana.py` use 68 MIT Python rules from Qodana commit
`ef50bd41b9200455901676fa816c9597e5b3b3a0`, with a byte manifest and strict
execution/advisory findings. This snapshot does not establish historical parity
with the mutable primary pack. Broader profiles in
`opengrep/scan_qodana_profiles.py` include multiple licence groups, including
Commons Clause material; do not treat the entire collection as permissive OSS.
Separate 2.0.0/2.1.0 canaries do not change the production pilot version.

`.github/workflows/codeql.yml` pins action **4.39.7** at
`536ab0cf61cdc964bbc218ac93b5274e7c297b2c`. It configures Actions/Python and
conditional JS/TS/Rust analysis, PR/main-push/manual and Monday 03:41 UTC
triggers, but no merge-group trigger. **Separate live observation on the audit
date:** GitHub workflow ID `456482806` reported `disabled_manually`; the audit
did not establish why. Configuration is not active execution evidence.
CodeQL must be an explicitly eligible optional profile: its CLI is not a
universally open-source/private-repository entitlement [S1]. Preserve current
required-check protections while reconciling its actual state.

The planning-stage live recheck on 28 December confirmed the disabled state
and default-branch ruleset `29688322` requiring `Analyze (actions)` and
`Analyze (python)` alongside `policy-gate`. This is an unresolved receiving
prerequisite, not permission to bypass or weaken the existing checks.

`ast-grep/sgconfig.yml` and two rule files exist, but no executable pin or
invocation was found in the inspected workflows, composites or universal-health
scripts. Ruff **0.14.10**, source-quality ShellCheck **0.12.0** and shfmt
**3.15.0** provide complementary linting. Assign application rules to OpenGrep;
exclude workflow/composite YAML while retaining JavaScript action source.
Assign specific repository conventions/codemods to ast-grep after qualification.

## 3. CI/CD and pipeline hardening

`.github/workflows/zizmor.yml` runs for PR changes under `.github/**`, merge
groups, main pushes and Monday 03:17 UTC, with a 10-minute Ubuntu job.
The wrapper is pinned at `dc57e305f08a25141d9b9f7c4ce7e4d72208d732`, but its
effective upstream defaults select **latest analyzer**, **online audits** and
**advanced security upload**. A pinned wrapper is not a frozen analyzer [S2].
Pin analyzer/rule inputs explicitly, separate optional connected metadata
checks, and evaluate policy independently of SARIF-producing process success.

The inspected root workflows contain 444 `uses` references: 433 remote
40-hex references and 11 local references. Including composites, 446 remote
references are SHA-shaped. This is syntax/coherence evidence, not proof that
each commit or downloaded transitive input is trusted and immutable.
`tests/test_workflow_pin_coherence.py` and `scripts/agent_preflight.py` already
provide validators. `.github/actions/universal-health` includes actionlint
(kjanat fork **1.17.1**), ShellCheck **0.11.0**, typos **1.36.2** and offline
lychee **0.21.0**. Keep actionlint responsible for workflow syntax.

There is a direct policy conflict: `ast-grep/rules/gha-ban-step-security.yml`
retires Harden-Runner, while
`.github/workflows/searchright-workbench-privacy-qualification.yml` uses
Harden-Runner **2.24.0** at `a0aec960f8e7f7f2a0335a089fb53d28a4bedeab` with
audit egress. Reconcile that exception before activating the rule. Harden-Runner
is not a universal offline/free private-runner dependency [S3]. `pinact` appears
in documentation/fleet orchestration, not as a qualified executable invocation;
use it in maintenance, retaining the existing pin validator as the alert owner.

## 4. SCA and reachability

`.github/workflows/reusable-osv-scanner.yml` is callable only, with no root
caller. It pins OSV-Scanner action **2.8.0** at
`a2b667c3c1f146327c5e3ec33cc24173895ae77e`; the action's nested image uses a
mutable `v2.8.0` tag. Its 15-minute Ubuntu job supplies recursive scanning,
without a frozen database, explicit offline mode, reachability or SARIF contract.
Strict offline OSV scanning does not establish call-analysis coverage [S4].

`.github/actions/grype-scan/action.yml` and `scripts/grype_scan.py` verify
Grype **0.122.1** and Syft **1.57.2**, require actual versioned SBOM/image
identities, reject stale databases beyond 120 hours and distinguish advisory
scans from critical release enforcement. They retain JSON/evidence for 90 days.
They download the DB during execution and record its identity afterwards;
there is no caller-selected frozen snapshot contract. The separate offline
provisioning collectors use Grype **0.121.3** and Syft **1.57.1**.

`grype-release-rescan.yml` is reusable, with a 25-minute timeout. Native
dependency-review **5.0.1**, optional pip-audit action **1.1.0** (disabled in
the root source-quality caller), cargo-audit **0.22.0**, cargo-deny action
**2.1.5** and npm audits also exist. Select one application-dependency owner
per ecosystem and retain Grype for built artifacts/images.
`security/offline-ai/provision/grype.yaml` declares `vex-documents: []`.
Introduce OpenVEX only with reviewed artifact/advisory identities and rationale;
unknown reachability never means unaffected. Preserve original evidence.

## 5. SBOM and supply-chain provenance

`.github/workflows/supply-chain-evidence.yml` is reusable, with a 10-minute
contract job and 20-minute evidence job. Anchore SBOM action **0.24.4** is
called separately for SPDX and CycloneDX without an explicit Syft version;
upstream upload defaults and the outer upload can duplicate artifact work.
GitHub attest-build-provenance **4.2.2** uses a separate job's `id-token: write`
and `attestations: write` permissions.

The evidence job performs a fresh checkout and scans `inputs.artifact-path`,
but does not download the previous build's artifact by immutable identity.
A path string does not transfer build bytes between jobs. Fix that boundary
before claiming SBOM/attestation coverage of the released object. Reuse one
canonical inventory and deliberate format projections; retain
`.github/actions/cargo-lock-sbom` for its explicitly source-graph-only purpose.

`scripts/release_supply_chain.py`, `docs/release-supply-chain-standard.md` and
`schemas/release-supply-chain-v1.schema.json` explicitly distinguish offline
assembly, held publication and unqualified provenance. The managed
`slsa-verification.yml` still uses verifier **2.7.1** and the former generator
builder ID. Upstream migration guidance reports the legacy generator/verifier
unmaintained since August 2026; migration requires explicit signing/trusted
builders, not just a renamed action [S5]. Cosign bundle verification can be
offline with provisioned trust; public keyless signing needs connected identity
and signing services [S6]. No universal gitsign requirement is justified.

## 6. IaC and container posture

Trivy is proposed in `docs/local-ai-pr-review-standard.md`, not implemented as
a general scanner. Checkov is absent. Actual scope includes
`security/offline-ai/docker/Dockerfile`,
`security/offline-ai/provision/Base.Dockerfile` and `.clusterfuzzlite/Dockerfile`;
the audit found no Terraform/Helm/Kubernetes deployment templates.
Start with Trivy configuration checks for those files. Enable Checkov only for
demonstrated additional framework coverage. Disable duplicate vulnerability,
secret and GitHub Actions rule families in these posture profiles.

## 7. Dynamic and fuzz testing

`.github/workflows/receipt-boundary-fuzz.yml` already contains a narrow
ClusterFuzzLite workflow, pinned at `884713a6c30a92e5e8544c39945cd7cb630abcd1`.
Selected-path PR/push and manual triggers run Python **3.15.2** corpus work,
90 seconds of exploration and 14-day evidence retention; job timeouts are
10 and 30 minutes. Helper images remain tag-based `:v1`, with observed
identities recorded. Retained input replay and exploration have different
determinism claims. Qualify input/image identities without claiming universal
fuzz coverage or expanding scope automatically. Nuclei is absent and no
deployed service target is established; a general DAST rollout is not justified.

## 8. Runtime and kernel defense

No Falco or Tetragon integration was found. `reusable-ai-sec-pipeline.yml`,
`reusable-ai-sec-dapane.yml` under `.github/workflows/` and
`security/offline-ai/docker/qualify_image.py` enforce no network,
read-only/non-root operation, dropped capabilities,
no privilege escalation and limits of 4 CPUs, 8 GB RAM and 256 PIDs. General
tmpfs capacity is 2 GB; the Dapane profile uses 512 MB. Typical offline jobs
target self-hosted Linux x64 runners; separate Dapane hosted qualification
exists. These controls provide isolation, not kernel-event monitoring.
Kernel sensors are conditional on a supported kernel, privileges, an actual
host owner and an operating response process. Ordinary starter libraries/docs
have no corresponding runtime deployment and should not inherit a sensor job.

## Architectural glue and downstream implications

`.github/workflows/scorecard.yml` uses Scorecard action **2.6.0** on main pushes,
branch-protection events, Monday 19:23 UTC and manual dispatch, with a 15-minute
job, SARIF and `publish_results: true`. The managed template still uses **2.4.4**.
Full governance checks depend on connected repository metadata; keep them
outside the deterministic offline core and avoid aggregate-score gates that
conflict with the single-maintainer model.

SARIF exists for zizmor, Scorecard and CodeQL when active. OpenGrep/Grype use
other report contracts, and OSV has no explicit standardized output. Reuse
`scripts/security_alerts.py` and `docs/native-security-alerts.md`; do not create
a second alert writer. SARIF alone does not deduplicate different engines.
Preserve tool/rule IDs, invocation errors, scan scope, skipped files and input
identities; merge only reviewed equivalent findings. GitHub SARIF display is an
optional presentation service with eligibility/permission limits [S7].

| Addition or repair | Downstream effect |
| --- | --- |
| Frozen static scanners and rules | Immutable producer/caller pins; no user secrets; contents-read core; explicit Linux x64 support first; local hooks need local installation |
| Common reports/SARIF | Sanitized local artifact and independent policy gate; security-events-write only for eligible presentation jobs; fork/private fallback retains local results |
| OSV/Grype snapshots | Provision/cache verified databases separately; retain replay snapshots and fresh reassessment timestamps; do not duplicate ecosystem gates |
| SBOM/signatures | Transfer exact built bytes; release-only identity/trust permissions; no signing credentials on PR scanners |
| Trivy/Checkov/fuzz/runtime profiles | Opt in by actual source/runtime scope; separate heavy jobs, kernel privileges and specialist ownership |
| Seven starter updates | Qualify the producer first, update managed pins coherently, then observe each consumer's receiving checks; central merge does not prove rollout |

Planning targets, **not measured timings**, are a warm static core within five
minutes, 4 GB RSS and 2 GB additional disk, inside the stipulated 4-vCPU,
16-GB-RAM/~10-GB-total-disk runner. Count tools, downloads, expanded caches,
databases, images and artifacts together; run only one heavy profile per job.
Keep model/CodeQL jobs separate. The [plan](plan.md) gives the concrete Phase 1
file list and the Phase 2/3 acceptance boundaries.

## Primary external references

- [S1: CodeQL CLI licence](https://github.com/github/codeql-cli-binaries/blob/main/LICENSE.md).
- [S2: Pinned zizmor action defaults](https://github.com/zizmorcore/zizmor-action/blob/dc57e305f08a25141d9b9f7c4ce7e4d72208d732/action.yml) and [SARIF integration](https://github.com/zizmorcore/zizmor/blob/main/docs/integrations.md).
- [S3: Harden-Runner scope and tiers](https://github.com/step-security/harden-runner/blob/main/README.md).
- [S4: OSV offline mode](https://github.com/google/osv-scanner/blob/main/docs/offline-mode.md).
- [S5: SLSA action migration](https://github.com/slsa-framework/actions/blob/main/docs/migration.md).
- [S6: Cosign](https://github.com/sigstore/cosign) and [Sigstore signing overview](https://docs.sigstore.dev/cosign/signing/overview/).
- [S7: GitHub SARIF upload requirements](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/integrate-with-existing-tools/upload-sarif-file).

External references were read during the audit; moving upstream pages may
change. Recheck exact release, licence and platform support before locking a
new implementation. No external claim here confers deployment acceptance.
