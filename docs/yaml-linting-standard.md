# YAML Linting Standard (`yamllint` + `check-jsonschema`)

GitHub Actions workflow semantics and security remain owned by **`actionlint`** and **`zizmor`**.
For non-workflow YAML (`.pre-commit-config.yaml`, `CITATION.cff`, `mkdocs.yml`, `_quarto.yml`,
`docker-compose.yml`, simulation configs, and agent configs), the estate standardizes on a
**relaxed, bug-catching `.yamllint.yml`** paired with **`check-jsonschema`**.

## Canonical `.yamllint.yml`

- **Active bug-catching rules:** YAML syntax, `key-duplicates`, `colons`, `braces`, `hyphens`,
  `commas`, `octal-values`, and `truthy` (`check-keys: false` so GitHub Actions `on:` passes).
- **Disabled style rules:** `line-length` (avoids clashing with 40-char SHA pins),
  `document-start`, `comments`, `comments-indentation`, `indentation`, `empty-lines`, `new-lines`,
  `brackets`, `trailing-spaces`, and `new-line-at-end-of-file` (whitespace/EOF are already owned by
  `pre-commit-hooks`).

## CI Concurrency Hygiene

Do **not** create a standalone `yamllint` CI job across repositories under the 20-job free-tier cap.
Instead:

1. Copy `.yamllint.yml` from `templates/python/.yamllint.yml` (or repo root).
2. Add SHA-pinned `adrienverge/yamllint` (`v1.38.0`) and `python-jsonschema/check-jsonschema`
   (`0.40.0`) to `.pre-commit-config.yaml`.
3. Run `uvx yamllint==1.38.0 -c .yamllint.yml .` as a step inside an **existing** quality job (as
   done inside `actionlint` in `.github/workflows/source-quality.yml`).
