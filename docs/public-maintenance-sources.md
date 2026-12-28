# Public workflow reviews

## 27 December 2026

The [scheduled inventory](https://github.com/edithatogo/repository-standards/actions/runs/52179680747)
reported two changes among nine reference files. The other seven blobs still
matched. The following changes stay local to their source repositories.

- [rare-venomics](https://github.com/edithatogo/rare-venomics/blob/ed76a2ce8d48ab40eb02d20b98e887f3a88356a1/.github/workflows/repository-assurance.yml)
  moved three shared calls to the revision that supports multiple reviewed
  gitlinks. Both Conductor and Ponytail match the recorded gitlinks. The
  publisher inventory action also changed its local pin. Keep these inputs
  specific to the source repository.
- [searchright](https://github.com/edithatogo/searchright/blob/82b0ceb29c2683a04eeaf76c040e9b83ca8ba90f/.github/workflows/coverage.yml)
  changed only the Codecov action pin from 7.0.0 to 7.1.1. The local coverage
  command is unchanged. This review does not enable uploads elsewhere.

The same run reported 14 observations and nine unknowns in its workflow
sample. Eight registry selections were absent from both public listings and
one belonged to a document repository with PRs disabled. The revised
[selection rule](cumulative-maintenance.md#how-improvements-enter-the-profile)
fills the rotation after checking eligibility. The separate configured preview
still holds both targets. No reference update installs a caller.

## 26 December 2026

### Reference workflows

Seven of the nine [reference files](../profiles/maintenance-sources.json)
changed. Each link identifies a public default-branch snapshot. Check the
repository identity, compare the previous and current Git blobs and recheck
the branch after reading. These references supply examples only. Nothing in
this review imports their code, changes a disabled workflow or delegates writes.

| Source | Review decision |
| --- | --- |
| [rare-venomics](https://github.com/edithatogo/rare-venomics/tree/626303cb1085811d42dd88779771602447f9468d/.github/workflows) | The mutation workflow removed an audit step. The assurance workflow revised local reporting and offline work. Keep those choices local. |
| [pelican-bench](https://github.com/edithatogo/pelican-bench/tree/71457d35183ea76e4fc788d646072658e6d9155e/.github/workflows) | Mutation selection now includes native replay inputs and uses setup-python 7.1.0. Maintenance delegates observation to the existing shared controller. Keep the benchmark protocol local. |
| [searchright](https://github.com/edithatogo/searchright/tree/1bbf646ceb463deb2d410df2235b1e1b2b3f0415/.github/workflows) | Coverage and control-plane workflow bytes match the previous review. |
| [rcagent](https://github.com/edithatogo/rcagent/tree/abc4f24da0103150b56ad62f8f8e8ba6b4165c49/.github/workflows) | The instruction checks removed an audit step and synthetic tests use uv 0.13.15. Neither change alters the shared contract. |
| [careops](https://github.com/edithatogo/careops/tree/8c1f7f14307f4ef589dd44856155763813597913/.github/workflows) | The local issue workflow refreshed cache restore to 6.1.0. Model execution remains outside this review. |

### Configured preview

The three local workflows in [unimelb-thesis-template-typst](https://github.com/edithatogo/unimelb-thesis-template-typst/tree/7e8c797644c704e195a4235c91d2473464a11110/.github/workflows)
removed audit-only runner steps. File identifiers changed. Workflow IDs,
paths, job names and the Renovate blob stayed fixed. After rebinding those
three exact blobs in the [observation rules](../profiles/maintenance-rollout.json),
the configured plan matched all eight local jobs on the same push.

| Capability | Push evidence | Expected jobs |
| --- | --- | --- |
| `privacy` | [Run 50749159829, attempt 1](https://github.com/edithatogo/unimelb-thesis-template-typst/actions/runs/50749159829/attempts/1) | 1 |
| `python-test` | [Run 50749159854, attempt 1](https://github.com/edithatogo/unimelb-thesis-template-typst/actions/runs/50749159854/attempts/1) | 1 |
| `typst-build` | [Run 50749160297, attempt 1](https://github.com/edithatogo/unimelb-thesis-template-typst/actions/runs/50749160297/attempts/1) | 6 |

The only remaining Typst hold is `observation_only`.
Scholarly Publishing Agents also retains `branch_protection_unverified` and
`governance_review`. Both previews still propose a declaration and a managed
workflow. Neither result authorizes a write, OIDC or a receiving claim.
Re-run the configured plan when any local workflow or default branch changes.

## Historical consumer pins

Ten revisions in the public audit fall outside the default branch ancestry.
For each pull request, verify ancestry to the reviewed head and compare the
pinned Git tree and each referenced entry point with the merged revision.
For the released component, verify the tag and the release notes. A matching
entry point alone leaves the code behind it unverified.

| Pinned revision | Origin | Comparison |
| --- | --- | --- |
| [`06a7bd00074b`](https://github.com/edithatogo/repository-standards/tree/06a7bd00074b402fe91b2e3ed7a8af806be945e7) | [PR #153](https://github.com/edithatogo/repository-standards/pull/153) | Same complete tree |
| [`28b9a2754163`](https://github.com/edithatogo/repository-standards/tree/28b9a2754163ca0ec7600a7daf17ee88b0d29b45) | [PR #619](https://github.com/edithatogo/repository-standards/pull/619) | Same complete tree |
| [`32ff27061809`](https://github.com/edithatogo/repository-standards/tree/32ff270618098ffa8f8162f58efabfdfe93de799) | [PR #153](https://github.com/edithatogo/repository-standards/pull/153) | Same entry point only |
| [`36362fa872e4`](https://github.com/edithatogo/repository-standards/tree/36362fa872e4ce747266a6e795fcefa3dd343f67) | [PR #126](https://github.com/edithatogo/repository-standards/pull/126) | Offline pipeline differs |
| [`4057d1a05f86`](https://github.com/edithatogo/repository-standards/tree/4057d1a05f862b62abba308c4eced9e0018ac180) | [PR #242](https://github.com/edithatogo/repository-standards/pull/242) | Same complete tree |
| [`5faba2c52077`](https://github.com/edithatogo/repository-standards/tree/5faba2c520775e61d5a7032eda6677ec1c022d21) | [Published tag](release-notes.md#privacy-secretsv20261116-py3151) | Exact release, retain the pinned version |
| [`610f76cb8267`](https://github.com/edithatogo/repository-standards/tree/610f76cb8267b45cadf18310a973233e293960ab) | [PR #153](https://github.com/edithatogo/repository-standards/pull/153) | Same entry point only |
| [`63c3d0b76d97`](https://github.com/edithatogo/repository-standards/tree/63c3d0b76d975d00b5bf42a74ceca500311934dc) | [PR #241](https://github.com/edithatogo/repository-standards/pull/241) | Same complete tree |
| [`b30b07bcdaa6`](https://github.com/edithatogo/repository-standards/tree/b30b07bcdaa6aebad2c6a57a4d0adc3616dabfe4) | [PR #148](https://github.com/edithatogo/repository-standards/pull/148) | Same entry point only |
| [`bc76f1fbe0fa`](https://github.com/edithatogo/repository-standards/tree/bc76f1fbe0fa87a1371eadc06b08f54b48c623f7) | [PR #153](https://github.com/edithatogo/repository-standards/pull/153) | Cargo SBOM matches, Grype differs |

Retain existing pins. Keep the two different entry points on hold. For any
replacement, review the full referenced implementation and permissions,
then require a passing native run on the exact new consumer revision.
This comparison provides provenance only. It cannot qualify an offline
runtime, a release or an unexecuted job.
