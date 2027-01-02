# LIB04/LIB05 — selective Octokit and shared schema compilation

The owner directed selective Octokit use and standardization of existing schema
validation. This continues AM-WP2/3. The mutable status, ownership, qualification
and receiving links are in `metadata.json.library_replacements.LIB04` and `LIB05`.
One integrator writes the overlapping paths; independent reviewers are read-only.

Baseline main: `3be0fd8c0532acd27d11051b8141359d2053f48e`.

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

Three source contexts require separately received producer renewal: the
local-agent workflow prerequisite, the estate-evidence source binding and the
research renderer prerequisite. Review the exact changed source and actual
native findings, retain the previous decisions, receive the producer, then
adopt its immutable revision in the implementation candidate. The delegated
activity helper is also an exact prerequisite. Scanner rules, thresholds,
enrollment, runtime permissions and receiving controls retain their contracts.

Qualification requires complete/failed observation fixtures, dialect/reference
and nonmutation tests, existing semantic suites, native enforcement, full
policy, independent review and exact received tree readback. Historical failures
and superseded attempts remain evidence. Source changes do not establish model
effectiveness, consumer rollout or comparative frontier acceptance.

## Sources

- [github-script release](https://github.com/actions/github-script/releases/tag/v9.0.0)
- [Pinned action metadata](https://github.com/actions/github-script/blob/3a2844b7e9c422d3c10d287c895573f7108da1b3/action.yml)
- [Pinned implementation](https://github.com/actions/github-script/blob/3a2844b7e9c422d3c10d287c895573f7108da1b3/src/main.ts)
- [fastjsonschema dialect/default behavior](https://horejsek.github.io/python-fastjsonschema/)
