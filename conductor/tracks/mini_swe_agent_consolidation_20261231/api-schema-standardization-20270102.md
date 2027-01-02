# LIB04/LIB05 — selective Octokit and shared schema compilation

The owner directed selective Octokit use and standardization of existing schema
validation. This continues AM-WP2/3. The mutable status, ownership, qualification
and receiving links are in `metadata.json.library_replacements.LIB04` and `LIB05`.
One integrator writes the overlapping paths; independent reviewers are read-only.

Baseline main: `3be0fd8c0532acd27d11051b8141359d2053f48e`.
Qualification includes the unrelated received #908 setup-validator update at
`fad5be04f9aa5f9f2b29cda6de45dc2bd3e21b7b`.

## LIB04 boundary

The `route-model-tier/activity` step in `local-agent-maintenance.yml` replaces
shell/CLI payload and pagination handling with the Octokit client supplied by
SHA-pinned `actions/github-script` v9.0.0. This is a newly adopted action with
bundled dependencies, not an existing direct SDK dependency. Its MIT-licensed
release uses Node 24, requiring Actions runner 2.327.1 or newer.

The static `scripts/maintenance_activity.cjs` is loaded from the existing
authoritative `.standards-tooling` checkout at `job.workflow_sha`. It reads
repository metadata and all open-PR pages, preserves the first API-ordered
`agent/maintenance-` candidate, and emits the same five outputs only after
complete valid observations. Genuine empty results remain distinct from failed
or malformed responses. Requests have a 15-second timeout, two configured
retries with explicit exempt statuses, the existing overall job timeout, and
fixed value-free errors. Permissions, routing, publication and Python
`_github_api.py` remain under their existing contracts.

## LIB05 boundary

`scripts/_schema_validation.py` is the single production fastjsonschema
compilation boundary for eleven callers. It accepts already parsed
repository-owned schemas, compiles with `use_default=False`, checks supported
schema positions and prevents transport. External-looking references resolve
only through a caller-supplied fixed mapping of local documents. Parsing,
caller caches, fixed errors, source/digest/freshness checks and semantic
authorization rules remain with each existing caller.

The native dialect is Draft-07. Newer-declared schemas are admitted only for
the explicitly qualified common subset, including `$defs` JSON-pointer
targets; this does not claim full Draft 2020-12 support. Unsupported keywords,
newer `$ref` assertion siblings and incompatible tuple semantics are rejected.
Property names and ordinary literal values remain data. String-valued `$ref`,
`$id` or legacy `id` inside literal dictionaries is explicitly unsupported:
the pinned engine's resolver and diagnostic expansion otherwise treat them as
schema references or identifiers. The guard covers all non-schema positions,
including malformed annotation values and property-dependency lists.
The native detailed exception mode remains; compact exceptions fail on existing
`const` rules in this pinned version. The shared boundary rejects the unsupported
literal case before compilation, retaining native exception types and caller-owned
public error codes. Existing package/fuzz imports include the helper.

The security-report schema's line-requires-path condition uses equivalent
`if`/`then` keywords so the existing structural engine enforces it. The
work-package schema's newer cardinality features remain outside this compiler;
`work_packages.py` continues to enforce its independently tested unfinished
package limit and retained received history. The isolated Hugging Face lane
retains its existing Draft202012Validator. The policy dependency lock is unchanged.

## Admission and receiving

The initial candidate required three source-context renewals. Owner commit
`503a2d5299e7d8bc8310b76c5f0cef0ed350ccc8` subsequently supplied the same unused-import
cleanup and changed the agent runner to explicit `[bash, "-c", command]` arguments.
That compatible owner change is preserved. Independent review and execution tests
confirm the existing Bash, timeout and guard behavior; it adds no isolation claim.
The complete native scan then removed exactly that runner finding and added none.

Only the estate-evidence source binding and research renderer prerequisite remain
active renewal needs. A narrowed two-record draft was reviewed and passed local
enforcement, but the owner concurrently received the already reviewed original
three-record producer through [#910](https://github.com/edithatogo/repository-standards/pull/910).
Its received commit is `8964dd3fe4b14fb5c4318f0a9ccc9ccc03ddf84e`; the receiving
tree exactly matches reviewed head `662e1a13c02990db0351c8d9025cebaf2d174574`.
The additional renewed runner entry is inactive for the owner's current source.
The other 92 repository decisions and separate `.github` consumer remain unchanged.

Implementation [#909](https://github.com/edithatogo/repository-standards/pull/909)
adopts that received immutable producer and its authoritative catalogue. This
also reconciles the owner's concurrent duplicate digest updates while preserving
both required digest values and the Bash/import changes. The unpublished narrowed
draft remains historical evidence; it is not an adopted catalogue. Scanner rules,
thresholds, enrollment, runtime permissions and receiving controls retain their
contracts. The received producer record retains the original review and entries.

Qualification requires complete/failed observation fixtures, dialect/reference
and nonmutation tests, existing semantic suites, native enforcement, full
policy, independent review and exact received tree readback. Historical failures
and superseded attempts remain evidence. Source changes do not establish model
effectiveness, consumer rollout or comparative frontier acceptance.

## Qualification and measurements

- Independent Octokit and schema source reviews accepted. Seven schema review
  findings were resolved: package/isolated imports, delivery and CI inventories,
  reviewer-source classification, and literal reference/identifier compatibility.
- Final schema/Octokit/receipt/assurance focused run: 112 tests passed. Owner
  reconciliation run: 90 tests passed. Admission/scanner contracts: 32 passed.
- Initial hosted full policy: run `53229072653`, 5,493 tests across 416 modules,
  zero failures/errors and 179 declared capability skips. Local full policy has
  the same count; only the pre-existing Unix-socket environment restriction failed.
- Hosted Octokit observation: run `53229072500`, job `164837564682`, succeeded
  at merge ref `41ae9ecff851f103d0f0b62da70848aa76e8242e` with the pinned action
  and exact helper. This is a live observation, not injected API fixtures.
- Hosted receipt packaging: run `53229072614` binds the new helper in the
  toolchain source inventory and passes all 35 synthetic self-test cases.
- Owner-source native capture: all 778 Python files scanned; 146 observations,
  zero analysis errors/skips, 53 INFO and 93 WARNING. No runner finding remains.
  Renewed-producer enforcement and final receiving evidence are recorded in
  metadata and the linked PR checks for their exact candidate revisions.

Eleven production callers now share one compilation policy. Physical production
source grew by 156 lines, including the 136-line schema adapter, 30-line activity
helper, workflow reduction and owner runner cleanup. Tests, evidence and Conductor
records are counted separately. This change demonstrates consistent enforcement
and maintained API reuse; it establishes no runtime or maintenance-cost saving.
The Python dependency lock is unchanged; the new SHA-pinned action introduces its
bundled Node dependencies. PyYAML remains unchanged.

## Sources

- [github-script release](https://github.com/actions/github-script/releases/tag/v9.0.0)
- [Pinned action metadata](https://github.com/actions/github-script/blob/3a2844b7e9c422d3c10d287c895573f7108da1b3/action.yml)
- [Pinned implementation](https://github.com/actions/github-script/blob/3a2844b7e9c422d3c10d287c895573f7108da1b3/src/main.ts)
- [fastjsonschema dialect/default behavior](https://horejsek.github.io/python-fastjsonschema/)
