# Estate Dependency & Toolchain Graph

This repository tracks **canonical toolchain standards and annotated exceptions** in [`registry/toolchain-standards.json`](../registry/toolchain-standards.json).

To respect the public/private boundary (`AGENTS.md`), **no per-repository private inventory snapshot is committed here**. Instead, dependency relationships are queried live on demand via GitHub GraphQL (`dependencyGraphManifests` completeness headers and repository metadata) and the GitHub Dependency Graph SBOM API (`/dependency-graph/sbom`) using [`scripts/build_dependency_graph.py`](../scripts/build_dependency_graph.py).

## Usage

Use the repository's installed `.venv` from [development setup](../README.md#installation-and-development).
The graph uses the directly pinned, hash-verified `json5` package; it does not
require Node or the Renovate validation installation. For a graph-only environment:

```bash
python3.15 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r tooling/estate-evidence-requirements.txt
```

Validate the committed standards registry offline:

```bash
.venv/bin/python scripts/build_dependency_graph.py --offline-validate
```

Query the public estate live (writes JSON to stdout):

```bash
.venv/bin/python scripts/build_dependency_graph.py
```

Query including private repositories into a local, untracked file (writing `--include-private` inside `registry/` is refused):

```bash
.venv/bin/python scripts/build_dependency_graph.py --include-private --graph-out /tmp/estate-graph.json
.venv/bin/python scripts/build_dependency_graph.py --offline-validate --graph-in /tmp/estate-graph.json
```

## Renovate parsing contract

JSON and JSON5 configuration use one parser. Strings retain their literal values,
including comment markers and commas before `}` or `]`. The graph accepts one
complete object and rejects duplicate keys, nonfinite numbers (including floating
point overflow), inputs over 64 KiB in UTF-8, and nesting over 32 containers.
These duplicate, number and size/depth checks deliberately tighten the former
normalizer's behavior. Malformed, empty, unavailable or unsupported configuration
emits `renovate_parse_error`; file presence still sets `controls.renovate` and
other graph edges remain available.

The parser has no per-call timeout. Input and result-depth limits plus handling
of its `RecursionError` bound the supported input contract; the scheduled job
retains its existing 20-minute timeout. This graph adapter does not change the
community/bootstrap auditor's separate JSON5 `unknown` result.

## Key Toolchain Standards

- **Updater**: Renovate (`github>edithatogo/renovate-config`), replacing duplicate Dependabot version-update configs.
- **Runner hardening**: Native GitHub least-privilege `permissions`, `persist-credentials: false`, 40-char SHA pinning, and `zizmor` / `actionlint` (no third-party StepSecurity Harden-Runner).
- **Codemods**: OpenRewrite (`Apache-2.0`) for JVM/Android, Python, TS/JS, Go, YAML, JSON, GitHub Actions, and Docker. Proprietary Moderne CLI (`mod`) is not a canonical requirement. Rust uses `ast-grep` + `clippy --fix` + `cargo-deny`.
- **Vulnerability scanning**: `Grype` (over `Syft` SBOMs) + Apache-2.0 `OSV-Scanner`.
- **Workflow hygiene**: `shellcheck` + `shfmt`, actor/branch bot-loop suppression, and phased tool ordering (`format -> lint -> sast -> test`).
- **Control plane & weekly advisor**: See [Estate Dependency & Toolchain Control Plane](estate-dependency-control-plane.md) for `scripts/estate/analyze_dependency_graph.py`, the paired local `mini-swe-agent` advisor, and graph-driven rollout waves.
