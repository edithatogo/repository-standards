# Reproducible release and supply-chain evidence standard (F05)

This standard defines the central v1 publication and release supply-chain
evidence contract for `frontier_05_release_supplychain_20261113`. It makes
SBOMs, dependency audits, provenance envelopes, reproducibility comparisons,
publication separation, pinned action monitoring, and rollback instructions
machine-verifiable by downstream consumers rather than trusting workflow
generation alone.

## Reuse-first boundaries

Following Ponytail discipline, `scripts/release_supply_chain.py` reuses the
existing policy modules rather than duplicating validation logic:

- `scripts/grype_scan.py` (`inventory_summary`, `validate_database`, `evaluate`)
  for CycloneDX, SPDX, and Syft SBOM version resolution, vulnerability database
  freshness (`<= 120 h`), and Grype policy evaluation without silent ignores.
- `scripts/released_sbom.py` (`select_asset`) for immutable published GitHub
  release SBOM asset selection by numeric asset ID, size, and SHA-256 digest.
- `scripts/attested_evidence.py` (`authenticate_bytes`) for hosted
  `gh attestation verify` delegation bound to exact bytes, repository, commit,
  workflow, and optional run attempt.
- `scripts/verify_receipt.py` (`timestamp`, `strict_pairs`, `finite_float`,
  `matches`) for strict RFC 3339 timestamps, duplicate-key rejection, and
  non-finite JSON rejection.
- `scripts/action_dependency_update.py` (`PIN`) for 40-character commit SHA
  pinning checks on external GitHub Actions references.

## Workflow and composite action pins

[Policy tests](../tests/test_workflow_pin_coherence.py) check external
`uses:` in workflow jobs and steps and in local composite steps
(`action.yml` or `action.yaml` under `.github/actions/`). The local action
tree must be link-free. Preflight checks the whole tree on any change there.
Workflow-wide SHA convergence is separate: published actions may have
independent compatibility pins. This checks syntax, not provenance
or dependencies hidden in external actions. Run locally with
`PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -p test_workflow_pin_coherence.py`.

