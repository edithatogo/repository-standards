# Starter nine-ID receiving observation, 30 December 2026

The unchanged Starter monitor failed again in receiving-main
[run 52645980771](https://github.com/edithatogo/repository-standards/actions/runs/52645980771)
at source `4350153a8f0fb264da1c17a428c4b3610b6d1ec4`, tree
`cf7655a70ef93f408036f5be770a57da5d2a7506`. This is a separate dated observation.
The original [two-ID assessment](tar8-compatibility-20261230.md),
[four-ID checkpoint](starter-advisory-receiving-20261230.md) and
[six-ID PR #794 observation](starter-advisory-pr794-receiving-20261230.md)
remain byte-identical. The [new record](starter-advisory-pr799-receiving-20261230.json)
binds the original evidence without treating this count as permanently current.

| Observation | Original identity/result |
| --- | --- |
| Node job | [162919259982](https://github.com/edithatogo/repository-standards/actions/runs/52645980771/job/162919259982), failed |
| Docs job | [162919260071](https://github.com/edithatogo/repository-standards/actions/runs/52645980771/job/162919260071), failed |
| Other Starter jobs | Six successful |
| Advisory artifact IDs | Node `18197176785`; docs `18198085149` |
| Each original ZIP | 2,661 bytes, SHA-256 `sha256:2d4e55c6f30806bc2dda46c9cea1489170ceaf2ccfce4157754061b3c4fc6a88` |
| Each JSON member | `npm-upstream-advisories.json`, 9,802 bytes, SHA-256 `sha256:50df4a6ae52c3fd8657f44bd903fef28417975dfac72b91303c393ee5c39cc1c` |
| Response comparison | 31 records; all 28 prior records unchanged; three added, none removed |
| Reviewed identities | All 22 existing canonical record hashes still match |
| Unreviewed at this observation | Nine; zero new admissions |

Both original archives and their JSON members are byte-identical, with distinct
provider artifact/job identities. The additional records are
[GHSA-8282-h5g3-523j](https://github.com/advisories/GHSA-8282-h5g3-523j),
[GHSA-844h-fxvq-x544](https://github.com/advisories/GHSA-844h-fxvq-x544) and
[GHSA-p4w4-63wp-74wq](https://github.com/advisories/GHSA-p4w4-63wp-74wq).
All six previously observed IDs remain in the response. The unchanged monitor
fails after ordinary npm audits report zero; those audit messages do not prove
coverage of any newly observed record in the private distribution.

The original provider metadata binds artifact size/digest, run and source before
the bounded JSON members are read in memory without extraction or execution.
The immutable npm CLI subtree is still `c210109ce129657b15fb68923fd65ea5ac3d004b`.
The source lock, private distribution, existing reviewed-record manifest,
no-init boundary, monitor and ordinary qualification requirements are unchanged.
The 183-file original receiving packet is bound by the JSON record; its other
F05 transport-receiving conclusions remain separately owned.

The existing distribution owner must adjudicate applicability and a supported
correction for the records in this observation, then satisfy the unchanged
source/licence, audit, original-identity monitor, ordinary CLI/stream/generated-
Starter, independent-review, exact hosted and protected-receiving gates. The
rejected tar8 compatibility experiment and private donor, no-init retirement,
owner-operated retirement and offline-deployment requirements remain open. No
package or audit campaign, vulnerability reproduction, admission, upstream
submission or new native transport execution was performed for this record.
