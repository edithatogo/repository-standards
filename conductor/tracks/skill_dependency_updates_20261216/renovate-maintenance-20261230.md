# Renovate validation maintenance — 30 December 2026

Status: implemented and locally qualified on Linux; independent review, fresh
hosted checks and protected receiving remain pending. This follow-up belongs to
`skill_dependency_updates_20261216`. The completed historical feature and its
receiving records retain their original scope. The
[structured record](renovate-maintenance-20261230.json) binds the source and logs.

## Original failure and ownership

The received base is
[`a4e9b02632aab16a77fdea5474c763414588099a`](https://github.com/edithatogo/repository-standards/commit/a4e9b02632aab16a77fdea5474c763414588099a).
Fresh provider observations found only the separately held PR #794 open and no
competing Renovate-validation candidate. Its original
[skill-updates job](https://github.com/edithatogo/repository-standards/actions/runs/52632327844/job/162873571517)
passed strict configuration validation and 27 native tests, then failed the
unchanged `npm audit --audit-level=low` gate. The installed Renovate 45.38.0
selected tar 8.1.5. Advisory `GHSA-2h56-6pjq-xv8m` produced two low-severity
dependency records; tar 8.1.6 is the first fixed release identified by the
advisory metadata. The original provider log is retained; an original standalone
audit JSON artifact was not available.

The failure belongs to the unchanged validation dependency graph, rather than
PR #794's privacy-source changes. This prerequisite has a separate receiving
boundary. PR #794 must adopt its received commit before renewed qualification.
Starter distribution maintenance remains a separate work package.

## Maintained package and bounded correction

The official stable
[Renovate 45.59.1 release](https://github.com/renovatebot/renovate/releases/tag/45.59.1)
was published at `2026-12-29T21:59:11Z`. Its tag resolves to source commit
[`86254d4bac9c2b708e2f7099aef38286a2d9993b`](https://github.com/renovatebot/renovate/tree/86254d4bac9c2b708e2f7099aef38286a2d9993b).
The declared dependencies, engines and licence match the npm metadata after
resolving that source's own pnpm workspace catalogue. The npm metadata does not
publish a `gitHead`; this comparison is not an independent source rebuild.

The native lock update selects Renovate 45.59.1 and its own tar 8.1.12 dependency,
with no tar override. All 61 changed lock records are retained in the review
packet, including upstream dependency updates and metadata-client deduplication.
Both metadata callers now resolve gcp-metadata 9.3.0 and gaxios 8.4.0. Removing
the unused override for the retired metadata 8 path leaves the generated lock
byte-identical. Version assertions now describe the actual maintained graph;
additional assertions reject a remaining old path and check both callers'
resolution. Both callers retain their real JSON-response and HTTP-error tests.

The Yarn provenance consumer version is rebound only after checking the exact
caller bytes, sole runtime importer, upstream requirement and exports. The
caller digest remains
`sha256:9442500d0763946c28d36e7c7d4bea7c3c0dd67e479dba34364c5263dc8317e0`.
All 125 captured original-package observations, parser implementation, source
attribution and the version/caller/importer qualification guards remain intact.
The literal deletion adapter, sole mover caller and source-identity checks are
unchanged. Its existing boundary fixtures run only after asserting that the
private replacement is installed.

The frozen install uses Node 24.24.0 and npm 11.21.3 on Linux x86_64. Node satisfies
the package's `^24.22.3 || ^26.13.1` engine. Installation keeps lifecycle scripts
disabled; only the existing explicit RE2 native build is enabled. The final
manifest and lock remain byte-identical across that installation.

Both npm archives match their published and locked SHA-512 identities. After the
final frozen install, 3,211 Renovate files and 382 tar files match their complete
regular-file archive inventories. Renovate retains `AGPL-3.0-only`; tar retains
`BlueOak-1.0.0`. The 528 lock records have corresponding locally installed
manifests, and the graph introduces no new declared licence types. This is a lock
and package-manifest inventory, not a complete built-artifact SBOM or new legal
approval. Fifty-six received control paths, including adapter implementations,
manager tests, workflow, update policy, APM inputs and npm CLI distribution, are
byte-identical to the received base.

## Preserved execution history

| Attempt | Strict config | Native contracts | Audit |
| --- | --- | --- | --- |
| Original hosted job, old locked graph | Passed | 27 passed | Failed: two low dependency records for one advisory |
| First local package update | Passed | 24 passed, 3 failed | Passed: zero reported vulnerabilities |
| Reviewed version/graph bindings | Passed | 27 passed | Passed: zero reported vulnerabilities |
| Final frozen install and explicit RE2 build | Passed | 27 passed | Passed: zero reported vulnerabilities |

The three initial local failures were the old direct metadata-version assertion,
old client-version assertion and explicit Yarn consumer-version review guard.
They are retained as failed observations. The subsequent review established the
new graph and unchanged adapter caller contract before rebinding those versions;
no case or qualification guard was removed. All native attempts have zero skips
and cancellations. The audit's existing `http-proxy` environment-option warning
is retained separately from its successful exit code.

The final exact-base preflight receipt accompanies the frozen candidate. Local
results do not substitute for the authoritative hosted full policy suite and
other required gates. A zero audit count is only the observed advisory response
for this graph; adapter provenance and functional checks remain required.

The first preflight correctly rejected the historically completed track status
with two new open receiving tasks. Its failure is preserved. The existing track
is reopened for this maintenance follow-up; the previous completion scope,
date and hosted reception remain in `historical_completion` and their original
receipts. Only this track's entry from the canonical view generator is applied
to `conductor/tracks.md`, preserving the other entries and historical narrative.

## Receiving requirements

- Independent panel inspection of the actual diff and original evidence.
- Fresh exact-candidate `skill-updates` execution and all applicable repository
  policy, security and privacy checks.
- Ordinary protected merge, receiving-tree verification and Conductor receiving
  reconciliation before PR #794 adopts this prerequisite.

The update changes only the isolated validation installation. It does not operate
the hosted Renovate service, qualify other operating systems, alter the Starter
distribution or change scanner/admission controls. Historical failures and the
separate Starter qualification hold remain in force.
