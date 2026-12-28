# Phase 1 implementation and qualification — 28 December 2026

## Outcome and source boundary

The local producer and root CI integration are implemented. This is a reviewed
implementation candidate, with protected receiving and consumer adoption still
open. The full eight-layer track is not complete.

Qualification used local commit
`02e5d77b15fe402a20371864702d2a45ecca1215`, tree
`f00f705cda099ff951aa299f04e75e4dde2be6aa`, integrated with main
`9f64b67a0dac99a7fe7976b23d3e0094b7183b05`. The audit retains its original
source identity. This report and its Conductor metadata are subsequent
documentation of that qualification, not an assertion of hosted execution.

The [machine-readable receipt](phase1-local-qualification-20261228.json)
binds every producer source/configuration/workflow file by SHA-256, records the
normalized native report identities, and preserves the failed full gate.
The [operator contract](../../../docs/security-static-standard.md) provides
local commands, permission boundaries and adoption instructions.

## Delivered source

| Component | Implementation |
| --- | --- |
| Ownership and frozen inputs | `profiles/security-scanners.json`, `tooling/security-scanners.lock.json`; zizmor 1.33.1, OpenGrep 1.33.1, ast-grep 0.51.4, optional pinact 5.0.2. Asset and executable hashes/sizes are verified separately. |
| Preparation and offline evaluation | `scripts/security_tooling.py`, `scripts/security_scanners.py`, `scripts/security_opengrep.py`. Connected acquisition is separate from local verification/execution; errors, timeouts and incomplete coverage fail. |
| Frozen Python rules | Reuses the existing 68-rule MIT Qodana snapshot and its reviewed compatibility transformation. The effective rule identity binds both. No claim of equivalence to the legacy registry gate. |
| Reports and policy | `scripts/security_reports.py`, `schemas/security-scan.schema.json`. One owner per tool run, typed coverage and invocation state, independent policy exit code, value-free JSON and SARIF 2.1.0 projection. |
| Root CI | `.github/actions/security-static/action.yml`, `.github/workflows/zizmor.yml`, new `.github/workflows/security-python.yml`. Scan jobs have read-only authority; optional upload jobs only process exact report artifacts. |
| Existing policy reconciliation | Removed the retired Harden-Runner audit step from SearchRight Workbench qualification, as required by the existing ast-grep rule. Added CodeQL merge-group trigger and full group range classification without changing required check names. |
| Privacy and existing enforcement | Gitleaks/Presidio producers, dispositions and consumer pins remain authoritative. Trusted-summary report adapters refuse missing coverage. Existing SHA coherence checks, actionlint, Ruff and legacy OpenGrep enforcement retain ownership. |

The Python caller was moved out of `source-quality.yml` when PR #730
consolidated #725–#729 and acquired that file. It also owns root hook SHA pins,
managed zizmor template delivery, and the legacy reusable OpenGrep workflow.
Those paths have no change from this candidate. Both the #724 maintenance
Conductor entry and this security entry are retained.

## Actual offline qualification

Each complete profile ran twice in a fresh Linux user/network namespace with
only the loopback interface and no IPv4 routes. No external network interface
was available. Both normalized JSON **and** SARIF outputs were byte-identical
between repeated runs. Private native report/settings/cache directories were
removed after each invocation. Acquisition was performed separately.

| Profile / engine | Selected / scanned | Skips | Findings | Observed elapsed |
| --- | --- | --- | --- | --- |
| Workflow / zizmor | 124 / 124 | 0 | 18 advisory findings across four rule identifiers | 0.689–0.834 s for the combined workflow profile |
| Workflow / ast-grep | 124 / 124 | 0 | 0 repository-policy findings | Included in the workflow profile |
| Python / OpenGrep | 648 / 648 | 0 | 161 advisory findings across eleven rule identifiers | 13.113–13.503 s |

A policy pass here means complete execution under the declared advisory
finding policy; it does **not** mean that no findings were reported. The new
Python supplement is not a promotion to blocking enforcement. Finding
disposition and any cross-engine rule overlap remain with the incumbent owners
before alert adoption or promotion. No live alert state was changed.

