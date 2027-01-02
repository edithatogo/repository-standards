#!/usr/bin/env bash
set -euo pipefail

# Estate rollout wrapper for standardizing non-fork Python repositories on Astral ty (1.5.0).
# Dry-run by default; pass --apply to execute multi-gitter against target repos.
# Always skips forks and archived repositories.

OWNER="edithatogo"
STANDARDS_REF=""
MODE="dry-run"
BATCH_SIZE=5
REPOS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --owner) OWNER="$2"; shift 2 ;;
    --standards-ref) STANDARDS_REF="$2"; shift 2 ;;
    --repo) REPOS+=("$2"); shift 2 ;;
    --batch-size) BATCH_SIZE="$2"; shift 2 ;;
    --apply) MODE="apply"; shift ;;
    --dry-run) MODE="dry-run"; shift ;;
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
if [[ "${#REPOS[@]}" -eq 0 ]]; then
  echo "ERROR: Specify at least one --repo <name> (bounded waves recommended under 20-job cap)" >&2
  exit 2
fi
if [[ "${#REPOS[@]}" -gt "$BATCH_SIZE" ]]; then
  echo "ERROR: ${#REPOS[@]} repos exceed --batch-size ${BATCH_SIZE}; split into smaller waves" >&2
  exit 2
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MIGRATE_SCRIPT="${REPO_ROOT}/scripts/py_typing/migrate_ty.py"

ELIGIBLE=()
for repo in "${REPOS[@]}"; do
  slug="${repo}"
  if [[ "$slug" != */* ]]; then
    slug="${OWNER}/${repo}"
  fi
  meta="$(gh repo view "$slug" --json isFork,isArchived,isPrivate --jq '[.isFork, .isArchived, .isPrivate] | @tsv')"
  read -r is_fork is_archived is_private <<< "$meta"
  if [[ "$is_fork" == "true" ]]; then
    echo "SKIP (fork): ${slug}"
    continue
  fi
  if [[ "$is_archived" == "true" ]]; then
    echo "SKIP (archived): ${slug}"
    continue
  fi
  ELIGIBLE+=("$slug")
done

if [[ "${#ELIGIBLE[@]}" -eq 0 ]]; then
  echo "No eligible non-fork, non-archived repositories to process."
  exit 0
fi

echo "Mode: ${MODE} | standards_ref: ${STANDARDS_REF} | eligible (${#ELIGIBLE[@]}): ${ELIGIBLE[*]}"

if [[ "$MODE" == "dry-run" ]]; then
  echo "Dry-run only. Re-run with --apply to open migration PRs via multi-gitter."
  exit 0
fi

WORK_SCRIPT="$(mktemp)"
trap 'rm -f "$WORK_SCRIPT"' EXIT
cat > "$WORK_SCRIPT" <<EOF
#!/usr/bin/env bash
set -euo pipefail
python3 "${MIGRATE_SCRIPT}" --repo . --apply --add-workflow --owner "${OWNER}" --standards-ref "${STANDARDS_REF}"
EOF
chmod +x "$WORK_SCRIPT"

MG_ARGS=(run --branch "chore/migrate-ty-typing" --commit-message "chore(typing): standardize on Astral ty 1.5.0" --pr-title "chore(typing): standardize on Astral ty 1.5.0" --pr-body "Migrates Python type checking from mypy/pyright to SHA-pinned Astral \`ty\` \`1.5.0\` via \`edithatogo/repository-standards/.github/workflows/reusable-ty-check.yml@${STANDARDS_REF}\`.")
for slug in "${ELIGIBLE[@]}"; do
  MG_ARGS+=(--repo "$slug")
done
MG_ARGS+=("$WORK_SCRIPT")

exec multi-gitter "${MG_ARGS[@]}"
