# Catalogue qualification and reception, 26–31 December 2026

## Local verification

CPython 3.15.1, DuckDB 2.0.1 and the digest-pinned Unity Catalog 0.8.0
container were used. The public Hub registry at
`2747e50cdb910bd8d4b22e0eaba1426cfd51e0e5` matched 77 of 108 current
public listings. All 31 unmatched IDs remained visible as gaps. The proposed
registry additions passed schema, access and canonical checks offline.
At that point registry acceptance was still outstanding.

Of 113 public GitHub repositories, 90 active original trees were scanned,
19 forks and four archives were excluded. Twenty-seven trees yielded 752
table candidates, 38 manifests and 19 descriptors. These are file counts.

The cold-cache refresh fetched all 96 pinned files for 27 configurations.
All 31 registered tables, including four discovery and lineage projections,
passed direct and catalogue-resolved comparisons. The service denied anonymous
access. A second pass created zero objects. On the cold-cache run the replay
read all 31 tables in 210 ms directly and 1,093 ms through UC with local digest
checks in both paths. The inventory query found 172 source records covering
93 distinct authorities. These measurements describe one local run.

Keep the portable files for direct consumption. Use UC for cross-project
discovery and controlled registration. A persistent shared deployment, user
grants and rollout to private collections require their own receiving evidence.

## Source verification and external gates

