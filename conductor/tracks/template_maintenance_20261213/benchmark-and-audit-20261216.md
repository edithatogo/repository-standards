# Starter Maintenance Benchmark, Compatibility, and Audit Record (2026-12-16)

Observed on 16 December 2026 against `edithatogo/repository-standards` base `main`
(`fa66ebd`, incorporating PR `#508` at `b754ce5c` and PR `#516` at `ece689c`).

> **Scope boundary:** All measurements and checks below qualify starter
> components under `templates/` only. Generated component checks do **not**
> satisfy F04 live-consumer qualification (per `registry/canaries.json` and
> `spec.md`).

## 1. Execution Environment and Baseline Measurement

### Environment constraints

- **Local sandbox runtime:** Python `3.12.16` (`/venv/bin/python`), `pytest 9.2.0`,
  `coverage 7.17.3` (with C extension), `GNU Make 4.3`, `uv 0.13.9`.
- **Absent local runtimes:** Python `3.15.3`, `node`, and `npm` are not installed
  in this sandbox (`node: command not found`, `npm: command not found`).
  `uv lock --check --offline` exits `2` locally because `templates/{python,data}/pyproject.toml`
  declares `requires-python = ">=3.14"`.
- **Authoritative starter CI target:** Python `3.15.3` (`.python-version`,
  `templates/{python,data}/.github/workflows/ci.yml`, and
  `.github/workflows/template-catalog.yml`; reusable `.github/workflows/{python,data}-ci.yml`
  defaults to `"3.15.2"` when unoverridden), `uv==0.13.15` (`requirements-tools.txt`),
  `pytest==9.2.0`, `pytest-cov==7.1.0`, `coverage==7.18.0`, `hatchling==1.33.0`,
  and `hatch-vcs==0.5.0` (`uv.lock`).
