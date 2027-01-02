# Astral Python Stack Standard

Status: Preferred default for all non-fork Python repositories in `edithatogo`.

## Target Toolchain

Replace legacy Python tooling (`pip`, `poetry`, `pipenv`, `pyenv`, `black`, `isort`, `flake8`, `mypy`, `pyright`) with:

| Capability | Standard Tool | Pinned Reference |
| --- | --- | --- |
| Package, environment & Python management | `uv` (`pyproject.toml` + `uv.lock`) | `[dependency-groups]` |
| Linting & formatting | `ruff` (`ruff check`, `ruff format`) | `ruff>=0.17.0,<1` |
| Type checking | `ty` (`ty check`) | `ty>=1.5.0,<2` (binary SHA-256 `de0fbbcdecc1de7c6afc6f27719e342786113836ee1dc493c998b5a311e95e2e`) |
| CI runtime setup | `astral-sh/setup-uv` | `36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2` |
| CI lint/format | `astral-sh/ruff-action` | `278981a28ce3188b1e39527901f38254bf3aac89 # v4.1.0` |
| PEP 740 package attestations | `astral-sh/attest-action` | `feb3cb0c981e24ce823147a4d0027be06c8276d5 # v0.0.8` |
| Pre-commit (lint/format) | `astral-sh/ruff-pre-commit` | `580f4ecf88124e8226fb96231fe92f115d14b339 # v0.17.8` |
| Pre-commit (lockfile) | `astral-sh/uv-pre-commit` | `9c045ec19dc98040ec6b39dc18b1939e9640187a # 0.14.0` |
| Editor recommendations | `.vscode/extensions.json` | `charliermarsh.ruff`, `astral-sh.ty` |

## Standard `pyproject.toml` Baseline

```toml
[dependency-groups]
dev = [
  "pytest==9.2.0",
  "pytest-cov==7.1.0",
  "ruff>=0.17.0,<1",
  "ty>=1.5.0,<2",
]

[tool.ruff]
line-length = 100
target-version = "py314"

[tool.ruff.lint]
select = ["E", "W", "F", "I", "UP", "B", "SIM"]

[tool.ty.environment]
python-version = "3.14"

[tool.ty.src]
include = ["src", "tests"]
```

## Standard Reusable CI Workflow

Call `.github/workflows/reusable-python-astral-ci.yml` pinned to a full 40-character commit SHA:

```yaml
jobs:
  ci:
    permissions:
      contents: read
    uses: edithatogo/repository-standards/.github/workflows/reusable-python-astral-ci.yml@<40-char-sha>
    with:
      python-version: "3.15"
```

## Standard Pre-Commit Hooks

```yaml
- repo: https://github.com/astral-sh/ruff-pre-commit
  rev: 580f4ecf88124e8226fb96231fe92f115d14b339 # v0.17.8
  hooks:
    - id: ruff-check
    - id: ruff-format
- repo: https://github.com/astral-sh/uv-pre-commit
  rev: 9c045ec19dc98040ec6b39dc18b1939e9640187a # 0.14.0
  hooks:
    - id: uv-lock
```

## Standard VS Code Extensions (`.vscode/extensions.json`)

```json
{
  "recommendations": [
    "charliermarsh.ruff",
    "astral-sh.ty"
  ]
}
```

## Deterministic Downstream Migration

Use the stdlib-only migrator (dry-run by default):

```bash
python3 scripts/py_astral/migrate_astral_stack.py --repo /path/to/repo
python3 scripts/py_astral/migrate_astral_stack.py --repo /path/to/repo --apply --add-workflow --add-pre-commit --standards-ref <40-char-sha> --verify
```

All downstream changes must be submitted on isolated branches as Pull Requests — never push directly to `main`.

See [Estate Dependency & Toolchain Control Plane](estate-dependency-control-plane.md) for the weekly graph analyzer, local `mini-swe-agent` advisor loop, Arrow/Parquet/DuckDB data plane, `pytest` plugin suite, `tox`/`nox` retirement policy, and cross-OS/arch CI matrix.
