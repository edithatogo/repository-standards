# Native transport receiving — 30 December 2026

[PR #799](https://github.com/edithatogo/repository-standards/pull/799) received the
central immutable transport prerequisite through ordinary branch protection.
The original inert native transport and wheel canaries passed, and the original
provider archives, payloads and receipts were verified. F05 and
[issue #761](https://github.com/edithatogo/repository-standards/issues/761) remain
open. This record does not approve native releases or production support.

The [structured record](native-transport-receiving-20261230.json) binds the
original packets and independent reviews. The
[local implementation record](native-artifact-transport-20261230.md) remains an
unchanged historical checkpoint, including its then-pending acceptance and
original failures. This new documentation candidate still requires its own
independent review, exact-candidate hosted checks and protected receiving.

## Source identity and receiving

| Identity | Immutable value |
| --- | --- |
| Final candidate head | `1cf3148fc142b97d4b97fbf65c3049c8d10936a2` |
| Actual hosted tested merge and reusable-workflow source | `beb95477d234c3515508e2b48ba6f34d24b22e8f` |
| Received commit | `4350153a8f0fb264da1c17a428c4b3610b6d1ec4` |
| Received parent | `dc1e1c1a673b05ea7fbf5dfb07c62a309b0553e0` |
| Identical reviewed, tested and received tree | `cf7655a70ef93f408036f5be770a57da5d2a7506` |

All nine received source paths match the reviewed candidate. The strict active
ruleset `29688322` required `policy-gate`, `Analyze (actions)` and
`Analyze (python)`; all succeeded before receiving. No bypass, permission
expansion or requirement change was used. The PR became ready at `00:27:48Z`;
the commit's committer date is `00:28:07Z`, while the provider's PR merge time
is `00:28:08Z`. The owner deleted the completed branch at `00:28:11Z`, confirmed
by its timeline event and a separate absent-ref response. These are distinct
provider observations on 30 December 2026 UTC.

Independent source review covered architecture, defensive security, contracts,
regression evidence and preservation of the wheel path. A separate integration
review checked the actual nine files on received PR #794. Before receiving,
the integration owner independently retrieved all four canary archives and
verified the original receipts and inventory members. The provider collector
also authored the transport implementation; its byte checks are not counted
as a new independent code review.

## Original same-run transport evidence

[Run 52644509772, attempt 1](https://github.com/edithatogo/repository-standards/actions/runs/52644509772)
passed all six build/contract/verification jobs. Its provider head is the final
candidate above, and both receipts identify actual standards source
`beb95477d234c3515508e2b48ba6f34d24b22e8f`. Numeric IDs, repository ID
`1318044577`, run, attempt, original provider ZIP digests and independently
supplied payload identities agree.

| Original artifact | Provider ID | ZIP bytes | Verified contained material |
| --- | --- | ---: | --- |
| Native fixture | `18196438610` | 310 | `sec21_native_fixture.tar.gz`, 146 bytes |
| Held native receipt | `18196448497` | 725 | Original `transport-receipt.json` |
| Existing wheel fixture | `18197770045` | 469 | `sec21_canary-0.1.0-py3-none-any.whl`, 717 bytes |
| Wheel evidence | `18195364679` | 6,503 | Original receipt and three metadata-inventory formats |

The native provider ZIP SHA-256 is
`47da97819b9cffcafbddae7165d184b576ad9f1ba847a3b41fb93e2219e5a4cc`;
its contained archive SHA-256 is
`13b9b193cc3be7314fbd451183819f013e1e232bf31e58a91dd9175f0e05103c`.
The original held receipt reports `transport_verified` and
`github_hosted_transport_only`, with native members and inventory completeness
unverified, attestation unverified, support unapproved, publication/write
unauthorized and `slsa_level_claim: none`. The known 53-byte `inert.txt` member
was inspected in memory; no payload code or binary was executed. Hosted
qualification covers this tar.gz fixture. ZIP retains its local test evidence
without a hosted ZIP observation. The earlier local compressed fixture was
151 bytes; equality or cross-environment reproducibility is not claimed.

The wheel provider ZIP SHA-256 is
`dc18cef03385270b4c3500c8b672273c55ef06b1d24e0623fb00f90764d152d6`;
its wheel SHA-256 is
`e23c1cfbd1e18781f9fc4e3e45e20ea692fba60749b7c5a535a8a991e31af713`.
Three member digests and three inventory-format digests match the originals.
The inventory identifies one fixture package and is explicitly limited to
verified wheel metadata; dependency and runtime completeness remain unknown.
The wheel was neither installed nor executed by the collector.

The received canary workflow triggers on `pull_request` and `workflow_dispatch`,
not on receiving pushes. No receiving-push native/wheel canary ran or was
dispatched. Exact tree and workflow/dependency equality preserve applicability
of the original successful execution; the record does not relabel it as a run
using the later received `4350153a` source pin.

## Qualification and retained failures

| Dated checkpoint | Workflows | Jobs | Check runs |
| --- | --- | --- | --- |
| Frozen draft qualification | 12 success, 1 zero-job startup failure | 29 success, 7 skipped | 30 success, 7 skipped |
| Candidate after ready | 12 success, 3 zero-job startup failures | The additional failed runs produced no jobs | Original check history retained |
| Receiving main | 13 success, 1 skipped, 1 failed | 30 success, 7 skipped, 2 failed | 30 success, 7 skipped, 2 failed |

The draft policy [run 52644509696](https://github.com/edithatogo/repository-standards/actions/runs/52644509696)
and receiving policy [run 52645980762](https://github.com/edithatogo/repository-standards/actions/runs/52645980762)
each selected 5,079 tests across 385 modules on Python 3.15.1, with 154 explicit
skips and zero failures, errors, crashes or timeouts. Each ran the 19 native
transport tests successfully without skips. These overlapping executions are
separate observations, not independent samples or additive unique-test counts.

Receiving Conductor checks passed 16 runtime tests, 12 view tests, 27 Renovate
contracts and the unchanged low-threshold audit. Privacy reported Gitleaks
0 detected/0 reviewed/0 blocking and Presidio 9 selected/9 scanned with no
advisory, blocking or skipped finding. Existing source-quality advisories and
nonblocking security findings remain in the original reports.

Coverage binds 247 policy-source files to the actual tested source at each
checkpoint: 46,114 of 54,192 lines and 15,886 of 20,240 branches. The common
XML SHA-256 is
`c9f438f157d431fa9c52308a7435a3543cca33e892489202a479ed3ad6cb51bd`.
The publisher reported processing queued; completed external processing was
not independently observed. This is policy-code coverage, not native release
or physical-platform evidence.

Startup failures `52644509623`, `52645931862` and `52645926337` remain failed.
Their annotations were not inspected. The established policy restriction for
two older PR #794 events is not inferred to explain these runs. The historical
test-first, import, inspection-helper and Conductor-origin preparation failures
remain preserved. No cancellation was observed in these terminal checkpoints.

Receiving Starter [run 52645980771](https://github.com/edithatogo/repository-standards/actions/runs/52645980771)
failed its Node and documentation jobs on the unchanged upstream advisory
monitor. The separate [nine-ID observation](../template_consolidation_20261212/starter-advisory-pr799-receiving-20261230.md)
binds both original archives and preserves the earlier two-, four- and six-ID
observations. Ordinary npm audit zero does not clear that monitor. No dependency,
admission, threshold or test was changed to alter these results.

The frozen hosted packet contains 150 files, 29 original executed-job logs and
13 verified provider ZIPs. The receiving packet contains 183 files, 32 original
executed-job logs and 19 verified ZIPs. Its manifest SHA-256 is
`5694fe9bc68e7710e711338c42b84bdff48e39e462264b142b3e5c8cf6c105c1`;
the hosted manifest is
`b9095bf0c839ea28921b0109c0b99e2f2db66f29e6386e31642071b618778a51`.
Original logs, provider timestamp anomalies and legacy empty pending-status
responses remain intact. The structured record supplies further receipt hashes.

## Remaining acceptance

Actual native consumers still need per-target transport, member/profile and
aggregate reconciliation, complete built inventories and licence review,
authenticated provenance, independent rebuild evidence, minimum-runtime and
package lifecycle qualification, and owner-controlled support and publication
acceptance. The native profile's real-release gates remain open; this one inert
transport prerequisite does not satisfy them. No SLSA level is claimed.