The [Atlas reader](https://github.com/edithatogo/global-medicines-atlas/pull/1530)
was received on main at `1606cd548383870c803228aadee008b1b71f9d00`.
The anonymous check covered all 108 public listings. The Hub rejected the
separate metadata pull request for lack of write access. Its 31 additions
were pending at that point.

The [catalogue source](https://github.com/edithatogo/repository-standards/pull/668)
at `8b61fde4c1480fb054bc99b46599f5a890fae9cb` passed 13 pilot tests and
the local policy suite (3,915 tests in 392 seconds, 105 optional-tool or
fixture skips). Independent comparison against Hub file metadata matched
88 LFS digests and eight Git blob IDs. A fresh instance survived restart
and resolved the same 31 tables. That scan observed 112 public repositories,
including 18 forks, with the same 90 original active trees and 809 candidates.

On that first revision the [catalogue contracts](https://github.com/edithatogo/repository-standards/actions/runs/51918922092)
and [policy gate](https://github.com/edithatogo/repository-standards/actions/runs/51918922067)
passed. The [starter checks](https://github.com/edithatogo/repository-standards/actions/runs/51918922082)
reproduced two npm audit failures also present on main. The
[starter repair](https://github.com/edithatogo/repository-standards/pull/670)
was received separately. The original failures remain in the history.

## Main branch and first hosted refresh

The catalogue landed at `0008eb5ba34ce7da9fb7aa7516228151b2acfd75`.
All 17 paths matched the qualified source at receipt and at
`03f68385b2d90602031dd3290a3bf1dd34f4668e`. The 13 pilot tests and
the 17-path preflight passed on the latter revision.

The [push run](https://github.com/edithatogo/repository-standards/actions/runs/51923651483)
passed contracts and refresh on an isolated runner. It observed 108 Hub
listings, 105 public GitHub repositories and 809 candidate files. Counts of
repositories reflect each observation time. The registry still had 31 gaps.
A local refresh on the received code matched those inventory counts and the
registry revision. The 27 analytical tables contained 126,980 rows in total.
The four metadata tables included candidates from 27 public projects.

The runner created 38 objects and compared 31 tables. Repeating the same
registration created zero objects. Anonymous requests were denied on both
passes. The replay measured 135 ms directly and 785 ms through the catalogue.
The workflow uploaded public metadata and a verification receipt with archive
SHA-256 `1eac3715a460e63c92e5c96d0200e45ed7294b4ce84ebbbe5f89d58b412324a5`.
The 14-day retention limit applies. This verifies the main-branch run.
The first scheduled invocation and upstream registry acceptance are separate
observations.

## Registry publisher qualification

The GitHub delivery client uses the hash-locked Hugging Face Hub 2.8.0
client in a separate CPython 3.15.1 environment. A clean pip installation
passed dependency validation. All 17 offline delivery tests passed with
the Hub client installed. Anonymous validation checked 108 public listings
twice and reproduced all three reviewed output hashes. The proposal still
adds 31 discovery records, including one gated listing.

The local test did not mint a GitHub Actions identity. A verified hosted
write check, proposal readback and acceptance on the Hub are distinct
observations. The earlier catalogue refresh provides no publishing grant.

## Trusted Publisher setup and permission check

The owner approved a GitHub Actions publisher for the registry dataset.
The Hub settings readback confirmed the repository, main ref, full workflow
ref and repository content write permission. The temporary owner login
was removed. The [first hosted permission check](https://github.com/edithatogo/repository-standards/actions/runs/51945059752/attempts/1)
validated the three reviewed files against 108 listings. The client returned
`RepositoryNotFoundError` during its account permission check. No proposal
was made by that attempt.

Verify the workload identity with the Hub's upload planning operation.
Require anonymous denial, an authenticated regular file plan and the existing
pinned-parent and output checks before proposing a change. The anonymous
metadata-only planning request returned HTTP 401 locally. The owner
submission and hosted readback are recorded below.

## Registry proposal and readback

The [hosted check](https://github.com/edithatogo/repository-standards/actions/runs/51951046808)
confirmed anonymous denial and a successful upload plan using the dataset's
GitHub Actions identity. The [automatic submission](https://github.com/edithatogo/repository-standards/actions/runs/51949590395)
passed planning but the Hub returned HTTP 403 when asked to create a pull
request. The owner authorised [Hub PR #2](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/discussions/2)
through a temporary Hub login. That login was removed. Creating new proposals
with the workflow identity remains unverified.

Anonymous readback at `860c4897de8b63260ab0913c4c0e5a884f58acb6`
matched the reviewed digests of `catalog.json`, `validate_registry.py`
and `reconciliation-report.md`. All previous records were unchanged.
The 31 additions matched the approved list. Two live inventory reads agreed
and the proposed registry covered all 108 public listings with no unmatched
or unlisted entries. No dataset contents or access rules changed.

The registry's main branch remained at
`2747e50cdb910bd8d4b22e0eaba1426cfd51e0e5` with 77 matches.
The [GitHub readback](https://github.com/edithatogo/repository-standards/actions/runs/51954878269)
and [scheduled publisher check](https://github.com/edithatogo/repository-standards/actions/runs/52004565137)
both verified the existing PR without creating a duplicate. The first
[scheduled catalogue refresh](https://github.com/edithatogo/repository-standards/actions/runs/52007761418)
observed the same parent, 108 listings, 31 missing and none held.

### Pre-merge comparison

On 26 December at 22:24 UTC, the independent
[Atlas registry reader](https://github.com/edithatogo/global-medicines-atlas/blob/bae536cf3d2dc0c8be6a5cc274c53adf07571785/scripts/qualify_hf_public_registry_gap.py)
found the same 31 missing IDs across two anonymous scans. Its missing set
equalled the public additions in PR #2. The connector returned 108 public
listings over two pages. The proposal matched 105 open and three gated
listings by ID and access. The local Unity Catalog view still reported 77
listed and 31 missing at the parent revision.

## Owner request for PR #2

[PR #698](https://github.com/edithatogo/repository-standards/pull/698)
provided one time-limited manual command for PR #2 at the reviewed commit.
No workflow grant, event trigger or scheduled behaviour changed. At
`669372a53943f3850358bcb9da1771f82353440e` the 26 delivery tests and
[policy checks](https://github.com/edithatogo/repository-standards/actions/runs/52063261842)
passed. Local discovery ran 4,095 tests with 124 skips in 513.703 seconds.

The owner [dispatched the command](https://github.com/edithatogo/repository-standards/actions/runs/52064143887/job/160984042062)
on `fe8c48a195e1bb211b74d595cb8a0df6859f02fa`. It checked the original
parent, PR commit, exact file changes, three reviewed hashes and 108 public
listings. The dataset identity passed upload planning. The merge endpoint
returned HTTP 401. At 05:42 UTC on 27 December the public API still reported
PR #2 open and main at `2747e50cdb910bd8d4b22e0eaba1426cfd51e0e5`.

The workflow, publisher client and tests were restored to their exact
pre-dispatch versions in [#699](https://github.com/edithatogo/repository-standards/pull/699).

## Accepted registry and catalogue refresh

At 05:54:09 UTC on 27 December 2026 the owner merged
[Hub PR #2](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/discussions/2)
at [`15be17e7d05ef184cc0b2078bfae29dbdca3f8f6`](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/commit/15be17e7d05ef184cc0b2078bfae29dbdca3f8f6)
using an interactive Hub login. The local login was removed. Anonymous
readback at the receiving revision matched the pinned schema and all three
[approved SHA-256 digests](metadata.json). All prior records were preserved.
The 31 additions were discovery metadata only.

| Public inventory | Before | After |
| --- | ---: | ---: |
| Listed on the Hub | 108 | 108 |
| Matched in the registry | 77 | 108 |
| Missing | 31 | 0 |
| Unmatched registry entries | 0 | 0 |
| Access mismatches | 0 | 0 |

The Hub connector returned two pages. Two stable anonymous scans and the
[independent Atlas audit](https://github.com/edithatogo/global-medicines-atlas/pull/1531)
agreed on all 105 open and three gated listings. There were no duplicate IDs
or invalid canonical references. The audit excluded private identities and
read no gated payloads. All 18 public collections retained the same metadata.

At GitHub main `4c2fbe0893cc2d3dbdb37026b74f05651e834176`, the
[restored publisher](https://github.com/edithatogo/repository-standards/actions/runs/52065499513)
verified the registry with no submission. The
[hosted refresh](https://github.com/edithatogo/repository-standards/actions/runs/52065502242)
and local refresh both resolved the accepted commit with zero missing and
zero held records. The full discovery results and all 31 table hashes matched.
The existing local instance created four new metadata projections. The fresh
runner created 38 objects. Both compared 31 tables on each pass, rejected
anonymous catalogue access and created zero objects on replay.

The hosted metadata archive had SHA-256
`acb2bd845d2c146ca20cf45e21d90e4e6fee03160382aa841a681ddf3c8e7241`
with 14-day retention. This closes the discovery and pilot checks. It
does not grant source rights or qualify a wider deployment.

## Post-merge verification

After [Standards #700](https://github.com/edithatogo/repository-standards/pull/700)
and [Atlas #1531](https://github.com/edithatogo/global-medicines-atlas/pull/1531)
merged, the 27 December 2026 check at 08:13 UTC again matched all 108
public listing IDs, access labels and canonical references. One source
revision advanced between acceptance and this check. Its access stayed
public. The [publisher check](https://github.com/edithatogo/repository-standards/actions/runs/52080037399)
ran in verification mode and submitted nothing.

The [hosted catalogue](https://github.com/edithatogo/repository-standards/actions/runs/52080003112)
and the final local scan agreed on all 108 Hub rows and 809 GitHub candidate
files. A project with no candidates advanced between scans. Only the
`research.governance.github_projects` table differed, giving 30 matching
hashes out of 31. Replaying the hosted revisions reproduced **31 of 31**
table hashes. The [metadata](metadata.json) retains the hosted archive digest.

The separate [Atlas sensitive scan](https://github.com/edithatogo/global-medicines-atlas/actions/runs/52079738480)
reported 1,784 matches on the merged revision, the same count as on the
base and candidate. The nine changed files introduced no new or changed
matches. Those findings remained unresolved at this observation. Discovery
acceptance covers neither privacy clearance nor wider rollout.

## Hosted physiology refresh

On 30 December 2026, [#825](https://github.com/edithatogo/repository-standards/pull/825)
merged at `6e36c6625f44`. The [hosted refresh](https://github.com/edithatogo/repository-standards/actions/runs/52778304348)
scanned both physiology projects, including the one with 64-character Git
object IDs. All **109 public listings** matched the [accepted registry](https://huggingface.co/datasets/edithatogo/dataset-estate-registry/commit/2bf1c047ecaa60c7ad9aa39f871678c2067cceac).
Of these, 106 were open and three gated. None were missing or held.
The physiology archive remains discoverable with source-specific rights review.

The isolated Unity Catalog instance denied anonymous access and matched all
31 pilot tables twice. Replay created no objects. Rebuilding from the hosted
inputs reproduced every table hash. The [current registry batch](metadata.json)
records the run, archive digest and table plan under `hosted_catalogue`.

All three required checks passed. The optional [Enrolled Python security job](https://github.com/edithatogo/repository-standards/actions/runs/52775157458/job/163349691096)
reported the same findings as the [base](https://github.com/edithatogo/repository-standards/actions/runs/52774945342/job/163348965868).
Track that work separately in [#822](https://github.com/edithatogo/repository-standards/pull/822)
and [#826](https://github.com/edithatogo/repository-standards/pull/826).

## Owner verification

On 30 December 2026 the isolated owner service compared **67 tables** twice.
The 60 analytical tables came from 138 pinned files across seven reviewed
sources. Seven governance tables provide discovery and lineage. Replay
created zero objects. Anonymous requests were denied. After a stop and
restart all tables retained their expected registrations, hashes and counts.
An access-group query found zero private or gated payload tables.

The separate owner schedule polls at six-hour intervals. Private inventories
and detailed receipts remain with the operator. Verification covers the
single-owner installation. No public portal, organisation-wide access,
clinical approval or publication licence is implied.

## CKAN discovery

[PR #836](https://github.com/edithatogo/repository-standards/pull/836)
received the owner catalogue at `ef77d78a2c0b`. Its
[hosted pilot](https://github.com/edithatogo/repository-standards/actions/runs/52794113051)
passed. The following checks exercised the separate single-operator host.

On 30 December 2026 the [paired launcher](../../../scripts/catalogue_with_portal.sh)
refreshed and verified all 67 Unity Catalog tables. The public registry
matched all 109 Hub listings. CKAN 2.12.2 indexed the 106 open distributions
and one separately reviewed GitHub example. The three gated listings stayed
out. Comparing the selected fields with authenticated discovery found no
private or gated identities. The portal stores external references only.

- The anonymous list, search results and detail API matched all **107**
  records and **179** links. Each of the 121 distinct destinations returned
  HTTP 200 on its original host. All six collection filters, pagination and
  every detail page worked. Browser tests covered desktop and mobile search.
- With the website closed, removing a listing made it private. Search and
  listing APIs returned 106 entries. After stopping and starting the pair,
  health returned 200 and catalogue requests returned 503 until publication.
  Reinstatement preserved all dataset and resource IDs. A replay made zero
  writes. The owner receipt and input metadata digests were unchanged.
- Unity Catalog rejected anonymous requests. CKAN rejected HTTP writes and
  the local publisher verified its organisation editor role. The web process
  mounted the code and lease directories read-only. No database or search
  engine port was published.
- The offline catalogue and CKAN contracts ran 40 tests. Another 34 registry
  and Conductor tests passed. The [runbook](../../../docs/catalogue-ckan.md)
  describes the expiry, review and rollback procedure.

The checks exercised the installed refresh path directly. The existing owner
schedule uses that path. This evidence covers the local installation and
grants no internet hosting or new source release authority.

## Refresh evidence

[#842](https://github.com/edithatogo/repository-standards/pull/842) landed at
`9e0dd5fb4b27`. The receiving tree matched the reviewed candidate and all
three required checks passed. The [hosted refresh](https://github.com/edithatogo/repository-standards/actions/runs/52805906584)
matched 109 public listings and reproduced all 31 public tables. The optional
Node and Docs starter jobs reported the same findings on the base, candidate
and merge. Both [subsequently passed](https://github.com/edithatogo/repository-standards/actions/runs/52889285804)
after the [separate repair](../template_consolidation_20261212/plan.md).

On 30 December the [scheduled registry job](https://github.com/edithatogo/repository-standards/actions/runs/52853849518)
found the reviewed files on Hub main. The direct owner refresh picked up
two public release revisions. CKAN updated two links, retained all 107
dataset and 179 resource identifiers, and made zero writes on replay.
All 121 distinct URLs returned HTTP 200. The next
[scheduled GitHub refresh](https://github.com/edithatogo/repository-standards/actions/runs/52856275372)
matched all 109 public identities with zero missing or held. Rebuilding
from its artifact reproduced all 31 table hashes and counts. They matched
the owner snapshot taken just before that run.

The separate six-hour owner schedule advanced twice without a fresh local
feed or receipt pair within 30 minutes of either expected start. Available
task history did not establish a cause. Direct retries verified both
services but left unattended execution unconfirmed at that point.

On 31 December the installed interval check rejected the previous unbound
receipt. A fresh direct run then verified all 67 owner tables and 107 CKAN
records. Both replays made zero changes. Checking from the beginning of that
run returned 0. Moving the requested start beyond the observation returned
2. The receipt and lease hashes were identical before and after the checks.
The offline catalogue suite passed 45 tests and the registry and Conductor
suites passed 34, including the regression for a missed polling interval.

## Unattended owner refresh

On 31 December 2026 the scheduler recorded and delivered the owner task.
The authenticated inventory, Unity Catalog receipt and CKAN receipt followed
in that order within the same interval. The task verified both services
before any manual retry. The CKAN receipt matched the SHA-256 of the exact
owner receipt. The [interval check](../../../docs/catalogue-ckan.md#check-a-refresh-interval)
returned exit code 0 with `fresh` true for both the scheduler start and the
operator start. Rechecking left both receipts and the lease unchanged.

All 109 public Hub listings matched the registry with zero missing or held.
Both passes compared 67 Unity Catalog tables and replay created no objects.
CKAN verified 107 listings and 179 links. One listing changed, 106 stayed
the same and replay made zero writes. No access or approval decisions changed.
This confirms one unattended run. The two earlier missed intervals remain
unexplained. The operator retains the timestamps and raw evidence privately.

Separately, [#875](https://github.com/edithatogo/repository-standards/pull/875)
landed at `3241a614ab18`. Its [hosted pilot](https://github.com/edithatogo/repository-standards/actions/runs/52907054920)
matched all 109 public listings and compared all 31 pilot tables twice
with zero creates on replay.
