# Public maintenance results at 28 December 2026

Reconciled on 29 December from the 04:22 UTC snapshot of 28 December.
[F02](plan.md) owns the enforcement evidence. The figures below cover the
96 active public repositories visible in that snapshot, including forks.
The later [F03 rollout](../frontier_03_managed_remediation_20261113/public-maintenance-receiving-20261229.md)
counts a different set of PRs and checks. Keep the two samples separate.

## Enforcement and merges

The initial review verified 21 ruleset exceptions and 22 classic branch
exceptions across 36 repositories. Classic administrator exemptions can also
permit direct pushes. The later read verified owner or administrator access
on all 33 branch rulesets governing PRs or checks. Six other rulesets covered
only deletion and force pushes. The later read did not verify classic
settings again. These observations leave F02 live canaries and rollout open.

All 58 PRs in the original public sample across 39 repositories merged.
Of the 27 drafts, 21 added the offline four-layer CI profile. The separate
follow-up and concurrent history contained 514 more merges and one closure.
Each repository and PR number appears in only one sample. These counts
describe GitHub outcomes across contributors.

## Receiving checks

[F01](../frontier_01_evidence_inventory_20261113/plan.md) records the limits of
the observation. For each default commit, take the most recent push attempt
per workflow. Report failure first, then pending, then cancellation. Exclude
absent and skipped jobs from successes.

| Push outcome | Repositories |
| --- | ---: |
| Passed | 69 |
| Failed | 13 |
| Pending | 2 |
| Cancelled with no failure or pending job | 9 |
| No completed push run | 3 |

All nine cancellations involved offline security. The
[offline rollout](../offline_ai_security_rollout_20261111/plan.md) still needs
isolated runner qualification and a completed check for each receiving commit.
Recheck the current default commit before acting on any historical result.

### Selected receiving evidence

| Merged change | Observed default commit | Result and remaining work |
| --- | --- | --- |
| [Central #712](https://github.com/edithatogo/repository-standards/pull/712) and [#715](https://github.com/edithatogo/repository-standards/pull/715) | `50cc169d96e5` | All nine push workflows passed, including the [policy gate](https://github.com/edithatogo/repository-standards/actions/runs/52221638598). App installation and credentials require separate evidence. |
| [Searchright #930](https://github.com/edithatogo/searchright/pull/930) | `abdb1bba41cd` | All ten [push workflows](https://github.com/edithatogo/searchright/actions/runs/52221650934) passed. [#928](https://github.com/edithatogo/searchright/pull/928) retained the prior dependency review controls. |
| [Lifecourse #73](https://github.com/edithatogo/lifecourse/pull/73) | `20ec1d5d63f1` | All six workflows passed, including the [offline privacy guard](https://github.com/edithatogo/lifecourse/actions/runs/52097658795). |
| [CareOps #511](https://github.com/edithatogo/careops/pull/511) and [#512](https://github.com/edithatogo/careops/pull/512) | `246cc2e44c3b` | Fourteen passed, including [privacy](https://github.com/edithatogo/careops/actions/runs/52083493551). Three jobs remained [queued](https://github.com/edithatogo/careops/actions/runs/52083493589). |
| [ee_trd #27](https://github.com/edithatogo/ee_trd/pull/27) | `1bac11bf885c` | Four workflows passed. The [pipeline](https://github.com/edithatogo/ee_trd/actions/runs/52213576310) failed. Local type checking still reported 24 diagnostics. |
| [Astro Polyglot #77](https://github.com/edithatogo/astro-polyglot/pull/77) | `c363bcfff0dd` | CI and privacy passed. The [release workflow](https://github.com/edithatogo/astro-polyglot/actions/runs/52211275822) could not open its version PR. Publication remains a separate decision. |

[F04](../frontier_04_verification_harness_20261113/plan.md) retains the
receiving checks. The [privacy rollout](../privacy_secrets_rollout_20261110/plan.md)
retains the two bounded reviews. This record changes no enforcement,
review scope, release decision or track completion marker.
