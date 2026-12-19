# Dependabot remediation — 16 December 2026

## Scope and receiving status

The authenticated initial inventory contains 50 open alerts across two locked tooling installations. Every alert is recorded separately in [the machine-readable ledger](dependabot-remediation-20261216.json). Related fixes share one reviewable work package.

The dependency source and distribution qualification are complete. The receiving pull request will record the actual hosted checks, protected merge and resulting authenticated Dependabot state after those gates complete. Source qualification alone is not GitHub closure. No alert is dismissed, security category disabled or audit failure ignored.

## Dependency repairs

### Renovate validation

The validator uses only three pure Yarn parsing functions. A small BSD-attributed replacement preserves those functions and removes the unused package-installation/archive implementation. Its qualification compares 125 observations captured from the original Yarn 4.9.3 package, verifies the exact Renovate importer contract and exercises the actual npm manager.

The cache uses cacache 21.0.2. Only gcp-metadata 8.1.4 receives gaxios 7.3.1, which removes its obsolete rimraf dependency; the separate metadata 9.3.0/gaxios 8.4.0 path is preserved. The old log mover already disables globbing at both deletion calls, so its small callback adapter uses Node's literal filesystem removal. Tests verify actual cache operations, both HTTP-client paths, cross-device move fallback and literal deletion boundaries.

[Installation, provenance and verification commands](../tooling/renovate-validation/README.md) describe the qualified scope and adapter retirement conditions. The final native install passes strict configuration validation and all 24 manager/compatibility checks, with zero native audit findings.

### npm CLI

The current npm bundle cannot be repaired by ineffective nested overrides or by substituting tar 8 APIs for tar 7 callers. The candidate keeps npm 12.2.3 CLI source unchanged while making its real dependencies independently installable and locked. Glob 14.0.9 and minimatch 11.0.13 repair the matching paths. Tar 7.5.24 supplies one upstream-released fix; the remaining tar findings require the maintained Debian backports and the independently reviewed ordinary-stream correction.

The backport has a distinct private package identity and retains its original tar name/version, patch provenance and source hashes. Native npm audit is supplemented by [original-identity advisory monitoring](../tooling/npm-cli/audit_upstream_backport.py). Changed or unreviewed upstream advisories, absent evidence and changed package bytes fail qualification. The authoritative per-advisory patch and validation mapping is [the backport manifest](../tooling/npm-cli/backport-manifest.json).

The generator copies the two explicitly declared archives and hash-verified supporting files before creating a destination. New Node/docs projects retain the same native audit and original-identity check. A read-only daily workflow repeats the checks, and a narrowly scoped Renovate manager still proposes new upstream npm releases. A version-only change cannot qualify an unreconstructed distribution.

The conventional `build-tools` manifest contains only the nine compiler, bundler, type and runtime inputs needed for reconstruction; its 67 dependencies audit clean. Generated consumers and scheduled CI audit that build lock as well as the installed runtime graph. Clean reconstruction reproduces both complete archives byte for byte.

The first hosted privacy scan misclassified 14 distinct public provenance identifiers as credentials. Independent review recomputed the npm source hashes, verified the public signing fingerprints and verified the Debian source signature. Those fields now use explicit typed identifiers. Their decoded values are unchanged. The tar archive changes only its embedded provenance document; all 246 compiled files, source hashes and patches remain unchanged. The npm archive is unchanged. Fresh installation, native audit, original-identity monitoring, ordinary npm/stream checks and reconstruction qualify the new archive. [The metadata qualification record](../tooling/npm-cli/vendor/metadata-representation-qualification.json) distinguishes those fresh checks from the earlier suites on identical executable bytes. The generator now copies 41 declared inputs, including that additional record. Scanner rules and exclusions are unchanged.

The local backport is a temporary compatibility obligation. Its source, attribution, rebuild recipe, qualification inputs and advisory monitor must remain together until a qualified supported npm dependency graph allows the backport to be retired.

## Individual initial alerts

The following table maps every initial alert to its repair. GitHub closure is tracked separately from source qualification in the linked ledger.

