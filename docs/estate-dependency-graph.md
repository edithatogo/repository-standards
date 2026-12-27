# Estate Dependency & Toolchain Graph

This repository tracks **canonical toolchain standards and annotated exceptions** in [`registry/toolchain-standards.json`](../registry/toolchain-standards.json).

To respect the public/private boundary (`AGENTS.md`), **no per-repository private inventory snapshot is committed here**. Instead, dependency relationships are queried live on demand via GitHub GraphQL (`dependencyGraphManifests` completeness headers and repository metadata) and the GitHub Dependency Graph SBOM API (`/dependency-graph/sbom`) using [`scripts/build_dependency_graph.py`](../scripts/build_dependency_graph.py).

## Usage

Validate the committed standards registry offline:

```bash
python3 scripts/build_dependency_graph.py --offline-validate
```

Query the public estate live (writes JSON to stdout):

```bash
python3 scripts/build_dependency_graph.py
```

Query including private repositories into a local, untracked file (writing `--include-private` inside `registry/` is refused):

```bash
python3 scripts/build_dependency_graph.py --include-private --graph-out /tmp/estate-graph.json
python3 scripts/build_dependency_graph.py --offline-validate --graph-in /tmp/estate-graph.json
```

## Key Toolchain Standards

- **Updater**: Renovate (`github>edithatogo/renovate-config`), replacing duplicate Dependabot version-update configs.
- **Runner hardening**: Native GitHub least-privilege `permissions`, `persist-credentials: false`, 40-char SHA pinning, and `zizmor` / `actionlint` (no third-party StepSecurity Harden-Runner).
- **Codemods**: OpenRewrite (`Apache-2.0`) for JVM/Android, Python, TS/JS, Go, YAML, JSON, GitHub Actions, and Docker. Proprietary Moderne CLI (`mod`) is not a canonical requirement. Rust uses `ast-grep` + `clippy --fix` + `cargo-deny`.
- **Vulnerability scanning**: `Grype` (over `Syft` SBOMs) + Apache-2.0 `OSV-Scanner`.
- **Workflow hygiene**: `shellcheck` + `shfmt`, actor/branch bot-loop suppression, and phased tool ordering (`format -> lint -> sast -> test`).