Peak **single-child** RSS was 80,668 KiB for the workflow profile and
290,032 KiB for Python. These are not aggregate parallel-job memory figures.
The four-tool directory, including optional pinact, occupied 161,628,536
logical bytes. Peak sampled Python temporary allocation was 257,187,840 bytes
(about 245 MiB). Together those observations are about 400 MiB, excluding the
base runner, checkout and connected acquisition. Sampling was every 50 ms and
can miss shorter peaks; the workflow scan's zero sampled temporary bytes is
not a zero-disk-use claim. Cold acquisition elapsed time was not qualified.

These observed warm runs fit the planned 4 CPU / 16 GiB / approximately 10 GiB
runner envelope with substantial headroom. Per-profile timeouts, active output
byte caps, inventory limits and four-worker limits remain in force. Different
consumer sizes and languages still need their own coverage/resource receipt.

## Verification and retained failure

- **59 new security tests passed** across acquisition, report normalization,
  OpenGrep execution, profile selection and workflow permission boundaries.
- Native Ruff checks passed for changed Python; the repository's pinned
  actionlint passed the four changed/new executable workflows.
- `agent_preflight.py --changed-only` passed: seven isolated stdlib modules,
  17 blob-integrity checks, 17 workflow hygiene checks, four Conductor checks,
  and four compile/diff checks.
- Locked Conductor context passed; the view audit found 25 tracks and zero
  malformed metadata or registry drift.
- The final canonical policy gate ran **4,309 tests** in **71.10 seconds**:
  **4,183 passed, 123 skipped, two failed and one errored**. All static checks
  passed, and 333 of 334 test modules passed.

The sole unsuccessful module is `test_offline_dlp_socket_contract.py`.
`socket.socket(AF_UNIX, ...)` raises `PermissionError: EPERM` in this execution
environment before the intended bind/chmod paths can run. This reproduces the
earlier baseline limitation. The tests and enforcement remain unchanged; the
full gate is **not passed**. It must run in a qualified environment that supports
the required local sockets before acceptance.

The first full run also caught an uploader SHA-coherence regression. The two
new upload jobs were corrected to use the repository's existing canonical
`github/codeql-action/upload-sarif` SHA
`915412ff23e8b7659517e607487dbeae018f2934` (v4.39.5). The final full run contains
no pin-coherence failure. No allowlist or test was weakened.

Independent agents reviewed different authors' components. Material findings
were repaired and reviewed again: report-array interoperability, safe argument
errors, output caps and child cleanup, acquisition and scan deadlines, complete
managed-template selection, producer output boundaries, and uploader identity.
Source review is separate from hosted receiving evidence.

## Remaining Phase 1 receiving work

This section preserves the pre-reception state of the source qualification
above. The [current receiving record](phase1-receiving-20261228.md) supersedes
items 1–3: #730 is received, CodeQL default setup produces the required checks,
and authenticated settings inspection established the no-paid automatic-review
configuration. Hosted and consumer acceptance still require their own receipts.

1. Preserve and receive the incumbent maintenance changes in PR #730,
   particularly root hook SHA pins and its existing template/workflow ownership.
2. Reconcile live CodeQL workflow `456482806`, still observed as
   `disabled_manually`. Active ruleset `29688322` continues to require
   `policy-gate`, `Analyze (actions)` and `Analyze (python)`. No bypass or required
   check removal is permitted; source trigger repair alone does not enable it.
3. Verify automatic code/security review settings cannot spend paid credits
   before creating a PR, as required by
   [`docs/agentic-development.md`](../../../docs/agentic-development.md#public-maintenance-writes).
   Those provider settings remain unobserved, so retain the reviewed candidate
   branch without a PR.
4. Obtain the full native gate in a socket-capable environment and actual hosted
   root-workflow receipts. Only then receive the producer and qualify one
   downstream consumer at its immutable revision, followed by starter pins.
5. Reconcile existing alert categories and engine rule ownership before setting
   `SECURITY_STATIC_SARIF=true`. It is left unset; sanitized artifacts and the
   local policy gate work without it. Private repositories need no paid
   code-scanning entitlement for the artifact/local route.

SEC-10's source/input contract is complete. SEC-11 and SEC-12 have delivered
their owned producer/root source increments, while their operational,
incumbent-owned and consumer receiving criteria remain open. The track metadata
continues to report no hosted canary, no estate rollout and no protected receipt.
