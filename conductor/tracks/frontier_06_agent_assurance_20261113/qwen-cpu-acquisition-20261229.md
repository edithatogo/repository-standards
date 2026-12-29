# Qwen CPU acquisition receiving record

Date: 29 December 2026. Existing owners: F03/F06 SM03 and SM08.

Status: **Native scorer and acquisition diagnostics received. Two execution
attempts stopped during asset acquisition before model execution; the second
identifies the small-file redirect failure.**

## Received source

[PR #750](https://github.com/edithatogo/repository-standards/pull/750) received
the independently reviewed scorer, bounded controller and authored functional
condition at `1220816902d14e24bb2efeb5431b1d2c316af32c`, tree
`de3894a044916328698d942b1e7d4e4b90b1a87d`. The final head
`d2e102d4897d532dcbfed62b762e332f0c3579fd` settled all 45 receiving checks:
34 successes and 11 intentional skips. Required policy and Actions/Python
CodeQL checks passed. The
[hosted policy job](https://github.com/edithatogo/repository-standards/actions/runs/52447581080/job/162245498614)
passed all 349 modules: 4,533 tests, 125 skips, zero failures or errors.

The earlier source-check failure for four test-only temporary paths remains in
its original run. The reviewed correction uses temporary directories owned by
the tests. No production guard or finding baseline was weakened. The local
full-suite failure caused by unavailable socket creation is also retained;
the independent hosted full suite subsequently passed.

## First native workflow observation

[Run 52448309695](https://github.com/edithatogo/repository-standards/actions/runs/52448309695)
was a public manual dispatch on the received main revision, attempt 1, with
`execute_native_canary=true`. Offline guards passed. The native job installed
and verified the exact 42-distribution wheel closure and Python 3.12.16, then
stopped with `asset_acquisition_failed` before launching the worker service.

The retained worker receipt has `status: not_started` and `phase: reserved`.
The summary retains `actual_native_observed: false`; no model response or
supervisor receipt exists. The source orders complete asset verification
before service launch. This run supplies no native scores, model-weight byte
verification or ranking-quality observation.

Original artifact `18114226822`, `qwen-reranker-evidence-52448309695-1.zip`,
contains 187,657 bytes. Its ZIP SHA-256 is
`68719073fd74fa09d635eb8465b441b3fefca064ca6d7052161d02fb4e05bf88`.
Independent review verified the original archive and every member named by its
manifest, together with the installed-package metadata and source bindings.

## Acquisition diagnosis and correction boundary

The first controller discarded curl diagnostics and wrote its acquisition
receipt only after all six files succeeded. The artifact therefore cannot
identify the failed asset, curl exit code or HTTP status. It cannot establish
the historical transport cause.

The Qwen download subprocess retained only `PATH` and `LANG`, whereas the
successful producer acquisition inherited its transport environment. A narrow
correction can preserve runner proxy and CA settings without inheriting model
credentials or a curl configuration file. Incremental per-asset receipts must
retain bounded numeric process/HTTP outcomes and integrity results, including
the first failure, without raw error messages, environment values or redirected
URLs.

The frozen model revision, six-file sizes and digests, condition, fixture,
runtime lock, HTTPS verification, aggregate acquisition deadline, zero retries,
CPU/memory limits and isolated worker network remain authoritative. A later
run must retain its own source and original evidence; it cannot convert this
failed observation into a pass.

The separate Liquid eight-request/100-answer condition and D03 collection
requirements remain unchanged. Actual model execution, authored functional
qualification, independent task quality and operational admission are distinct
states. SM03 and SM08 remain open.

## Diagnostic receiving and second observation

[PR #752](https://github.com/edithatogo/repository-standards/pull/752) received
incremental acquisition receipts at `d0b0b54988eee4b84d6c5342cd1bdf2c12909197`,
tree `0bc8519a728c196b1850f153b04bf3d212808a08`. All 30 source checks settled:
23 successes and seven intentional skips. The full hosted policy gate passed
350/350 modules and 4,557 tests, with 125 skips and zero failures or errors.

[Run 52450747874](https://github.com/edithatogo/repository-standards/actions/runs/52450747874)
used that received source, public manual dispatch and attempt 1. Its retained
acquisition receipt identifies `generation_config.json`: curl exit 63 and HTTP
307 under the exact 214-byte limit. The preceding `config.json` transfer passed
its 727-byte/hash checks with HTTP 200. Two files were attempted, one verified,
and the remaining four were not attempted. No allowlisted proxy or CA environment
settings were present to inherit. The worker remained reserved/not started, so
no native forward ran.

Original artifact `18115346439`, `qwen-reranker-evidence-52450747874-1.zip`,
contains 188,626 bytes. Its ZIP SHA-256 is
`b4fb60da9efa03f8166a027ebd84a3ea6e82aee67cea78f342780a7670e5d4e1`.
The original archive and all ten manifest-listed members pass size/hash checks.
This new observation identifies the current failure; it does not retroactively
add missing transport evidence to the first run.

The route correction uses the immutable raw endpoint for manifest-listed
Git-managed files, preserving resolve for LFS-backed assets. It retains every
asset's exact transfer limit and final byte/hash verification, the original
180-second aggregate deadline, no retries and all worker limits. A fake-process
regression models the rejected small-file redirect and verifies that both
LFS-backed files still resolve through their original route. This is a source
correction; successful hosted acquisition and native scoring remain unobserved.
