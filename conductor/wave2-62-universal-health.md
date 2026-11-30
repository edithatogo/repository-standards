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
