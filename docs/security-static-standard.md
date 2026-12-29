# Deterministic static security profiles

The Phase 1 producer is a Linux x86-64 CLI with separately verified acquisition,
evaluation and presentation. Its policy is
[`profiles/security-scanners.json`](../profiles/security-scanners.json); its
executable inputs are in
[`tooling/security-scanners.lock.json`](../tooling/security-scanners.lock.json).
The Conductor owner is
[`security_stack_alignment_20261228`](../conductor/tracks/security_stack_alignment_20261228/index.md).

## Ownership and scope

| Profile or control | Surface | Policy and alert ownership |
| --- | --- | --- |
| `workflow-security`: zizmor 1.33.1 | Tracked root workflow YAML, composite manifests, starter workflows and ready-to-use managed workflow templates | Offline embedded audits; advisory findings, mandatory complete execution. Replaces the root floating analyzer invocation. |
| `workflow-security`: ast-grep 0.51.4 | The same explicit YAML inventory | Enforces the existing `gha-step-security-banned` repository rule. This repository policy is distinct from zizmor security audits. |
| `python-security`: OpenGrep 1.33.1 | Tracked `.py` and `.pyi`, including Python action helpers | Existing 68-rule MIT snapshot, advisory by default, mandatory complete execution. Explicitly enrolled consumers can enforce unresolved WARNING/ERROR findings through a received producer. No workflow/composite YAML or unqualified language coverage. |
| `python-style-preview`: ast-grep | Tracked Python in an explicitly selected repository or subtree | Optional local migration preview for Python 3.14+. Ruff remains the automatic style owner. No CI upload or automatic rewrite. |
| Gitleaks and Presidio | Existing secret and supported textual PII inventories | Existing privacy installer, wrappers, review records and blocking policy remain authoritative. No second secret/PII scanner is added. |
| actionlint and existing SHA validators | Workflow syntax and immutable reference policy | Existing gates remain authoritative. Optional pinact 5.0.2 assists maintenance without another alert job. |
| CodeQL | Existing eligible deep language analysis | Existing check names and rule policy remain; merge-queue scope now uses the full group base/head range. |

The older reusable OpenGrep registry gate and its reviewed dispositions remain
unchanged. The frozen Python supplement does **not** establish parity with
`p/python`. It reuses `opengrep/scan_qodana.py` for bundle verification, the
already reviewed compatibility transform, native invocation and complete
target/rule coverage. Its report rule identity hashes the manifest identity
and the full compatibility-transform contract, including expected derived
rule bytes. Unsupported or skipped analysis is an error, even in advisory
mode. Promotion to a blocking source policy requires coverage and disposition
review by the existing OpenGrep owner.

The direct OpenGrep CLI also supports optional
[exact finding-review evidence](opengrep-reviewed-findings.md). Its version-two
declaration binds complete native findings and source/index bytes to the
executable, effective rules and producer configuration. Matching the fixed
WARNING/ERROR scope produces a count-only receipt; it preserves every finding,
the common report's `reviewed_count`, and both existing gates. It does not infer
independent approval from a review URL or promote the advisory profile.

The separate [enrolled policy](opengrep-admitted-policy.md) is an explicit
opt-in. Its producer-owned catalogue binds individual native observations to
their source bytes and reviewed prerequisites. Every finding remains visible;
only unchanged, independently admitted occurrences satisfy that gate. Root
candidate qualification cannot grant itself authority over a separately pinned
received producer. Existing defaults, registry callers and optional publisher
settings retain their current boundaries.

The inventory covers regular **tracked worktree bytes**. It is not a scan of
staged Git blobs, untracked files, arbitrary languages or reachable history.
Stage new source before local qualification. Missing files, symlinks, unresolved
index stages, excessive input, parser errors and changed source during a scan
cannot produce a clean receipt. Workflow collection includes explicit tracked
inputs even if an ignore file would normally hide them. Every YAML file in the
declared `managed-files/templates/` workflow directory is selected regardless
of content; a malformed workflow must fail rather than disappear from scope.
`.in` templates need their rendered consumer qualification.

## Local preparation and evaluation

Use the repository's qualified Python 3.15.1 environment on Linux x86-64.
The new helpers use the standard library; acquisition does not execute the
downloaded scanner. Each asset and extracted executable must match both its
locked size and SHA-256. Existing corrupt binaries fail rather than being
silently replaced. Release checksums are byte-identity evidence, not a claim of
signature verification or source-build equivalence.

From a trusted producer checkout:

