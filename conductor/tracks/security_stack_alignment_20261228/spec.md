# Specification — deterministic security stack alignment

## Goal and authority

Turn the [28 December audit](SECURITY_GAP_ANALYSIS.md) into a sequenced upgrade
that runs through CLI hooks or GitHub Actions, with no cloud LLM or paid SaaS
dependency. The owner's instruction to proceed authorizes preparation and
implementation through existing repository controls. Individual candidates
still need independent review, applicable checks and protected reception.

This is a coordination track. Its `metadata.json` owns coordination readiness;
capability metadata remains authoritative for implementation and deployment.
Related tracks are not all blocking dependencies. Each plan unit names its
actual predecessor and incumbent integrator. Do not create another scheduler,
root work-package registry, alert writer or dependency-update bot.

## Ownership and tool boundaries

| Surface | Primary control | Incumbent implementation owner |
| --- | --- | --- |
| Secrets; supported textual PII | Gitleaks; existing Presidio wrapper | [Privacy](../privacy_secrets_rollout_20261110/index.md) |
| Application source SAST | OpenGrep, with reviewed immutable rule packs | [OpenGrep](../opengrep_sast_20261120/index.md) |
| Workflow, composite-action and rendered starter YAML | zizmor security analysis; actionlint syntax | [F02](../frontier_02_enforcement_20261113/index.md), with [F05](../frontier_05_release_supplychain_20261113/index.md) for pin policy |
| Repository-specific structural rules and safe codemods | ast-grep | F02 policy; [F03](../frontier_03_managed_remediation_20261113/index.md) maintenance |
| Action reference maintenance | Existing pin checks; pinact as an optional repair tool | F03 and existing Renovate owner |
| Source dependency inventory | OSV or the selected native ecosystem audit | F02 policy, [Grype rollout](../grype_rollout_20261120/index.md) coordination |
| Built artifacts and container package inventory | Grype | Grype rollout |
| SBOM, artifact identity, attestations and trust | Syft, signature verification and explicit provenance | F05 |
| Container/IaC configuration | Trivy configuration profile; Checkov only for proven unique coverage | [Offline security](../offline_ai_security_rollout_20261111/index.md) and F02 |
| Existing receipt replay and target qualification | Existing bounded ClusterFuzzLite lane | [F04](../frontier_04_verification_harness_20261113/index.md), [F07](../frontier_07_observability_certification_20261113/index.md) |
| Model/runtime isolation and conditional host sensors | Existing sandbox; optional Tetragon or Falco | Offline security and the actual runner owner |
| Reporting, freshness, resource observations and governance | Common report/SARIF; existing native alert observer; Scorecard | F07, with F03 retaining alert lifecycle ownership |
| Managed files and seven starters | Immutable qualified producer pins | [Template consolidation](../template_consolidation_20261212/index.md), [template maintenance](../template_maintenance_20261213/index.md), [bootstrap](../community_bootstrap_20261115/index.md) |

Exclude workflow/composite-action YAML from application OpenGrep profiles,
including generated starter copies; keep JavaScript/TypeScript action source
within application SAST scope. Avoid enabling the same secret, vulnerability
or workflow checks through Trivy, Checkov or a second general-purpose scanner.
Preserve separately justified CodeQL coverage as an optional profile; record
entitlement and language applicability before activation.

SARIF is an exchange/presentation format, not automatic cross-engine
deduplication. Retain tool/rule identities and fingerprints. Any equivalence
mapping needs review; shared CWE, line or message alone cannot merge findings.
One source owner supplies each blocking policy decision. Repeated history or
scheduled rescans retain run identity without opening duplicate alerts.

## Reproducible execution contract

1. Separate connected acquisition from evaluation. Lock executable, container,
   rules, configuration, vulnerability database and optional model identities.
   Retain source revision, selected file inventory and applicability decisions.
2. Evaluation must use locally available verified inputs with no rule registry,
   model API, credential verification or silent database refresh. Missing,
   malformed or unqualified inputs are errors, never clean scans.
3. Record database observation date and freshness policy. Preserve an old
   snapshot for historical replay; assess current exposure against a separately
   acquired fresh snapshot. A cache hit alone is not an identity check.
4. Normalize nondeterministic ordering, temporary paths and timestamps for
   result comparisons while retaining the original invocation evidence.
5. Keep execution status, findings, coverage/skips and policy verdict distinct.
   An exited process or empty SARIF file does not prove complete clean coverage.
6. GitHub SARIF upload, full Scorecard metadata collection and public keyless
   signing are connected steps outside the offline evaluation claim. Local
   results and a policy gate must work without paid code-scanning entitlement.

Preserve sanitized, source-bound evidence and reviewed privacy dispositions.
Keep raw secret/PII scanner reports temporary, delete them on exit and never
upload them, as required by the existing privacy standard. Repository names
and file coordinates may themselves reveal private information: classify and
sanitize them before any public report. Do not emit matched values, snippets,
raw logs or hashes of low-entropy personal values. Keep reviewed exceptions
bound to their original source identities.

## Resource and downstream contract

Budget against **4 vCPUs, 16 GB RAM and approximately 10 GB available disk**.
Measure peak use including downloads, unpacked tools, caches, databases,
container layers and reports. Run one heavy profile per runner; a model lane
or CodeQL job does not share the lightweight default scan budget.

Initial qualification targets, not measured promises: warm Phase 1 static
checks at most 5 minutes, 4 GB peak RSS and 2 GB additional disk; configuration
scanning at most 3 minutes; a single artifact SBOM/scanning job at most
10 minutes for the declared pilot inventory. Publish cold/warm timings and
limits; narrow scope or split jobs if the declared runner envelope is exceeded.

Core scans need no user secret and ordinarily only `contents: read` in CI.
Grant `security-events: write` only to an eligible presentation job; fork or
private-repository limitations must not suppress local findings or the gate.
Release signing credentials/OIDC and artifact publishing permissions belong
only in separately trusted release jobs. Never give an untrusted PR a signer.

Qualify producer source, then one applicable consumer, then the seven starter
profiles and bounded downstream cohorts. Install local hooks explicitly;
shipping a configuration does not establish installation. Update immutable
consumer pins through existing maintenance ownership. Record rollback to the
last qualified pin while retaining the original findings and stronger gates.

## Acceptance and exclusions

Acceptance requires identical normalized results for repeated offline
evaluation of the same qualified inputs, truthful missing/error/skip behavior,
privacy-safe reports, measured runner fit and one owner for overlapping rules.
Use existing validators and focused inert fixtures before adding dependencies.
Independent review follows [F06](../frontier_06_agent_assurance_20261113/index.md).

No universal TruffleHog, NLP model, CodeQL, Nuclei, Checkov, fuzzing or kernel
sensor rollout follows from listing those tools. Select them only for an
applicable surface and evidence of additional coverage within the constraints.
No live-target scanning, vulnerability reproduction, new fuzz campaign,
runtime deployment, release publication or provider activation is part of the
planning package. No source change closes a consumer or operational gate.
