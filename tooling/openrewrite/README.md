# Apache-2.0 OpenRewrite Multi-Language Hub Harness

Runs open-source **OpenRewrite** (`org.openrewrite.rewrite:7.39.0`, Apache-2.0) **without** the proprietary Moderne CLI (`mod`) across supported non-JVM text/infrastructure formats and JVM/Android codebases:

- **Java / Kotlin** (`rewrite-static-analysis`)
- **YAML & GitHub Actions** (`rewrite-github-actions`, `rewrite-yaml`)
- **Dockerfile** (`rewrite-docker`)
- **JSON, XML, Properties** (built into OpenRewrite core)
- **HCL / Terraform** (`rewrite-terraform`)

## Why Python / JS / TS / Go Are Excluded Here

OpenRewrite's `rewrite-python`, `rewrite-javascript`, and `rewrite-go` parsers use socket-based remote workers under the **Moderne Source Available License** and require `mod`. Use OSS **`ast-grep`**, **`Ruff --fix`**, **`Biome --write`**, **`clippy --fix`**, and **`go fix`** for those languages.

## Usage

Run from an **existing Gradle project** root (i.e., a repository containing `settings.gradle` or `settings.gradle.kts`, such as `CallTrack`) via `multi-gitter` or directly using the shipped Gradle init script (`tooling/openrewrite/init.gradle`):

```bash
gradle -I /path/to/repository-standards/tooling/openrewrite/init.gradle rewriteDryRun \
  -PrewriteRecipe=org.openrewrite.github.FindOrAddPermissions
```

Do **not** pass `-p /path/to/repository-standards/tooling/openrewrite`, because `-p` changes Gradle's start directory away from the target repository and causes OpenRewrite to inspect the harness directory instead of the consumer project.

Non-Gradle repositories (YAML, GitHub Actions, Dockerfile, or HCL without `settings.gradle` / `settings.gradle.kts`) cannot invoke `gradle -I` directly; use OSS **`ast-grep`**, **`actionlint`**, **`zizmor`**, **`pinact`**, and **`shfmt`** for those repositories instead.