[GitHub lockfiles](https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles)
can add source identity and transitive action pins. Pilot on one workflow in
a disposable checkout before adoption. Start with
`gh actions-lock --no-fix .github/workflows/source-quality.yml` using a verified
[CLI release](https://github.com/github/gh-actions-lock). Check these boundaries:

- A caller's lock does not cover reusable workflow calls. Inspect
  `python-quality.yml` separately. Pin remote workflow calls by full SHA and
  review the callee's lock. Container images still need digests.
- The local community, Grype, privacy and universal health actions use remote
  steps. The CLI does not follow `./` actions. Review checkout versus workflow
  revision semantics before switching to `$/`; never silently ignore them.
- Keep the inline SHA gates. Reject an onboarding diff that converts pins to
  tags without an independently reviewed equivalent gate. Confirm the deployed
  [Renovate manager](https://docs.renovatebot.com/modules/manager/github-actions/)
  refreshes an existing lock on a real update. Review its diff and run online
  `--verify` plus a missing-pin negative test. `--verify-local` checks coverage,
  not upstream identity. No lockfile or enforcement setting is enabled here.

In a disposable checkout on 18 December 2026, the verified v0.5.1 CLI
kept the three distinct SHAs in the lock but rewrote four inline references
in `source-quality.yml` to tags. Online verification passed; removing the
lock failed local verification for all three. Four other workflows reported
local-action errors. Keep the inline pins; the experiment did not establish
runner enforcement or automatic refresh.

## Publication contract (`schemas/release-supply-chain-v1.schema.json`)

Every release evidence contract binds:

1. **Source identity**: exact repository, `https://github.com/<owner>/<repo>`
   URI, full non-zero commit SHA, and source ref.
2. **Immutable toolchain**: positively validated immutable reference (OCI or
   HTTPS content digest `@sha256:`/`@sha512:`, or full 40-/64-hex commit-SHA
   pin on an HTTPS or repository reference; bare tags, branch refs, and
   unpinned URIs are rejected), lockfile SHA-256, and pinned component digests.
3. **Artifacts**: exact filenames, archetype kinds, sizes, and SHA-256 digests
   for Python wheels (`python_wheel`), Rust crates (`rust_crate`), Node packages
   (`node_package`), container images (`container_image`), data/DOI releases
   (`data_release`), and documentation bundles (`documentation`).
4. **Resolved SBOM & dependency audit**: CycloneDX, SPDX, or Syft resolved
   package inventory paired with fresh Grype database metadata, mode, severity
   cutoff, match counts, and report SHA-256.
5. **Provenance envelope & negative controls**: SLSA v1 predicate type, trusted
   builder ID, source URI/digest, exact subject-to-artifact digest parity,
   signing status, trust validity window, and revocation flag.
6. **Reproducibility accounting**: comparison of two or more build digests;
   divergent digests fail closed unless concrete nondeterminism causes are
   explicitly recorded (`nondeterministic_documented`).
7. **Publication separation & authorization**: build/validation must stay
   separate from publication (`stage_separated_from_validation: true`);
   untrusted `pull_request` / `pull_request_target` triggers and `refs/pull/*`
   refs cannot publish; live releases, registry uploads, and DOI/data deposits
   require explicit owner/tag/environment authorization, a non-blocking audit,
   and independently verified hosted provenance.
8. **Pinned action monitoring & rollback**: verification that workflow actions
   remain SHA-pinned and concrete rollback/yank instructions are recorded.

## Claim boundaries and open hosted gates

Offline assembly and verification (`scripts/release_supply_chain.py assemble`
and `verify`) prove only structural, digest, and policy consistency:

- Offline mode always sets `provenance.slsa_level_claim = "none"`,
  `verification.mode = "offline_contract_only"`, `verification.status = "held"`
  (or `"fail"` on audit/pinning failure), `publish_authorized = false`, and
  `write_authorized = false`.
- Any SLSA level claim (`build_l1`, `build_l2`, `build_l3`) is rejected unless
  the caller independently established hosted cryptographic attestation
  (`--hosted-attestation-verified`) and `signing_status == "verified_hosted"`.
- A `verification.status = "pass"` verdict is accepted only when
  `verification.mode == "hosted_attested"`, independent hosted attestation was
  established (`--hosted-attestation-verified`),
  `provenance.signing_status == "verified_hosted"`, `hosted_gates_open` is
  empty, the dependency audit is non-blocking, and all workflow actions are
  SHA-pinned.
- [The reusable workflow](../.github/workflows/supply-chain-evidence.yml)
  invokes the pinned offline verifier when a contract path is supplied.
  Omitting the path skips the contract check; neither case authorizes release.
- Live release tagging, hosted Sigstore/OIDC attestation verification, hosted
  Grype release-SBOM rescan, and downstream consumer canary runs remain open
  external gates until observed on hosted runners.

## SEC-21 same-run wheel transport (bounded increment received)

PR [#758](https://github.com/edithatogo/repository-standards/pull/758) received
this interface at `92aa80d788a9540748f2e43c31e58a4ec2008436`, with original
policy and same-repository wheel canary results on an identical tested and
received tree. See the [receiving evidence and review limitations](../conductor/tracks/frontier_05_release_supplychain_20261113/native-archive-intake-20261229.md#original-receiving-reconciliation--29-december-2026).
This is bounded producer evidence; consumer adoption and other build profiles
require their own qualification.

The existing reusable workflow now has an explicit caller contract: build
once, upload a single wheel named `f05-build-<run-id>-<attempt>-<wheel-basename>`,
and pass the numeric artifact ID, upload archive SHA-256 and independently
computed file SHA-256 through the build job's outputs. The receiver checks
repository, head repository, run, provider head SHA, attempt-specific name,
expiry, byte length, archive digest and exact member digest. Both archive
and payload are capped at 64 MiB. No checkout path substitutes for a build.

The initial profile is a single wheel's bounded dist-info metadata, not
an arbitrary release archive or complete dependency inventory. Syft 1.58.0
is acquired by digest and runs without networking on those metadata bytes.
SPDX and CycloneDX derive from one native inventory, and exact package
identity parity and unchanged source members are required. Raw SBOM retention
is opt-in; one evidence upload retains the receipt and tool identity.
Caller permissions are contents/actions read. No attestation is minted;
existing F05 held release and signing verification gates remain in force.
An optional v1 contract must declare the same wheel name, digest and size;
this is subject binding only, not cryptographic verification of the contract's
claimed SBOM, audit or provenance. Existing pinned consumers must qualify
before migrating. See [interface reference](interface-reference.md#supply-chain-evidence).

## Native archive metadata intake

PR [#774](https://github.com/edithatogo/repository-standards/pull/774) received
the separate [metadata assessor](../scripts/native_archive_intake.py) and
[intake schema](../schemas/native-archive-intake-v1.schema.json) at
`861502242835c78fec6c8c0c702658ad7504b71a`. It preserves the six F05 kinds and
wheel workflow. A declaration of every target and evidence reference remains
held; it does not establish archive bytes, inventory completeness, provenance
or release acceptance. The [native profile request #761](https://github.com/edithatogo/repository-standards/issues/761)
remains open.

`assess_intake(document, expected_context=...)` optionally compares a separately
selected caller-owned `source`, `run` and `required_targets` object against the
intake. These three fields use the existing intake shapes and must all be
supplied together. Invalid or mismatched context is rejected; a matching target
set still reports absent records. Omitting the argument preserves declaration-only
assessment. Neither route authenticates the caller's policy or evidence, and
both return the same held result with no write, attestation or publication
authority. The [received caller-context increment](../conductor/tracks/frontier_05_release_supplychain_20261113/native-archive-intake-20261229.md#caller-context-comparison-received--29-december-2026)
records actual review, hosted checks and protected receiving through #779 at
`535380b9da2579ac0a49961c3d9e6cb6bccc5e0d`, preserving the earlier local and
pending-state observations as history.

## Additive native binary archive profile

The [native binary archive profile](native-binary-release-profile.md) was
received through [#783](https://github.com/edithatogo/repository-standards/pull/783)
at `598ee311a32e246cb1b0c467cfc9e1a3276ba7a4`. Its closed named selector
`native_binary_archive_v1` preserves the default six-kind F05 v1 contract and
existing wheel transport. Per-target and exact-target aggregate verification
bind supplied archive/member, inventory, licence and audit bytes to caller-owned
source/run/target context. The result is unconditionally held for publication,
provenance, inventory completeness and support. Consumers must pin the complete
reviewed producer and qualify their own integration; actual native transport,
built inventory, provenance, rebuild and release/support acceptance remain
open under #761. The linked profile and owning plan supply the full contract
and source-bound receiving evidence.
