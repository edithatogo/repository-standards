# Interface reference

This reference describes the inputs, outputs and failure behavior of the
repository's reusable software and operator commands. It was reconciled with
source `ece689c342512afd7ab6bb92de06a99a2c073f65` on 16 December 2026, then
updated for native security observation received in
`fa66ebd53c18d3272e21f7f3481c1dafac09d3d3`, the accompanying source controls,
and F05 workflow wiring received in
`401a34fa053f3766e99a7e64db928c0dcc02692d`. The bounded-execution and lineage
interfaces below reflect B01–B03 received in
`bf60d09842daf88a7eaed8601d1c9e9cc1a9d0fe`; the native-boundary snapshot checker
reflects `15010236bfbdd7cc43628dbb823dea893a097b2c`. Expanded F02 enforcement
contracts and simulation reflect `4f35f01b43d916e3a5b6205d242b5988324cecbe`.
Python/data starter test selection reflects `9551fb291a8b335848addee3ab5cdcd45b57e4a2`.
Use the documentation and runtime belonging to the immutable revision you
adopt. The [build and qualification index](delivered-interfaces-and-builds.md)
records construction routes and the limits of observed acceptance.

The interfaces are the command lines, reusable Actions/workflows, exchanged
records and explicitly exposed libraries described below. Private Python helper
functions, fixture runners and fixed qualification canaries are implementation
details of their owning command or workflow. This distinction does not remove
an interface documented elsewhere or turn a draft adapter into qualified
software. Native GitHub Actions forms describe the dispatch inputs of
repository-local maintenance workflows; those workflows are not reusable
`workflow_call` APIs unless listed here.

## Command-line conventions

