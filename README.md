# Repository standards

[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/edithatogo/repository-standards/badge)](https://securityscorecards.dev/viewer/?uri=github.com/edithatogo/repository-standards)

Executable CI/CD, security, dependency-management, coverage, release, research-governance, and solo-maintainer standards for the `edithatogo` repository estate.

[Install and run the tests](#installation-and-development) · [Audit a snapshot](#usage-audit-a-repository-snapshot) · [Contribute](CONTRIBUTING.md)

## Automated maintenance architecture

Maintenance runs through four decoupled layers (zero cloud LLMs, single-job `ubuntu-latest`):

| Layer | Entrypoints | Responsibility |
| --- | --- | --- |
| **1. Tier 1/2 Deterministic** | `.github/CODEOWNERS`, [deterministic-health-suite.yml](.github/workflows/deterministic-health-suite.yml) (`reusable-vulture.yml` + `reusable-osv-scanner.yml`), [opentofu-validate.yml](.github/workflows/opentofu-validate.yml), [changelog-preview.yml](.github/workflows/changelog-preview.yml), [repo-standards-harness.yml](.github/workflows/repo-standards-harness.yml) (`alint`, `repohealth`, `editorconfig-checker`, `security-insights`), [release-provenance.yml](.github/workflows/release-provenance.yml), `pinact-verify.yml` | Fast, zero-model checks and native GitHub features first |
| **2. Bidirectional Pairing Router** | [workflow-pairing-registry.json](config/workflow-pairing-registry.json) (`107` deterministic ↔ `39` agentic), [deterministic-agent-escalation.yml](.github/workflows/deterministic-agent-escalation.yml) | Escalates failed deterministic runs to the paired agent (capped at `<12` active runs) |
| **3. Local `mini-swe-agent` Fleet** | 39 `agent-*.yml` workflows including [agent-ci-failure-fixer.yml](.github/workflows/agent-ci-failure-fixer.yml), compiled by `scripts/compile_aw.py` ([standard](docs/agent-workflows-standard.md)) | Pre-gated (`needs_agent`), pre-hydrated (`deterministic_scan`), `env -u GH_TOKEN` inside loop, live read+write post-steps |
| **4. Merge & Settings Control** | [pr-merge-chain.yml](.github/workflows/pr-merge-chain.yml), [agent-fleet-caller.yml](managed-files/templates/agent-fleet-caller.yml), [infra/github-settings/](infra/github-settings/README.md) | Sequential auto-merge train, pinned downstream rollout, declarative OpenTofu repo/ruleset config |

## Agentic development

The default development model is one maintainer working primarily through coding agents.
Use the [agentic development workflow](docs/agentic-development.md), the
[pinned Conductor installation](tooling/conductor-lock.json) and the
[template consolidation track](conductor/tracks/template_consolidation_20261212/index.md).
Material changes carry executable acceptance evidence and receive through automated
checks and independent agent review, with zero mandatory human approvals.

The [agent skill dependency standard](docs/agent-skill-dependencies.md) covers
Renovate updates, coherent Conductor release locks and the native APM pilot for
owned skills and Ponytail.

The [issue lifecycle](docs/issue-lifecycle.md) adds selected issue assessment,
bounded Conductor implementation/review and native-evidence closure to F03.
Its read-only observer is available through the existing estate workflow;
unattended execution remains subject to the recorded runtime and writer gates.

The [native security alert observer](docs/native-security-alerts.md) collects
complete, bounded Dependabot, code-scanning and secret-scanning observations,
prepares source-bound handoffs and checks native closure without creating a
second writer. The [security and community increment](conductor/tracks/frontier_03_managed_remediation_20261113/security-community-20261216.md)
records its receiving and operational evidence alongside the accessibility
community gate and native CodeQL coverage correction.

The [Conductor execution cycle](docs/conductor-cycle.md) adds opt-in phase/track
implementation, fresh read-only review and bounded repair on one candidate branch.
It reuses existing work-package ownership and retains receiving-main acceptance
as a separate gate. The [consumer example](examples/conductor-cycle/config.json)
is disabled until its actual repository, runner and model runtime are configured.

The [local agentic maintenance standard](docs/local-agentic-maintenance-standard.md)
adds an opt-in, zero-cloud CPU runner workflow pairing
[`setup-local-llm`](.github/actions/setup-local-llm/action.yml) (`llama.cpp`
`b11960` with `draft-mtp`) and
[`local-agent-maintenance.yml`](.github/workflows/local-agent-maintenance.yml)
using [`config/mini_swe_agent.yaml`](config/mini_swe_agent.yaml). Code-repair
triggers default to `unsloth/Qwen3.5-9B-MTP-GGUF` (6 steps) and lightweight
triggers route automatically to `unsloth/Qwen3.5-4B-MTP-GGUF` (12 steps), behind
deterministic pre-checks and post-validation. Owner dispatches can publish a
[validated candidate branch](docs/local-agentic-maintenance-standard.md#publish-a-public-candidate)
without triggering a pull request or requesting a paid review.

The separate 39-workflow generated model fleet is held for qualification.
Normal calls require an owner-directed manual preview; automatic events and
ordinary PR publication remain gated. The
[fleet activation contract](docs/agent-workflows-standard.md#current-activation-boundary)
describes the existing setup canary and bounded manual comment/label exception.

## Operating model

- [`registry/repositories.json`](registry/repositories.json) declares each active, non-fork, non-archived repository's archetype, risk profile, lifecycle status, exceptions, and sole-developer contract.
- [`profiles/archetype-profiles.json`](profiles/archetype-profiles.json) defines inherited controls for software, data, documentation, typesetting, research and infrastructure profiles.
- [`managed-files/manifest.json`](managed-files/manifest.json) separates centrally managed material from repository-owned context.
- The [scheduled collector](docs/estate-evidence-standard.md) publishes aggregate evidence. The [registry scanner](scripts/audit_estate_conformance.py) is a separate, on-demand assessment.
- [`schemas/verification-receipt.schema.json`](schemas/verification-receipt.schema.json) defines evidence from a one-command validation harness.

The posture is deliberately compatible with one maintainer: zero mandatory human approvals, no CODEOWNERS dependency, automated low-risk dependency updates only after stable checks, and protection against deletion and non-fast-forward changes where supported.

## Safe rollout

The scanner reports drift before managed-file synchronisation or ruleset activation. Lifecycle, licence, publication and canonicalisation decisions stay `review_required` until evidence supports them. See [`docs/continuous-conformance-standard.md`](docs/continuous-conformance-standard.md).

## Dataset discovery

The [dataset catalogue](docs/dataset-catalogue.md) reconciles public Hub
identities and GitHub file candidates. An optional local Unity Catalog pilot
verifies pinned analytical tables and lets DuckDB query them by logical name.

## Research experiment evidence

The [research experiment evidence standard](docs/research-experiment-evidence-standard.md) binds versioned inputs, pipeline, attempts, outputs and editable BPMN/Mermaid/ER sources. F04 owns central qualification; consumers adopt by reviewed revision-pinned PRs, not blanket rollout.

## Modular reasoning

The [Rust-first reasoning standard](docs/neurosymbolic-standard.md) defines
shared evidence boundaries, backend selection and consumer qualification.
[evidence-gate](crates/evidence-gate) reuses rcagent's existing DM02 disposition
semantics. Archived repositories are excluded from rollout.

## Scientific/native ecosystem

The [scientific/native profile](docs/scientific-native.md) coordinates ownership,
frontier dependency qualification and resource evidence without replacing local
numerical gates. Delivery is tracked in [Conductor](conductor/index.md).

## Merge conflict preparation

The [merge conflict workflow](docs/merge-conflict-workflow.md) provides native
Git previews and bounded structural JSON proposals from one central tooling
installation. Its [batch command](docs/merge-conflict-workflow.md#central-batch-preparation)
processes up to four explicit isolated repositories per run, preserves separate
private receipts and reports partial results as incomplete. Consumer clones do
not need copies of the tooling. Candidate preparation does not activate a remote
writer, enroll repositories or admit a model for inference.

## Automatic PR branch updates

The [PR updater](.github/workflows/auto-update-prs.yml) defaults to dry-run.
Without a PAT or commissioning mode, scheduled runs inspect only this repository.
See the [runbook](docs/automatic-pr-branch-updates.md) for scope, permissions,
single-PR checks, write safeguards and rollback to dry-run.

## Optional FAIR research software assessment

The [FAIR research software standard](docs/fair-research-software-standard.md) defines an **opt-in advisory** profile for active public scientific libraries and reusable research methods. The [policy](profiles/fair-research-software.json) and optional `fair_software.enabled` registry field preserve disabled-by-default semantics; an automated howfairis assessment is not a certification, release gate or substitute for separate ARDC and reproducibility evidence.

## Privacy and secret scanning

The [privacy and secrets standard](docs/privacy-secrets-standard.md) defines a
shared pinned Gitleaks/Presidio action, isolated scanner dependencies and
value-free findings. It supplements existing repository controls and distinguishes
configured workflows, executed scans and unsupported content. The
[local commands](privacy/local-hooks.md) support checks before commit or push;
hooks require installation in each working clone.

The [rollout track](conductor/tracks/privacy_secrets_rollout_20261110/index.md)
records implementation and aggregate deployment evidence. Its inventory includes
active forks as well as owned projects; archived repositories remain separately
accounted for. Private repository details are not published here.

## Grype dependency and release scanning

The [Grype rollout](docs/grype-rollout.md) supplies checksum-pinned vulnerability
scanning for resolved SBOMs and immutable image candidates, with advisory PR
findings, critical release gates and retained tool/database evidence. Consumer
publication and existing qualification gates remain separate.

## Community and repository bootstrap

The [community/bootstrap standard](docs/community-bootstrap-standard.md) defines
versioned applicability, inherited account defaults, local overrides and starter
requirements. Its [policy](profiles/community-bootstrap.json),
[applicability schema](schemas/community-bootstrap-declaration.schema.json) and
[offline auditor](scripts/audit_community_bootstrap.py) are maintained here.
Shared forms and community policies live in
[edithatogo/.github](https://github.com/edithatogo/.github); language-specific
setup and working directories live in the [seven consolidated starters](templates/README.md).

This increment has a [separate delivery track](conductor/tracks/community_bootstrap_20261115/index.md).
A valid file or successful snapshot audit does not establish a hosted run,
active provider, enabled setting or estate-wide rollout.

The [Community Standards file gate](docs/community-bootstrap-standard.md#continuous-community-file-gate)
provides a small consumer CI check using the same auditor. It checks effective
community file bodies and templates, plus a nonempty local licence file, through
the [shared action](.github/actions/community-standards/action.yml). The full
18-control bootstrap policy remains unchanged.

## Installation and development

The [interface and build index](docs/delivered-interfaces-and-builds.md) connects
the source commands, reusable workflows and exchange schemas to their
contracts, and identifies optional image and unqualified adapter boundaries.

Use the repository's qualified **Python 3.15.1** runtime. The commands below use
a POSIX shell; on Windows use the corresponding `.venv/Scripts/python.exe`
interpreter and set `PYYAML_FORCE_LIBYAML` in the shell environment.

```sh
python3.15 -c 'import sys; assert sys.version_info[:3] == (3, 15, 1), sys.version'
python3.15 -m venv --copies .venv
.venv/bin/python -m pip install --disable-pip-version-check --only-binary=:all: --require-hashes \
  -r tooling/estate-evidence-requirements.txt \
  -r tooling/community-bootstrap-build-requirements.txt
PYYAML_FORCE_LIBYAML=0 .venv/bin/python -m pip install --disable-pip-version-check \
  --no-build-isolation --no-deps --no-binary=pyyaml --require-hashes \
  -r tooling/community-bootstrap-requirements.txt
.venv/bin/python -m pip install --disable-pip-version-check --no-index --no-deps --no-build-isolation \
  'models-lang-decisions @ git+https://github.com/edithatogo/models_lang.git@195c374eb6cdc585dcfae538a4bd41f3bc308fe8'
```

The parser is built from a hash-verified source distribution with its native
extension disabled; its build tools are pinned separately. It changes policy
tooling only. Consumer language/runtime pins remain repository-owned.
The last command installs the reviewed first-party, standard-library-only native
decision contract from its immutable source revision. It adds no model runtime
or model assets; the existing wheel/source dependency pins remain unchanged.

The central suite needs Git, Bash 5, GNU coreutils (`realpath -e`) and
`dpkg`. On macOS, put the Homebrew tools ahead of the system tools and use
a physical temporary directory: path-safety checks reject symlinked parents
such as `/tmp` on macOS.

```sh
brew install bash coreutils dpkg
export PATH="$(brew --prefix bash)/bin:$(brew --prefix coreutils)/libexec/gnubin:$(brew --prefix dpkg)/bin:$PATH"
export TMPDIR="$(cd "${TMPDIR:-/tmp}" && pwd -P)"
```

Run the one-command policy test suite from the repository root:

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
```

The suite reports optional Presidio/Gitleaks capability skips when those isolated
tools are not installed. Such skips are not executed scanner evidence. See
[CONTRIBUTING.md](CONTRIBUTING.md) for focused schema, privacy and hosted
checks applicable to a change.

## Usage: audit a repository snapshot

Supply a checkout of the consumer, an independently captured public account
defaults checkout, and JSON metadata describing observed GitHub settings:

```sh
.venv/bin/python scripts/audit_community_bootstrap.py \
  --repository-dir /path/to/consumer \
  --defaults-dir /path/to/account-defaults \
  --metadata /path/to/observed-settings.json \
  --policy profiles/community-bootstrap.json \
  --output /path/outside-checkouts/community-report.json
```

The [standard](docs/community-bootstrap-standard.md#snapshot-audit-and-evidence)
documents the metadata and result states. The auditor reads local snapshots,
does not fetch repositories or change GitHub settings, and keeps unavailable
evidence explicit. Keep reports concerning private repositories private.

## Security, support and rights

Report vulnerabilities through the affected repository's private route described
in [SECURITY.md](SECURITY.md). For help and contribution questions, see
[SUPPORT.md](SUPPORT.md), [CONTRIBUTING.md](CONTRIBUTING.md) and the
[Code of Conduct](CODE_OF_CONDUCT.md).

Central standards tooling uses the existing [Apache-2.0 licence](LICENSE).
Imported starters retain their [scoped MIT licences](templates/README.md#licences);
publication imports retain the rights notices in each `publishing/` directory.
Use [CITATION.cff](CITATION.cff) for citation metadata. These statements do not
assign a licence or supported-version promise to other repositories.
