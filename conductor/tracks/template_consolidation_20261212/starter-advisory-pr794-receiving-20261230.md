# Starter six-ID receiving observation, 30 December 2026

The unchanged Node/docs Starter advisory monitor failed in receiving-main
[run 52643224866](https://github.com/edithatogo/repository-standards/actions/runs/52643224866)
at commit `dc1e1c1a673b05ea7fbf5dfb07c62a309b0553e0`. This additional observation
preserves the original [two-ID compatibility assessment](tar8-compatibility-20261230.md)
and [four-ID PR #798 checkpoint](starter-advisory-receiving-20261230.md) byte for
byte. It does not establish a correction or admit any new advisory record.

The [machine-readable record](starter-advisory-pr794-receiving-20261230.json)
binds original provider metadata, both archives and both failed job logs:

| Observation | Original identity/result |
| --- | --- |
| Node job | [162909939763](https://github.com/edithatogo/repository-standards/actions/runs/52643224866/job/162909939763), failed |
| Docs job | [162909939977](https://github.com/edithatogo/repository-standards/actions/runs/52643224866/job/162909939977), failed |
| Node advisory artifact | `18195407753`, 2,461 bytes, SHA-256 `sha256:8e61c9c5038471f4ee9d4f6dbda0c6d451324ef3297769bd8199b909c2d99279` |
| Docs advisory artifact | `18196083102`, 2,461 bytes, SHA-256 `sha256:abf98655a456c00e64be0bdb21497396ecc1c371fa7dc17ca484577764117271` |
| Identical JSON member | `npm-upstream-advisories.json`, 8,899 bytes, SHA-256 `sha256:277f7be1195ca97e1bd957cf637cdb4e239ed9afc538669efab272cae29c85cb` |
| Response comparison | 28 records; all 26 prior records unchanged; two added, none removed |
| Existing reviewed record hashes | All 22 canonical hashes still match |
| Unreviewed records | Six; zero new admissions |

Provider artifact IDs, sizes, digests, run and source identities were verified
before the small original ZIP members were read in memory. No member was
extracted or executed. The original logs show ordinary npm audits reporting
zero vulnerabilities before the separate original-identity monitor rejects the
unreviewed set. That ordinary audit result does not establish private-backport
coverage for newly observed upstream records.

The two additional records are
[GHSA-5mp5-f8vr-fwgg](https://github.com/advisories/GHSA-5mp5-f8vr-fwgg) and
[GHSA-qm2x-gh7j-rqqf](https://github.com/advisories/GHSA-qm2x-gh7j-rqqf).
The earlier four remain:
[GHSA-2h56-6pjq-xv8m](https://github.com/advisories/GHSA-2h56-6pjq-xv8m),
[GHSA-5vw7-xqq4-x9hg](https://github.com/advisories/GHSA-5vw7-xqq4-x9hg),
[GHSA-9pfw-68pj-348w](https://github.com/advisories/GHSA-9pfw-68pj-348w) and
[GHSA-hjrx-998g-jwmr](https://github.com/advisories/GHSA-hjrx-998g-jwmr).
The existing distribution owner must adjudicate applicability and a supported
correction using source evidence. No package, audit or exploit experiment was
run for this documentation observation, and no upstream submission was made.

The complete npm CLI subtree remains `c210109ce129657b15fb68923fd65ea5ac3d004b`.
The private tar distribution, source lock, reviewed-record manifest, monitor,
no-init boundary and ordinary qualification contracts are unchanged. The failed
tar8 stream/API and ordinary npm-pack observations remain valid reasons to
reject an unsupported major-version override. Generated Starter qualification
with that incompatible graph remains unperformed.

The next accepted implementation must provide a maintained npm/pacote graph
with compatible tar APIs, or a separately reviewed compatible correction through
the existing source-reconstruction process. It must then satisfy unchanged
source/licence, audit, monitor, ordinary CLI/stream/generated-project,
independent-review, exact hosted and protected-receiving gates. Private donor,
no-init retirement, owner-operated retirement and offline-deployment requirements
remain open. This new documentation package has its own receiving gates.
