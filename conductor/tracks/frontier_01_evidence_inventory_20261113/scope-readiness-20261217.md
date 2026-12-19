# Scope and current-evidence follow-through — 17 December 2026

This is the current F01 follow-through record. Earlier credential failures and
two-repository checkpoints remain historical evidence. The track remains open;
neither a successful audit nor this reconciliation is a compliance certificate.

## Received operational baseline

The owner approved the existing read-only audit App's installation across owned
repositories. Workflow-issued tokens remain restricted to the explicit current
283-repository allowlist. The installation can cover future repositories; the
allowlist does not automatically add them. Existing read permissions and token
verification/revocation remain unchanged.

[Run 49823321162](https://github.com/edithatogo/repository-standards/actions/runs/49823321162)
received the earlier source correction at
`ff63c0a7bf3df475db9d1b44baf63d7998852826`. The subsequent successful
[run 49895769882](https://github.com/edithatogo/repository-standards/actions/runs/49895769882)
used current baseline `6464bcf72b2af6f1dd012899fea166ada92e4079`, generated its
public receipt at **2026-12-16 20:25:17 UTC**, and published to the existing
[issue #16](https://github.com/edithatogo/repository-standards/issues/16).
Its recorded expiry is **2026-12-16 21:27:00 UTC**. Later reading or republishing
cannot extend that deadline. Artifact `17045696856` contains the public aggregate;
the private collection remains within the existing ephemeral boundary.

| Baseline denominator | Observed count |
| --- | ---: |
| Credential-visible owned repositories | 283 |
| Private repositories within that observation | 116 |
| Active non-fork, non-archived, non-disabled repositories | 193 |
| Repositories outside that registry eligibility definition | 90 |
| Registry-matched observations | 182 |
| Unmatched observations across the full audit scope | 101 |
| Known unavailable registry entries | 1 |

The audit scope includes forks and inactive repositories; the registry declares
an active non-fork scope. Before the added cross-tabulation, **101 unmatched does
not mean 101 eligible enrollment candidates**. At least 11 eligible repositories
are unmatched, but the exact intersection is not recoverable from the original
aggregate totals. Current metadata, rather than stored visibility or a guessed
subtraction, must determine that partition. No identities of new private
repositories are added to public source or artifacts.

## Work-package acceptance

The implementation adds deterministic, aggregate-only scope classification and
clear evidence-age reporting within existing F01 ownership. It preserves raw
unmatched/control counts, old evidence compatibility, existing TTLs, credential
scope, the daily collection cadence and all writer gates. The separate Conductor
wrapper reports commissioning prerequisites without implying model execution or
private runner admission.

Source qualification, independent review and actual receiving evidence must be
recorded here after they complete. A generated fixture or a local source test
does not establish that the new classification has run against the live estate.

## Remaining acceptance conditions

- Qualify the new report on receiving main and verify its actual aggregate
  partitions, checksum/provenance and bounded issue publication.
- Keep evidence expired after its immutable deadline until a fresh collection
  succeeds; preserve failed, unknown and not-applicable control distinctions.
- Classify eligible unmatched candidates before proposing registry enrollment.
  Private identifying proposals need the existing protected operator-store
  contract, rather than a public registry append or an opaque placeholder.
- Verify producer attestation independently before claiming that acceptance.
- Complete the native lifecycle lineage canary and the separately owned
  enforcement/provider gates; observations grant none of those authorities.
- Archive F01 only after its full specification's acceptance conditions pass.
