# Seven starter qualification receipt

Observed 13 December 2026, Australia/Brisbane. This report distinguishes source
reception, locally executed checks, component CI and actual consumer deployment.
Qualified starter sources are in [`templates/`](../../../templates/README.md); the
[transformation inventory](starter-transformation-manifest.json) records
SHA-256, Git blob identity, mode, additions, modifications and deletions. All seven
MIT licence files remain byte-identical to their admitted donors.

## Source reception

Eleven ordinary pull requests were received across the seven donors. Seven
unfinished offline-security drafts were closed explicitly **superseded and
unmerged**, following the owner's decision to transfer their requirements into
the [published central handoff](https://github.com/edithatogo/repository-standards/blob/63a945f891eef1c76f30925061d23db0a31b05ba/conductor/tracks/template_consolidation_20261212/offline-security-handoff.md).
Each closure retains the original description and exact unqualified head. The
post-closure API readback found zero open PRs in all seven donors, and unchanged
main revisions. Full merge heads, resulting commits and native checks are in
[source reception](source-pr-receipts.json); original source blob inventories are
in `templates/provenance/*.json` at the repository root.

| Starter | Admitted source main | Offline PR superseded |
| --- | --- | --- |
| Python | `cf102c7dc834221ef756d07dd312fd1a221c4d1e` | [#7](https://github.com/edithatogo/template-solo-python/pull/7) |
| Rust | `8f946c2cf5e2fa9155dbc62a5922a8ef01a6ccff` | [#4](https://github.com/edithatogo/template-solo-rust/pull/4) |
| Node | `a2d9d20debc89199c588cd1de065b771a4a36dc5` | [#7](https://github.com/edithatogo/template-solo-node/pull/7) |
| Data | `5af0942ce49d442c8fce41f2733023b5bfa49f5b` | [#7](https://github.com/edithatogo/template-solo-data/pull/7) |
| Docs | `3dbed4bac5dbc7a2ec33b0421acfaff70573c6d3` | [#4](https://github.com/edithatogo/template-solo-docs/pull/4) |
| LaTeX | `68d4c6b2694c83aaba636f78283a507eb0f0b81f` | [#5](https://github.com/edithatogo/template-solo-latex/pull/5) |
| Typst | `fbb834e995262eb015da0f1ace7a9574382dcd1d` | [#6](https://github.com/edithatogo/template-solo-typst/pull/6) |

The offline jobs remained queued with runner ID zero and no executed steps for
the `self-hosted, linux, x64, ai-security-offline` labels. No scanner image,
model, runner isolation, enforcement or consumer rollout pass is inferred from
closing those drafts. The receiving track retains those qualification gates.

## Executed local qualification

| Starter | Actual tools | Executed checks and outcome |
| --- | --- | --- |
| Python | Python 3.15.2; uv 0.13.15; pytest 9.2.0; pytest-cov 7.1.0; Hatchling 1.33.0; hatch-vcs 0.5.0 | `make verify` passed: locked environment, one installed-package/generated-VCS metadata test, coverage XML, source archive and wheel. Export without Git produced version `0.0.0` through the existing fallback. |
| Data | Same Python/build/test toolchain | `make verify` passed: two tests covering installed version metadata and safe structured-log allow-list behavior; coverage XML, source archive and wheel. |
| Rust | rustc and Cargo 1.100.1; Rust 2024 edition | `make verify` passed rustfmt, Clippy with denied warnings and locked all-feature tests. The inherited `ready()` example remains a starter skeleton. |
| Node | Node 26.15.0 LTS; npm 12.2.3 | Final `make verify` passed with the built-in test and experimental coverage/LCOV reporters. No third-party application/test dependencies remain. `npm audit --json` reported zero dependency vulnerabilities. The inherited smoke scaffold has no application source. |
| Docs | Node 26.15.0; npm 12.2.3; markdownlint-cli2 0.24.2 | `make verify` installed the committed lock and passed all seven owned Markdown files. Nested `node_modules` and vendored `.repo-tools` are excluded when the generator adds Conductor. Source lint does not establish external-link availability or publication. |
| Typst | Typst 0.15.1; Typstyle 0.15.4; qpdf 12.4.3; pdftotext 25.03.0 | `make verify` passed formatting, compilation, PDF structure and nonempty text extraction. The generated single-page PDF was visually inspected: title, author, numbered heading and text are present and correctly laid out. |
| LaTeX | Local latexmk 4.86; LuaHBTeX 1.18.0, TeX Live 2025/dev/Debian | Local `make verify` could not compile because `lualatex.fmt` is absent. This is not the selected TeX Live 2026 environment. The source is pinned to a reviewed immutable 2026 image; the receiving native container job must qualify it. |

Raw logs, timestamps, exit codes and log hashes are in
[native validation](candidate-validation.json), [tool versions](candidate-tool-versions.json)
and [Node validation](node-native-final-validation.json). Hosted run links are
recorded in [runtime qualification](runtime-qualification.json). The first managed-Python tool-install attempt failed
because the interpreter is externally managed; an isolated venv install with
`pip --require-hashes` then succeeded. No system-package protection was disabled.

## Dependency and tool decisions

The selected Node baseline is the current stable LTS, 26.15.0 (Lithium), rather
than the 27.0 alpha entries in the official release index. The Rust stable
manifest identifies 1.100.1. Official metadata was read from the
[Node release index](https://nodejs.org/dist/index.json),
[Rust stable manifest](https://static.rust-lang.org/dist/channel-rust-stable.toml),
[PyPI JSON](https://pypi.org/pypi/uv/0.13.15/json),
[npm registry](https://registry.npmjs.org/markdownlint-cli2/0.24.2), and upstream
GitHub releases. Metadata and release-asset integrity receipts are retained in
the associated JSON files.

Python/data runtime and test packages are resolved in `uv.lock`. Isolated build
dependencies are also pinned and hashed, including the editable-install helper.
The supported strictness is checked by `uv sync --locked`, which rejects stale
manifests instead of silently rewriting the lock. uv's build-dependency hash
enforcement is still an experimental option in the stable 0.13.15 tool; the
version is pinned and the build was executed. A future upgrade must qualify
that interface. The
[official uv settings](https://docs.astral.sh/uv/reference/settings/#build-constraint-dependencies)
and [build guidance](https://docs.astral.sh/uv/concepts/projects/build/)
describe these distinct runtime and isolated-build constraints.

The first Node candidate retained c8 12.0.0. Its current compatible dependency
graph still reported four moderate advisories through glob and minimatch.
Updating within declared ranges did not remove them. The final candidate uses
the existing Node runtime's native coverage capability instead of forcing
unsupported dependency overrides. A separate, unshipped compatibility fixture
proved valid LCOV source/function/branch records, zero coverage for unimported
source and a nonzero exit for a deliberately failing assertion. The official
[Node test-runner documentation](https://nodejs.org/api/test.html) documents the
LCOV reporter, while the
[CLI reference](https://nodejs.org/api/cli.html#--test-coverage-include-all)
marks coverage controls experimental. `node-native-coverage-assessment.json`
records the actual experiment. No sample application was invented to inflate
the starter's coverage: its report has an empty source list.

The docs tooling lock retains four **low** advisory paths through
`markdownlint-cli2 -> markdownlint -> micromark-extension-math -> katex`.
The current upstream math extension constrains KaTeX to the 0.16 line, while
[GHSA-238p-pmpm-9mq7](https://github.com/advisories/GHSA-238p-pmpm-9mq7)
is patched in 0.18.2. Its stated prerequisite is pre-existing prototype
pollution affecting the renderer options. No high or critical findings were
reported in this lock audit. An unqualified cross-minor override or downgrade of
the current linter was not used. This residual dependency issue remains visible;
an audit pass at a high-severity threshold is not called a clean scan.

All directly touched action references use immutable commits. Python/data/Node
reuse the reviewed central `a23be110d7fe8212a118db76b70dabf4d39707e7` workflows
with explicit tool/command inputs. Docs and Typst have small pinned native
workflows because those central interfaces did not expose their new lock/tool
versions. Shared central workflows were not broadly changed. Competing
Dependabot files were removed from six candidates; the existing Renovate
configuration remains the single update provider.

The TeX image receipt resolves the reviewed latex-action 4.1.0 source's 2026
mapping to
`ghcr.io/xu-cheng/texlive-debian@sha256:78ac2204b8df113aca0561e8f173ad5b89ee51e90795173d2fe9bcf0fbce162e`.
The OCI manifest digest was independently calculated from returned bytes. Native
compiler version/output still belongs to receiving CI. The official action
rejects simultaneous `docker_image` and `texlive_version`, so the caller uses
only the image digest. The qpdf ZIP was also extracted with actual system
`unzip`: `bin/qpdf` and the `lib/libqpdf.so.30` symlink work as required by CI.

## What this establishes

The result is a maintained starter catalogue with explicit native harnesses,
small dependency sets, immutable shared-tool references, hashed environments
and preserved licence/provenance. These are appropriate current engineering
practices for a single developer using agents. No claim is made that the
catalogue is universally best, a completed application, a scientific validation
framework, a deployed security service, or a qualified estate-wide consumer.

Independent review found and prompted repairs for escaping context-file
symlinks and malformed Conductor lock metadata before writes. The receiving
runtime's eight behavioral tests and generator's seven behavioral tests passed
on Python 3.15.2 after those repairs. Exact reviewed file hashes are in
[independent review](independent-agent-review.json). Root integration additionally owns native
Conductor installation, hosted component qualification, actual consumer gates,
and final private/archive readback.

## Receiving update

The generated Node and docs projects now install npm 12.2.3 from a local
committed package lock, without a global tool replacement. Both generated native
harnesses passed. LaTeX has also passed the actual pinned TeX Live 2026 receiving
container job; the local 2025 format limitation above remains an honest record
of that separate attempt. [The runtime receipt](runtime-qualification.json)
links the hosted evidence and distinguishes it from final main reception.

## Python maintenance refresh — 13 December 2026

[Python 3.15.3](https://www.python.org/downloads/release/python-3153/) was released
on 8 December 2026. The [official Actions runner distribution](https://github.com/actions/python-versions/releases/tag/3.15.3-48195386273)
was published on 9 December and includes the Ubuntu 24.04 and 26.04 x64 assets
used by the new qualification workflows. Its published content identifiers are
`sha256:8a3c072dac09429d2fb119d6444cb1bc337c8eb616ddac9777cb668af09464db`
for Ubuntu 24.04 and
`sha256:520c4207bf9767a58657cf11e238232685786afadca3b00643786070ba0e3135`
for Ubuntu 26.04. These identify the offered distributions; they are not local
installation or test receipts.

The maintained Python/data starters, their explicit reusable-workflow inputs,
and the new Conductor, starter-catalogue and publication qualification workflows
now select 3.15.3. Publication setup commands and current usage guidance agree
with that runtime. The Python/data locks retain their existing `>=3.14` support
floor and unchanged dependency hashes; they do not pin an older patch release.

The transformation manifest now records the eight changed starter files. Prior
3.15.2 command outcomes and source-provenance inventories remain unchanged.
Native 3.15.3 qualification is required from the refreshed receiving workflows;
static pin and manifest checks do not substitute for those executions. Existing
estate, privacy and offline image runtime contracts remain on their independently
qualified 3.15.2 inputs; this refresh is scoped to the newly maintained components.