```sh
SECURITY_ROOT="$(pwd -P)"
SECURITY_TOOLS="$(mktemp -d "${TMPDIR:-/tmp}/security-tools.XXXXXXXX")"
SECURITY_REPORTS="$(mktemp -d "${TMPDIR:-/tmp}/security-reports.XXXXXXXX")"

# Connected preparation, or replace this with a previously verified tool bundle.
.venv/bin/python -I scripts/security_tooling.py acquire \
  --tool zizmor --tool ast-grep --tool opengrep --directory "$SECURITY_TOOLS"

# Offline evaluation; verification never fetches a missing tool or rule pack.
.venv/bin/python -I scripts/security_tooling.py verify \
  --tool zizmor --tool ast-grep --tool opengrep --directory "$SECURITY_TOOLS"
.venv/bin/python -I scripts/security_scanners.py \
  --profile workflow-security --root "$SECURITY_ROOT" \
  --tools "$SECURITY_TOOLS" --output "$SECURITY_REPORTS"
.venv/bin/python -I scripts/security_reports.py validate "$SECURITY_REPORTS/reports.json"
.venv/bin/python -I scripts/security_reports.py gate "$SECURITY_REPORTS/reports.json"
```

Use a new output directory for each invocation; existing reports are never
overwritten. For Python use `--profile python-security`, and optionally
`--source relative/subdirectory`. This is the same CLI that a local pre-commit
hook can invoke. It does not install hooks, modify the index, or rewrite source.
The separate privacy staged/range hook remains the owner for introduced secrets
and PII. Received maintenance PR #730 supplies root hook revision pinning
(formerly #725–#729); those privacy and hook controls remain authoritative.

Pass `--public-paths` only for independently classified public source. Without
it, findings are aggregates by tool/rule/severity and neither path names nor
line numbers enter JSON, SARIF or fingerprints. Native messages and snippets
are discarded in both modes. Native reports, diagnostics and temporary scanner
state are private and deleted on success and failure. CLI parsing and execution
errors return fixed diagnostics, without relaying supplied arguments.

Evaluation strips inherited credentials, uses private cache/settings directories,
disables zizmor online behavior and OpenGrep metrics/version checks, and uses
only local rule bytes. These are offline code paths, **not** a kernel network
sandbox. Any claim of execution with network access denied must have its own
observed network-denial receipt. Connected preparation and GitHub presentation
are not counted as offline scanning.

## Reports and enforcement

[`security-scan.schema.json`](../schemas/security-scan.schema.json) defines
versioned normalized reports. A report binds the selected source commit,
worktree inventory, producer configuration/implementation, executable and rule
identities. Findings and execution status are separate. Policy returns:

| Exit | Meaning |
| --- | --- |
| `0` | Complete scan passed the declared policy, including advisory findings; or explicit `not_applicable` with zero selected files. Inspect the finding counts. |
| `1` | A complete scan has findings that breach a blocking policy. |
| `2` | Execution, input identity, coverage or report qualification failed. |

The runner assembles the complete expected tool set for one requested profile.
The standalone report CLI evaluates only the qualified reports supplied by its
caller. It accepts one report object or a flat array per file, rejects duplicate
owners, and does not independently attest that an external caller supplied all
required profiles or the expected source revision. Do not use a partial report
collection as an admission substitute for the runner.

`security_reports.py completed REPORT...` checks whether every supplied,
validated report records complete execution. It returns `0` for complete
scans, including blocking findings; `1` for valid error or `not_applicable`
receipts; and `2` for invalid or missing input. This is separate from the
finding gate. It does not establish the expected source or full profile-owner
set; the trusted scanner driver establishes those before this check.

`reports.json` is the policy receipt. `results.sarif` projects it into distinct
tool runs with stable identities; `metrics.json` contains nondeterministic
resource observations and is deliberately outside the normalized comparison.
SARIF serialization or upload success cannot override the local gate. SARIF
aggregation does not deduplicate semantically overlapping findings across
engines. The workflow/Python/privacy boundaries, advisory pilot and explicit
upload adoption prevent a second automatic alert feed during qualification.

The common module also accepts **trusted, qualified** Gitleaks/Presidio wrapper
summaries and retains aggregates only. The current Gitleaks summary has no
complete file-coverage counter, so the adapter requires caller-qualified coverage
and refuses to invent it. This package does not repin the established privacy
producer or publish its private source records merely to exercise an adapter.

## GitHub Actions and downstream adoption

The local composite
[`security-static`](../.github/actions/security-static/action.yml) prepares
tools, scans, and retains sanitized artifacts for seven days. Each caller
enforces its returned exit code after artifact retention. Acquisition failures
and missing report artifacts also fail. Root integration uses:

- `.github/workflows/zizmor.yml`: workflow and repository structural policy.
- `.github/workflows/security-python.yml`: local advisory candidate qualification
  and a separate enrolled policy job using a received immutable producer.
- `.github/workflows/codeql.yml`: merge-group trigger and scope correction.

Scanning has only `contents: read`; checkout does not persist credentials.
In the two root workflows, optional presentation is a separate job with
`security-events: write` and `actions: read`.
It downloads the exact same-run artifact ID and treats digest mismatch as an
error. It never checks out or executes submitted repository code. Fork/PR runs
retain artifacts and enforce the local gate without uploading to code scanning.

The composite's ordinary `artifact-id` remains available for investigation.
The root's `Enrolled Python security` job has only read permission and emits
aggregate-only artifacts. It cannot adopt candidate catalogue edits from its
source checkout: its action and catalogue come from the received producer pin.
The existing local candidate job retains its public-source presentation input,
and the optional Python publisher consumes only that candidate job's artifact.
Job-level failure and branch-required status are distinct; the Conductor
receiving record reports the observed protection settings.

Its additive `publication-artifact-id` is exposed only after the scanner exits
`0` or `1`, every normalized report passes the completion check, and artifact
retention succeeds. Root publishers consume only this qualified output.
Execution errors, malformed or missing reports, and N/A receipts cannot reach
the upload job. Completed scans with blocking findings remain publishable while
the independent core gate still fails. Existing artifact-only consumers need
no new secret, permission, input or producer repin for this correction.

SARIF upload requires the explicit repository variable
`SECURITY_STATIC_SARIF=true`, a public repository, and a default-branch push
(or the workflow profile's schedule). This switch is left unset by this change.
Before enabling it, reconcile the old zizmor category and review OpenGrep/CodeQL
rule ownership. Also qualify source-aware publication fingerprints, configured
rule catalogs on clean runs, and native analysis readback. The completion output
does not establish those separate adoption requirements. No second automatic
category is activated during migration.
Private repositories retain the artifact/local route without a paid code-scanning
requirement. No new user secret, OIDC permission or cloud LLM API is needed.

The producer is received through
[PR #734](https://github.com/edithatogo/repository-standards/pull/734) at
`367159d31d912fcb034ee1bd8387b00f7dee035a`. Managed and starter baseline callers
retain that revision. Explicitly enrolled root and pilot callers use the
subsequent received admission producer recorded in the
[admission continuation](../conductor/tracks/security_stack_alignment_20261228/phase1-admitted-python-20261229.md).
Each new producer must complete receiving and consumer qualification before
repinning. The
[current Conductor record](../conductor/tracks/security_stack_alignment_20261228/phase1-receiving-20261228.md)
binds the actual consumer and starter evidence and distinguishes component
qualification from reception.

This delivery adds separate workflow and Python callers to all seven starters.
The managed zizmor path keeps its existing repository-infrastructure delivery
scope; the new managed Python entry has no automatic profile enrollment.
Both are thin calls to the received composite. They retain sanitized artifacts
and enforce local policy, with no code-scanning publisher job. Setting
`SECURITY_STATIC_SARIF` alone does not add a publisher to these consumer callers.
Their default `public-paths: 'false'` retains aggregate findings only.

Existing consumers keep their local control ownership and stricter gates.
Adoption requires their own readback before replacing a caller, alert category
or required check. Seven starter privacy pins, the existing blocking reusable
OpenGrep gate and its dispositions remain unchanged. No estate-wide repin or
repository setting change is performed by this package. The profile covers
tracked Python application/data code and support helpers; it does not establish
SAST coverage for other languages or validate product behavior.

The retired Harden-Runner audit step is removed from the SearchRight Workbench
qualification workflow, reconciling it with the pre-existing ast-grep ban.
Its read-only permissions, credential handling and native privacy qualification
remain. No replacement kernel sensor or equivalent egress enforcement is claimed.
Runtime monitoring requires the separately scoped Phase 3 operator/profile.

## Optional deterministic maintenance

Acquire and verify `pinact` through the same lock with `--tool pinact`. Its
nonmutating offline mode is `pinact run --fix=false --no-api FILE...`. Invoke it
with a clean environment and explicit inert configuration; do not inherit a
token, keyring setting, `PINACT_CONFIG`, minimum-age or online verification
options. This checks syntax only and cannot prove the upstream identity of a
40-character reference. Existing SHA coherence checks and Renovate retain that
maintenance responsibility. Online resolution and source rewrites need their
normal reviewed maintenance candidate. The ast-grep migration preview likewise
does not use `--update-all` or introduce another Ruff alert stream.

## Resource and receiving limits

The source inventory is capped at 10,000 files, 8 MiB per file and 256 MiB total.
Each profile has a five-minute evaluation deadline and at most four OpenGrep or
ast-grep workers; native stdout/stderr drains enforce size limits during
execution. Jobs have a ten-minute overall timeout including preparation.
Qualification targets are warm evaluation under five minutes, peak RSS under
4 GiB and added disk under 2 GiB within the 4 CPU / 16 GiB / approximately 10 GiB
runner envelope. Targets are not measurements.

The four locked executables total 161,628,536 bytes; their download assets total
71,980,921 bytes. Normal workflow jobs acquire only their profile's tools.
`peak_child_rss_kib` is the maximum single child RSS, not aggregate parallel-job
memory. Full-repository measurements and limitations belong in the owning
Conductor implementation receipt. Native Actions execution, effective required
checks, consumer pins and protected reception each need their own evidence.
The live repository uses CodeQL **default setup**, whose active dynamic workflow
produces the existing required checks. The advanced `.github/workflows/codeql.yml`
remains disabled to avoid duplicate analysis; its source trigger support does
not change the selected provider. The [receiving record](../conductor/tracks/security_stack_alignment_20261228/phase1-receiving-20261228.md)
records direct provider and review-cost observations. Recheck them before a
future PR event; source edits cannot establish current provider settings.
