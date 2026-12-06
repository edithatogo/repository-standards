# Local reconciler reception and remaining execution gates — 6 December 2026

Refs #323, #192, #24, #69 and F03/F04/F06/F07. Receiving base
e1f28147acd9b0c4cde94e87b32bc9e3a1153dee. The original #323 coordinator
duplicated native proposal logic, kept a competing local JSON attempt state,
executed untrusted consumer tests/packages on the credential-bearing host
and pushed PR branches. Its five open review findings are valid.

## Correction and ownership

Replace that implementation, not merely its default flag, with a local
read-only public-queue operator view. Require an explicit owned public repo
or public owner. Legacy no-scope cron invocation and --apply fail closed;
--dry-run remains a compatibility flag, all invocations are read-only.
Reuse merge_conflict_github discovery, native immutable QueueStore.load,
source_identity and the canonical controller operation_key/disposition.
Enforce GET/read-only GraphQL only. No local checkout, subprocess, package
manager, independent queue/state file, preparation, model, writer or merge.
Read current vetoes before consulting an exact repository/head/base/policy
record. Missing or inconsistent inventory or queue holds; existing attempts
and prepared outcomes are never reset, charged or saved. Recorded results
are advisory and require fresh central revalidation. A read is not an
atomic snapshot or independently verified freshness. Public identities
only; no source, issue bodies, titles, tokens or arbitrary diagnostics.

| Original review | Resolution |
| --- | --- |
| P1 remote writer | Remove push and commit paths entirely. |
| P1 unsafe consumer tests | Remove coordinator test/build/package execution. Existing F04 isolated verification remains mandatory. |
| P1 missing eligibility | Reuse canonical metadata inventory and disposition (draft, fork, changes requested, labels, stale head, unknown). |
| P2 lockfiles | No lockfile is selected or committed. Existing protected-path refusal remains until separately qualified exact manifest/lock regeneration and frozen independent tests, including npm. |
| P2 lost attempts | No local work attempt starts, no shadow state. Existing central exact operation queue is sole preparation/attempt owner; a provider failure cannot reset it or execute a retry. |

This narrows the proposed local worker intentionally. Deterministic native
repair already exists through F03's object acquisition, candidate assembly,
verification and installed launcher. Do not conflate an existing advisory
result with a checked candidate. Actual test execution and lockfile
regeneration remain unimplemented in this coordinator. A durable production
pre-dispatch reservation and independent verifier still precede any future
mutating or executable worker. No owner permission, production write,
automatic merge, agent admission or private estate coverage follows.

## Validation

Local RED was missing replacement module. GREEN eight focused tests on
Python 3.13.5 with reduced local fixtures for the controller/provider
dependencies (not an exact full checkout); compileall passed. Local
source/test blobs 4bd30450ff6fb11ef8423a3655df782ee192e1a1 and
920b803d3db80fdd44acf6db7a1dfafa2e082646. Hosted tests use actual controller
and GitHub modules; full 3.15.2 policy, exact-head review and receiving
checks required. No live API test or NAS deployment is claimed.

## Reconciled next work

The central lane already received stack inspection (#344), F06 exact
head/hunk validator (#320), composed writer-disabled recovery (#333),
metadata diagnosis (#335), native System One attestation (#345),
checkpoint publication rehearsal (#346), and loopback transport (#347).
Keep #192's B/C/D/E acceptance open. #24 still requires scoped App,
F01/F02, provider-side transaction/protection and rollback evidence.
#69 needs independently protected private storage and actual longitudinal
outcomes. #76 still needs verified creation preflight integration and
auditable disposition, not automatic issue closure from lexical similarity.
The next independent implementation is bounded real issue observation and
candidate retrieval (D02), no model or write. The actual d1.3-ultra trial
requires provider version, access, rights/retention, hard spend and latest
anchor evidence; do not add speculative offline gates or use soft caps as
hard ceilings. Preserve #260 and routine inference/admission holds.
