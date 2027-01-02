#!/usr/bin/env bash
set -euo pipefail

# Estate rollout wrapper for hybrid dynamic versioning using multi-gitter.
# Dry-run by default; pass --apply to execute multi-gitter against target repos.

OWNER="edithatogo"
STANDARDS_REF=""
MODE="dry-run"
ALLOW_AGENT="false"
REPOS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --owner) OWNER="$2"; shift 2 ;;
    --standards-ref) STANDARDS_REF="$2"; shift 2 ;;
    --repo) REPOS+=("$2"); shift 2 ;;
    --apply) MODE="apply"; shift ;;
    --dry-run) MODE="dry-run"; shift ;;
    --allow-agent) ALLOW_AGENT="true"; shift ;;
    *) echo "Unknown flag: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$STANDARDS_REF" ]]; then
  STANDARDS_REF="$(git rev-parse HEAD)"
fi
if [[ ! "$STANDARDS_REF" =~ ^[0-9a-f]{40}$ ]]; then
  echo "ERROR: --standards-ref must be a full 40-character commit SHA" >&2
  exit 2
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MIGRATE_SCRIPT="${REPO_ROOT}/scripts/versioning/migrate_dynamic_versioning.py"

WORK_SCRIPT="$(mktemp)"
trap 'rm -f "$WORK_SCRIPT"' EXIT
cat > "$WORK_SCRIPT" <<EOF
#!/usr/bin/env bash
set -euo pipefail
mkdir -p .github/workflows

cat > .github/workflows/pr-gate.yml <<'YAML'
name: PR Version Gate
on:
  pull_request:
    types: [opened, edited, synchronize, reopened]
  issue_comment:
    types: [created]
permissions:
  contents: read
  pull-requests: write
jobs:
  version-gate:
    uses: ${OWNER}/repository-standards/.github/workflows/reusable-pr-version-gate.yml@${STANDARDS_REF}
    with:
      standards_ref: ${STANDARDS_REF}
      pr_number: \${{ github.event.pull_request.number || github.event.issue.number || '' }}
      pr_title: \${{ github.event.pull_request.title || '' }}
      pr_body: \${{ github.event.pull_request.body || '' }}
      base_ref: \${{ github.event.pull_request.base.ref || 'main' }}
      comment_body: \${{ github.event.comment.body || '' }}
YAML

cat > .github/workflows/release.yml <<'YAML'
name: Dynamic Release
on:
  push:
    branches: [main]
  workflow_dispatch: {}
permissions:
  contents: write
  pull-requests: write
jobs:
  release:
    uses: ${OWNER}/repository-standards/.github/workflows/reusable-dynamic-release.yml@${STANDARDS_REF}
    with:
      standards_ref: ${STANDARDS_REF}
      release_mode: release-please
YAML

MIGRATE_ARGS=(--repo . --apply --skip-build-check)
if [[ "${ALLOW_AGENT}" == "true" ]]; then
  MIGRATE_ARGS+=(--allow-agent)
fi
python3 "${MIGRATE_SCRIPT}" "\${MIGRATE_ARGS[@]}"
EOF
chmod +x "$WORK_SCRIPT"

MG_ARGS=(
  run "$WORK_SCRIPT"
  --branch chore/dynamic-versioning-rollout
  --commit-message "chore(versioning): adopt hybrid dynamic versioning thin callers"
  --pr-title "chore(versioning): adopt hybrid dynamic versioning thin callers"
  --pr-body "Installs thin callers for reusable-pr-version-gate and reusable-dynamic-release pinned to ${STANDARDS_REF}."
)
if [[ "$MODE" == "dry-run" ]]; then
  MG_ARGS+=(--dry-run)
fi
for r in "${REPOS[@]}"; do
  MG_ARGS+=(--repo "${OWNER}/${r}")
done

if ! command -v multi-gitter >/dev/null 2>&1; then
  echo "multi-gitter not installed; generated script preview:"
  cat "$WORK_SCRIPT"
  exit 0
fi

multi-gitter "${MG_ARGS[@]}"