On this Digital Equity branch, run the commands from the repository root
with the repository-local CPython 3.15.1 environment
installed by [the development instructions](../README.md#installation-and-development).
Publication components and isolated Node tooling have their own versions below.
For commands exposing an argument parser, `.venv/bin/python scripts/NAME.py --help`, and
`SUBCOMMAND --help` where applicable, display that parameter reference without
starting the requested operation. The credential wrapper authenticates before
delegation; use the underlying collector's help to inspect its arguments.
Help still requires that component's installed imports. Bracketed arguments in
this document are optional; repeated flags are identified explicitly.

JSON inputs use the linked schemas and component contracts. A structurally
valid record does not authenticate its claims. Preserve `held`, `unknown`,
`incomplete`, skipped and unexecuted outcomes rather than interpreting them as
success. Report files containing private inventory, repository paths or source
retain the input's access restrictions. Do not upload them merely because a
command returned zero.

### Policy, community and work packages

| Command and complete parameter surface | Output and side effects | Result contract |
| --- | --- | --- |
| `audit_estate_conformance.py --registry PATH --profiles PATH --managed-files PATH --output-dir DIR [--issue-repository OWNER/REPO --issue-number N] [--workers N]` | Reads the declared estate using `ESTATE_AUDIT_TOKEN`, or `GITHUB_TOKEN` as fallback; writes `estate-conformance.json` and `.md` in the output directory and prints aggregate JSON. Optional issue reconciliation additionally requires the issue selectors and `ISSUE_TOKEN`. Default workers: 4. | Exit 0 for completed collection, 3 if any repository scan fails, 2 for absent credentials or invalid CLI arguments. Conformance and scan completion are different fields. [Contract](continuous-conformance-standard.md). |
| `audit_repository_product_metadata.py --owner OWNER --output-dir DIR` | Uses `GITHUB_TOKEN`, or `GH_TOKEN` as fallback, to read active nonfork/nonarchived repositories. Writes `repository-product-metadata-audit.json` and `.md`, and prints the repository count. | Exit 0 completed, 2 absent credentials; unavailable/incomplete remote evidence raises a nonzero error instead of an empty successful audit. Reports may contain private repository metadata. |
| `audit_community_bootstrap.py --repository-dir DIR [--defaults-dir DIR] [--metadata PATH] [--policy PATH] [--output PATH]` | Audits local files and supplied observations; emits JSON to stdout or the selected output. It does not activate GitHub settings. | Exit 0 conformant, 1 nonconformant, 2 invalid input or unavailable paths. [Contract](community-bootstrap-standard.md). |
| `check_community_standards.py observe --repository OWNER/REPO --revision SHA`; `audit --repository-dir DIR --defaults-dir DIR --metadata PATH` | `observe` obtains public account-default metadata; `audit` binds the supplied checkouts to that observation. Both print JSON. | Exit 0 accepted, 1 failed conformance, 2 invalid/unavailable input. Account-default uncertainty remains explicit. |
| `work_packages.py COMMAND [PACKAGE_ID] --root DIR --manifest RELPATH --dag RELPATH [--snapshot RELPATH] [--package ID] [--changed-path RELPATH ...]` | Commands: `validate`, `context`, `ready`, `conflicts`, `reconcile`. Emits deterministic JSON for an existing package, dependency DAG and optional local observation; no live fetch or writer is added. | Exit 1 on invalid context, errors or evidence-integrity mismatch, otherwise 0. [Package, path, ownership and context contract](work-package-standard.md). |
| `pr_overlap_check.py (--prs-json PATH \| --repo OWNER/REPO) [--base-branch NAME] [--exclude-pr N ...] [--candidate-files PATH ...] [--git-diff-base REF] [--repo-dir DIR] [--include-untracked] [--candidate-id ID] [--timeout SECONDS] [--fail-on-overlap] [--candidate-only] [--format json\|markdown] [--output PATH]` | Reads a local snapshot or public GitHub PR file lists, computes intersections and suggested conflict-free waves, and emits a report. Network reads use `GH_TOKEN`/`GITHUB_TOKEN` when supplied. | Exit 2 for malformed/incomplete input, or the requested overlap-failure condition; 0 otherwise. A suggested wave does not authorize concurrent writers or merges. |
| `sync_conductor_views.py [--root DIR] [--conductor-dir DIR] [--tracks-md PATH] [--no-tracks-md] (--check\|--report\|--render) [--format markdown\|json] [--write] [--output PATH]` | Audits per-track metadata or renders the derived readiness view. `--write` is valid only with `--render`; without it rendering uses stdout. | Exit 2 on invalid metadata, and on drift in check mode; 0 otherwise. [Canonical readiness rule](work-package-standard.md). |
| `scientific_ecosystem.py policy\|candidate\|receipt PATH` | Reads JSON and prints `{validation, errors}`. It does not execute a scientific workload. | Exit 0 valid, 1 invalid. [Scientific/native contracts](scientific-native.md). |
| `innovation_native_boundaries.py SNAPSHOT [--policy PATH] [--accepted-pins PATH] [--archetypes PATH] [--indent N]` | Reads a consumer snapshot and prints sorted JSON without executing consumer code or changing files. Policy defaults to `profiles/scientific-native.json`, archetypes to `profiles/archetype-profiles.json`, indentation to 2; `--accepted-pins` optionally supplies accepted provider revisions. | Exit 0 for passed checks or a recognized non-scientific archetype (`not_applicable`), 1 for boundary violations, 2 for invalid/missing/unsafe input. Runtime acceptance remains false. [Snapshot and check contract](innovation-ecosystem-boundaries.md#central-read-only-native-boundary-checker), [Python API below](#native-consumer-snapshot-inspection). |
| `research_evidence.py verify RECORD`; `render GRAPH DIRECTORY` | Verifies a research evidence envelope, or exclusively creates `pipeline.bpmn`, `pipeline.mmd` and `lineage.mmd` in the existing directory. | Exit 0 accepted, 1 validation/I/O failure. [Research contract](research-experiment-evidence-standard.md). |
| `duplicate_issue_report.py --input PATH --output PATH` | Reads a bounded JSON issue snapshot and exclusively creates a new JSON report of possible duplicate intentions. Does not fetch or mutate issues. | Exit 0 written, 2 invalid input/I/O, including an already existing destination. [Interpretation](duplicate-tracker-report.md). |

Arguments after `scripts/` above name files in that directory. The audit
transport, output privacy and issue-update conditions are specified in the
owning contracts; this reference does not broaden them.

### F02 enforcement and offline simulation

Run `python scripts/f02_enforcement_policy.py SUBCOMMAND` with the parameters
below. The [F02 standard](enforcement-policy-standard.md) defines risk tiers,
checks bound to the exact source head, audited recovery, exceptions, rollback
and conflict rules.
Input files contain JSON records; `--as-of` is a date in `YYYY-MM-DD` form.
Commands inspect supplied observations without contacting GitHub or activating
rulesets. A selected output file is created or replaced and must be disjoint
from every input. Plans and simulations retain held and externally blocked
repositories explicitly.

| Subcommand | Parameters | Output and result |
| --- | --- | --- |
| `contract` | Required `--profiles PATH`; optional `--assurance-controls PATH --output PATH`. | Prints contract identity, digest and authority summary; `--output` retains the complete validated contract. Exit 0 after construction. |
| `render` | Required `--registry PATH --profiles PATH --repository OWNER/REPO`; optional `--observed PATH --output PATH`. | Prints repository, risk tier and policy digest; `--output` retains the complete desired policy, preserving supplied stronger local controls. Exit 0 after rendering. |
| `evaluate-gate` | Required `--policy PATH --event PATH`; optional `--output PATH`. | Prints the complete allow/deny verdict and optionally writes it. Exit 0 when `allowed` is true, 1 when denied. This is an offline decision over supplied evidence. |
| `plan` | Required `--registry PATH --profiles PATH --observations PATH --as-of DATE --output PATH`; optional `--privacy PATH --limit N` (default 25). | Writes the schema-validated dry-run plan, blockers and applicable audit/rollback records; prints aggregate counts and digest. Exit 0 means the plan was generated, including any held cases. |
| `simulate` | Required `--inventory PATH --profiles PATH --observations PATH --as-of DATE --output PATH`; optional `--proposed-changes PATH --privacy PATH --batch-size N` (default 10). | Writes scenario outcomes, conflicts and bounded risk-tier batches; prints aggregate counts, authority flags and digest. Exit 0 means simulation completed, including denied scenarios or held repositories. |

Invalid CLI syntax exits 2. Caught input, validation and I/O failures print
`status: held_invalid_input` and exit 2. Contract construction does not authorize
write activation; plans and simulations keep `write_authorized` and
`live_enforcement_verified` false. Simulations also keep `hosted_canary_verified`
and `estate_rollout_verified` false.

The corresponding Python entrypoints in
[`f02_enforcement_policy`](../scripts/f02_enforcement_policy.py) are
`build_enforcement_contract`, `render_ruleset_policy`, `evaluate_pr_merge_gate`,
`generate_enforcement_plan` and `simulate_ruleset_changes`; they return the full
record dictionaries used by these commands. Module callers can also use
`detect_ruleset_conflicts(rulesets, *, default_branch='main')` and
`plan_conflict_free_batches(eligible_items, *, batch_size=10)` to obtain conflict
or batch lists. The [schema definitions](../schemas/enforcement-policy.schema.json)
and [audit contract](enforcement-policy-standard.md#admins-only-blockers-entitlement-gaps-exceptions-and-rollback-audit)
specify the associated contract, blocker, exception, rollback and action records.

### Conductor and issue lifecycle

| Command | Inputs | Outputs and behavior |
| --- | --- | --- |
| `scripts/compile_aw.py` | `<template.md>` plus optional `--name`, `--tier auto\|fast\|accurate`, `--trigger live\|dispatch-only\|upstream`, `--write-pr`, `--dry-run`. | Compiles `awesome-agentic-workflows` templates into `config/mini-swe-agent/<slug>.yaml` and `.github/workflows/agent-<slug>.yml` reusing `setup-local-llm` and `local_agent_maintenance.py`. Enforces prompt budget, zero cloud API keys, and zero `safe-outputs` residue. [Fleet docs](#agent-workflow-fleet). |
| `scripts/conductor_runtime.py` | `check`, `status`, `prompt` or `prepare-update`; optional `--track ID`; `prompt` also takes `setup`, `newTrack`, `implement`, `status`, `review` or `revert`; `prepare-update` accepts `--release TAG`. | Validates the installed lock/context, displays status or an upstream prompt, or prepares the existing update route. Ordinary success is 0; failed checks are nonzero. Printing a prompt does not invoke a model. [Agentic workflow](agentic-development.md). |
| `scripts/conductor_cycle.py` | `plan`, `run` or `status`; required `--root DIR --config RELPATH`; `--state-dir DIR` for run/status; `--execute` explicitly requests configured inference/local edits. | JSON readiness/held results and private durable attempt state. Exit 0 for `ready`, `candidate_ready`, `awaiting_receiving` or `not_started`; 2 for held/error states. The [cycle contract](conductor-cycle.md) defines state ownership, resumable units, receiving evidence and required runtime configuration. |
| `scripts/issue_lifecycle.py` | Action plus selectors described below. | JSON outcome and the private coordinator ledger where applicable. Exit 2 for held/unknown closure or unavailable operation; 0 for other completed outcomes. The [lifecycle contract](issue-lifecycle.md) defines action-specific requirements, request/result envelopes and native evidence. |
| `scripts/security_alerts.py` | `observe`, `prepare-handoff` or `verify-closure`; required `--repository OWNER/REPO`. Action-specific options: `--kind`, `--limit`, `--include-records`, `--number`, `--source-sha`, `--root`, `--manifest`, `--dag`, `--package`, `--handoff`, `--expected-handoff-sha256`, `--analysis-id`. | Uses the existing scoped `GH_TOKEN` for native reads. `observe` prints aggregate JSON by default; individual observation records require `--include-records` and private handling. Other actions return their documented handoff/completion structures. Exit 0 for a complete requested observation or completed handoff, 2 for incomplete/held/error outcomes. It never dismisses an alert or grants execution/writer authority. The [native security contract](native-security-alerts.md) defines selectors, bounds, output records and the trusted `verify_completion` callback API. |

The lifecycle actions are `observe`, `assess`, `assess-worker`, `claim`, `run`,
`status`, `handoff`, `bind-pr`, `verify-close`, `close`, `reconcile-close`,
`retire`, `prepare-cycle`, `run-cycle` and `reconcile-cycle`. Its options are
`--root`, `--policy`, `--issue`, `--pr`, `--reason`, `--snapshot`, `--proposal`,
`--work-item`, `--database`, `--worker-config`, `--cycle-config`, `--cycle-state`,
`--claimant` (default `primary`), `--include-context` and `--apply`.
An action accepts only the context established by its contract; an `--apply`
flag does not override disabled execution/closure policy or receiving checks.
`issue_lifecycle_cycle.py` is the internal coordinator called by these actions,
not a second command-line API.

### Source acquisition and project generation

`python scripts/create_project.py PROFILE DESTINATION [--init-conductor] [--dry-run]`
accepts `python`, `data`, `node`, `rust`, `docs`, `latex` or `typst` from the
[catalogue](../templates/catalog.json). The destination must be absent and
outside this checkout. It prints JSON describing planned/generated files and
Conductor initialization; failures exit 1 and never overwrite an existing
destination. `--dry-run` writes nothing. `--init-conductor` initializes the
standalone Git project and obtains the pinned official extension. See
[starter usage, runtime prerequisites and native verification](../templates/README.md).

Generated starter interfaces are their own README, `BOOTSTRAP.md`, package
entrypoints and `make verify` target. Python/data expose their starter package;
Node/Rust retain the original package names; documentation/LaTeX/Typst produce
their documented text/PDF results. A generator success does not qualify the
application subsequently written in that starter.

### Conflict preparation

The [conflict workflow guide](merge-conflict-workflow.md) specifies isolated
bare stores, private manifests, exact source identities and native verification.
The following parameters belong to the installed, trusted central tooling.
Invoke the verified launcher with the documented `python -I -S -B` flags; it
refuses an ordinary non-isolated interpreter invocation:

| Command | Parameters | Output and status |
| --- | --- | --- |
| `merge_conflict_install.py` | Required `--source-root`, `--revision`, `--destination`, `--git`. | Installs the fixed offline tools into a new destination; prints installation JSON. Exit 0 installed, 2 refused. |
| `merge_conflict_launch.py` | Required `--installation-sha256`; `candidate` takes `--repo --head --base --output` and repeated `--allow-path`; `batch` takes `--manifest --output-dir`; `assemble` takes `--repo --head --base --candidate --candidate-sha256 --output` and repeated `--allow-path`. | Verifies the private installation before invoking the selected operation. Prints bounded execution JSON; exit 0 accepted, 2 incomplete/refused. |
| `merge_conflict_candidate.py`, `merge_conflict_tree.py` | Required `--repo --head --base --output`; optional repeated `--allow-path`. | Writes a private candidate or assembled-tree receipt. New Git objects are confined to the isolated store; no checkout or remote publication. Exit 2 for held/refused output, otherwise 0. |
| `merge_conflict_verify.py` | Required `--repo --head --base --candidate --candidate-sha256 --output`; optional repeated `--allow-path`. | The CLI assembles a candidate and prints JSON. It does not run arbitrary consumer tests or authorize a writer. Exit 0 assembled, 2 held. |
| `merge_conflict_batch.py` | Required `--manifest PATH --output-dir DIR`. | Sequentially processes the explicit bounded target list; private per-target receipts and aggregate JSON preserve partial results. Exit 0 when candidates are produced for the accepted batch; 2 incomplete/invalid. |
| `merge_conflict_enroll.py` | Required `--revision --default-branch --workflow-name --output`; repeat `--workflow-name` for one to eight exact consumer CI names. Optional `--uv-runtime` selects the pinned variant with cache access denied on the called job. | Exclusively writes a small consumer workflow to the chosen path. Rejects wildcard, duplicate and self-reconciliation subscriptions. No installation or remote mutation. Invalid input/I/O is nonzero. |
| `merge_conflict_wakeups.py` | Required `--repository --repository-id --head`. Repeat `--workflow-name` only to check a proposal. | Checks [public default-branch PR triggers](merge-conflict-automation.md#enrollment-and-rollout) using read-only metadata. Returns JSON and exits 0 for covered, 1 for a gap and 2 for unknown or unsupported evidence. |
| `merge_conflict_models.py` | `--profile`, `--roles`, required `--budget`, optional `--evidence`, `--visual-input`, `--visual-budget`, `--native-baseline-failed`, `--lexical-failed`, `--escalation-requested`. | Emits a documentary model-selection plan, with no acquisition/inference. Exit 0 plan produced, 2 invalid profile/input. [Role and budget contract](merge-conflict-models.md). |

The separate [reconciliation controller](merge-conflict-automation.md) owns
its provider queue, eligibility, attempts and optional native writer. Neither
a local candidate nor a proposed model plan grants that controller authority.

### Privacy, inventory and release evidence

| Command | Inputs | Outputs and status |
| --- | --- | --- |
| `privacy/install.sh PYTHON DESTINATION` | Exact Python 3.15.1 interpreter and new scanner destination; online checksum/hash-locked preparation. | Creates the isolated scanner environment and verified Gitleaks executable. Failure is nonzero; no consumer project dependencies are replaced. [Privacy installation](privacy-secrets-standard.md). |
| `scripts/privacy_guard.py` | `--root` (current directory), `--binary` (`gitleaks`), `--mode auto\|full`, `--profile repository\|sensitive`, optional `--base`, `--head` (`HEAD`), `--staged`. | Runs both scanners and prints their value-free JSON summaries. Exit 0 no blockers, 1 blocking finding, 2 scan error. Automatic mode uses the event or explicit revisions; it never means all remote/deleted history. |
| `scripts/secrets_scan.py` | `--root`, optional `--base`, `--head`, `--staged`, `--full-history`, `--binary`. | Value-free Gitleaks JSON; raw reports remain temporary/private. Exit 0 accepted, 1 finding, 2 error. Full history means locally reachable refs in a complete clone. |
| `scripts/privacy_scan.py` | `--root`, mutually exclusive `--base`/`--staged`, `--head`, `--profile repository\|sensitive`, optional `--report PATH`. | Presidio JSON with coverage, reviewed matches and finding counts, optionally copied to `--report`. Exit 0 no blockers, 1 blocking finding, 2 scan error. [Finding and coverage rules](privacy-secrets-standard.md). |
| `scripts/estate_evidence.py` | Required `--private-output --public-dir`; optional `--owner` (`edithatogo`), `--registry`, `--source-sha`, `--run-id`, `--workers` (4); scoped read credential. | Private repository-level evidence and separately allowlisted public aggregates, validated against their schemas. Exit 0 complete inventory for declared scope, 3 incomplete, 2 invalid/unavailable. [Evidence contract](estate-evidence-standard.md). |
| `scripts/estate_audit_credential.py` | Forwards collector arguments to `estate_evidence.py` and supplies the configured owner. The fixed `security-observe` mode instead reads aggregate native alerts for the current workflow repository. `ESTATE_AUDIT_AUTH_MODE` defaults to `token`, requiring `ESTATE_AUDIT_TOKEN`; `app` requires the named environment configuration below. | Uses the explicit token or obtains and revokes a verified installation token with purpose-specific read permissions. Security mode narrows App scope to the native repository ID within the existing private allowlist. Retains collector status; fixed credential errors print JSON and exit 2. GitHub Actions invocation is restricted to main push/schedule/dispatch. No workflow-token fallback or credential output. |
| `scripts/inventory_coverage.py` | Required `--repository --repository-id --workflow-id`; optional `--start --end`, `--target-workflow-only`, `--closed-six-hour-window`. | Bounded public aggregate describing provider run/artifact coverage, including incomplete/held outcomes. [Signed inventory and coverage contract](../conductor/tracks/frontier_07_observability_certification_20261113/signed-inventory-provenance.md). |
| `scripts/inventory_ingestion.py` | Required `--repository --repository-id --workflow-id`; optional `--start --end`. | Private ephemeral ingestion/recovery and aggregate JSON; this route does not claim signature verification. |
| `scripts/inventory_signed_ingestion.py` | Required `--repository --repository-id --workflow-id --run-id`. | Verifies a selected completed producer, archive, native signature and run attempt before ephemeral insertion. JSON preserves historical-completeness and persistence limits. No downloaded code is executed. |
| `scripts/verify_receipt.py` | Positional receipt; required `--sha256 --repository --revision --not-before` and repeated `--require-check`. | Offline-consistency JSON, never signature or write authority. Exit 0 pass, 1 observed failed check, 2 invalid/unavailable receipt. [Receipt schema](../schemas/verification-receipt.schema.json). |
| `scripts/attested_evidence.py` | Positional artifact; required `--sha256 --producer-repository --producer-revision --workflow`; optional paired `--run-id --run-attempt`. | Native GitHub attestation verification JSON, including whether the exact run was verified. Exit 0 verified, 2 rejected/unavailable. Caller supplies independently trusted expected identities. |
| `scripts/cargo_lock_sbom.py` | Required `--lockfile --output --name --source-sha`. | CycloneDX 1.6 JSON of all resolved lock packages and a package-count summary. Exit 0 complete, 1 invalid/I/O. Does not modify the lock or establish binary composition. |
| `scripts/grype_scan.py` | Exactly one `--sbom`/`--image`; required `--source-sha --output-directory`; optional `--platform --go-main-module --mode advisory\|enforce --severity-cutoff --source-role`. | Retained report and evidence directory; policy outcome `pass`, `findings`, `blocked` or `error`. Exit 1 blocked/error, 0 otherwise. [Grype contract](grype-rollout.md). |
| `scripts/released_sbom.py` | Required `--repository --asset --output-directory`; GitHub job output environment. | Selects a published stable release asset once, validates its numeric identity/size/hash, writes download evidence and named step outputs. Exit 0 verified, 1 failure. It is normally invoked by the download action below. |

Inventory tools return success only for their documented accepted observation;
nonzero results and JSON completeness/authority fields must both be inspected.
Their private store APIs are internal to the signed-ingestion/recovery contract.

The App wrapper's configuration fields are `ESTATE_AUDIT_APP_ID`,
`ESTATE_AUDIT_INSTALLATION_ID`, `ESTATE_AUDIT_OWNER`,
`ESTATE_AUDIT_REPOSITORY_IDS` (a nonempty unique JSON list of numeric IDs) and
`ESTATE_AUDIT_APP_PRIVATE_KEY` (an unencrypted RSA private key). Token mode
defaults owner to `edithatogo`; App mode requires an explicit owner. The
[cryptographic controls](cryptographic-controls.md) describe RSA admission,
in-memory signing and fixed errors. Supply credentials only through the trusted
receiver; this interface does not grant wider repository or API permissions.
The fixed security mode also requires native `GITHUB_REPOSITORY` and
`GITHUB_REPOSITORY_ID`; it accepts no extra CLI arguments. The
[App setup contract](estate-audit-app-setup.md#optional-native-security-observation)
defines the optional alert-read grants and separate live acceptance.

`scripts/release_supply_chain.py verify CONTRACT` additionally requires
`--sha256 --repository --source-uri --source-sha --not-before` and repeated
`--trusted-builder`; `--hosted-attestation-verified` is a separately established
input, not a request to bypass native verification. `assemble` requires
`--repository --release-tag --archetype --source-sha --source-ref
--toolchain-json --sbom --grype-report --grype-exit-code --db-status --builder-id
--rollback-json --publication-json --output` and one or more `--artifact` paths.
It also accepts `--severity-cutoff`, `--mode`, and repeated `--action-ref`,
`--build-digest` and `--nondeterminism-note`. It writes the contract and prints
verification JSON: exit 0 accepted, 1 policy failure, 2 invalid input. The
[F05 reference](release-supply-chain-standard.md) defines every envelope field
and the deliberately held offline result.

### Native tooling and publication commands

| Route | Inputs/options | Outputs |
| --- | --- | --- |
| `scripts/run_policy_gate.py` | `--full` (default) or `--fast`; optional `--modules`, `--workers`, `--timeout`, `--json-out`, `--root`, `--verbose`. | Human-readable static/test results and optional deterministic JSON receipt. Exit 0 pass, nonzero failed/unavailable checks. `--fast` is local iteration, not full acceptance. Internal worker switches are not an operator API. |
| `tooling/npm-cli/audit_upstream_backport.py MANIFEST --installed DIR` | Reviewed manifest and installed tar distribution; contacts the public advisory endpoint using the original upstream identity. | JSON upstream/distribution identity and reviewed advisory count. Unknown/changed records, altered bytes or transport failure are nonzero. [Distribution contract](../tooling/npm-cli/README.md). |
| `tooling/npm-cli/rebuild_distributions.py [--npm-cli PATH] [--output-dir DIR]` | Node 26.15.0 and the installed locked CLI; checksum-pinned public sources and frozen build tools. | Reconstructed comparison archives and JSON exact-hash results. Optional output copies never replace committed distributions; mismatch is nonzero. |
| `tooling/npm-cli/verify_npm_cli.py --npm PATH --label TEXT [--node PATH] [--report PATH]` | Candidate npm executable and isolated fixture context. | JSON ordinary-operation checks/report, nonzero on failure. It exercises install/pack/cache/workspaces with lifecycle scripts disabled and never publishes. |
| `tooling/renovate-validation/node_modules/.bin/renovate-config-validator --strict --no-global renovate.json` | Node 24.24.0; frozen isolated Renovate installation, with the documented explicit RE2 rebuild. | Native validation result, exit nonzero on invalid configuration. [Setup and manager tests](../tooling/renovate-validation/README.md). |
| `make verify` in a generated starter | The profile's source, locks and documented native tools. | Package/test/coverage or PDF/lint results appropriate to the [seven profiles](../templates/README.md); nonzero failure. |
| `make test-fast` in a generated Python or data starter | Locked test dependencies and local test files; runs `pytest -m "not slow"`. | Local iteration result excluding `slow` tests; nonzero failure. Full `make verify` and CI still run the complete suite. [Python](../templates/python/CONTRIBUTING.md) and [data](../templates/data/CONTRIBUTING.md) guides define marker use. |
| `make quality`, `make arxiv-readiness`, `make readability`, `make arxiv-variants` in `publishing/arxiv` | Manuscript `paper/`, declared sources and bibliography; setup and tool versions in the [canonical guide](../publishing/arxiv/README.md). | Canonical PDF/source readiness, manifest/checksums, readability JSON or independently prepared variants. `make clean` removes generated build files. No submission occurs. |
| `make required-gate PYTHON=.venv/bin/python` in `publishing/arxiv-latex` | Python 3.15.3, uv 0.13.15, Tectonic 0.17.0, manuscript and CSL references. | PDF, privacy-checked source tarball, submission manifest/checksums, score and tests. `PYTHON`, `ARXIV_PDF_FLAGS` and `ARXIV_PDF_OUTPUT_DIR` are the [Makefile](../publishing/arxiv-latex/Makefile) override inputs. [Adaptation guide](../publishing/arxiv-latex/README.md). |
| `npm run lint` in `publishing/project-pages/overlay` | Node 26.15.0 and locked npm; reviewed overlay applied to its documented upstream base. | ESLint result for the local JavaScript entrypoint, not a built or deployed website. [Reconstruction/adaptation](../publishing/project-pages/README.md). |

Fixed canary/probe commands remain described by their [Conductor tracks](../conductor/tracks.md)
and invoking workflows. They produce qualification receipts for their named
experiment, not new general-purpose model, archive, publication or writer APIs.
Upstream npm, Renovate, Conductor and typesetting command references remain
applicable to their unchanged commands; the local adaptations are identified
above and in their own READMEs.

## Exchanged records

All 16 root `schemas/*.json` definitions are indexed here. Each defines input
types, required properties, enumerated results and additional-property rules;
follow the owning document for semantic checks, source binding and failure
behavior.

| Record | Input/output purpose | Reference |
| --- | --- | --- |
| Repository entry and canary registry | Classifications, exceptions and component/consumer qualification observations | [Repository entry](../schemas/repository-entry.schema.json), [canaries](../schemas/canary-registry.schema.json) |
| Community policy/declaration | Applicable required/recommended files and explicit environment/template rationale | [Policy](../schemas/community-bootstrap-policy.schema.json), [declaration](../schemas/community-bootstrap-declaration.schema.json) |
| Work package | Existing package ownership, dependencies, context and evidence declarations | [Schema](../schemas/work-package-v1.schema.json), [contract](work-package-standard.md) |
| Conductor cycle | Selected repository/unit/phase, package context, checks, limits, skills and runtime | [Schema](../schemas/conductor-cycle-config-v1.schema.json), [cycle](conductor-cycle.md) |
| F02 enforcement records | Dry-run desired policy and contract, blockers, exception/action audits, rollback records and offline simulation batches | [Schema and definitions](../schemas/enforcement-policy.schema.json), [enforcement contract](enforcement-policy-standard.md), [commands and results](#f02-enforcement-and-offline-simulation) |
| Estate evidence | Private per-repository observations and a distinct allowlisted public aggregate | [Private](../schemas/estate-evidence.schema.json), [public](../schemas/estate-evidence-public.schema.json) |
| Verification receipt | Repository/revision, time, named checks and observed result | [Schema](../schemas/verification-receipt.schema.json), [verification CLI](#privacy-inventory-and-release-evidence) |
| Research evidence | Definition, run/attempt and editable diagram identities | [Schema](../schemas/research-evidence-run.schema.json), [contract](research-experiment-evidence-standard.md) |
| Two-tier lineage candidate | Separate runner closure and raw/extract artifact registry, pinned candidate algorithm and dependency edges | [Schema](../schemas/two-tier-merkle-lineage-v1.schema.json), [B02 integrity contract](bounded-execution-merkle-lineage.md#b02--two-tier-merkle-scientific-lineage-attestation), [inspection APIs below](#bounded-execution-and-lineage-inspection) |
| Release evidence | Source/toolchain/artifacts/SBOM/audit/provenance/reproducibility/publication/rollback fields | [Schema](../schemas/release-supply-chain-v1.schema.json), [F05](release-supply-chain-standard.md) |
| Evidence-gate input | Eight checked Boolean observations | [Schema](../schemas/evidence-gate-input-v1.schema.json), [library below](#rust-evidence-gate) |
| Local review response | Untrusted model role/status/findings, subject to independent validation | [Schema](../schemas/local-ai-pr-review.schema.json), [shadow-lane contract](local-ai-pr-review-standard.md) |
| Immutable Markdown declaration | Exact reviewed paths, bytes and rationale for style-lint applicability | [Schema](../schemas/health-immutable-markdown.schema.json); it does not suppress privacy or other checks |

## Library and local socket APIs

### Native consumer snapshot inspection

`innovation_native_boundaries.evaluate_consumer_snapshot(snapshot_target, *,
policy_path=None, accepted_pins_path=None, archetypes_path=None)` accepts a path
string or `Path` and returns `(exit_code, report_dict)` using the CLI statuses
above. A directory selects `boundary-snapshot.json`, falling back to
`consumer-snapshot.json`; a manifest file uses its parent as the snapshot root.
The optional paths select the same policy, accepted-pin and archetype inputs as
the CLI. External accepted pins take precedence over snapshot and policy pins.

The report separates `declared_policy`, `source_scan`, `resolved_dependency`,
`native_execution` and `release_evidence`, preserving `unknown` and `unrun`.
An overall `pass` reports no detected boundary violations; it does not establish
that every state passed or that a consumer can run or publish. The authority is
`central-readonly-boundary-check`, `read_only` is true, and
`runtime_acceptance_granted` is always false. The
[existing contract](innovation-ecosystem-boundaries.md#enforced-central-boundary-checks)
defines source/dependency checks, native artifact and supplied receipt checks,
and provider/ownership constraints. The checker neither executes native
artifacts nor establishes scientific or numerical accuracy.

### Bounded execution and lineage inspection

These Python module APIs take caller-supplied source or staged bytes; neither
module exposes a command-line parser, options or exit-status contract. Import
them with `scripts` on the Python module path. The
[B01–B03 standard](bounded-execution-merkle-lineage.md) specifies the process-group
runner, candidate lineage algorithm and deterministic scientific property
requirements without implying consumer runtime or scientific acceptance.

| API | Inputs and bounds | Result and rejection |
| --- | --- | --- |
| `bounded_execution_conformance.assess_pgid_runner_conformance(source)` | Nonempty Python source string, at most 256 KiB encoded as UTF-8. | Read-only AST result with `conformant`, `sampling_scope` (`pgid_group`, `single_pid` or `unknown`), four named `checks`, `violations`, and `runtime_verified: false`. Syntax errors return a nonconformant result; invalid type, empty or oversized source raises `bounded_process.ProcessError('invalid_runner_source')`. |
| `lineage_manifest.validate_manifest_schema(doc)` | Parsed manifest object conforming to the linked Draft-07 schema, version 1 and `sha256-merkle-candidate-v1`. | Returns `None` after structural validation. A non-object raises `LineageError('invalid_manifest')`; schema violations raise `LineageError('schema_validation_failed')`. This call does not verify staged bytes, dependency acyclicity or declared roots. |
| `lineage_manifest.inspect_manifest(raw, objects, *, expected_digest)` | Raw UTF-8 JSON bytes, at most 1 MiB; independently trusted manifest SHA-256; exact path-to-bytes object dictionary, at most 32 MiB total; 1–256 rows in each tier. | Verifies the schema, independent manifest identity, portable disjoint paths, staged byte digests, acyclic known dependencies and both roots. Returns the two roots, `manifest_sha256` and `objects_verified`; `provenance_verified`, `scientific_qualification` and `write_authorized` remain false. Rejection raises `LineageError` with a fixed reason. |

The AST checker examines isolated-session creation, process-group RSS sampling,
group termination and absence of single-PID polling. It does not execute source
or enforce the standard's 4 GiB / 40-minute workstation ceilings. The lineage
inspector consumes only the supplied object bytes and the repository-owned
schema; consumer encoding parity, signatures and original-to-extract semantics
retain the separate [B02 acceptance boundary](bounded-execution-merkle-lineage.md#consumer-alignment-and-candidate-algorithm-boundary).

### Rust evidence gate

The [dependency-free crate](../crates/evidence-gate/README.md) exposes
`gate_disposition(GateInput) -> Disposition` and
`explain_disposition(GateInput) -> ExplainedDisposition`. `GateInput` requires
all eight Boolean fields: `hard_review`, `source_conflict`, `privacy_veto`,
`authority_veto`, `all_required_valid`, `calibrated`, `uncertain` and
`eligible_continue`. There is no permissive default.

`Disposition` is `Abstain`, `Escalate`, `CandidateForReview` or
`ContinueBoundedStep`; `as_str()` returns `abstain`, `escalate`,
`candidate_for_review` or `continue_bounded_step`. `ExplainedDisposition` has
`disposition` and `reasons: Vec<GateReason>`. `GateReason::as_str()` returns
`privacy_veto`, `authority_veto`, `hard_review`, `source_conflict`,
`required_evidence_invalid`, `uncalibrated`, `uncertain`, `review_candidate`
or `eligible_continue`. Reasons contain only the deciding precedence tier.
The constants are `CONTRACT_VERSION = evidence-gate.v1` and
`EXPLANATION_CONTRACT_VERSION = evidence-gate-explanation.v1`.

The functions perform no I/O and return a disposition rather than an error for
each supplied Boolean combination. Callers establish the observations and
authority before calling; neither function authenticates data or approves a
clinical, publication or write decision.

### Optional DLP boundaries

The [offline profile](../security/offline-ai/README.md) requires a provisioned
local model and explicit integration at the actual source/sink. The APIs do
not automatically intercept an application:

| Interface | Inputs | Result and rejection |
| --- | --- | --- |
| `security.local_dlp.redact_sensitive_data(value)` | String; provisioned local Presidio/GLiNER assets. | String with recognized spans replaced by `[REDACTED]`; non-string input raises `TypeError`, unavailable/rejected processing raises `DLPUnavailable`. Recognition is not comprehensive clinical de-identification. |
| `security.local_dlp.sanitize_context(value)` | Strings, lists, tuples, dictionaries and supported scalar values. Dictionary keys must be exact built-in string/bool/int/float/None types. | Recursively sanitized structure; redacted-key collision or unsupported object/key raises `DLPUnavailable`. |
| `security.agent_boundary.guarded_invoke(sink, payload)` and `guarded_transform(transform, payload)` | Callable plus a sanitizable payload. | Sanitizes input before invocation and sanitizes returned output. Non-callable input raises `TypeError`; DLP/call failures become value-free `DLPUnavailable` messages. |
| `security.dlp_socket` broker | One UTF-8 JSON line `{payload: VALUE}` over a local Unix socket; maximum 1 MiB including newline. Environment `DLP_SOCKET_PATH`, default `/run/offline-dlp/dlp.sock`; pre-existing private directory. | One JSON line `{ok: true, payload: VALUE}` or `{ok: false, error: DLP_REJECTED}`. Duplicate keys, non-finite constants, unsupported envelope and oversize input reject. No HTTP endpoint. Directory is owned by the server user with mode 0700; socket mode 0600. |
| Node `sanitizeViaSocket(payload, {socketPath, timeoutMs} = {})` | JSON-serializable payload; absolute Unix-socket path defaults to `/run/offline-dlp/dlp.sock`; positive finite timeout defaults to 5000 ms. | `Promise` of the broker's sanitized payload; all serialization/transport/protocol failures reject with `Error('DLP_REJECTED')`. [Module/types](../security/offline-ai/clients/node/dlp-client.mjs). |
| Rust `sanitize_via_socket(&Path, &serde_json::Value)` | Absolute local socket path and JSON value; 1 MiB request/response bounds and five-second I/O timeouts. | `Result<Value, DlpRejected>`; the error displays `DLP_REJECTED`. This [adapter remains unqualified](../security/offline-ai/clients/rust/README.md); documenting it does not establish a successful native build or model integration. |
| Application `security/agent_security_adapter.py: respond(prompt: str, vars: dict) -> str` | The application's explicit in-repository adapter, executed only by the qualified isolated provider. | Application response for synthetic evaluation. With `enforce_ai`, missing/invalid adapter fails; the mock does not become application coverage. |

The JSON shapes above use symbolic field values for readability; actual wire
messages require double-quoted JSON keys/strings and the terminating newline.

### Private Renovate compatibility packages

These packages serve only the reviewed callers in the isolated validator.
They are not general replacements for Yarn or rimraf. A changed upstream
caller/import surface requires fresh qualification.

| Export | Parameters | Return and errors |
| --- | --- | --- |
| `structUtils.parseDescriptor(string, strict = false)` | Yarn descriptor string; strict mode requires an explicit range. Scoped names use `@scope/name`. | Object with `identHash`, `scope` (string/null), `name`, `descriptorHash`, `range`. Loose missing range becomes `unknown`; an explicitly supplied `unknown` range or invalid descriptor throws `Error`. Hashes preserve the upstream SHA-512 identity convention, not artifact authentication. |
| `structUtils.parseRange(range, opts)` | Yarn range string; optional `opts.requireProtocol` (Boolean or required protocol string), `requireSource` and `parseSelector`. | `{protocol, source, selector, params}`. Protocol/source/params may be null. Selector is a decoded string or `querystring.parse` result when requested; params use the same query parser. Invalid range, missing/incorrect requirements or malformed URI encoding throw. |
| `miscUtils.tryParseOptionalBoolean(value)` | `true`, `false`, `1`, `0` as supported Boolean/number/string forms, or `undefined`. | Matching Boolean; `undefined` stays undefined; any unrecognized input returns null. [Source provenance and tests](../tooling/renovate-validation/compat/yarn-parser/README.md). |
| CommonJS `removeLiteral(target, options, callback)` | Nonempty path string; options exactly `{disableGlob: true}`; callback required. | Returns undefined; asynchronous callback receives any deletion error. Missing callback throws `TypeError` synchronously. Invalid target/options and filesystem-root refusal call back asynchronously with an error. Uses recursive, forceful native removal without following a final symlink; no glob, sync or CLI API. [Restricted caller contract](../tooling/renovate-validation/compat/literal-rimraf/README.md). |

The private tar distribution retains the documented tar 7 API, including
ordinary Node stream behavior, with the recorded security fixes. Its complete
[API reference](../tooling/npm-cli/vendor/tar-distribution-README.md),
[distribution/monitor contract](../tooling/npm-cli/README.md) and original
upstream identity remain visible. The npm distribution retains upstream npm
12.2.3 command source; the local packaging and reconstruction inputs are
documented above.

## GitHub Actions interfaces

Use an independently reviewed full commit SHA in external `uses:` references.
Composite action inputs are strings; workflow input types are declared below.
An omitted optional string without a default is empty, and omitted optional
Boolean input without a default is false. The caller's permissions, repository
settings and component qualification remain applicable.

The central declarations contain eight composite Actions with 31 inputs and
19 reusable workflows with 55 `workflow_call` inputs. The separately described
managed consumer SLSA template has eight inputs and is outside that central
workflow count.

An action with no named outputs still reports step status and may produce a
file or retained artifact described below. All 19 central reusable workflows
declare no `workflow_call.outputs`; their outputs are job conclusions,
named artifacts and the stated provider observations. They do not declare
caller-supplied `workflow_call.secrets`. Credentials available through the
GitHub runtime or explicitly configured receiver are still subject to each
workflow's permissions and [reusable CI contract](reusable-ci-security.md).

### Composite Actions

#### cargo-lock-sbom

[Resolved Cargo lock inventory](../.github/actions/cargo-lock-sbom/action.yml). Produces the selected CycloneDX JSON file from the exact Cargo.lock. No named Action outputs. This is a resolved source inventory, not proof of a built binary.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `lockfile` | string | Required | Exact Cargo.lock used by the locked build |
| `output` | string | Required | Output CycloneDX JSON path |
| `name` | string | Required | Repository or package inventory name |
| `source-sha` | string | Required; `${{ github.sha }}` | Exact source Git commit |

#### community-standards

[Community Standards](../.github/actions/community-standards/action.yml). Takes no inputs. Checks the candidate against observed public defaults and local licence presence, then retains bounded metadata/report JSON as `community-standards` for 14 days. No named Action outputs. A missing private observation remains unknown; no settings are changed.

#### download-release-sbom

[Download immutable released SBOM](../.github/actions/download-release-sbom/action.yml). Selects the latest stable published release once, then verifies the exact asset ID, size and digest in the new/empty directory. Failure to verify is a failed step. The observed tag identity does not establish build provenance.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `sbom-asset` | string | Required | Exact JSON asset filename in the latest stable release |
| `output-directory` | string | Required | New or empty download directory |

| Named output | Meaning |
| --- | --- |
| `sbom` | Verified downloaded SBOM path |
| `source-sha` | Observed release tag commit (does not establish build provenance) |
| `evidence-directory` | SBOM and immutable asset metadata |

#### grype-scan

[Grype release vulnerability evidence](../.github/actions/grype-scan/action.yml). Accept exactly one of `sbom` or `image`; images require an immutable platform digest. Operational errors always fail. Advisory mode retains findings without asserting release acceptance; enforce mode applies the declared severity threshold. Unless `upload-artifact` is false, retain the evidence under `artifact-name` for 90 days, including after policy failure.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `sbom` | string | Optional; empty string | Resolved CycloneDX, SPDX or Syft JSON (exactly one of sbom/image) |
| `image` | string | Optional; empty string | Registry image at a platform manifest sha256 digest |
| `platform` | string | Optional; empty string | Expected image platform (linux/amd64 or linux/arm64) |
| `go-main-module` | string | Optional; `github.com/${{ github.repository }}` | Exact caller Go module allowed to remain explicitly unmatchable when binary build metadata reports UNKNOWN |
| `mode` | string | Optional; `advisory` | advisory reports findings; enforce blocks the severity threshold; operational errors always fail |
| `severity-cutoff` | string | Optional; `critical` | Initial release policy is critical; baselined consumers may choose high |
| `source-sha` | string | Optional; `${{ github.sha }}` | Exact source Git commit |
| `source-role` | string | Optional; `build-source` | build-source, monitor-workflow or observed-release-tag (describes the source-sha claim) |
| `output-directory` | string | Required | New or empty directory for scan evidence |
| `artifact-name` | string | Required | Unique evidence artifact name within this workflow run |
| `upload-artifact` | string | Optional; `true` | Set false only when the caller retains evidence through its own qualified storage |

| Named output | Meaning |
| --- | --- |
| `evidence-directory` | Absolute evidence directory |
| `report` | Grype report path (absent if scan could not run) |
| `policy-outcome` | pass, findings, blocked, or error |

#### opengrep-qodana

[Pinned Qodana Python supplement](../.github/actions/opengrep-qodana/action.yml). Prints execution receipts and advisory finding summaries for the pinned Python supplement. Engine/rule/source verification and analysis failures are nonzero; a successful advisory run does not mean there were no findings. No named outputs or raw-findings upload.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `engine_path` | string | Required | Absolute path to the caller's already qualified OpenGrep standalone CLI |
| `engine_version` | string | Required | Exact expected CLI version |
| `engine_sha256` | string | Required | Expected SHA-256 of that CLI |
| `source_path` | string | Optional; `.` | Existing repository-relative Python source directory |

#### opengrep-qodana-profiles

[Pinned Qodana language profiles](../.github/actions/opengrep-qodana-profiles/action.yml). Prints receipts for the selected detected source families. Unqualified profiles and execution/integrity failures fail explicitly; reported findings remain advisory. No named outputs or raw-findings upload.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `engine_path` | string | Required | Absolute path to the caller's digest-verified OpenGrep standalone CLI |
| `engine_version` | string | Required | Exact expected CLI version |
| `engine_sha256` | string | Required | Expected SHA-256 of that CLI |
| `source_path` | string | Optional; `.` | Existing repository-relative directory containing tracked source |
| `profiles` | string | Optional; `auto` | Comma-separated profile names or auto for all detected source families; unqualified profiles fail explicitly |

#### privacy-secrets

[Presidio and Gitleaks](../.github/actions/privacy-secrets/action.yml). Returns the scanner step result and bounded JSON counts. `auto` examines introduced commits; `full` examines reachable history and tracked text. `repository` and `sensitive` retain their separate blocking policies. No named outputs or raw-findings upload; unsupported formats and incomplete history remain explicit coverage limits. See the [privacy contract](privacy-secrets-standard.md).

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `mode` | string | Optional; `auto` | auto scans introduced commits; full audits reachable history and tracked text. |
| `profile` | string | Optional; `repository` | repository or sensitive; sensitive also blocks contact identifiers outside data paths. |

#### universal-health

[Universal repository health](../.github/actions/universal-health/action.yml). Runs the six pinned health tools against tracked source and fails on their required checks. No named outputs or artifact upload. A reviewed gitlink does not scan its contents; an exact immutable Markdown declaration affects only Markdown linting, not secret/privacy scanning.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `working-directory` | string | Optional; `.` | Git working tree to inspect |
| `reviewed-gitlink` | string | Optional; empty string | One or more newline-separated explicit reviewed external gitlink path@40-hex-object ID entries; their contents remain unscanned |
| `reviewed-immutable-markdown` | string | Optional; empty string | Tracked JSON declaration of independently reviewed immutable Markdown paths and SHA256 values; those exact bytes are not Markdown-linted |

#### setup-local-llm

[Setup local LLM (llama.cpp MTP)](../.github/actions/setup-local-llm/action.yml). Restores or downloads pinned model weights and verifies their SHA-256 before starting the local server. The action never saves a cache. Each job limits its local working files to 8 GB.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `model_repo` | string | Optional; `unsloth/Qwen3.5-9B-MTP-GGUF` | Hugging Face repository containing MTP-enabled GGUF weights |
| `model_file` | string | Optional, `Qwen3.5-9B-Q4_K_M.gguf` | GGUF filename to restore or download |
| `model_alias` | string | Optional; `qwen3.5-9b-mtp` | Model alias exposed by `llama-server` |
| `model_revision` | string | From the manifest | Full revision for a custom model, paired with its SHA-256 |
| `model_sha256` | string | From the manifest | SHA-256 of the pinned model file |
| `llama_cpp_release` | string | Optional; `b11960` | Pinned `ggml-org/llama.cpp` release tag with `draft-mtp` support |
| `llama_cpp_sha256` | string | Optional; empty string | Expected SHA-256 hex digest for `llama.cpp` archive (required when overriding release) |

| Named output | Meaning |
| --- | --- |
| `endpoint` | Local OpenAI-compatible loopback base URL (`http://127.0.0.1:8080/v1`) |
| `model_alias` | Configured `llama-server` model alias |
| `model_path` | Absolute path to cached GGUF file |
| `log_file` | Path to `llama-server` stdout/stderr log file |
| `server_pid` | PID of background `llama-server` process |
| `cache_hit` | Whether `actions/cache/restore` found the pinned weights |

### Reusable workflows

The `install-command`, `test-command` and `generated-command` fields below
are executable, trusted caller-maintained Bash code. They must not contain
untrusted issue/PR text or event interpolation. The read-only test job and
separate upload job are described in the [CI security contract](reusable-ci-security.md).

#### coverage-evidence

[Coverage evidence](../.github/workflows/coverage-evidence.yml). Checks out the caller and uploads the supplied coverage file selection to Codecov using OIDC. The `upload` job conclusion is the result; no retained GitHub artifact is declared. Caller token permissions must permit the declared OIDC request.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `files` | string | Required | Coverage file selection passed to the Codecov action. |
| `flags` | string | Optional; `unit` | Codecov grouping flags for these reports. |
| `fail-ci-if-error` | boolean | Optional; `true` | Whether a coverage upload error fails the job. |

#### data-ci

[Data pipeline CI](../.github/workflows/data-ci.yml). Runs the trusted install/test commands in the read-only `test` job. The single coverage report is retained as `coverage-artifact-name` plus run ID/attempt for one day and passed by artifact ID to a separate OIDC Codecov job. Failed tests or missing/invalid coverage fail their jobs.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `python-version` | string | Optional; `3.15.2` | Python runtime selected by setup-python. |
| `install-command` | string | Optional; `python -m pip install -e ".[test]"` | Trusted caller-maintained Bash code; never interpolate untrusted event data |
| `test-command` | string | Optional; `python -m pytest --cov --cov-report=xml` | Trusted caller-maintained Bash code; never interpolate untrusted event data |
| `coverage-file` | string | Optional; `coverage.xml` | Single coverage report produced by the test command |
| `coverage-artifact-name` | string | Optional; `data-coverage` | Unique name if this reusable workflow is called more than once per run |

#### docs-ci

[Documentation CI](../.github/workflows/docs-ci.yml). Takes no inputs. The `validate` job runs Markdown lint on `**/*.md`; lint failure fails the job. No artifact upload is declared.

#### grype-release-rescan

[Rescan immutable released SBOM](../.github/workflows/grype-release-rescan.yml). Downloads and verifies the latest stable released SBOM, then runs advisory Grype monitoring. Retains input-selection evidence as `artifact-name` plus `-input` and scanner evidence under `artifact-name`, for 90 days. Operational/integrity errors fail even though vulnerability findings are advisory.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `sbom-asset` | string | Required | Exact JSON SBOM asset filename in the latest published stable release |
| `artifact-name` | string | Optional; `grype-released-sbom` | Unique evidence name within the caller workflow |
| `severity-cutoff` | string | Optional; `critical` | Report threshold; released-asset monitoring remains advisory |

#### latex-ci

[LaTeX CI](../.github/workflows/latex-ci.yml). Builds and checks the selected LaTeX document. Retains the PDF selected by `pdf-file` under `artifact-name` for 14 days; a missing PDF fails the upload. `pdf-file` is interpreted from the workflow workspace, so callers using a subdirectory must select its actual produced path.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `root-file` | string | Optional; `main.tex` | Document entrypoint in the selected source directory. |
| `working-directory` | string | Optional; `.` | Source working directory used by the compiler. |
| `pdf-file` | string | Optional; `build/main.pdf` | Produced PDF path selected for checks and retention. |
| `artifact-name` | string | Optional; `latex-pdf` | Name of the retained workflow artifact. |

#### local-agent-maintenance

[Local agent maintenance](../.github/workflows/local-agent-maintenance.yml) runs a local CPU model only when a check fails or the operator supplies a task. The read-only job validates the patch. A separate owner dispatch can publish a new branch. See [public candidate publication](local-agentic-maintenance-standard.md#publish-a-public-candidate).

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `standards_ref` | string | Optional; empty string | Full 40-character commit SHA of `edithatogo/repository-standards` matching this workflow pin |
| `task_type` | string | Optional; `auto` | Task class (`auto`, `docs`, `triage`, `changelog`, `lint`, `fix`, `ci-repair`, `merge-conflict`, `maintenance`) |
| `task_prompt` | string | Optional; empty string | Optional semantic task instructions passed when deterministic checks require synthesis |
| `precheck_command` | string | Optional; empty string | Optional trusted Bash command run before LLM startup (skips agent when exit 0 and no `task_prompt`) |
| `validate_command` | string | Optional; empty string | Optional trusted Bash command re-run after agent edits (defaults to `precheck_command` or auto-detected checks) |
| `inactivity_days` | number | Optional; `90` | Skip scheduled runs when repository has not been pushed within this many days |
| `runner_os` | string | Optional; `ubuntu-latest` | Free public GitHub Actions CPU runner label (`ubuntu-latest`, `ubuntu-24.04`, `ubuntu-24.04-arm`) |
| `agent_config_path` | string | Optional; empty string | Optional consumer override path to `mini-swe-agent` YAML config (defaults to central `config/mini_swe_agent.yaml`) |
| `dry_run` | boolean | `true` | Retain the validated patch without publishing a branch |
| `allow_write_branch` | boolean | `false` on a reusable call, `true` on manual dispatch | Permit an owner dispatch from the default branch to publish when `dry_run` is off |
| `allow_write_pr` | boolean | `false` | Explicit owner dispatch for the separately configured PR-writer App. Requires branch mode and preview off. |
| `enabled` | boolean | `false` | Opt in to read-only PR and schedule events |
| `verify_pr_writer_app` | boolean | `false` on manual dispatch | Check App configuration without starting the agent or publishing |

`standards_ref` is a reusable-call input; manual `workflow_dispatch` does not
declare it. Configuration-only verification uses default main with
`verify_pr_writer_app=true`, `dry_run=true`, `allow_write_branch=false`,
`allow_write_pr=false`, `task_type=auto` and an empty `task_prompt`, after the
existing dedicated App configuration has been corrected.

#### Agent workflow fleet

The 39 reusable `agent-*.yml` model workflows are held for qualification.
They are separate from the [scheduled maintenance preview](local-agentic-maintenance-standard.md).
`scripts/compile_aw.py` generates the workflows and their
`config/mini-swe-agent/*.yaml` files from
`OneRose328/awesome-agentic-workflows@00f7e9d076c6b157fc0ffba75f95696094f32a2d`.
Each `workflow_call` accepts `dry_run` (boolean, default `true`) and either
`pr_number` for PR workflows or `issue_number` for issue workflows.
Normal runs require owner-directed `workflow_dispatch` with `dry_run=true`;
reusable calls must inherit that permitted caller event. Automatic events and
router publication requests are held before checkout or model startup.

Auto Triage's bounded comment/label qualification additionally admits an owner
dispatch on central repository 1318044577's received default branch with
explicit `dry_run=false` and a positive integer `issue_number`. The generated
preparation guard validates the target before inference. This exception does
not enable general issue-opened automation or commission another publisher.

Setup Validator alone also declares `publisher_canary` (string, default empty).
Values `v1` and `v2` select the fixed LIB02 publisher trial; nonempty values are
admitted only for owner `workflow_dispatch` runs from central received `main`.
`dry_run` still prevents remote writes, and `sign_commits` requests independently
verified action signing. The canary skips the model and uses only the repository
token, preserving the distinct automatic-CI and wider migration gates described
in the [fleet standard](agent-workflows-standard.md#lib02-ordinary-publisher-canary).

- **Engine:** Reuses `./.github/actions/setup-local-llm` (`Qwen3.5-9B/4B` MTP),
  hash-locked `tooling/local-agent/requirements.txt`, and
  `scripts/local_agent_maintenance.py run` with zero cloud LLMs and source-bound
  pinned tooling.
- **Execution and publication:** Inner-loop `mode: yolo` and `confirm_exit: false`
  are separate from the manual admission gate and `dry_run: true` default.
  All GitHub mutations remain decoupled in
  deterministic post-steps (`gh pr comment`, repo-label-filtered
  `gh pr/issue edit --add-label`, `gh issue create`, and `check-diff`-gated
  candidate PR creation including the deterministic-first
  `agent-merge-conflict-helper.yml` conflict resolver).
- **Triggers:** `workflow_dispatch` and reusable `workflow_call` on all 39
  workflows. The former label, ready-for-review, issue-opened, schedule and
  release triggers remain disabled pending their own acceptance gates.
- **Pairing and pre-gates:** The [pairing registry](../config/workflow-pairing-registry.json)
  retains deterministic-to-agent mappings. The router's dispatch acknowledgement
  is distinct from admission and execution; every admitted model also retains
  `steps.prepare.outputs.needs_agent != 'false'` and existing context preparation.
- **PR creation and signing:** The existing implementations and separate
  conflict publisher are preserved. Eight ordinary PR publishers remain held
  for dedicated App configuration, unattended checks, admitted-head concurrency
  and independent repair/signing acceptance. Trigger labels confer no authority.
  Full guide: [`agent-workflows-standard.md`](agent-workflows-standard.md).
- **Governance separation:** Distinct from F03's scheduled preview cadence and
  strictly separate from the model-free
  `deterministic_maintenance_gap_remediation_20261228` track. See the
  [consolidation track](../conductor/tracks/mini_swe_agent_consolidation_20261231/index.md).

#### node-ci

[Node CI](../.github/workflows/node-ci.yml). Uses the selected Node runtime and frozen npm installation, then runs the trusted test command. The coverage report is retained as `coverage-artifact-name` plus run ID/attempt for one day and uploaded by artifact ID in a separate OIDC Codecov job. Test code does not run in that upload job.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `node-version` | string | Optional; `24` | Node runtime selected by setup-node. |
| `test-command` | string | Optional; `npm test` | Trusted caller-maintained Bash code; never interpolate untrusted event data |
| `coverage-file` | string | Optional; `coverage/lcov.info` | Single coverage report produced by the test command |
| `coverage-artifact-name` | string | Optional; `node-coverage` | Unique name if this reusable workflow is called more than once per run |

#### python-ci

[Python CI](../.github/workflows/python-ci.yml). Runs the trusted install/test commands with the selected Python runtime. The coverage report is retained as `coverage-artifact-name` plus run ID/attempt for one day and uploaded by artifact ID in a separate OIDC Codecov job. Failed tests or missing/invalid coverage fail their jobs.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `python-version` | string | Optional; `3.15.2` | Python runtime selected by setup-python. |
| `install-command` | string | Optional; `python -m pip install -e ".[test]"` | Trusted caller-maintained Bash code; never interpolate untrusted event data |
| `test-command` | string | Optional; `python -m pytest --cov --cov-report=xml` | Trusted caller-maintained Bash code; never interpolate untrusted event data |
| `coverage-file` | string | Optional; `coverage.xml` | Single coverage report produced by the test command |
| `coverage-artifact-name` | string | Optional; `python-coverage` | Unique name if this reusable workflow is called more than once per run |

#### python-quality

[Python quality](../.github/workflows/python-quality.yml). Runs source-quality checks and the explicitly selected type checker. The separate dependency-audit job queries public package identifiers only when the caller enables it. A supplied generated-file command must write only inside `OUTPUT_DIR`; it runs twice from the checkout, writing into two separate output directories that are compared for reproducibility. No comparison with tracked generated files or artifact upload is declared.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `python-version` | string | Optional; `3.15.2` | Python runtime selected by setup-python. |
| `type-checker` | string | Optional; `none` | none, ty (recommended, SHA-256 verified binary), mypy or pyright (hash-locked install) |
| `audit-public-dependencies` | boolean | Required | Explicit permission to query public package identifiers in the audited lock |
| `generated-command` | string | Optional; empty string | Trusted Bash command writing only to the supplied OUTPUT_DIR; empty when not applicable |

#### reusable-ty-check

[Reusable ty type check](../.github/workflows/reusable-ty-check.yml). Runs SHA-256 verified Astral `ty` `1.5.0` across non-fork Python repositories with read-only permissions.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `python-version` | string | Optional; `3.15.2` | Python runtime selected by setup-python. |
| `paths` | string | Optional; `.` | Whitespace-separated paths passed to `ty check`. |
| `baseline` | string | Optional; empty string | Optional path to a `ty` JSON diagnostic baseline file. |
| `extra-args` | string | Optional; empty string | Optional extra arguments passed to `ty check`. |

#### reusable-python-astral-ci

[Reusable Astral Python CI](../.github/workflows/reusable-python-astral-ci.yml). Preferred estate Python CI using SHA-pinned `astral-sh/setup-uv`, `astral-sh/ruff-action`, `uv run ty check`, and `uv run pytest`. See [Astral Python Stack Standard](astral-python-stack.md).

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `python-version` | string | Optional; `3.15` | Python version provisioned by `astral-sh/setup-uv`. |
| `uv-version` | string | Optional; empty string | Optional explicit `uv` version override. |
| `sync-args` | string | Optional; `--frozen --all-groups` | Arguments passed to `uv sync`. |
| `run-pytest` | boolean | Optional; `true` | Run `uv run pytest` when tests exist. |
| `pytest-args` | string | Optional; `-q` | Arguments passed to `pytest`. |
| `ty-args` | string | Optional; empty string | Extra arguments passed to `ty check`. |
| `ruff-args` | string | Optional; `check` | Arguments passed to `astral-sh/ruff-action`. |

#### reusable-python-matrix

[Reusable Cross-OS/Arch Python Matrix](../.github/workflows/reusable-python-matrix.yml). Tests the supported Python window (`3.15` + `3.14`) across `ubuntu-24.04`, `ubuntu-24.04-arm`, `macos-15`, `windows-2025`, `windows-11-arm`, and opt-in QEMU-emulated `linux/riscv64`.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `python-versions` | string | Optional; `'["3.15", "3.14"]'` | JSON array of Python versions (max 2). |
| `enable-arm` | boolean | Optional; `true` | Include native `arm64` Linux and Windows runners. |
| `enable-riscv` | boolean | Optional; `false` | Enable opt-in QEMU `linux/riscv64` verification job. |
| `sync-args` | string | Optional; `--frozen --all-groups` | Arguments passed to `uv sync`. |
| `test-args` | string | Optional; `-q` | Arguments passed to `uv run pytest`. |

#### reusable-ai-sec-apple

[Offline AI security (Apple Container)](../.github/workflows/reusable-ai-sec-apple.yml). Verifies the pre-provisioned offline scanner result on its dedicated, per-run self-hosted runner. The result must match repository, source, event, run/attempt, policy, image and enforcement mode. This route is restricted to the listed qualified consumers (`CallTrack`, `fyi-archive`, `paignia`); other repositories fail. No artifact upload is declared.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `enforce_ai` | boolean | Optional; `false` | Select the profile’s blocking AI decision mode; false retains its configured advisory mode. |

#### reusable-ai-sec-dapane

[Dapane hosted offline AI security](../.github/workflows/reusable-ai-sec-dapane.yml). Uses the restricted Dapane/rcagent hosted qualification route and its pinned image/consumer policies. Image review, scanner operation and source identity must pass. Retains bounded JSON/text/SBOM/vulnerability evidence as the selected consumer prefix plus `-hosted-offline-security-` and run ID/attempt for 14 days. Enabling a Boolean does not enroll another consumer or approve an image.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `enforce_ai` | boolean | Optional; `false` | Select the profile’s blocking AI decision mode; false retains its configured advisory mode. |
| `github_hosted` | boolean | Optional; `false` | Select the explicitly qualified GitHub-hosted route instead of the dedicated receiver. |
| `verify_scanner_model` | boolean | Optional; `false` | Require the profile’s scanner model-load/operation verification. |

#### reusable-ai-sec-pipeline

[Offline AI security (four layers)](../.github/workflows/reusable-ai-sec-pipeline.yml). Runs the offline four-layer profile on the configured runner. `qualify_archive` selects the explicitly restricted Archive qualification route for `edithatogo/aegisworkbench`; it does not authorize arbitrary hosted consumers. That route retains `archive-offline-qualification-` plus run ID/attempt for 14 days. The [profile contract](../security/offline-ai/README.md) defines model enforcement and receiver prerequisites.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `enforce_ai` | boolean | Optional; `false` | Select the profile’s blocking AI decision mode; false retains its configured advisory mode. |
| `qualify_archive` | boolean | Optional; `false` | Select the restricted Archive hosted build and qualification route. |

#### reusable-conductor-cycle

[Reusable Conductor cycle](../.github/workflows/reusable-conductor-cycle.yml). Runs the existing cycle on the configured persistent isolated receiver. The `cycle` job conclusion and private durable state are the outputs; no public artifact upload. `standards-ref` must equal the reviewed workflow pin, and `run` still requires the receiver configuration and authority in the [cycle contract](conductor-cycle.md).

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `standards-ref` | string | Required | Reviewed 40-character standards commit, matching the caller's workflow pin |
| `config-path` | string | Optional; `conductor/cycle.json` | Configuration path inside the persistent isolated consumer checkout |
| `mode` | string | Optional; `plan` | plan, run or status; run invokes the configured agent |

#### reusable-merge-conflict-reconcile

[Reusable merge conflict reconciliation](../.github/workflows/reusable-merge-conflict-reconcile.yml). Runs the existing bounded reconciliation controller at the exact reviewed revision. Retains `conflict-reconciliation-` plus run ID/attempt for 14 days. Candidate generation does not bypass eligibility, native verification, the receiving gate or separately configured write authority. See the [controller contract](merge-conflict-automation.md).

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `standards_revision` | string | Required | Full reviewed repository-standards revision; match the caller's uses pin |

#### reusable-opengrep-sast

[Reusable OpenGrep SAST](../.github/workflows/reusable-opengrep-sast.yml). Verifies the engine and positive/negative controls, then scans the selected tracked Python source. Unreviewed blocking findings, analysis errors, missing coverage or stale exact dispositions fail. The pinned Qodana supplement reports findings advisory while enforcing successful execution. Raw findings remain local to the job; no artifact or SARIF upload is declared.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `source_path` | string | Optional; `.` | Repository-relative Python source directory |
| `reviewed_findings` | string | Optional; empty string | Tracked JSON exact-source/finding dispositions with independent review references |

#### rust-audit

[Rust advisory audit](../.github/workflows/rust-audit.yml). The `advisory-audit` job resolves the declared workspace/lock and runs cargo-audit. `generate-library-lock` permits only the stated ephemeral library lock route; it does not alter a committed lock. Operational failures and the configured audit result remain visible. No artifact upload is declared.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `workspace-directory` | string | Optional; `.` | Repository-relative directory of the Cargo workspace root |
| `rust-version` | string | Optional; `stable` | Qualified caller toolchain, preferably an exact version |
| `generate-library-lock` | boolean | Optional; `false` | Explicitly allow an ephemeral lock for a library without a committed lock |

#### rust-ci

[Rust CI](../.github/workflows/rust-ci.yml). Takes no inputs. Runs rustfmt, Clippy with warnings denied, and cargo-llvm-cov workspace/all-features tests on the selected stable toolchain. Produces `lcov.info` and uploads it to Codecov using OIDC; no retained GitHub artifact is declared.

#### rust-dependency-policy

[Reusable Rust dependency policy](../.github/workflows/rust-dependency-policy.yml). The `dependency-policy` job resolves the selected Cargo manifest and applies the repository dependency policy. Its job conclusion reports acceptance/failure; no artifact upload is declared.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `manifest-path` | string | Optional; `./Cargo.toml` | Path to the Cargo.toml for this workspace |
| `rust-version` | string | Optional; `stable` | Cargo toolchain for dependency graph resolution |

#### supply-chain-evidence

[Supply-chain evidence](../.github/workflows/supply-chain-evidence.yml). The
default `python_wheel` selection retains SEC-21's versioned caller migration:
the caller must pass the single
already-built wheel's immutable same-run artifact ID, upload archive digest,
and independently computed wheel digest. The build must upload exactly one
file under the artifact name
`f05-build-<run-id>-<run-attempt>-<wheel-basename>`. Source directories,
cross-run artifacts, expired archives and unknown artifact formats fail closed.
Rerun the build and evidence jobs together; a previous attempt is not the
current build. No release or attestation is minted by this revision.

For that default wheel selection, the read-only receiving job checks archive and payload identity, extracts
only the three expected wheel metadata members without installation, inventories
once using digest-pinned Syft 1.58.0 and derives SPDX and CycloneDX from that
canonical inventory. It verifies package identity parity and rehashes the
original wheel and metadata. This is a metadata-only profile, not a complete
runtime/dependency inventory. It retains one seven-day evidence artifact
(`supply-chain-evidence-<run-id>-<attempt>-<artifact-id>`) containing
the receipt and tool identity; raw reports require explicit opt-in.
The optional F05 contract check remains separate and held, and its declared
single wheel digest, name and size must agree with the transported artifact.

The explicit `native_binary_archive` selection is a separate held transport
prerequisite. It uses the same read-only numeric-ID/provider-ZIP verifier for a
single flat tar.gz/ZIP payload and additionally requires an independent original
payload byte count. Its name is
`f05-build-<run-id>-<run-attempt>-<native-archive-basename>`. It copies verified
opaque bytes without opening or executing the inner archive, skips wheel
inventory, rejects contract/inventory-retention inputs, and retains only a held
transport receipt in the evidence artifact. See the
[native qualification boundary](native-binary-release-profile.md#explicit-native-transport-prerequisite)
for the received #799/#800 transport evidence, the additive offline
transport/profile composition and the remaining native release requirements.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `artifact-path` | string | Required | Single portable payload basename; wheel by default, tar.gz/ZIP only with the native selection |
| `artifact-kind` | string | Optional; `python_wheel` | Closed choice: `python_wheel` inventory or held `native_binary_archive` transport |
| `artifact-size` | string | Optional; empty | Independent positive original payload byte count, required only for native transport; maximum 64 MiB |
| `artifact-id` | string | Required | Immutable numeric upload-artifact ID |
| `artifact-archive-sha256` | string | Required | Upload artifact archive digest |
| `artifact-sha256` | string | Required | Independent original payload SHA-256 |
| `retain-inventory` | boolean | Optional; false | Approve raw wheel SBOM retention in the caller repository; must remain false for native transport |
| `contract-path` | string | Optional; empty | Repository-relative assembled F05 v1 wheel contract; native transport requires empty contract inputs |
| `contract-sha256` | string | Optional; empty | Expected contract digest, required with contract-path |
| `trusted-builder-id` | string | Optional | Expected HTTPS builder identity for offline contract verification; legacy default retained |
| `not-before` | string | Optional; empty | Contract freshness floor (default 24 hours) |
| `standards-ref` | string | Optional; empty | Expected central workflow commit, checked even without a contract |

Callers require `contents: read` and `actions: read` only. Existing pinned
legacy callers are unchanged and must not update the pin until their actual
build profile is qualified. This workflow does not authorize a release,
verify hosted signatures, or replace the separate F05 publication gate.

#### typst-ci

[Typst CI](../.github/workflows/typst-ci.yml). Checks formatting, compiles the selected Typst document and checks the PDF. If supplied, `profile` becomes the document input named `profile`. Retains `output-file` under `artifact-name` for 14 days; missing output fails the upload.

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `root-file` | string | Optional; `main.typ` | Document entrypoint in the selected source directory. |
| `output-file` | string | Optional; `build/main.pdf` | Destination PDF path in the workspace. |
| `artifact-name` | string | Optional; `typst-pdf` | Name of the retained workflow artifact. |
| `profile` | string | Optional; empty string | Optional value of the Typst document input named profile. |

### Managed consumer SLSA verification template

The [SLSA provenance verification template](../managed-files/templates/slsa-verification.yml)
is materialised at `.github/workflows/slsa-verification.yml` in consumers with
published artifacts, according to the [managed-file manifest](../managed-files/manifest.json).
Its `verify` job requires the selected artifact and signed provenance files to
be present in its checked-out workspace. It verifies the artifact SHA-256,
provenance subject, source URI/commit and builder before invoking the pinned
`slsa-verifier` for cryptographic verification. Optional F05 contract checks
require matching source, builder and artifact identities, acceptable recorded
signing status and the documented separation from publication.

The job conclusion is the result; no `workflow_call.outputs`, caller-supplied
secrets or retained artifact upload are declared. Failed input, digest,
provenance or contract checks fail the job. Paths must remain inside the
checkout without symlink components, and `pull_request_target` is rejected.
The workflow holds only `contents: read`; publication remains a separate
consumer gate under the [F05 contract](release-supply-chain-standard.md).

| Input | Type | Required/default | Meaning |
| --- | --- | --- | --- |
| `artifact` | string | Required | Repository-relative path to the release artifact to verify |
| `artifact-sha256` | string | Required | Independently expected, nonzero 64-character lowercase hexadecimal SHA-256 of the artifact |
| `provenance` | string | Required | Repository-relative path to a signed SLSA provenance envelope or Sigstore bundle |
| `source-uri` | string | Required | Expected source repository URI in the form `https://github.com/OWNER/REPO` |
| `source-sha` | string | Required | Expected immutable, nonzero 40- or 64-character lowercase hexadecimal source commit |
| `builder-id` | string | Optional; `https://github.com/slsa-framework/slsa-github-generator/.github/workflows/generator_generic_slsa3.yml` | Expected HTTPS builder identity |
| `source-tag` | string | Optional; empty string | Immutable release tag additionally bound by `slsa-verifier` when supplied |
| `contract-path` | string | Optional; empty string | Repository-relative F05 v1 contract for identity, recorded trust and publication-separation parity checks |
