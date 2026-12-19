> Historical audit captured before paper PR #39 was repaired and received, and
> before this continuation reconciled the latest owner instructions. Current
> reception and consumer evidence is in [receiving-reconciliation.md](receiving-reconciliation.md).
> Preserve the project-page donor's public fork relationship. The earlier
> detachment proposal below is superseded; no detachment, visibility change,
> archival or deletion is authorized in this chat.

# Public donor drift audit — 15 December 2026

Observed 15 December 2026 (UTC) via unauthenticated public GitHub REST API
readback against frozen catalog SHAs recorded in `templates/catalog.json`
and `publishing/catalog.json`. Read-only audit only: no repository was
modified, detached, made private, or archived. All unexecuted live
retirement gates in [plan.md](plan.md) remain open.

## Public donor comparison table (10 repositories)

| Repository | Catalog entry | Default branch | Archived | Fork | Frozen SHA | Live HEAD SHA | Drift | Open PRs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `edithatogo/template-solo-python` | `template:python` | `main` | `false` | `false` | `cf102c7dc834221ef756d07dd312fd1a221c4d1e` | `fb5a5efaf9436637060f8f378a622710ee47179d` | ahead +1 | 0 |
| `edithatogo/template-solo-rust` | `template:rust` | `main` | `false` | `false` | `8f946c2cf5e2fa9155dbc62a5922a8ef01a6ccff` | `25cee71067a183adb3513ea44ddc7add2419cd1d` | ahead +1 | 0 |
| `edithatogo/template-solo-node` | `template:node` | `main` | `false` | `false` | `a2d9d20debc89199c588cd1de065b771a4a36dc5` | `15aa8c1093f8c825de0c1481ffa73569f49f64d2` | ahead +1 | 0 |
| `edithatogo/template-solo-data` | `template:data` | `main` | `false` | `false` | `5af0942ce49d442c8fce41f2733023b5bfa49f5b` | `768895acfef8c4bb950942dfffd1dfbeb09c8693` | ahead +1 | 0 |
| `edithatogo/template-solo-docs` | `template:docs` | `main` | `false` | `false` | `3dbed4bac5dbc7a2ec33b0421acfaff70573c6d3` | `374611d6ad8bc47f6b9f20cb3171cb4fe5ecdb8c` | ahead +1 | 0 |
| `edithatogo/template-solo-latex` | `template:latex` | `main` | `false` | `false` | `68d4c6b2694c83aaba636f78283a507eb0f0b81f` | `68d4c6b2694c83aaba636f78283a507eb0f0b81f` | identical (0) | 0 |
| `edithatogo/template-solo-typst` | `template:typst` | `main` | `false` | `false` | `fbb834e995262eb015da0f1ace7a9574382dcd1d` | `d428971697a23223b33d6ca93dc1b0114e58a7dd` | ahead +1 | 0 |
| `edithatogo/arxiv-paper-template` | `publishing:arxiv` | `main` | `false` | `false` | `0334455cd2f930d995b62ebe96d0a6d79dc67bd6` | `0334455cd2f930d995b62ebe96d0a6d79dc67bd6` | identical (0) | #39 (renovate[bot]) |
| `edithatogo/arxiv-latex-template` | `publishing:arxiv-latex` | `main` | `false` | `false` | `0f4e8832a31d10c6993831a20edc02b24ddd8943` | `0f4e8832a31d10c6993831a20edc02b24ddd8943` | identical (0) | 0 |
| `edithatogo/Academic-project-page-template` | `publishing:project-pages` | `master` | `false` | `true` | `21882b8089b83cf933808143b8b2e07a0ca911bf` | `21882b8089b83cf933808143b8b2e07a0ca911bf` | identical (0) | 0 |

## Drifted donor commits observed since freeze

Six of the seven `template-solo-*` donors advanced by exactly one `renovate[bot]`
commit updating the pinned `edithatogo/repository-standards` digest in
`.github/workflows/ci.yml` (+1/-1 lines); no starter payload files changed.

| Repository | Live HEAD commit | Committed (UTC) | Author | Changed path | Subject |
| --- | --- | --- | --- | --- | --- |
| `edithatogo/template-solo-python` | `fb5a5efaf9436637060f8f378a622710ee47179d` | `2026-12-13T16:44:55Z` | `renovate[bot]` | `.github/workflows/ci.yml` (+1/-1) | chore(deps): update edithatogo/repository-standards digest to 8bcbff0 (#17) |
| `edithatogo/template-solo-rust` | `25cee71067a183adb3513ea44ddc7add2419cd1d` | `2026-12-13T17:15:03Z` | `renovate[bot]` | `.github/workflows/ci.yml` (+1/-1) | chore(deps): update edithatogo/repository-standards digest to 8bcbff0 (#16) |
| `edithatogo/template-solo-node` | `15aa8c1093f8c825de0c1481ffa73569f49f64d2` | `2026-12-14T00:56:34Z` | `renovate[bot]` | `.github/workflows/ci.yml` (+1/-1) | chore(deps): update edithatogo/repository-standards digest to 6faa4ea (#16) |
| `edithatogo/template-solo-data` | `768895acfef8c4bb950942dfffd1dfbeb09c8693` | `2026-12-13T17:22:54Z` | `renovate[bot]` | `.github/workflows/ci.yml` (+1/-1) | chore(deps): update edithatogo/repository-standards digest to 8bcbff0 (#17) |
| `edithatogo/template-solo-docs` | `374611d6ad8bc47f6b9f20cb3171cb4fe5ecdb8c` | `2026-12-13T16:33:44Z` | `renovate[bot]` | `.github/workflows/ci.yml` (+1/-1) | chore(deps): update edithatogo/repository-standards digest to 8bcbff0 (#11) |
| `edithatogo/template-solo-typst` | `d428971697a23223b33d6ca93dc1b0114e58a7dd` | `2026-12-14T05:42:40Z` | `renovate[bot]` | `.github/workflows/ci.yml` (+1/-1) | chore(deps): update edithatogo/repository-standards digest to 6faa4ea (#14) |

## Open pull requests observed on public donors

- `edithatogo/arxiv-paper-template` PR [#39](https://github.com/edithatogo/arxiv-paper-template/pull/39) (head `5d48b753756a6c37d821aca6a7dc3bfa533913d0`, author `renovate[bot]`, draft=`false`): chore(deps): update dependency pyyaml to v6.0.5 — modifies `requirements-arxiv.txt` (+76/-76).

## Retirement blockers unchanged

- **Two private code donors**: Remain held pending resolution of GitHub's
  account billing restriction and source PR reception (names omitted from
  this public repository per privacy boundaries).
- **`edithatogo/Academic-project-page-template`**: Public fork of
  `eliahuhorwitz/Academic-project-page-template` (`default_branch=master`,
  `fork=true`, `archived=false`). Self-service fork detachment drops PR #5
  and repository metadata; privatization remains blocked on Support-assisted
  history-preserving detachment per [fork-retirement.md](fork-retirement.md).
- **Consumer & receiving-main gates**: Consumer migrations (`pelican-bench`,
  `voiage`, `closer-to-whom`), carried-forward donor issues, and receiving-main
  verification remain open before retiring eligible donors.
