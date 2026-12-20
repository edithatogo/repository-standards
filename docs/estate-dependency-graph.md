# Estate Dependency & Toolchain Graph

Generated: `2026-12-20` | Owner: `edithatogo` | Unarchived source repos: **177**

Source policy: [`registry/toolchain-standards.json`](../registry/toolchain-standards.json) | Machine-readable graph: [`registry/toolchain-dependency-graph.json`](../registry/toolchain-dependency-graph.json)

## Summary

- **Visibility**: `private`: 85, `public`: 92
- **Internal cross-repo edges**: **245**
- **Annotated variations**: **9**
- **Detected drift items**: **39**

## Ecosystem Counts

| Ecosystem | Repositories |
|---|---:|
| `go` | 3 |
| `javascript_typescript` | 16 |
| `julia` | 2 |
| `jvm_android` | 2 |
| `python` | 58 |
| `rust` | 23 |
| `swift` | 1 |

## Control Coverage

| Control | Present | Coverage |
|---|---:|---:|
| `biome` | 3 / 177 | 1.7% |
| `deny_toml` | 19 / 177 | 10.7% |
| `dependabot_yml` | 18 / 177 | 10.2% |
| `merge_conflict_reconcile` | 156 / 177 | 88.1% |
| `offline_ai_security` | 46 / 177 | 26.0% |
| `pre_commit` | 89 / 177 | 50.3% |
| `privacy_secrets` | 142 / 177 | 80.2% |
| `renovate` | 107 / 177 | 60.5% |

## Shared Internal Dependency Hubs

```mermaid
flowchart LR
  n0["workflow_reuse (155 repos)"] --> h0["repository-standards"]
  n1["renovate_preset (81 repos)"] --> h1["renovate-config"]
  n2["manifest_dependency (2 repos)"] --> h2["citeweft"]
  n3["manifest_dependency (2 repos)"] --> h3["models_lang"]
  n4["manifest_dependency (1 repos)"] --> h4["fyi-cli"]
  n5["manifest_dependency (1 repos)"] --> h5["kairos"]
  n6["renovate_preset (1 repos)"] --> h6["paignia"]
  n7["manifest_dependency (1 repos)"] --> h7["repository-standards"]
  n8["renovate_preset (1 repos)"] --> h8["repository-standards"]
```

## Annotated Variations

| Repository | Subject | Actual | Rationale | Review After |
|---|---|---|---|---|
| `edithatogo/* (Rust repos)` | `estate_codemods` | ast-grep + clippy --fix + cargo-deny | OpenRewrite and Moderne CLI do not natively parse Rust yet; use ast-grep and native Cargo/Clippy tooling for Rust repositories. | `2027-06-20` |
| `edithatogo/Academic-project-page-template` | `visibility_and_fork_retirement` | public unarchived fork | Explicitly preserved public fork relationship per conductor/tracks/template_consolidation_20261212/fork-retirement.md. | `2027-12-20` |
| `edithatogo/CallTrack` | `codemod_static_analysis` | org.openrewrite.rewrite:7.39.0 + org.openrewrite.recipe:rewrite-static-analysis:2.41.1 | CallTrack integrates org.openrewrite.rewrite:7.39.0 + rewrite-static-analysis:2.41.1 directly in Gradle (matching strict SHA-256 verification-metadata.xml); Python, TS/JS, and Go repos consume recipes via Moderne CLI (mod) and Code Genome Project. | `2027-06-20` |
| `edithatogo/foi-process` | `rust_advisories` | chrono 0.4.45 (RUSTSEC-2026-0543 unmaintained) | No safe upgrade path for chrono while schemars 1.2.2 depends on chrono 0.4; serde 1.0.230 and serde_json 1.0.157 already upgraded. | `2027-03-31` |
| `edithatogo/fyi-cli` | `rust_advisories` | 7 transitive RustSec exceptions expired 2026-12-14 (arti-client, p256/elliptic-curve, zbus/zvariant) | security/advisory-exceptions.json forbids unauthorized expiry extensions pending upstream crate upgrades or replacement. | `2027-03-31` |
| `edithatogo/legislation` | `archive_consolidation` | standalone TypeScript CLI and MCP server | Only corpus-legislation-nz consolidated into archive-govt-nz; legislation is explicitly excluded as a non-donor consuming published datasets. | `2027-12-20` |
| `edithatogo/paignia` | `structure_lint` | upstream asamarts/alint install.sh returns HTTP 404 | External pinned installer URL unavailable; track upstream replacement or vendor verified binary. | `2027-03-31` |
| `edithatogo/rareburden-commons` | `merge_conflict_observer` | push + workflow_dispatch + schedule (no workflow_run trigger) | Repository policy scripts/check_github_workflows.py explicitly forbids workflow_run triggers. | `2027-06-20` |
| `edithatogo/tobac` | `structure_lint` | upstream asamarts/alint install.sh returns HTTP 404 | External pinned installer URL unavailable; track upstream replacement or vendor verified binary. | `2027-03-31` |

## Drift Summary

| Issue | Count |
|---|---:|
| `dependabot_without_renovate` | 5 |
| `dual_updater` | 13 |
| `missing_merge_conflict_reconcile` | 21 |