- **Sandbox plugin isolation:** Default `/venv` auto-loads five unrelated
  third-party pytest entry-point plugins (`anyio`, `fast_array_utils`,
  `jaxtyping`, `typeguard`, `zarr.testing`), adding ~7.3–7.8 s of startup
  overhead (`8.3676 s` median on `python`, `7.8739 s` median on `data`, n=3).
  To match the locked starter environment (`pytest` + `pytest-cov` only), local
  paired benchmarks set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` and stage a clean
  PEP 621 fallback `0.0.0` metadata overlay in `/tmp` (matching `hatch-vcs`
  `fallback_version = "0.0.0"` on Git-less exports).

### Historical CI-toolchain baseline (Python 3.15.2, 2026-12-12)

From `conductor/tracks/template_consolidation_20261212/candidate-validation.json`:

| Starter | Command | Executed tests | Duration (s) | Exit | Log SHA-256 |
| --- | --- | --- | --- | --- | --- |
| `templates/python` | `make verify` (`uv sync` + `pytest --cov --cov-report=xml` + `uv build`) | 1 | 1.32 | 0 | `sha256:0c4e5cf7738c461949adc9f20aa9d6290afa5f3fa8a9832412805195f47a7a4b` |
| `templates/data` | `make verify` (`uv sync` + `pytest --cov --cov-report=xml` + `uv build`) | 2 | 1.11 | 0 | `sha256:7b9f299f12384132a35188ea151598340ca5050f59826f1a123faf19253dc5c1` |

### Local baseline before changes (Python 3.12.16, clean autoload-disabled, n=5)

| Starter | Plain `pytest -q` median (min–max, s) | `coverage(ctrace)+xml` median (min–max, s) | `coverage(sysmon)+xml` line-only median (min–max, s) | Tests passed | Collection with stray outside file (no `testpaths`) |
| --- | --- | --- | --- | --- | --- |
| `templates/python` | 0.5854 (0.5751–0.6819) | 1.2808 (1.2358–1.4686) | 1.1023 (1.0865–1.1309) | 1 | 2 tests collected (leaked outside `tests/`) |
| `templates/data` | 0.5834 (0.5517–0.6161) | 1.3099 (1.2384–1.4907) | 1.0998 (1.0426–1.1106) | 2 | 3 tests collected (leaked outside `tests/`) |

## 2. Bounded Local Selection Without Reducing Full CI

Minimal additions applied symmetrically to `templates/python/` and `templates/data/`:

1. **`pyproject.toml` (`[tool.pytest.ini_options]`):**
   - `testpaths = ["tests"]`: prevents pytest from scanning `.tooling/`,
     `tooling/`, `scripts/`, `.repo-tools/`, or user scratch directories.
   - `addopts = "--strict-markers"`: fails fast on typoed/unregistered markers
     without deselecting any tests.
   - Registered `slow` marker:
     `"slow: marks slow or expensive tests excluded from opt-in local fast runs (-m 'not slow')"`.
   - Zero changes to `[build-system]`, `[project]`, `[project.optional-dependencies]`,
     `[tool.hatch.*]`, `[tool.uv]`, `uv.lock`, or `requirements-tools.txt`.
2. **`Makefile`:**
   - `verify` is **byte-identical** to before:
     `uv sync --locked --extra test`, `uv run --locked --extra test python -m pytest --cov --cov-report=xml`,
     and `uv build --no-sources`.
   - Added opt-in `test-fast` target:
     `uv run --locked --extra test python -m pytest -m "not slow"`.
3. **`.github/workflows/ci.yml`:** Unmodified; continues invoking `make verify`
   with the full test suite, coverage XML upload, and distribution build.
4. **`CONTRIBUTING.md`:** Documented `make test-fast` as opt-in local iteration
   while keeping `make verify` authoritative for full verification and CI.

## 3. `sysmon` and Acceleration Tool Compatibility Qualification

### Empirical `coverage 7.17.3` core matrix on Python 3.12.16 (probe harness)

| Core (`COVERAGE_CORE`) | Branch coverage | `dynamic_context = test_function` | Exit | Observed time (s) | Compatibility outcome |
| --- | --- | --- | --- | --- | --- |
| `ctrace` | No | No | 0 | 10.010 | Passed (100% line coverage) |
| `ctrace` | Yes | No | 0 | 10.230 | Passed (100% branch coverage) |
| `ctrace` | No | Yes | 0 | 12.209 | Passed |
| `ctrace` | Yes | Yes | 0 | 12.362 | Passed |
| `pytrace` | No | No | 0 | 19.829 | Passed (~2x slower than `ctrace`) |
| `pytrace` | Yes | No | 0 | 19.808 | Passed |
| `sysmon` | No | No | 0 | 7.563 | Passed cleanly (line-only) |
| `sysmon` | Yes | No | 0 | 9.958 | Fallback + `CoverageWarning (no-sysmon)`: `sys.monitoring can't measure branches in this version` |
| `sysmon` | No | Yes | 0 | 12.204 | Fallback + `CoverageWarning (no-sysmon)`: `it doesn't yet support dynamic contexts` |
| `sysmon` | Yes | Yes | 0 | 12.247 | Fallback + `CoverageWarning (no-sysmon)` |

