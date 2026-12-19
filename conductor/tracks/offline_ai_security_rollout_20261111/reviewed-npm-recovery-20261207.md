# Exact npm security-update recovery — 7 December 2026 (Australia/Brisbane)

Refs #180, #72, #374, #375, #376. Receiving base `d7dd05bbd832987daa1ad8dc3eabc7312758dd12`. [Policy 146116831841](https://github.com/edithatogo/repository-standards/actions/runs/47660545651/job/146116831841) failed catalogue byte verification and the masked dependency-review check (2,032 tests, one error, one failure, 40 skips); [image 146116831463](https://github.com/edithatogo/repository-standards/actions/runs/47660545653/job/146116831463) refused the stale immutable source reference. Preserve both gates. #375 merged the Hono lead before coherent review.

Generic candidate run 47660545652 cannot qualify these inputs: downloaded archive 15991469231 SHA-256 cfdcb10ba8a105d359e81546144cd9ece9bf7b57f4dbfb4c98016d53421f63be, CRC checked, contained a different 334,446-byte npm lock (SHA-256 81f7bc8420a2ca20780110c049780b84231d2774e463cebe469e2b046298714c) and changed Python candidate. Neither is adopted.

## Exact-input review

[Run 47661814278 / job 146120817710](https://github.com/edithatogo/repository-standards/actions/runs/47661814278/job/146120817710) at `9e2185fbeab9cd83a963bb5657009f08ba87e1f2` passed three existing helper tests, structural lock validation, exact registry metadata checks, native script-disabled npm ci --dry-run and audit (both exit 0) on Node 24.22.3/npm 11.19.1. Exactly two changed paths/overrides versus reviewed `706fb29684978d3b88bcea9103eb37ea92e9c307`: basic-ftp 6.2.4 to 6.2.6 and @hono/node-server 2.1.6 to 2.1.11. 600 retained, 602 unique releases; 598 Linux packages selected; zero reported npm advisories; no scripts executed or node_modules created.

Archive 15992532556 (169,259 bytes) independently downloaded; SHA-256 `971e4e6d597d46cfdf4c07f56fbf291777c2ff11f3a70f493f1c2e237620e065`, all ZIP CRCs and receipt/delta file hashes verified. Receipt SHA-256 `3ed6fc9e4b23af3767b3227f31e7f9cef20a453b1757aef8901157c27eaeaf8b`; delta SHA-256 `dce17b41f7d4a0bdefb3261d3b484836ffe90efd01719e092f9d1d5d016cc20d`. Exact #376 inputs at `f1ee10828129eec8c3ab9e9d9d75711cdbb2d60c`:

| File | Git blob | SHA-256 |
|---|---|---|
| package.json | 4d491263e2917250269fb1b4d0797d6e3a0f1a7c | ea4df77b3237d9bd442807c78da3389dd532c20447512145ad2fc14a35e56054 |
| package-lock.json | 3af1246677aa1b8ad7e4ff684bf3bc587ed90346 | 9af680f5bdde9d6069e853a156d6bd50fc7dc6df9ba7171a49588a9f30a20f83 |

Receive verified preparation evidence in dependency-review and sources catalogue only. Preserve previous review, unchanged Python and reviewed Go inputs, and every security gate. Actual installation, image controls, SBOM/all-layer vulnerability evidence, vulnerability disposition, model, runner and release remain separate.

Extend narrow #374 no-automerge policy to reviewed Promptfoo files without disabling discovery. Local isolated Python 3.13.5 regression reproduced RED (missing rule, 0 != 1), GREEN 1/1. Exact config/test blobs 62cd2e4b07317ba13478c8e91d71b6c0b7c71499 and 34cddec2e3c446aff9e292189e5a49920cff6e4e. Provider effectiveness not yet observed. Follow source commit with direct pin-only descendant. Require exact-head full policy and image checks. No automatic merge or deployment.

## Receiving #376 — 7 December 2026

Merged normally at `37f86d58e02eeaab43f991f985aa01fa1a94b6e9` from exact tested head `92567b81f6c8c4b61fe4cbe9bea1235da1397c46`; all 13 observed checks succeeded. [Policy job 146124117422](https://github.com/edithatogo/repository-standards/actions/runs/47662860526/job/146124117422) ran 2,033 tests: 1,993 passed, 40 existing skips, zero failures/errors. [Image job 146124116278](https://github.com/edithatogo/repository-standards/actions/runs/47662860495/job/146124116278) passed immutable policy selection, all four preparation stages, all eight offline controls, SBOM and vulnerability evidence collection. Archive 15993766529 (16,380,695 bytes), downloaded and independently SHA-256/ZIP CRC verified: `24c96ad0a8014107b61c763e2e67d0802f759b43f904b7f7f0780b4e42cf6022`. Both SBOM and vulnerability receipt member hashes and asset-manifest binding independently verified. Exact policy source `3a620ed41c729b4852ec9eb800fe8c2a664323bc`; image digest `sha256:df1837f7f0cdaa9d6e626687c220b40e9d34de355336f0342b7297d7c007a23d`; qualification.json SHA-256 `0c958347756fec28a41479a0a84e858bbd62eb977046839439bb939f82612719`. SBOM 921 packages, including basic-ftp 6.2.6 and @hono/node-server 2.1.11. All-layer Grype 200 matches (59 High, 71 Medium, 14 Low, 56 Negligible; zero Critical/ignored). Vulnerability review is pending, release and runner not qualified. Scanner network disabled; image not exported. Preserve distinct scope and no deployment. The subsequent cross-spawn probe is a separate execution and may not inherit this image result.
