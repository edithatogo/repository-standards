# Release and source-delivery notes

These notes explain the changes and upgrade consequences of existing component
tags and received source revisions. The tag notes were prepared retrospectively
on 16 December 2026; they were not necessarily available when the tags were
created. This documentation change creates no release, tag, package publication
or consumer deployment.

## Distribution and version selection

Repository Standards distributes reusable Actions, workflows, source tools,
schemas and project starters through this Git repository. Consumers select a
reviewed full commit SHA and the component they adopt. The component's
installation, native checks and receiving contract remain applicable after a
source update. See the [interface reference](interface-reference.md) and
[build evidence](delivered-interfaces-and-builds.md).

The public [release API](https://api.github.com/repos/edithatogo/repository-standards/releases?per_page=100)
returned no GitHub Releases on 16 December 2026. The
[tag refs](https://api.github.com/repos/edithatogo/repository-standards/git/matching-refs/tags/)
contained two privacy-scanner component tags. Dates in their names are version
labels, not independently verified publication timestamps.

| Component tag | Observed target commit | Notes |
| --- | --- | --- |
| `privacy-secrets/v2026.12.12-py3152` | `1b455b4ec8ba66554a1269ae495a1efd17e7dd00` | [Python 3.15.2 component](#privacy-secretsv20261212-py3152) |
| `privacy-secrets/v2026.11.16-py3151` | `5faba2c520775e61d5a7032eda6677ec1c022d21` | [Python 3.15.1 component](#privacy-secretsv20261116-py3151) |

Use the target SHA to review historical contents. For new adoption, review the
current component and its qualifications: an older tag does not contain later
security repairs. Immutable pins require an explicit update to receive fixes.

## Received source through 16 December 2026

This section describes source received through
[`ece689c342512afd7ab6bb92de06a99a2c073f65`](https://github.com/edithatogo/repository-standards/commit/ece689c342512afd7ab6bb92de06a99a2c073f65).
It records a source-distribution checkpoint, not a newly declared component
release. The [five-commit comparison](https://github.com/edithatogo/repository-standards/compare/7a7eb98f4990025a811124fead870a51d6d165db...ece689c342512afd7ab6bb92de06a99a2c073f65)
shows changes since the preceding 16 December baseline.

### Security and dependency changes

[PR #512](https://github.com/edithatogo/repository-standards/pull/512) replaces
privacy-scanner references to a commit outside received repository ancestry
with received revision `c8ca38b069c7388303863fdc2d80080303dca2f9`. The reviewed
19-file scanner source closure is byte-identical to the former pin; this
repairs provenance while preserving scanner rules and exceptions. The finding
is [code-scanning alert #104](https://github.com/edithatogo/repository-standards/security/code-scanning/104).
Current assurance metadata points to that implementation and a separate
[qualification record](../conductor/evidence/privacy-review-qualification-20261216.json),
which distinguishes historical execution from source equivalence.

[PR #516](https://github.com/edithatogo/repository-standards/pull/516) repairs the
locked npm/Renovate tooling graphs and propagates the selected distribution to
generated Node/documentation starters:

- The Renovate installation uses patched dependency paths. Its private Yarn
  parser supplies only the three pure functions used by the reviewed importer.
  Its private literal-path deletion adapter supplies only the reviewed log
  mover's callback contract. A changed upstream caller requires qualification.
- The npm 12.2.3 distribution retains its 416 nonmanifest upstream source files
  and replaces its vulnerable bundled graph with 68 frozen direct dependencies,
  reviewed glob/minimatch replacements and a private tar 7 security backport.
  Native tests cover the retained ordinary npm and tar stream contracts.
- The backport monitor retains the original `tar@7.5.24` advisory identity,
  verifies complete advisory records, reviewed patches and installed bytes,
  and fails on new/changed findings or missing evidence. Package renaming and
  a zero native-audit count are not treated as security proofs.
- Source-checksum and OpenPGP-fingerprint records use explicit algorithm
  prefixes. Reconstruction requires those typed values; readers must preserve
  their algorithm instead of inferring it from hexadecimal length.

The [npm distribution contract](../tooling/npm-cli/README.md),
[backport advisory mapping](../tooling/npm-cli/vendor/advisory-coverage.json) and
[Renovate contract](../tooling/renovate-validation/README.md) identify exact
packages, licences, checks and scope. These are dependency fixes, identified
separately from defects in Repository Standards' own runtime. They affect the
isolated installations and generated projects; they do not update the hosted
Renovate service or a consumer's global npm.

**Upgrade impact:** use Node 26.15.0 for the locked npm distribution and Node
24.24.0 for the isolated Renovate validator. Reinstall with their frozen
commands, including `--ignore-scripts`; Renovate explicitly rebuilds only the
reviewed RE2 native dependency. Run the original-identity backport monitor as
well as native audit and compatibility checks. A changed importer, dependency
version or operating system requires the stated qualification. These narrow
adapters are unsuitable as general upstream-package replacements.

### Conductor and lifecycle changes

[PR #513](https://github.com/edithatogo/repository-standards/pull/513) checks
candidate freshness before reuse and handoff.
[PR #514](https://github.com/edithatogo/repository-standards/pull/514) reconciles
the handoff's receiving evidence and remaining gates.
[PR #515](https://github.com/edithatogo/repository-standards/pull/515) connects
issue-lifecycle claims to native Conductor cycles. These changes preserve the
source, attempt and ownership context across resumable work.

**Upgrade impact:** follow the configuration and private state rules in
[Conductor cycle](conductor-cycle.md) and [issue lifecycle](issue-lifecycle.md).
Previously prepared candidates must pass the current freshness and receiving
checks. The committed lifecycle policy still defaults to observation with
execution and closure disabled. A source update does not enable a worker,
grant provider permissions or qualify a consumer deployment.

## Additional source received during the follow-up

[PR #517](https://github.com/edithatogo/repository-standards/pull/517) was
received at
[`fa66ebd53c18d3272e21f7f3481c1dafac09d3d3`](https://github.com/edithatogo/repository-standards/commit/fa66ebd53c18d3272e21f7f3481c1dafac09d3d3).
It adds bounded native GitHub security inventories, existing work-package
handoffs and separate native/completion evidence, plus accessibility policy
and community-conformance evidence. The [native security contract](native-security-alerts.md)
defines the new command and read permissions; it retains incomplete states,
private individual records and held writer/closure authority. The
[accessibility policy](../ACCESSIBILITY.md) documents the applicable process
without asserting that a policy file proves accessible product behavior.

**Upgrade impact:** requalify the existing scoped read credential against the
requested native APIs before enabling scheduled observation. Source receipt
does not enable the opt-in schedule or commission issue execution. The
accompanying warning cleanup preserves the newly received GET pagination
behavior and its fixed-error/privacy boundary.

## privacy-secrets/v2026.12.12-py3152

The observed target is
[`1b455b4ec8ba66554a1269ae495a1efd17e7dd00`](https://github.com/edithatogo/repository-standards/tree/1b455b4ec8ba66554a1269ae495a1efd17e7dd00).
Its [Action declaration](https://github.com/edithatogo/repository-standards/blob/1b455b4ec8ba66554a1269ae495a1efd17e7dd00/.github/actions/privacy-secrets/action.yml)
and [component contract](https://github.com/edithatogo/repository-standards/blob/1b455b4ec8ba66554a1269ae495a1efd17e7dd00/docs/privacy-secrets-standard.md)
define the delivered behavior.

### Changes from the Python 3.15.1 component

- Move the isolated scanner to **Python 3.15.2**, with **uv 0.13.10** and the
  corresponding rebuilt Presidio compatibility wheels. Preserve Presidio
  2.2.366 scanner code and MIT notices, Gitleaks 8.30.1, required hashes and
  complete dependency checks. Wheel timestamps, native debug paths and
  installer permissions are controlled for the qualified environment.
- Add reviewed privacy-finding records bound to exact Git blob, path, entity,
  line, character offsets and matched-value digest. They apply only to the
  repository profile and never to staged content. Changed blobs, unreviewed
  findings and sensitive-profile scans retain their blocking policy. Safe
  summaries distinguish reviewed matches from remaining ones.
- Include merge changes in documented Gitleaks commit-range/full-history
  coverage. Personal-identifier scanning still examines selected final blobs,
  not every historical version.

**Upgrade impact:** provision Python 3.15.2 and rebuild the isolated scanner
with that revision's installer and lock. Reusing a Python 3.15.1 environment is
not the supported route. Action inputs remain `mode` (`auto` by default) and
`profile` (`repository` by default). Full audits need complete fetched history
and inspection of reported coverage gaps. Update local hooks in each working
clone explicitly; source changes do not install them.

Reviewed records are central, exact-source decisions, without caller-controlled
wildcard suppression. Binary documents, non-UTF-8 data, LFS payloads, symlinks,
submodules and over-limit files remain outside the baseline's text coverage.
Consumer-native checks and privacy assessment remain necessary.

## privacy-secrets/v2026.11.16-py3151

The observed target is
[`5faba2c520775e61d5a7032eda6677ec1c022d21`](https://github.com/edithatogo/repository-standards/tree/5faba2c520775e61d5a7032eda6677ec1c022d21).
Its [Action declaration](https://github.com/edithatogo/repository-standards/blob/5faba2c520775e61d5a7032eda6677ec1c022d21/.github/actions/privacy-secrets/action.yml)
and [component contract](https://github.com/edithatogo/repository-standards/blob/5faba2c520775e61d5a7032eda6677ec1c022d21/docs/privacy-secrets-standard.md)
define the delivered behavior.

This component supplies checksum-locked Gitleaks 8.30.1 and Presidio 2.2.366
source-control checks in isolated **Python 3.15.1** with **uv 0.13.8**. The
compatibility build retains Presidio's implementation and MIT notices while
preparing package metadata for that runtime. Inputs are `mode` (`auto` or
`full`) and `profile` (`repository` or `sensitive`), defaulting to
`auto`/`repository`.

The Action reads trusted tooling from its pinned source and consumer text as
Git blobs. It does not execute consumer package hooks or scanner configuration.
Secrets block under the independent baseline; identifier blocking depends on
the selected profile and documented context. Bounded summaries retain advisory
counts and coverage limits; raw finding values remain private temporary data.

**Adoption impact:** reproduce this tag with the exact Python 3.15.1 scanner
route recorded at its target. It adds a source-control check without changing
application runtime dependencies or automatically redacting files. CI runs
after a push reaches the provider; pre-upload checking requires installed local
hooks. For new adoption, review the later Python 3.15.2 component and received
fixes above.

## Own-source security corrections in received history

The following public reviews led to corrections present in the received source
above. The table identifies the accepted implementation and upgrade effect;
a finding on a proposed branch is not evidence that it was deployed.

| Public review | Received correction | User-visible consequence |
| --- | --- | --- |
| [Metadata batching, #129](https://github.com/edithatogo/repository-standards/pull/129) | [Commit `ae093cf305672c861a4790caecbf949bbc9df0ed`](https://github.com/edithatogo/repository-standards/commit/ae093cf305672c861a4790caecbf949bbc9df0ed) passes repository/branch/path values as GraphQL variables, rejects incomplete/truncated responses, bounds malformed badge parsing, and checks parsed DOI hosts. | Metadata audits fail on unavailable evidence instead of interpreting it as absence. Lookalike DOI substrings no longer count as valid citation evidence. Run the updated audit to refresh stale reports. |
| [DLP dictionary-key review in #126](https://github.com/edithatogo/repository-standards/pull/126#discussion_r4634643635) | [Received commit `6ddecb17fe1d1287e3bb48a23fac864228ba9214`](https://github.com/edithatogo/repository-standards/commit/6ddecb17fe1d1287e3bb48a23fac864228ba9214) restricts in-process dictionary keys to exact built-in scalar types, redacts string keys and rejects redacted-key collisions before invoking guarded callbacks or returning guarded results. | Unsupported compound/custom keys now raise `DLPUnavailable`. Applications using those inputs must adapt and complete their real boundary/model qualification; accepting source does not activate application interception. See the [receiving record](../conductor/tracks/offline_ai_security_rollout_20261111/index.md#python-dictionary-key-repair--30-november-2026). |
| [Publication packaging review, #437](https://github.com/edithatogo/repository-standards/pull/437) | [Repair `d707b75c979d3d9d43d2471b750497acd196c461`](https://github.com/edithatogo/repository-standards/commit/d707b75c979d3d9d43d2471b750497acd196c461), received in [`c8ca38b069c7388303863fdc2d80080303dca2f9`](https://github.com/edithatogo/repository-standards/commit/c8ca38b069c7388303863fdc2d80080303dca2f9), confines checked inputs, stages safe files and rejects symlinks/special aliases while retaining reproducible archive metadata. | Packages using unsupported aliases or changing source files during collection are refused. Rebuild submission packages through the current required gate from a stable supported source tree. |
| [Offline policy-source review, #487](https://github.com/edithatogo/repository-standards/pull/487) | [Repair `03c8763e1f34e0433934912c4d45eefda86f8793`](https://github.com/edithatogo/repository-standards/commit/03c8763e1f34e0433934912c4d45eefda86f8793), received in [`8824b1c2d2b1ee9342b330f72d59a6be363f6883`](https://github.com/edithatogo/repository-standards/commit/8824b1c2d2b1ee9342b330f72d59a6be363f6883), verifies the accepted self-bound identity, checkout and verification implementation rather than merely finding required text. | Modified/ambiguous policy guards fail source selection. Consumers still pin a full central workflow commit; custom changes to the protected implementation need renewed qualification. |

The [16 December follow-up security/application review](../conductor/tracks/frontier_07_observability_certification_20261113/best-practices-follow-up-20261216.md)
identified no public CVE/GHSA assignment for an own-project runtime vulnerability
in its completed public issue, PR and comment census. The authenticated
repository advisory overview also contained no entries. Those are dated
observations, not a claim that no vulnerability existed. The dependency GHSA
mapping remains separate. Future notes must name any publicly assigned CVE or
similar identifier for a fixed project-runtime vulnerability when one exists.

## Historical development records

Earlier dated summaries remain in the [changelog](../CHANGELOG.md). In
particular, its 15 November Python 3.15.2 qualification entry does not establish
that the distinct 16 November tag named `py3151` contains Python 3.15.2; the
exact tag target controls that component's runtime. Source distribution, build
success, release approval and deployment are separate observations.