On the clean starter harness (`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, line-only, n=5),
`COVERAGE_CORE=sysmon` measured `1.1023 s` vs `1.2808 s` for `ctrace` on `python`
(-13.9%) and `1.0998 s` vs `1.3099 s` on `data` (-16.0%).

### Source-verified `coverage.py` selection rules (`coverage/env.py`, `coverage/core.py`)

- `SYSMON_DEFAULT = CPYTHON and PYVERSION >= (3, 14)`: on the starters' target
  `requires-python = ">=3.14"` and CI Python `3.15.3` (with locked `coverage==7.18.0`),
  `coverage.py` automatically selects `sysmon` when compatible.
- `branch_right_left = pep669 and (PYVERSION > (3, 14, 0, "alpha", 5, 0))`:
  `sysmon` branch coverage is unavailable on Python 3.12–3.13 and enabled on
  Python 3.14+.
- `SysMonitor` still declares `supports_plugins = False` and
  `supports_dynamic_contexts = False`, and `Core.__init__` rejects `sysmon`
  whenever `dynamic_contexts` is enabled or `concurrency` includes `greenlet`,
  `eventlet`, or `gevent`.

### Qualified vs. rejected options

- **Qualified (adopted):**
  - `testpaths = ["tests"]`, `addopts = "--strict-markers"`, registered `slow`
    marker, and opt-in `make test-fast` (`pytest -m "not slow"`).
  - Leave `[tool.coverage.run]` `core` **unset** so `coverage 7.18.0` uses
    `sysmon` automatically on Python `>=3.14` / `3.15.3` where supported and
    falls back cleanly without `CoverageWarning (no-sysmon)` when downstream
    projects add dynamic contexts, file-tracer plugins, or greenlet concurrency.
    Native Python `3.15.3` execution confirmation belongs to hosted
    `template-catalog.yml` CI.
- **Rejected (explicitly not adopted in starters):**
  - **Forcing `[tool.coverage.run] core = "sysmon"`:** Emits `CoverageWarning`
    (fatal under `-W error`) whenever downstream projects enable
    `dynamic_context`, file-tracer plugins, greenlet/eventlet/gevent
    concurrency, or branch coverage on Python 3.12/3.13; unnecessary on Python
    3.14+/3.15.3 where `SYSMON_DEFAULT` is already automatic.
  - **`pytest-testmon` in starter locks:** Would add an unpinned third-party
    test-graph dependency and local SQLite state (`.testmondata`) for 1–2
    skeleton tests; downstream repositories should opt in only once suite size
    justifies it and rebuild its DB after dependency/inventory changes.
  - **`pytest-picked`:** Rejected per donor issues `#1`/`#3`; adds external
    git-diff plugin dependency without benefit for 1–2 skeleton tests.
  - **`freezegun`:** Rejected per donor issues `#1`/`#3`; prefer explicit
    injectable clocks and avoid global time freezing around asyncio/concurrency.

## 4. Paired Before/After Evidence and Behavior Preservation

Freshly generated starters (`scripts/create_project.py`), Python 3.12.16,
`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `-W error` on pytest invocations:

| Starter | Metric (n=5 unless noted) | Before (Baseline) | After (`testpaths` + `slow` + `test-fast`) | Delta / Verification |
| --- | --- | --- | --- | --- |
| `python` | Full CI-equiv `coverage(ctrace)+xml` median (min–max, s) | 1.2808 (1.2358–1.4686), 1 passed | 1.2125 (1.1651–1.2732), 1 passed | Behavior preserved (1/1 passed) |
| `python` | Plain full `pytest -q` median (min–max, s) | 0.5854 (0.5751–0.6819), 1 passed | 0.5319 (0.5019–0.6788), 1 passed | Zero warnings under `-W error` |
| `python` | Opt-in fast `-m "not slow"` median (min–max, s) | N/A | 0.5227 (0.5089–0.5311), 1 passed | **56.9% faster** than CI cov+xml |
| `python` | Collection with stray outside test file | 2 collected (leaked) | 1 collected (isolated to `tests/`) | Leakage eliminated |
| `python` | Synthetic 0.25 s `@pytest.mark.slow` (n=3) | N/A | Full: 0.7642 s (2 passed) vs Fast: 0.5152 s (1 passed, 1 deselected) | CI runs slow; fast excludes slow |
| `python` | Unregistered `@pytest.mark.unregistered_typo` | Allowed with warning | Exit code 2 (`--strict-markers`) | Fail-closed enforced |
| `data` | Full CI-equiv `coverage(ctrace)+xml` median (min–max, s) | 1.3099 (1.2384–1.4907), 2 passed | 1.2164 (1.2022–1.2327), 2 passed | Behavior preserved (2/2 passed) |
| `data` | Plain full `pytest -q` median (min–max, s) | 0.5834 (0.5517–0.6161), 2 passed | 0.5391 (0.5217–0.5544), 2 passed | Zero warnings under `-W error` |
| `data` | Opt-in fast `-m "not slow"` median (min–max, s) | N/A | 0.5235 (0.5169–0.5780), 2 passed | **57.0% faster** than CI cov+xml |
| `data` | Collection with stray outside test file | 3 collected (leaked) | 2 collected (isolated to `tests/`) | Leakage eliminated |
| `data` | Synthetic 0.25 s `@pytest.mark.slow` (n=3) | N/A | Full: 0.7803 s (3 passed) vs Fast: 0.5221 s (2 passed, 1 deselected) | CI runs slow; fast excludes slow |
| `data` | Unregistered `@pytest.mark.unregistered_typo` | Allowed with warning | Exit code 2 (`--strict-markers`) | Fail-closed enforced |

Automated regression coverage is enforced in `tests/test_template_maintenance.py`.

## 5. KaTeX-Chain Remediation and Markdown Lint/Audit Status

### Verified lockfile inventory

- **`templates/docs/package.json` & `templates/docs/package-lock.json`**
  (`lockfileVersion: 3`, 89 package entries):
  - `markdownlint-cli2@0.24.2` (`sha512-bgxzhJkgR7t2puRgePHZYVqKzC90etPzxOC+9ZNATjAVJB2zs7EAolfF1inVsrkgYN+ykVIHIxk0WypG2VVLZA==`)
  - `markdownlint@0.42.2` (`sha512-IhlUBVT+kHBX+u3EjEsQdFB4q0Rl0Hx+JsGsvVkonNut1/n8Kv8yXzwk0pazC9uF35JlwMZ+LxV4CQ9YNAbG8w==`)
  - `micromark-extension-math@3.1.0` (`sha512-lvEqd+fHjATVs+2v/8kg9i5Q0AP2k85H0WUOwpIVvUML8BapsMvh1XAogmQjOCsLpoKRCVQqEkQBB3NhVBcsOg==`) — upstream `dependencies` still declares `"katex": "^0.16.0"` and `"@types/katex": "^0.16.0"`.
  - `katex@0.19.1` (`sha512-jG8uKntjSEcm2EpQOh0XturpPuuC9r3Sq5HLHdsFdWZT27E672SF19QEi+of0/YeOy15lDgRhKvr5614uRrEfA==`) — pinned via scoped npm override `"overrides": { "micromark-extension-math": { "katex": "0.19.1" } }` introduced in PR `#508` (`b754ce5c1d27849a4491b57a1c4830bb567bafac`, 16 December 2026).
  - `@types/katex@0.16.8` (`sha512-trgaNyfU+Xh2Tc+ABIb44a5AYUpicB3uwirOioeOkNPPbmgRNtcWyDeeFRzjPZENO9Vq8gvVqfhaaXWLlevVwg==`).
- **`templates/node/package.json` & `templates/node/package-lock.json`**
  (`lockfileVersion: 3`, 1 package entry): root `replace-me@0.1.0` only; zero
  external runtime or dev dependencies (uses native `node --test` coverage).
- **PR `#516` (`ece689c342512afd7ab6bb92de06a99a2c073f65`) verification:**
  Remediated all 50 Dependabot alerts in `tooling/npm-cli` and
  `tooling/renovate-validation`, added `tooling/npm-cli/audit_upstream_backport.py`
  and `--audit-level=low` checks for `tooling/npm-cli` and
  `tooling/npm-cli/build-tools` to `templates/{docs,node}/.github/workflows/ci.yml`,
  and left `templates/docs/package.json` and `templates/docs/package-lock.json`
  unchanged.

### Honest remaining status (Plan item 5 remains open `[ ]`)

1. **Upstream range constraint still unresolved:** Although PR `#508` reduced
   `templates/docs` `npm audit` findings from 4 to 0 on Node 26.15.0 / npm 12.2.3
   with inline/display math checks via the scoped `katex@0.19.1` override,
   upstream `micromark-extension-math@3.1.0` still declares `"katex": "^0.16.0"`.
   Per `spec.md`, the override must be retired once a supported upstream
   `micromark-extension-math` release natively accepts `katex >= 0.18.2`.
2. **Local lint/audit not executable in sandbox:** `node` and `npm` are absent
   in this sandbox, so fresh local `npm ci`, `npm audit --audit-level=low`, and
   `markdownlint-cli2` runs could not be executed here. Hosted
   `template-catalog.yml` CI (Node 26.15.0 + `tooling/npm-cli` npm 12.2.3)
   remains required for live verification.

## 6. New-Path Dependency-Provider Observations

### Static catalogue and `renovate.json` audit (`templates/catalog.json`, 7 starters)

- **Zero competing Dependabot configs:** No `.github/dependabot.yml` exists
  anywhere under `templates/**`.
- **Standalone starter configs:** All seven starters retain their own
  `templates/<id>/renovate.json` (`extends: ["github>edithatogo/renovate-config"]`,
  `dependencyDashboard.enabled: true`) for generated projects.
- **Central `renovate.json` coverage:**
  - `pip_requirements.ignorePaths` excludes `tooling/agent-skills-apm/requirements.txt`,
    tests, examples, and caches, and does **not** exclude `templates/**`
    (covering `templates/{python,data}/requirements-tools.txt`). `pip-compile` is
    scoped exclusively to `/^tooling/agent-skills-apm/requirements\.txt$/`.
  - `pep621`/`uv` (`templates/{python,data}/{pyproject.toml,uv.lock}`),
    `npm` (`templates/{docs,node}/{package.json,package-lock.json}`),
    `cargo` (`templates/rust/{Cargo.toml,Cargo.lock}` — currently 0 dependencies),
    and `github-actions` (16 workflow files under `templates/*/.github/workflows/*.yml`,
    grouped under `groupName: "github-actions"`) are not excluded.

### Live GitHub Dependency Dashboard observation (Issue `#115`, 2026-12-16T09:28:02Z)

Readback of `https://github.com/edithatogo/repository-standards/issues/115`
(`body` length `49,930` characters):

- **Observed `templates/*` workflow discovery (`github-actions (83)`):**
  10 template workflow files appeared verbatim before body truncation:
  `templates/data/.github/workflows/{privacy-secrets,scorecard}.yml`,
  `templates/docs/.github/workflows/{ci,privacy-secrets}.yml`,
  `templates/latex/.github/workflows/{ci,privacy-secrets}.yml`,
  `templates/node/.github/workflows/privacy-secrets.yml`,
  `templates/python/.github/workflows/privacy-secrets.yml`,
  `templates/rust/.github/workflows/privacy-secrets.yml`, and
  `templates/typst/.github/workflows/ci.yml` (truncated at 1 entry).
- **Dashboard truncation boundary:** The issue body truncated at `49,930`
  characters inside `templates/typst/.github/workflows/ci.yml`, omitting
  alphabetical manager sections after `github-actions` (`npm`, `pep621`,
  `pip_requirements`, etc.) from the rendered issue text even though active
  update branches (`renovate/uv-0.x` -> `uv v0.13.16`,
  `renovate/google-gemini-cli-0.x` -> `0.74.0`, `renovate/pip-compile-refresh`)
  confirm those managers execute.
- **Observed coverage gaps to track in follow-up maintenance:**
  1. `templates/rust/Cargo.toml` has empty `[dependencies]`, so `cargo (3)` in
     `#115` does not list it (expected for a dependency-free skeleton).
  2. `templates/{python,data,node,rust}/.github/workflows/ci.yml` and
     `templates/latex/.github/workflows/merge-conflict-reconcile.yml` reference
     only same-repository reusable workflows (`edithatogo/repository-standards/.github/workflows/*@a23be110...`)
     and were not listed under `github-actions` in `#115`.
  3. Inline shell downloads in `templates/typst/.github/workflows/ci.yml`
     (`typst v0.15.1`, `typstyle v0.15.4`, SHA-256 pins) and the `docker_image`
     input in `templates/latex/.github/workflows/ci.yml`
     (`ghcr.io/xu-cheng/texlive-debian@sha256:78ac2204...`) have no
     `customManagers` regex in root `renovate.json`.
  4. Root `renovate.json` currently has no `templates/**`-scoped `packageRules`
     qualification notes or automerge holds (unlike `tooling/npm-cli`,
     `tooling/renovate-validation`, `tooling/agent-skills-apm`, and
     `security/offline-ai/provision/*`).
