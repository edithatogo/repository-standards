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

Run from a target repository root (via `multi-gitter` or directly) using a Gradle init script (`-I`) so Gradle keeps the consumer repository as its project root:

```bash
gradle -I /path/to/repository-standards/tooling/openrewrite/init.gradle rewriteDryRun \
  -PrewriteRecipe=org.openrewrite.github.FindOrAddPermissions
```

Do **not** pass `-p /path/to/repository-standards/tooling/openrewrite`, because `-p` changes Gradle's start directory away from the target repository and causes OpenRewrite to inspect the harness directory instead of the consumer project.

Example `init.gradle` (if running against a repository that does not already declare the OpenRewrite plugin):

```groovy
initscript {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
    dependencies {
        classpath 'org.openrewrite:plugin:7.39.0'
    }
}

allprojects {
    apply plugin: org.openrewrite.gradle.RewritePlugin
    repositories { mavenCentral() }
    dependencies {
        rewrite 'org.openrewrite.recipe:rewrite-static-analysis:2.41.1'
        rewrite 'org.openrewrite.recipe:rewrite-github-actions:2.20.0'
        rewrite 'org.openrewrite.recipe:rewrite-docker:0.3.0'
        rewrite 'org.openrewrite.recipe:rewrite-terraform:2.11.0'
    }
    rewrite {
        def selected = providers.gradleProperty('rewriteRecipe').orNull
        activeRecipe(selected ?: 'org.openrewrite.github.FindOrAddPermissions')
    }
}
```
