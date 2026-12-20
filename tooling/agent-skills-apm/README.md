# Native APM skill update pilot

This isolated project installs two real agent skills from immutable Git commits
using [Agent Package Manager](https://github.com/microsoft/apm). Renovate's native
`apm` manager can propose new commits while APM records the installed file hashes
in [apm.lock.yaml](apm.lock.yaml).

| Skill | Source | Package boundary |
| --- | --- | --- |
| Authentext | [edithatogo/authentext](https://github.com/edithatogo/authentext) | Root skill, including its references and verification scripts |
| Ponytail | [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail/tree/main/skills/ponytail) | The `skills/ponytail` subdirectory, with its licence |

[apm.yml](apm.yml) is the authoritative source list. Each dependency has a full
commit SHA and a trailing `# main` tracking comment. The SHA selects the installed
content; the comment tells Renovate which branch to monitor. Keep both parts.
The explicit `codex` target makes installation independent of local agent
directory detection. APM deploys these skills to its shared `.agents/skills/`
layout inside this pilot.

## Install and verify

Run from the repository root with Python 3.15.1, `uv` and Node.js 24 or later:

```sh
cd tooling/agent-skills-apm
uv venv --python 3.15.1 .venv
.venv/bin/python -I -c 'import sys; sys.exit(sys.version_info[:3] != (3, 15, 1))'
uv pip install --python .venv/bin/python --require-hashes -r requirements.txt
APM_NO_SCRIPTS=1 .venv/bin/apm install --frozen
APM_NO_SCRIPTS=1 .venv/bin/apm audit --ci
AGENT_SKILLS_APM_LIVE=1 .venv/bin/python ../../tests/test_agent_skills_apm.py -v
```

[requirements.in](requirements.in) selects the pilot CLI separately from the
repository's policy tooling. [requirements.txt](requirements.txt) locks its
Python dependencies with hashes. Regenerate it after changing the input:

```sh
uv pip compile --generate-hashes --python-version=3.15 --universal \
  --output-file=requirements.txt requirements.in
```

Keep the `=` form for these arguments in the generated command header. Renovate's
native `pip-compile` manager uses that header to connect `requirements.in` to its
generated lock; space-separated arguments prevent that artifact discovery.

Generated deployment directories, APM's source cache and the virtual environment
are ignored. Commit the manifest and the complete CLI-generated lockfile.

The repository's ordinary test suite checks source/ref agreement and the
deployment ledger without downloading skills. The opt-in test above also runs
the installed Authentext verifier: unchanged text must pass, and a change from
17 to 18 must fail. It requires the installed files and never substitutes a
mock skill for them.

## Receive an update

After Renovate changes a manifest pin, regenerate the lockfile using the pinned
CLI, then repeat the frozen install, audit and live test:

```sh
APM_NO_SCRIPTS=1 .venv/bin/apm install --no-frozen
APM_NO_SCRIPTS=1 .venv/bin/apm install --frozen
APM_NO_SCRIPTS=1 .venv/bin/apm audit --ci
AGENT_SKILLS_APM_LIVE=1 .venv/bin/python ../../tests/test_agent_skills_apm.py -v
```

Review the changed source commits and lockfile before reception. A different
repository or subpath is a source change. Reinstall from the received lockfile
on each consuming checkout. A repository update does not refresh a separately
installed desktop or ChatGPT plugin.

### Renovate requirements

Use the native `apm` manager with digest pinning and the repository's existing
review/check gates. No regex manager or custom lockfile writer is needed.
The bot must have a compatible APM CLI available. This repository selects
**0.42.0** in both `requirements.in` and its scoped Renovate `constraints.apm`;
the tests require these declarations to agree. Regenerate the hashed Python lock
and update that constraint together when qualifying a newer CLI. Native Renovate
45.38.0 validates this tool constraint as an exact version, not a `>=` range.
Dependency extraction was tested with Renovate **45.38.0**. Keep
`APM_NO_SCRIPTS=1` in the execution environment.

The native `renovate-config` tool constraint and the pilot's `pip-compile` CLI
dependency share the `apm-cli` update group. Its minimum group size of two waits
for both proposed updates before opening the grouped PR. The Python lock remains
a native generated artifact. Both updates retain review and automerge holds;
skill source revisions have their own update proposals.

The pilot's source rule explicitly clears inherited `groupName` and `groupSlug`
values. Clearing both keeps a source digest outside a shared catch-all update
group. Native composition tests cover both source packages, ordinary grouped
dependencies and the separate CLI/tool pair, including its effective branch slug.

The repository explicitly enables `pip-compile` discovery for this pilot's
`requirements.txt`; the manager has no default file patterns. It excludes that
generated file from `pip_requirements`, retaining all `config:recommended`
directory exclusions because manager `ignorePaths` replaces the inherited list.
Only the `pip-compile` input declaration joins the CLI group, so duplicate lock
declarations cannot substitute for the tool-constraint update.

Renovate 45.38.0 extracts both pins as `github-digest`, with `main` as the
reference and the full SHA as the digest. Its APM artifact updater uses
`apm install --no-frozen` when the manifest changes. The older 44.166.0 runtime
extracts these branch pins using `github-tags` and runs plain `apm install`;
it is not qualified for this pilot. Check the executing bot's version, rather
than treating configuration validation as proof of update capability.

Dependabot is not an additional update owner for these files. Its native APM
support is documented, but the deployment/lockfile-v4 correction in
[dependabot-core #16792](https://github.com/dependabot/dependabot-core/pull/16792)
was still open on 16 December 2026.

See [Renovate's APM manager](https://docs.renovatebot.com/modules/manager/apm/)
and [APM's update workflow](https://microsoft.github.io/apm/consumer/update-and-refresh/)
for the native manifest and regeneration behavior.

## Observed qualification

The original 16 December 2026 qualification used APM 0.41.0 to install both pinned sources. A second installation
into a directory containing only the tracked pilot files passed `--frozen` and
left the lockfile byte-for-byte unchanged. Native `apm audit --ci` passed all
15 local consistency checks with no deployment drift; organization policy
enforcement was skipped because APM did not locate a policy. The installed
verifier accepted identity and rejected numeric
drift on Node.js 24.24.0. Native Renovate 45.38.0 extracted both dependencies
without a skip reason.

The follow-up qualification installed [APM 0.42.0](https://github.com/microsoft/apm/releases/tag/v0.42.0)
through `pip --require-hashes` on Python 3.15.2. Initial frozen deployment and a
second frozen installation both passed with the existing deployment lock
unchanged; its `apm_version: 0.41.0` correctly retains the original generator.
The native audit passed all 15 local checks and the five live pilot tests passed,
including identity acceptance and numeric-drift rejection. No organization policy
was available, so organization-policy enforcement remains unassessed.

Native Renovate 45.38.0 also passed all four manager tests, including extraction
of the CLI input and its generated lock after native configuration and file
matching, exclusion of the duplicate requirements writer, extraction of the APM
tool constraint, and shared-group matching with unrelated dependencies excluded.
The previous space-separated compile header was rejected by the actual native parser; the
documented command now generates a supported header.

Authentext's current root package deploys **619 files**; Ponytail's selected
subdirectory deploys **2 files**. The native lockfile is **337,714 bytes** and is
retained in full. A slimmer Authentext package needs an upstream distribution
boundary that still includes all referenced assets. This pilot preserves the
existing complete package.

### First live native source update: 20 December 2026

Hosted Renovate **45.41.4** created [PR #625](https://github.com/edithatogo/repository-standards/pull/625)
at original bot commit `af10d87a94f0bdf77149b7c9d160da9ddfc56a4e`. It advanced
Authentext from `1bbd67a17b6127558cfebc9bfba5965f990b17f5` to
`5aab50aa0bf5f6cb7f974e424474ab817b5c6503` and regenerated the complete lock
with the configured **APM 0.42.0**. The bot changed only the manifest and lock;
both tracking comments and the Ponytail source pin were preserved.

The upstream comparison contains three commits changing four workflow files and
`renovate.json`. Authentext's skill instructions, references and verifier are
unchanged. Independent review reconciled all 621 file hashes and 623 deployment
records, including the two package-directory records, and verified the five
changed hashes against the selected upstream files.

On Python **3.15.1** and Node.js **24.24.0**, a clean frozen installation and a
second frozen installation passed. Native `apm audit --ci` passed all 15 local
checks with no drift; no organization policy was available, so its enforcement
remains unassessed. All five live pilot tests passed, including installed
identity acceptance and numeric-drift rejection. SHA-256 comparisons confirmed
that `apm.yml`, `apm.lock.yaml`, `requirements.in` and `requirements.txt` were
unchanged throughout qualification. The deployment lock's observed SHA-256 was
`15c6a36bdd7511a5a5f064af10bbde42dcf1c2cedb7827fcb346b7c7898659b1`.

The [original hosted skill-update job](https://github.com/edithatogo/repository-standards/actions/runs/50593783260/job/156113212200)
also passed. At this original-bot qualification checkpoint, final candidate
checks, protected merge, receiving-main verification and branch cleanup were
pending. Follow PR #625 for the subsequent receiving results.

A concurrent shared-preset change grouped non-major dependencies after the bot
created this proposal. Renovate consequently autoclosed it and deleted its
unmodified branch. The receiving repair preserves the shared PR-volume and
rebasing policy while clearing inherited grouping for skill source updates.
The original bot output and its qualification above remain the source evidence
for reception following the grouping repair.
