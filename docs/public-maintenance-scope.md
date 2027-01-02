# Public maintenance scope

The daily evidence job counts public repositories owned by the account,
including archives and forks. It verifies two listings and GitHub's public
repository count. Only the aggregate is published. A complete public inventory
leaves private coverage unknown. A missing required observation remains unknown
even when inventory is complete.

A separate [PR controller](automatic-pr-branch-updates.md) excludes forks,
archives, disabled repositories and repositories without pull requests.
Stable numeric IDs and matching default branches are prerequisites for managed
adoption. They confer no write authority. Discovery, governance, plan review,
workflow reception and commissioning have separate gates. Keep the existing
zero-human-approval policy and native test requirements.

## Public registry review on 26 December 2026

Two owner listings agreed on 94 public originals. Of these, 90 were active
and four were archived. The registry retains the four historical entries with
unsupported status. The active count includes this producer and the account
defaults. Forks can change independently of this count. No fork was enrolled.

| Repository | Observed purpose | Decision |
| --- | --- | --- |
| [glkvm-8021x](https://github.com/edithatogo/glkvm-8021x) | Shell project with lint and fixture smoke tests | Use the generic software profile. Retain the native tests. Review pinned privacy and conflict callers independently. |
| [maintenance-enforcement-canary](https://github.com/edithatogo/maintenance-enforcement-canary) | Isolated ruleset fixture, including intentionally failing tests | Archived read-only (`unsupported` / `historical`) on 2 January 2027 after consolidating fixtures from `branch-protection-pilot-20261228` and `mergeability-observer-pilot-20261228`; all three remain archived to preserve F02/F03/F06 audit links and `PILOT_ID = 1515123856`. |
| [populate](https://github.com/edithatogo/populate) | Public repository with Python project metadata and CI | Reconcile current visibility and keep coverage ingestion unverified until a receiving run proves it. |
| [Budget_2026_MMH](https://github.com/edithatogo/Budget_2026_MMH) | Document collection with pull requests disabled | Inventory only. Retain rights, provenance and privacy review. Exclude it from PR automation. |

The four archived Hermes repositories remain historical. Any reactivation needs
a fresh owner and status observation. Review future changes against GitHub's
public owner endpoint. Never infer visibility or permission from a registry ID.

For the collection boundary and recovery procedure see the
[estate evidence standard](estate-evidence-standard.md) and
[App setup](estate-audit-app-setup.md).
