#!/usr/bin/env bash
set -euo pipefail

# One-command local deterministic repository-standards validation runner.
# Runs every installed CLI checker in PATH without requiring cloud LLMs.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

FAIL=0
run_check() {
  local label="$1"
  local bin="$2"
  shift 2
  if ! command -v "$bin" >/dev/null 2>&1; then
    echo "SKIP: ${label} (${bin} not installed)"
    return 0
  fi
  echo "RUN:  ${label}"
  if ! "$@"; then
    echo "FAIL: ${label}" >&2
    FAIL=1
  fi
}

run_check "alint" alint alint check . --format human
run_check "repohealth" repohealth repohealth . --ci --threshold 70 --no-color
run_check "ast-grep rule tests" ast-grep ast-grep test -c ast-grep/sgconfig.yml
run_check "actionlint" actionlint actionlint
run_check "zizmor" zizmor zizmor .github/workflows/
run_check "typos" typos typos --format brief
run_check "pinact" pinact pinact run --check
run_check "conductor views" python3 python3 scripts/sync_conductor_views.py --root . --check --format json

exit "$FAIL"