| Alert | Installation | Package | Advisory | Repair |
| --- | --- | --- | --- | --- |
| [#13](https://github.com/edithatogo/repository-standards/security/dependabot/13) | npm CLI | minimatch | [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) | Minimatch 11.0.13 |
| [#14](https://github.com/edithatogo/repository-standards/security/dependabot/14) | npm CLI | glob | [GHSA-3g3m-2fjr-6pw4](https://github.com/advisories/GHSA-3g3m-2fjr-6pw4) | Glob 14.0.9 |
| [#15](https://github.com/edithatogo/repository-standards/security/dependabot/15) | npm CLI | glob | [GHSA-qxr8-q827-836c](https://github.com/advisories/GHSA-qxr8-q827-836c) | Glob 14.0.9 |
| [#16](https://github.com/edithatogo/repository-standards/security/dependabot/16) | npm CLI | minimatch | [GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4) | Minimatch 11.0.13 |
| [#17](https://github.com/edithatogo/repository-standards/security/dependabot/17) | npm CLI | tar | [GHSA-25mm-r35j-6hgm](https://github.com/advisories/GHSA-25mm-r35j-6hgm) | Qualified tar 7 backport and original-identity monitor |
| [#18](https://github.com/edithatogo/repository-standards/security/dependabot/18) | npm CLI | tar | [GHSA-98v3-7xjr-fg83](https://github.com/advisories/GHSA-98v3-7xjr-fg83) | Qualified tar 7 backport and original-identity monitor |
| [#19](https://github.com/edithatogo/repository-standards/security/dependabot/19) | npm CLI | tar | [GHSA-3wwj-8j6r-q339](https://github.com/advisories/GHSA-3wwj-8j6r-q339) | Qualified tar 7 backport and original-identity monitor |
| [#20](https://github.com/edithatogo/repository-standards/security/dependabot/20) | npm CLI | tar | [GHSA-4pf9-5fpx-xmr6](https://github.com/advisories/GHSA-4pf9-5fpx-xmr6) | Qualified tar 7 backport and original-identity monitor |
| [#21](https://github.com/edithatogo/repository-standards/security/dependabot/21) | npm CLI | tar | [GHSA-6wwr-g865-f46r](https://github.com/advisories/GHSA-6wwr-g865-f46r) | Qualified tar 7 backport and original-identity monitor |
| [#22](https://github.com/edithatogo/repository-standards/security/dependabot/22) | npm CLI | tar | [GHSA-gvrf-jx37-rjv5](https://github.com/advisories/GHSA-gvrf-jx37-rjv5) | Qualified tar 7 backport and original-identity monitor |
| [#23](https://github.com/edithatogo/repository-standards/security/dependabot/23) | npm CLI | tar | [GHSA-hqgx-p3r3-2cfg](https://github.com/advisories/GHSA-hqgx-p3r3-2cfg) | Qualified tar 7 backport and original-identity monitor |
| [#24](https://github.com/edithatogo/repository-standards/security/dependabot/24) | npm CLI | tar | [GHSA-jmj2-9c5q-vw73](https://github.com/advisories/GHSA-jmj2-9c5q-vw73) | Qualified tar 7 backport and original-identity monitor |
| [#25](https://github.com/edithatogo/repository-standards/security/dependabot/25) | npm CLI | tar | [GHSA-mhqm-9wj8-w7r4](https://github.com/advisories/GHSA-mhqm-9wj8-w7r4) | Qualified tar 7 backport and original-identity monitor |
| [#26](https://github.com/edithatogo/repository-standards/security/dependabot/26) | npm CLI | tar | [GHSA-ph3c-p786-j4rp](https://github.com/advisories/GHSA-ph3c-p786-j4rp) | Upstream tar 7.5.24 |
| [#27](https://github.com/edithatogo/repository-standards/security/dependabot/27) | npm CLI | tar | [GHSA-72fp-85cc-g945](https://github.com/advisories/GHSA-72fp-85cc-g945) | Qualified tar 7 backport and original-identity monitor |
| [#28](https://github.com/edithatogo/repository-standards/security/dependabot/28) | npm CLI | tar | [GHSA-7c32-79xj-j3jp](https://github.com/advisories/GHSA-7c32-79xj-j3jp) | Qualified tar 7 backport and original-identity monitor |
| [#29](https://github.com/edithatogo/repository-standards/security/dependabot/29) | npm CLI | tar | [GHSA-ffhw-4r4q-5cwv](https://github.com/advisories/GHSA-ffhw-4r4q-5cwv) | Qualified tar 7 backport and original-identity monitor |
| [#30](https://github.com/edithatogo/repository-standards/security/dependabot/30) | npm CLI | tar | [GHSA-mpg7-vg3p-wc3m](https://github.com/advisories/GHSA-mpg7-vg3p-wc3m) | Qualified tar 7 backport and original-identity monitor |
| [#31](https://github.com/edithatogo/repository-standards/security/dependabot/31) | npm CLI | tar | [GHSA-p96f-8xj2-g85p](https://github.com/advisories/GHSA-p96f-8xj2-g85p) | Qualified tar 7 backport and original-identity monitor |
| [#32](https://github.com/edithatogo/repository-standards/security/dependabot/32) | npm CLI | tar | [GHSA-qv2w-fc3h-pm27](https://github.com/advisories/GHSA-qv2w-fc3h-pm27) | Qualified tar 7 backport and original-identity monitor |
| [#33](https://github.com/edithatogo/repository-standards/security/dependabot/33) | npm CLI | tar | [GHSA-rgjp-p5j7-w36x](https://github.com/advisories/GHSA-rgjp-p5j7-w36x) | Qualified tar 7 backport and original-identity monitor |
| [#34](https://github.com/edithatogo/repository-standards/security/dependabot/34) | npm CLI | tar | [GHSA-wpwg-r92p-fjjh](https://github.com/advisories/GHSA-wpwg-r92p-fjjh) | Qualified tar 7 backport and original-identity monitor |
| [#35](https://github.com/edithatogo/repository-standards/security/dependabot/35) | npm CLI | tar | [GHSA-9hmx-4f52-v64x](https://github.com/advisories/GHSA-9hmx-4f52-v64x) | Qualified tar 7 backport and original-identity monitor |
| [#36](https://github.com/edithatogo/repository-standards/security/dependabot/36) | npm CLI | tar | [GHSA-xm6h-2993-3ch9](https://github.com/advisories/GHSA-xm6h-2993-3ch9) | Qualified tar 7 backport and original-identity monitor |
| [#37](https://github.com/edithatogo/repository-standards/security/dependabot/37) | npm CLI | glob | [GHSA-c6wh-w8c3-cv3g](https://github.com/advisories/GHSA-c6wh-w8c3-cv3g) | Glob 14.0.9 |
| [#38](https://github.com/edithatogo/repository-standards/security/dependabot/38) | npm CLI | tar | [GHSA-9239-v992-p74f](https://github.com/advisories/GHSA-9239-v992-p74f) | Qualified tar 7 backport and original-identity monitor |
| [#39](https://github.com/edithatogo/repository-standards/security/dependabot/39) | npm CLI | tar | [GHSA-343g-5v7x-x325](https://github.com/advisories/GHSA-343g-5v7x-x325) | Qualified tar 7 backport and original-identity monitor |
| [#40](https://github.com/edithatogo/repository-standards/security/dependabot/40) | npm CLI | tar | [GHSA-5qxq-cgm8-6j7r](https://github.com/advisories/GHSA-5qxq-cgm8-6j7r) | Qualified tar 7 backport and original-identity monitor |
| [#41](https://github.com/edithatogo/repository-standards/security/dependabot/41) | Renovate | minimatch | [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) | Cache/HTTP upgrades and literal mover dependency removal |
| [#43](https://github.com/edithatogo/repository-standards/security/dependabot/43) | Renovate | glob | [GHSA-qxr8-q827-836c](https://github.com/advisories/GHSA-qxr8-q827-836c) | Cache/HTTP upgrades and literal mover dependency removal |
| [#44](https://github.com/edithatogo/repository-standards/security/dependabot/44) | Renovate | minimatch | [GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4) | Cache/HTTP upgrades and literal mover dependency removal |
| [#45](https://github.com/edithatogo/repository-standards/security/dependabot/45) | Renovate | tar | [GHSA-25mm-r35j-6hgm](https://github.com/advisories/GHSA-25mm-r35j-6hgm) | Pure parser; archive dependency removed |
| [#46](https://github.com/edithatogo/repository-standards/security/dependabot/46) | Renovate | tar | [GHSA-98v3-7xjr-fg83](https://github.com/advisories/GHSA-98v3-7xjr-fg83) | Pure parser; archive dependency removed |
| [#47](https://github.com/edithatogo/repository-standards/security/dependabot/47) | Renovate | tar | [GHSA-3wwj-8j6r-q339](https://github.com/advisories/GHSA-3wwj-8j6r-q339) | Pure parser; archive dependency removed |
| [#48](https://github.com/edithatogo/repository-standards/security/dependabot/48) | Renovate | tar | [GHSA-4pf9-5fpx-xmr6](https://github.com/advisories/GHSA-4pf9-5fpx-xmr6) | Pure parser; archive dependency removed |
| [#49](https://github.com/edithatogo/repository-standards/security/dependabot/49) | Renovate | tar | [GHSA-6wwr-g865-f46r](https://github.com/advisories/GHSA-6wwr-g865-f46r) | Pure parser; archive dependency removed |
| [#50](https://github.com/edithatogo/repository-standards/security/dependabot/50) | Renovate | tar | [GHSA-gvrf-jx37-rjv5](https://github.com/advisories/GHSA-gvrf-jx37-rjv5) | Pure parser; archive dependency removed |
| [#51](https://github.com/edithatogo/repository-standards/security/dependabot/51) | Renovate | tar | [GHSA-hqgx-p3r3-2cfg](https://github.com/advisories/GHSA-hqgx-p3r3-2cfg) | Pure parser; archive dependency removed |
| [#52](https://github.com/edithatogo/repository-standards/security/dependabot/52) | Renovate | tar | [GHSA-jmj2-9c5q-vw73](https://github.com/advisories/GHSA-jmj2-9c5q-vw73) | Pure parser; archive dependency removed |
| [#53](https://github.com/edithatogo/repository-standards/security/dependabot/53) | Renovate | tar | [GHSA-mhqm-9wj8-w7r4](https://github.com/advisories/GHSA-mhqm-9wj8-w7r4) | Pure parser; archive dependency removed |
| [#55](https://github.com/edithatogo/repository-standards/security/dependabot/55) | Renovate | tar | [GHSA-7c32-79xj-j3jp](https://github.com/advisories/GHSA-7c32-79xj-j3jp) | Pure parser; archive dependency removed |
| [#56](https://github.com/edithatogo/repository-standards/security/dependabot/56) | Renovate | tar | [GHSA-ffhw-4r4q-5cwv](https://github.com/advisories/GHSA-ffhw-4r4q-5cwv) | Pure parser; archive dependency removed |
| [#57](https://github.com/edithatogo/repository-standards/security/dependabot/57) | Renovate | tar | [GHSA-mpg7-vg3p-wc3m](https://github.com/advisories/GHSA-mpg7-vg3p-wc3m) | Pure parser; archive dependency removed |
| [#58](https://github.com/edithatogo/repository-standards/security/dependabot/58) | Renovate | tar | [GHSA-p96f-8xj2-g85p](https://github.com/advisories/GHSA-p96f-8xj2-g85p) | Pure parser; archive dependency removed |
| [#59](https://github.com/edithatogo/repository-standards/security/dependabot/59) | Renovate | tar | [GHSA-qv2w-fc3h-pm27](https://github.com/advisories/GHSA-qv2w-fc3h-pm27) | Pure parser; archive dependency removed |
| [#60](https://github.com/edithatogo/repository-standards/security/dependabot/60) | Renovate | tar | [GHSA-rgjp-p5j7-w36x](https://github.com/advisories/GHSA-rgjp-p5j7-w36x) | Pure parser; archive dependency removed |
| [#61](https://github.com/edithatogo/repository-standards/security/dependabot/61) | Renovate | tar | [GHSA-wpwg-r92p-fjjh](https://github.com/advisories/GHSA-wpwg-r92p-fjjh) | Pure parser; archive dependency removed |
| [#64](https://github.com/edithatogo/repository-standards/security/dependabot/64) | Renovate | glob | [GHSA-c6wh-w8c3-cv3g](https://github.com/advisories/GHSA-c6wh-w8c3-cv3g) | Cache/HTTP upgrades and literal mover dependency removal |
| [#66](https://github.com/edithatogo/repository-standards/security/dependabot/66) | Renovate | tar | [GHSA-343g-5v7x-x325](https://github.com/advisories/GHSA-343g-5v7x-x325) | Pure parser; archive dependency removed |
| [#67](https://github.com/edithatogo/repository-standards/security/dependabot/67) | Renovate | tar | [GHSA-5qxq-cgm8-6j7r](https://github.com/advisories/GHSA-5qxq-cgm8-6j7r) | Pure parser; archive dependency removed |

## Concurrent work and evidence boundaries

The package preserves the additional candidate-freshness controls received in [PR #513](https://github.com/edithatogo/repository-standards/pull/513). It also preserves received [PR #512](https://github.com/edithatogo/repository-standards/pull/512), including its provenance and badge work. Its earlier compatible dependency fixes are reconciled with the complete surviving graph. Historical counts in its receipt remain attributed to that earlier package.

The owning [Conductor plan](../conductor/tracks/skill_dependency_updates_20261216/plan.md) records independent reviews, exact validation outcomes and receiving gates. Local socket restrictions are recorded as failures; they do not waive the actual hosted policy gate.
