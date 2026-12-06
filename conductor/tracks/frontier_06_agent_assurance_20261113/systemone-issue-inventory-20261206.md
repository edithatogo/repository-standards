# Native issue-intake inventory and retrieval — 6 December 2026

Refs #192/#76/#332/#334/#347; F01/F03/F06 D02 operational observation.
Receiving main e1f28147acd9b0c4cde94e87b32bc9e3a1153dee includes the
qualified loopback HTTP and anchor-publication rehearsals and disjoint F03
stack lifecycle and F06 validator. This increment does not further extend
their synthetic infrastructure. It advances the real issue-acquisition and
lexical retrieval gap independently of model or NAS access. No paid route,
provider credential or actual inference.

## Actual discovery and boundaries

Read-only GitHub connector reconnaissance of the fixed public repository
1318044577 reported 63 open items: 58 issues, 5 PRs, both canonical tracker
numbers present. This single preliminary observation was not the two-pass
qualified collector. At least one issue body exceeded the existing
16 KiB input bound. Do not report these preliminary counts as a stable
snapshot or candidate-retrieval performance.

The collector reuses the existing bounded gh GET transport and canonical
tracker mapping, not a second issue queue or writer. Fixed repository
identity and public/nonarchived/default-branch checks; maximum 200 open
items including PRs. Two independently read paginated inventories,
bracketed by three matching provider count reads; exact page sizes,
empty sentinel for a full page, unique IDs/numbers, scope and update
identity. Relevant title/body digest and byte-eligibility projection
must agree across both passes. A count/content race, malformed rows,
response limit or unavailable transport holds all aggregate metrics.
No claim of atomic snapshot or complete semantic classifications.

Size checks mirror D02's 1024-byte title, 16 KiB target and 4 KiB candidate
body bounds. Oversize issues are counted, not silently truncated. Rank at
most three candidates per size-eligible target: identical nonempty raw
title/body, normalized title equality, then ASCII title token Jaccard
>= 1/2 with at least three shared non-stopword tokens. Stable score and
issue-number tie breaks; PRs and self excluded. This is candidate
retrieval, not duplicate truth; never infer parent/child intent, close
issues, clear privacy or authorize model requests. The existing
tracker_preflight and classification gates remain unchanged. Lexical
retrieval may miss paraphrases, multilingual titles and body-only
matches; measure recall against an independent cohort before relying on it.

The main-only path-limited push/manual canary uses read-only contents,
issues and PR permissions; no secrets other than the scoped GitHub
read token, no public raw issue text, no provider call, label, comment,
closure, scheduler or model. The 90-second collection deadline and
8 MiB per-response cap reuse the bounded transport. Private projections
exist only in memory; publish fixed aggregate counts/holds, never
titles, bodies, per-issue IDs, hashes or candidate maps. Initial live
qualification requires actual main run and artifact readback. No
admission or new model/writer lane.

## Validation

Local test-first RED: missing module. GREEN seven focused unittest
methods, rerun on the staged source in 0.018 s, Python 3.13.5; compileall
passed. Exact source and test Git blobs
ef32651e8b02341b2eb40a59058c4ea55762cd64 and
3029841ce38f548ecc6e8da64d31650f939211e6. Tests use a fixture provider
and cover stable and changed inventory, duplicate/wrong identity,
boundary pagination, oversize counts, bounded deterministic candidate
ranking, and sanitized failure. No local full checkout or actual gh
execution asserted. Fresh hosted Python 3.15.2 policy, independent
review and actual receiving-main canary required.

Next: qualify retrieval against independently adjudicated candidate
sets and connect private per-issue observations to an admitted local
D02 lane only after privacy and scope evidence. Actual hosted
d1.3-ultra dispatch, calibrated decisions, production anchor storage
and all writes remain held. Vercel budget/routing reads were denied,
and its soft caps are not hard per-request ceilings; no expenditure
or permission change.
