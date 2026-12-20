# Supported Runtime & Dependency Version Policy (N-1 / N-2)

Source of truth: [`registry/runtime-support-policy.json`](../registry/runtime-support-policy.json).

To cut CI matrix bloat and stop carrying EOL compatibility shims across the estate, repositories standardize on **only the current release and 1–2 versions behind it** (`N`, `N-1`, and LTS equivalents):

| Runtime / Ecosystem | Supported Window | Drop | Notes |
| --- | --- | --- | --- |
| **Python** | **`3.14`**, **`3.15`** (`requires-python = ">=3.14"`) | `<=3.13` | Drop legacy `3.11`/`3.12`/`3.13` CI matrix entries during consolidation. |
| **Node.js** | **`22`**, **`24`** (`engines.node: ">=22"`) | `<=20` | Active and Maintenance LTS lines only. |
| **Go** | **`1.24`**, **`1.25`** | `<=1.23` | `N` and `N-1` per upstream Go support window. |
| **Rust** | MSRV within 2 minor releases of stable | Older MSRVs | Enforce via `clippy` and `cargo-deny`. |
| **JVM / Android** | JDK LTS **`17`**, **`21`** | JDK `<=11` | OpenRewrite (`Apache-2.0`) runs natively via Gradle. |
| **GitHub Actions** | Latest major, **40-char lowercase SHA** | Mutable tags | Enforced via `pinact`, `zizmor`, and `actionlint`. |

## Multi-Language OpenRewrite Strategy (Without Proprietary Moderne CLI)

- **Apache-2.0 OpenRewrite** (`tooling/openrewrite/`): runs without Moderne CLI for **Java, Kotlin, YAML, GitHub Actions, Docker, JSON, XML, Properties, and HCL/Terraform**.
- **Non-JVM languages** (Python, JS/TS, Go, Rust): OpenRewrite's non-JVM remote parsers carry the Moderne Source Available license and require `mod`. Use OSS **`ast-grep`** (`ast-grep/`), **`Ruff --fix`**, **`Biome --write`**, **`clippy --fix`**, and **`go fix`** instead, orchestrated cross-repo with **`multi-gitter`**.
