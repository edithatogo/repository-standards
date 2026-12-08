# Universal health lane (#62)

This lane owns the new universal-health action, its synthetic canary, tests
and this record; no existing workflow is changed. It implements actionlint,
Markdown lint, ShellCheck, typos, offline Lychee and strict YAML lint in
one fail-closed shell entry point, with explicit no-file applicability.
Installation is scoped to Linux x86_64: release SHA-256 values from the
four upstream GitHub release assets, the adopted Markdown action's exact
package/lock blobs plus npm integrity checks, and three PyPI wheel hashes.
Tools are versioned separately from the central policy interpreter.

For local use install the same tool versions on PATH, then from the target
Git checkout run `bash /path/to/pinned/repository-standards/.github/actions/universal-health/check.sh`.
A consumer can call the composite action at the accepted immutable commit
after checkout with persisted credentials disabled and read-only permissions.
Keep the existing Gitleaks/Presidio privacy workflow; this is additive, not
a replacement. The central positive/negative synthetic workflow tests the
actual installed tools. No external link queries are made by Lychee; remote
link availability is separately unknown. Only .sh/.bash scripts are
selected for standalone ShellCheck; other script types, tracked symlinks
or submodules require applicability review. Do not interpret a lint
exception as permission to disable a required security check.

Source provenance: [actionlint](https://github.com/rhysd/actionlint/releases/tag/v1.7.11),
[ShellCheck](https://github.com/koalaman/shellcheck/releases/tag/v0.11.0),
[typos](https://github.com/crate-ci/typos/releases/tag/v1.36.2),
[Lychee](https://github.com/lycheeverse/lychee/releases/tag/lychee-v0.21.0),
[markdownlint lock](https://github.com/DavidAnson/markdownlint-cli2-action/blob/21c1be1b93ad9ed58fa840aacc3f279cde2a72ff/package-lock.json),
[yamllint](https://pypi.org/project/yamllint/1.37.1/),
[pathspec](https://pypi.org/project/pathspec/0.12.1/),
[PyYAML](https://pypi.org/project/PyYAML/6.0.3/).

Full hosted policy and actual canary checks are required before source
acceptance. Consumer-specific false positives, exceptions and execution
remain to be recorded in their own lanes; no universal rollout is asserted.

## First hosted repair

At `fc211932a250edf8d1f6254fc664535c8c4df536`, [synthetic-health](https://github.com/edithatogo/repository-standards/actions/runs/46511228179/job/142174766955)
failed after the checksum-verified typos archive download because its member
was not named exactly typos. Resolve a unique basename from the verified
archive listing and extract only that member. No digest or failure gate is
relaxed. Zizmor flagged the version comment for the already pinned setup-node
SHA; correct it to v7.0.0 as observed in the upstream pin diagnostic. The
existing inventory-snapshot workflow_run observation is outside this lane.
Requalify all checks on the corrected head.

At `99cdf96b61791c4993c66f5c4566915fb492307d`, [the next hosted canary](https://github.com/edithatogo/repository-standards/actions/runs/46511793904/job/142176783212)
failed with HTTP 618 during release retrieval, before actual linting. This is
not a tool pass or evidence that the extraction repair was exercised. Add
fixed tool labels to the install log to identify the precise retrieval
boundary; retain the checksums and fail-closed behavior. Do not weaken
checks, suppress downloads or claim runtime qualification from static tests.

## Review correction

The first clean/negative synthetic canary passed at `0bffb295248d839fdbb9ddb2590296bcb85e7a78`
([job](https://github.com/edithatogo/repository-standards/actions/runs/46512063520/job/142177734016)).
Automated review correctly identified Markdown CLI's executable per-directory
configuration. Run Markdown lint only on copies of tracked Markdown in a fresh
scratch directory, with literal file arguments. Reject tracked paths resolving
outside the checkout. The synthetic fixture now includes a JavaScript config
that throws if executed; it must remain inert. Central default Markdown rules
apply; repository-specific config is not silently executed. Consumer-specific
exceptions still need a separately validated data-only policy. Requalify the
changed head, including the actual positive/negative canary.

## 9 December — exact external gitlink applicability

Rare Venomics #170 first [health run 48102398024 job 147604942436](https://github.com/edithatogo/rare-venomics/actions/runs/48102398024/job/147604942436) installed all six tools successfully, then failed at tracked directory: review submodule applicability. The complete Git tree shows exactly one external gitlink .agents/plugins/conductor at 6e8f9a860bcdd6a2c423473c12e745200688c633, no tracked symlinks. Default remains fail closed; the caller may explicitly supply one reviewed gitlink path@40-hex-index-object via reviewed-gitlink. Scan only regular stage-zero tracked source, log the exact unscanned external object, reject unmerged/unknown index entries, missing/extra/wrong declarations, symlinks and arbitrary directories. No submodule content is opened, cloned, scanned or executed. This is a scope disposition, not full third-party scan coverage or a security gate waiver. Keep original source and failed provider evidence. Adopt in consumer only after central actual qualification and independent review; no existing gate change.

Local RED on exact prior check.sh blob 1e9becef842d9e908fed11054b82a097d8d376d1: expected exact reviewed link still failed, exit 1 (test log SHA256 adad6621fc3e19b301c6f019b0866f61fda525708da8894999df6754931e4648). GREEN one focused method covering default refusal, exact pin acceptance/regular source scanned, extra/wrong/absent pin rejection and existing symlink refusal, using actual Git index and stub linters, exit 0 (SHA256 b0a98498c65c96fae015542c5e41bd1aa85a5262e14c623240ad70d05b99081d); bash -n passed. Tested shell blob a6020ce0547ee8f0dff491571a5e134efe1c1ab6, tests blob 74a8874dc168a8f02deddc04e32f7fb8f3644b16. Full hosted policy and actual six-tool positive/negative canary still required. No new dependency, permission, waiver, or automatic consumer adoption.
