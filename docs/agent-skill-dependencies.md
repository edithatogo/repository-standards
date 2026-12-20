# Updating agent skills

Renovate owns dependency discovery. A complete skill update includes the source
revision, installation lock and the files the agent loads. Independent agent
review and the receiving repository's checks determine readiness; no additional
human reviewer is required. The [Conductor track](../conductor/tracks/skill_dependency_updates_20261216/index.md)
records central implementation and actual consumer reception separately.

## Choose an existing installation mechanism

| Installation | Update discovery | Receiving action |
| --- | --- | --- |
| Git submodule | Renovate `git-submodules` | Reconcile its gitlink, lock and adapters; initialize the pinned checkout. |
| Native APM package | Renovate `apm` and `apm.lock.yaml` | Regenerate with the qualified CLI and verify a frozen install. |
| npm/Python package | Its native Renovate manager | Install from the package lock and refresh any generated assets. |
| Copied or adapted skill | Explicit upstream revision | Compare upstream changes, preserve local requirements and record the reviewed bytes. |
| Host/marketplace plugin | The host's update mechanism | Refresh that installation separately; a repository PR cannot update another host's cache. |

The shared [Renovate preset](https://github.com/edithatogo/renovate-config/blob/main/default.json)
keeps discovery enabled while withholding automatic merge for agent skill
submodules, native APM packages and the official Ponytail npm package. Consumers
with an `enabledManagers` allowlist must include the managers they actually use.
Other skill paths need an explicit matching consumer rule. Digest updates can
change instructions substantially, so a digest label is not a behavior assessment.
Skill source rules clear both inherited `groupName` and `groupSlug` values so
these proposals stay separate when the shared preset groups ordinary non-major
updates. The central Conductor release and APM source rules preserve that
boundary; the separate APM CLI/tool declarations retain their paired group.
Private dependencies need the updater's actual source access; absence of access
is an unresolved update, not evidence that the installation is current.

## Conductor releases in this repository

[`renovate.json`](../renovate.json) reads the `release` field in the existing
[`tooling/conductor-lock.json`](../tooling/conductor-lock.json) using a narrowly
scoped GitHub Releases custom manager. The native branch-tip updater for this
one submodule is disabled to keep one owner and the stable-release channel.
The official release prefix is retained; other submodules keep their own policy.

On the proposal branch, run:

```sh
git submodule update --init .repo-tools/conductor
python scripts/conductor_runtime.py prepare-update
python scripts/conductor_runtime.py check --track skill_dependency_updates_20261216
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
```

An explicit `--release conductor-vMAJOR.MINOR.PATCH` can prepare a selected
published stable release. The helper checks the official origin and published
release metadata, fetches the exact tag, inspects the descriptor and command
prompts as data, and updates the local checkout, index gitlink and lock together.
It refuses dirty installations, inconsistent old pointers, other origins,
prereleases and downgrades. It restores its owned paths if applying the candidate
fails. It does not commit, push, run upstream prompts or approve the update.

Review the upstream diff and any changed requirements, stage the lock with the
gitlink, and commit them in the same PR. A release-only Renovate proposal fails
the existing Conductor check until it has been prepared. Hosted checks and
independent review still apply. Do not use an unconditional `git submodule update
--remote` to replace a release selected by the lock.

## Locally adapted skills

PelicanBench is the receiving pilot: its existing installation helper compares
the index, checkout and upstream lock, and binds the reviewed upstream files and
local skill adapters. The refresh command uses the recorded gitlink instead of
a hardcoded old revision. A changed source or adapter requires reconciliation;
editing only `upstream_commit` is insufficient. The consumer keeps its benchmark,
rights and provenance requirements. See the actual consumer commit and checks in
the [implementation plan](../conductor/tracks/skill_dependency_updates_20261216/plan.md).

## Owned skills and Ponytail through APM

The [native APM pilot](../tooling/agent-skills-apm/README.md) installs pinned
Authentext and the upstream Ponytail skill into an isolated Codex target. Its
native lock includes the supporting files and licences. SHA pins retain the
tracking reference in a comment so Renovate can follow the intended branch.
The pilot demonstrates an updateable installation; it does not replace globally
installed plugins or publish a new skill package.

The pilot's manifest, lock, CLI constraints and actual installed files must agree.
Use the documented frozen install and audit on a clean checkout. Update tracked
deployment files together when a consumer commits them; this pilot ignores its
deployed copies and reconstructs them from the lock.

The pilot's CLI and Renovate tool constraint use one `apm-cli` update group with
both declarations required. A scoped file pattern enables native `pip-compile`
discovery of the pilot lock. `pip_requirements` excludes that generated file
while retaining the recommended directory exclusions, leaving one update owner.
The compile manager connects the input and generated lock using the recorded
`uv pip compile` command; preserve the documented `=` argument syntax when
regenerating it. CLI upgrades must pass
hash-verified installation, frozen deployment, native audit and live behavior
checks before reception. The qualified CLI is currently APM 0.42.0. The first
live native source update, [PR #625](https://github.com/edithatogo/repository-standards/pull/625),
was generated by hosted Renovate 45.41.4 on 20 December 2026 and regenerated the
deployment lock with APM 0.42.0. Its original bot commit passed clean and repeated
frozen installation, all 15 local audit checks and all five live pilot tests;
the manifest, deployment lock and hashed CLI requirements remained unchanged.
The earlier 0.41.0-generated lock qualification remains a dated historical result
in the [pilot instructions](../tooling/agent-skills-apm/README.md).

The existing [Conductor CI workflow](../.github/workflows/conductor.yml) verifies
the actual dependency managers using the npm-locked
[Renovate validation runtime](../tooling/renovate-validation/package.json), then
installs the hash-verified APM CLI and checks frozen deployment and installed
behavior. It does not require inference or a new updater credential.

Dependabot also documents native `gitsubmodule` and `apm` ecosystems. It is not
enabled over the same dependencies here. On 16 December 2026, its APM deployment
repair [PR #16792](https://github.com/dependabot/dependabot-core/pull/16792) remained
open; current lockfile/deployment compatibility must be verified before choosing
that updater for an APM consumer.

## Sources

- [Renovate submodule manager](https://docs.renovatebot.com/modules/manager/git-submodules/)
- [Renovate APM manager](https://docs.renovatebot.com/modules/manager/apm/)
- [APM update and installation guidance](https://microsoft.github.io/apm/consumer/update-and-refresh/)
- [Dependabot supported ecosystems](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories)
- [Official Ponytail distribution](https://github.com/DietrichGebert/ponytail)
