# Agentic project starters

The seven code starters are maintained here alongside the policies and workflows
that they use. Create a standalone project with the generator so its Conductor
context and pinned tools are installed together.

```sh
python3.15 scripts/create_project.py python /absolute/path/to/new-project --init-conductor
cd /absolute/path/to/new-project
python3.15 scripts/conductor_runtime.py check --track bootstrap
```

Use a new destination outside this checkout. The generator refuses existing paths
and source symlinks. It preserves source package names and their lockfiles; the
new project's `BOOTSTRAP.md` describes the coordinated rename. Without
`--init-conductor`, the files are created but Conductor is explicitly reported as
requiring initialization. `--dry-run` lists planned files without writing.

| Profile | Purpose | Native verification |
| --- | --- | --- |
| `python` | A small Python package with locked build/test tools | `make verify`: tests, coverage, wheel and source distribution |
| `data` | Python data work with a minimal logging contract | `make verify`: behavioral tests, coverage and distributions |
| `node` | A minimal Node project using the native test runner | `make verify`: locked install and native tests/coverage |
| `rust` | A dependency-free Rust library starting point | `make verify`: formatting, Clippy and tests |
| `docs` | Markdown documentation | `make verify`: locked Markdown linting |
| `latex` | A small LuaLaTeX document | `make verify`: compile, PDF structure and extracted-text checks |
| `typst` | A small Typst document | `make verify`: formatting, compile and PDF checks |

## Agent workflow

Read `AGENTS.md`, `conductor/index.md` and the active track. Define the product and
observable acceptance criteria, implement in an isolated branch, run native
checks, obtain independent agent review for material changes, and reconcile the
track after reception. The sole maintainer authorizes outcomes; a second human
reviewer is not required. The official pinned Conductor prompts are available to
any agent with `python3.15 scripts/conductor_runtime.py prompt implement`.

Gemini CLI is optional. For native extension discovery, install its committed
lock with `npm ci --prefix tooling/conductor-cli --ignore-scripts` and run
`tooling/conductor-cli/node_modules/.bin/gemini extensions link .repo-tools/conductor --consent`.
This registers the extension; it does not run model inference. Node and docs
projects also carry the locked npm CLI under `tooling/npm-cli`; their workflows
install that tool locally before verification.

## Deterministic static checks

Each generated starter includes two separate callers:

- `.github/workflows/zizmor.yml` scans tracked workflow and composite-action YAML
  with zizmor and the existing ast-grep repository policy.
- `.github/workflows/security-python.yml` scans supported tracked Python with the
  frozen OpenGrep rule bundle. Every generated starter includes Python support
  tooling; this does not establish Rust, JavaScript, TeX or Typst source coverage.

The callers use the same immutable central `security-static` composite, with
`contents: read`, Ubuntu 24.04 and separate ten-minute jobs. No new user secret,
product dependency or cloud-model service is required. Connected acquisition
verifies locked assets; evaluation uses local tools and rules. Missing tools,
execution errors and incomplete coverage fail. New zizmor/OpenGrep findings
remain advisory, while the ast-grep repository policy is blocking.

Only sanitized JSON, SARIF and resource metrics are retained, for seven days.
Source coordinates are disabled. These callers do not upload code-scanning
alerts; setting `SECURITY_STATIC_SARIF` alone does not add a publisher. Preserve
existing privacy and stronger language/security gates when adopting the callers
into an existing project. Follow the [static profile contract](../docs/security-static-standard.md)
for local CLI use, tool ownership, resource limits and qualified presentation.
Published caller pins require a received producer and an observed consumer pilot.

## Evidence and scope

[Catalogue](catalog.json) and [provenance](provenance) identify every donor and
final source commit. [The consolidation track](../conductor/tracks/template_consolidation_20261212/index.md)
records dependency qualification, native CI, transformations and reception.
The receiving workflow generates fresh standalone projects and runs each native
harness. The starter tests qualify a skeleton; they do not establish coverage or
correctness of an application that has not yet been written. In particular,
Node's empty-source coverage summary is not application coverage.

Generated-project checks qualify components. A live consumer and its receiving
checks remain necessary for estate propagation, as recorded in
[the qualification registry](../registry/canaries.json).

## Licences

Each starter retains its MIT licence. The generator adds the central Apache-2.0
Conductor runtime helper with its own licence and notice under `tooling/`. The
pinned official Conductor submodule retains its upstream licence and history.
Do not replace these scoped notices when renaming a generated project.
