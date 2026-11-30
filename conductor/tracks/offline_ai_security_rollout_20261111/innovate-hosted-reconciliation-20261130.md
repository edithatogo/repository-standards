# Innovate hosted offline-security reconciliation — 30 November 2026

Status: **held experimental lane; source reconciliation only, not implementation
or runtime acceptance**. Existing [PR #152](https://github.com/edithatogo/repository-standards/pull/152).
Retain the original offline rollout requirements and existing ownership.

## Immutable source and receiving state

- Original experiment: [`104ba988738724de20bc88972f39b9a2bbbd7f3f`](https://github.com/edithatogo/repository-standards/commit/104ba988738724de20bc88972f39b9a2bbbd7f3f).
- Receiving main: [`4c0109ad019f1df03eb64403564576bd35e178ad`](https://github.com/edithatogo/repository-standards/commit/4c0109ad019f1df03eb64403564576bd35e178ad).
- Common ancestor: `bcd1a6e117c7b6c23474dd389e4d063da6ab116c`.
- The central #126/#229 implementation and DLP replacement #246 have merged.
  Source integration does not establish image release, runner eligibility,
  full language coverage or Innovate deployment.
- The complete original experiment is retained as the first parent of the
  reconciliation commit, including its workflow, tests and historical evidence.
  It is not recreated or activated from this receipt.

## Path-level disposition

Complete recursive Git trees, without truncation, establish 153 paths changed
by the old branch: 86 byte/mode-identical to receiving main, 40 divergent
overlaps and 27 experiment-only paths. This candidate preserves every receiving
main leaf unchanged. The divergent paths use the current accepted source;
the older experiment-only paths are deferred from the candidate tree and
remain recoverable at their exact original commit. This is a deliberate held
reconciliation, not a declaration that the experiments are redundant, repaired,
deleted from Git history or accepted for deployment. No existing main file is
removed. The original canary would trigger on pull-request updates; it must not
be reintroduced before the owner requalifies its dependencies and target scope.

### Divergent paths — current main retained

Abbreviated blob identities are for navigation; the exact commit links above
bind the full path and bytes. Do not overlay these old versions on main.

| Path | Experiment blob | Receiving blob |
| --- | --- | --- |
| `.github/workflows/offline-image-qualification.yml` | `4b0d76d3d511` | `20fa27b7a466` |
| `.github/workflows/privacy-guard-tests.yml` | `cee7d62d859f` | `9ef47909cec2` |
| `.github/workflows/privacy-secrets.yml` | `b2c0022c264a` | `16a4ac071661` |
| `.github/workflows/reusable-ai-sec-pipeline.yml` | `9730c86a6f79` | `db4ea1dec1ca` |
| `conductor/tracks/offline_ai_security_rollout_20261111/index.md` | `f0ff59e05b6c` | `08f4276996ac` |
| `privacy/reviewed-findings.json` | `64e7a82d4c4f` | `924006b7d650` |
| `privacy/reviewed-findings.md` | `673677b0f04c` | `67bba766f1e9` |
| `privacy/reviewed-privacy-findings.json` | `684195753803` | `5e5819f0d6f0` |
| `privacy/reviewed-privacy-findings.md` | `0f8b58ebcd41` | `9877ef04e1ee` |
| `scripts/privacy_scan.py` | `11e17f5bf352` | `6600fae0b1e4` |
| `scripts/secrets_scan.py` | `7ae13e7bac16` | `04c0ca5ac975` |
| `security/offline-ai/.opengrep/rules.yaml` | `0ae880f9f886` | `9c76c807abbc` |
| `security/offline-ai/README.md` | `13f8c39fbb0a` | `f09978795f7f` |
| `security/offline-ai/docker/README.md` | `5258e2eccf2b` | `5e636f3a806a` |
| `security/offline-ai/docker/qualify_image.py` | `6ad8aa44cfdd` | `e6cf327736ec` |
| `security/offline-ai/provision/Base.Dockerfile` | `a09b6c2a31e1` | `05addd983c09` |
| `security/offline-ai/provision/README.md` | `15653a4da1c8` | `fea4a3273d7e` |
| `security/offline-ai/provision/base-images.json` | `8807fc79c6a1` | `7ebd3d09ebf7` |
| `security/offline-ai/provision/collect_vulnerabilities.py` | `aa09f48e5ac9` | `be291e6e6f7a` |
| `security/offline-ai/provision/gitleaks-build-sources.json` | `7a651b46b2bb` | `c8c47b42be9c` |
| `security/offline-ai/provision/gitleaks_candidate.py` | `970ae6a7d006` | `378093a2fbae` |
| `security/offline-ai/provision/os-packages.json` | `87c5586e26d7` | `5a29c19a9c39` |
| `security/offline-ai/provision/prepare_os_packages.py` | `f8df5bddc56d` | `fa93600fc5af` |
| `security/offline-ai/provision/prepare_vendor.py` | `49adea3fb40a` | `09252346c767` |
| `security/offline-ai/provision/qualify_hosted.sh` | `ac8d8012efe0` | `094e68aeecb3` |
| `security/offline-ai/provision/sources.json` | `3fe7968e412f` | `8b85d4a4d851` |
| `security/offline-ai/run.sh` | `f0d5afbfb91e` | `ce0bea800cff` |
| `security/offline-ai/scanner-notices/NOTICE.md` | `4f0f768a008b` | `1fcf74070c73` |
| `security/offline-ai/scripts/verify_sast_fixtures.py` | `249050902712` | `2ee502edfa3c` |
| `security/offline-ai/security/quiet_exec.py` | `0ec205b6f9d4` | `558dab27c9bc` |
| `security/offline-ai/tests/test_quiet_exec.py` | `255bca7dabd8` | `e0f756acef24` |
| `security/offline-ai/tests/test_verify_assets.py` | `27ac81f91892` | `8b967c030e58` |
| `tests/test_offline_gitleaks_candidate.py` | `227bba62451b` | `213b75e21708` |
| `tests/test_offline_image_qualification.py` | `a86403290994` | `4e571b72f0d7` |
| `tests/test_offline_os_packages.py` | `fae10d67d9ce` | `2cb355a0b078` |
| `tests/test_offline_vendor_preparation.py` | `e1190ca3b51a` | `9ae9b5e59633` |
| `tests/test_offline_vulnerability_evidence.py` | `a1af9eb13954` | `d8a6d83ddfa5` |
| `tests/test_privacy_scan.py` | `386e1b496aaa` | `d3934bd6c170` |
| `tests/test_privacy_wheel_build.py` | `a00c0059adb2` | `d372fb2a18ff` |
| `tests/test_secrets_scan.py` | `ebc1d87b3976` | `9a6d4975fde8` |

### Experiment-only paths — retained in the immutable original parent

These paths remain separately owned future work, not accepted current-main
files. Recover from the original commit when their dependency and consumer
requirements have been reconciled. Do not run or distribute old assets merely
to reproduce historical evidence.

| Path | Experiment blob | Receiving blob |
| --- | --- | --- |
| `.github/workflows/innovate44-offline-hosted-canary.yml` | `906b191ffe73` | Absent |
| `security/offline-ai/fixtures/taint/rust_env_alias_literals_good.rs` | `60ff25ba3b2e` | Absent |
| `security/offline-ai/fixtures/taint/rust_raw_identifier_bad.rs` | `51343ed99d66` | Absent |
| `security/offline-ai/fixtures/taint/rust_raw_log_macro_bad.rs` | `77846688b217` | Absent |
| `security/offline-ai/fixtures/taint/rust_unrelated_env_good.rs` | `a977446687a6` | Absent |
| `security/offline-ai/provision/cpython-backports.json` | `ed1ec08838e8` | Absent |
| `security/offline-ai/provision/cpython_backports.py` | `971385088e4d` | Absent |
| `security/offline-ai/provision/export_consumer_policy.py` | `924386cb081e` | Absent |
| `security/offline-ai/provision/git-source.json` | `fd231addb8de` | Absent |
| `security/offline-ai/provision/gitleaks-hosted-review.json` | `849a6f71130d` | Absent |
| `security/offline-ai/provision/gitleaks-image-candidate.json` | `8531fcbec75b` | Absent |
| `security/offline-ai/provision/gitleaks-report-permissions.patch` | `c3035525739b` | Absent |
| `security/offline-ai/provision/glibc-backports.json` | `4de9c4282b9c` | Absent |
| `security/offline-ai/provision/hosted-sast-rpm-lock.json` | `a43120a4034b` | Absent |
| `security/offline-ai/provision/hosted_sast_assets.py` | `7bd99a66e8cd` | Absent |
| `security/offline-ai/provision/probe_semgrep_rust.py` | `d4364096476c` | Absent |
| `security/offline-ai/provision/review_wolfi_image.py` | `a8f6c44c625e` | Absent |
| `security/offline-ai/provision/wolfi-image-review.json` | `2006d3cd885a` | Absent |
| `security/offline-ai/provision/wolfi-inventory.txt` | `b9e2c71f4698` | Absent |
| `security/offline-ai/provision/wolfi-packages.sha256` | `719f7b694580` | Absent |
| `security/offline-ai/scripts/scan_hosted_sast.py` | `33ebe706e21a` | Absent |
| `security/offline-ai/scripts/scan_opengrep.py` | `10ad3bfacc84` | Absent |
| `security/offline-ai/scripts/summarize_policy_test_failures.py` | `df978b3e83d7` | Absent |
| `security/offline-ai/tests/test_scan_opengrep.py` | `e309ea44c9ba` | Absent |
| `tests/test_offline_gitleaks_image_candidate.py` | `6a7e7dfc9bc1` | Absent |
| `tests/test_offline_policy_export.py` | `f01a9974a2ca` | Absent |
| `tests/test_review_wolfi_image.py` | `7a8af5f36541` | Absent |

## Remaining gates and ownership

- [#246](https://github.com/edithatogo/repository-standards/pull/246) received
  the dictionary-key and broker deadline corrections and their source tests.
  Source head `f31f1c2c7265e5f5f6657432e9a541c645300525`; receiving commit
  `4c0109ad019f1df03eb64403564576bd35e178ad`. The receiving-check status is recorded separately
  in #246; no fresh runtime acceptance follows from this reconciliation.
- [#159](https://github.com/edithatogo/repository-standards/pull/159) retains
  the distinct image and package reconciliation. Do not copy older image
  locks, reviewed exceptions, or scanner pins into the accepted policy.
- The Innovate hosted experiment and historical evidence remain available in
  the original PR body and [original track record](https://github.com/edithatogo/repository-standards/blob/104ba988738724de20bc88972f39b9a2bbbd7f3f/conductor/tracks/offline_ai_security_rollout_20261111/index.md).
  The owner must reconcile the still-relevant experiment-only sources,
  select the current immutable image and policy, independently qualify
  actual target inventory, parser completeness, vulnerability/rights
  disposition and network-denied execution before restarting a canary.
- No change to required checks, scanner gates, consumer pins, permissions,
  runner labels, model acquisition, release or enforcement. The ordinary
  documentation/source checks can validate this receipt, but cannot qualify
  any of those operational conditions.

Keep #152 draft. Do not treat removal of the old canary from the proposed diff
as a passing scanner result. Do not merge or close the held experiment solely
because conflict markers are absent. The original first parent is the
recovery source; a later increment must explicitly admit each remaining
necessary experimental change against then-current main.
