# Provider rollout checkpoint — 7 December 2026

Refs #1, #2, #3, #4, #24. [Structured checkpoint](provider-rollout-checkpoint-20261207.json). Historical registry blob 3376cdb130157dcf6f1dac88b762c55b843870e1 (generated 2026-07-31T09:11:33.4485417Z) lists 170 rows, 101 public/69 private; this is not a live estate denominator. The latest [F01 credentialed run 47720842859/job 146308379806](https://github.com/edithatogo/repository-standards/actions/runs/47720842859/job/146308379806) failed with estate_credential_unavailable before collection. Keep full inventory/attestation/activation/migration acceptance open.

## Renovate positive evidence (#2)

The bounded GitHub public repository search yielded 106 distinct candidate repositories; 92 of the 101 registered public rows were in that result. The exact open Renovate-authored Dependency Dashboard search returned 56 distinct repositories, including 49 registered public candidates and seven outside the registered public rows. No complete live eligibility denominator or universal installation assertion follows from search. Direct metadata checks confirmed seven public migration candidates are owned, non-fork, non-archived, non-disabled. Trees below were complete (not truncated); dashboard and configuration observations are separate from removal chronology and PR disposition.

Central [dashboard #115](https://github.com/edithatogo/repository-standards/issues/115) updated 2026-12-07T01:08:54Z; [#376](https://github.com/edithatogo/repository-standards/pull/376) and [#378](https://github.com/edithatogo/repository-standards/pull/378) are merged bot-origin dependency updates. Update only central registry status to hosted_app_verified; retain historical generated_at and all other statuses, especially migration states, until authenticated per-repository evidence permits transition.

| Public migration candidate | Dashboard | Dependabot config | Merged Renovate PR search | Open Dependabot PR search |
|---|---|---|---:|---:|
| citeweft | [Observed](https://github.com/edithatogo/citeweft/issues/31) | Present | 1 | 3 |
| foi-o | [Observed](https://github.com/edithatogo/foi-o/issues/170) | Present | 0 | 22 |
| global-family-justice-data | [Observed](https://github.com/edithatogo/global-family-justice-data/issues/129) | Present | 0 | 2 |
| microcosting_healthworkforce | [Observed](https://github.com/edithatogo/microcosting_healthworkforce/issues/44) | Absent | Unknown (rate limited) | Unknown (rate limited) |
| new-drug-reimbursement-game | [Observed](https://github.com/edithatogo/new-drug-reimbursement-game/issues/90) | Absent | Unknown (rate limited) | Unknown (rate limited) |
| nztaxmicrosim | [Observed](https://github.com/edithatogo/nztaxmicrosim/issues/194) | Absent | Unknown (rate limited) | Unknown (rate limited) |
| riopa-infrastructure | [Observed](https://github.com/edithatogo/riopa-infrastructure/issues/751) | Present | Unknown (rate limited) | Unknown (rate limited) |

Four of seven retain Dependabot configurations; three have no current config. At least 27 open Dependabot PRs across citeweft, FOI-O and global-family-justice-data. citeweft's one merged Renovate PR is onboarding, not proof every manager has produced successful dependency updates. For remaining searches GitHub returned secondary rate-limit errors; stop bounded calls, retain unknown. No consumer configuration removed and no PR closed. Verify current inherited config, manager coverage, successful first run/onboarding, existing bot PR dispositions and removal order before any #4 transition. Preserve old registry migration fields rather than treating current absence as verified chronology.

## Codecov and parent gate (#1/#3)

Registry historically records 14 active + 3 active OIDC-upload verified; 52 listed inactive, 53 private unverified, one public unverified, 41 N/A, six unknown. Counts not fresh coverage-provider observations. Central reusable coverage uploader uses OIDC, but configuration is not ingestion evidence. Central N/A classification should be reviewed against current executable test responsibilities; no fake upload or status change without test-produced coverage acceptance. No private data or repository names are added by this checkpoint.

## Next work and ownership

Owner must verify Renovate and Codecov App installation scope and provision the dedicated read-only ESTATE_AUDIT_TOKEN through repository Actions settings (never chat or committed file); rerun existing main-only F01 audit. Compare current credential-visible eligibility, real first-run receipts and test-generated coverage ingestion before #1/#2/#3/#4 closure. Complete known migration candidates serially through repository-local review. No install-scope change, private provider inference, credential substitution or consumer writes. Source PR follows #381's exact receiving tree; normal merge is required for the immutable policy pin, not squash/rebase. Keep all parent acceptance boxes open.
