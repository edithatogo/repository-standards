#!/usr/bin/env bash
set -euo pipefail

# Estate rollout wrapper for standardizing non-fork Python repositories on the Astral stack (uv, ruff, ty).
# Dry-run by default; pass --discover to inventory eligible repos, or --apply to open PRs via multi-gitter.
# Always skips forks and archived repositories. Respects bounded batch sizes under the 20-job Actions cap.

OWNER="edithatogo"
STANDARDS_REF=""
MODE="dry-run"
BATCH_SIZE=5
FROM_GRAPH=""
WAVE=1
REPOS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --owner) OWNER="$2"; shift 2 ;;
    --standards-ref) STANDARDS_REF="$2"; shift 2 ;;
    --repo) REPOS+=("$2"); shift 2 ;;
    --batch-size) BATCH_SIZE="$2"; shift 2 ;;
    --from-graph) FROM_GRAPH="$2"; shift 2 ;;
    --wave) WAVE="$2"; shift 2 ;;
    --discover) MODE="discover"; shift ;;
    --apply) MODE="apply"; shift ;;
    --dry-run) MODE="dry-run"; shift ;;
    *) echo "Unknown flag: $1" >&2; exit 2 ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MIGRATE_SCRIPT="${REPO_ROOT}/scripts/py_astral/migrate_astral_stack.py"

if [[ "$MODE" == "discover" ]]; then
  gh repo list "$OWNER" --source --no-archived --limit 1000 \
    --json nameWithOwner,primaryLanguage,isPrivate,defaultBranchRef \
    --jq '.[] | select(.primaryLanguage.name == "Python") | [.nameWithOwner, (if .isPrivate then "private" else "public" end), (.defaultBranchRef.name // "main")] | @tsv' \
    | sort
  exit 0
fi

if [[ -z "$STANDARDS_REF" ]]; then
  STANDARDS_REF="$(git -C "$REPO_ROOT" rev-parse HEAD)"
fi
if [[ ! "$STANDARDS_REF" =~ ^[0-9a-f]{40}$ ]]; then
  echo "ERROR: --standards-ref must be a full 40-character commit SHA" >&2
  exit 2
fi
if [[ -n "$FROM_GRAPH" && "${#REPOS[@]}" -eq 0 ]]; then
  while IFS= read -r line; do
    [[ -n "$line" ]] && REPOS+=("$line")
  done < <(python3 -c '
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
waves = data.get("waves") or []
idx = int(sys.argv[2]) - 1
if 0 <= idx < len(waves):
    for r in waves[idx]:
        print(r)
' "$FROM_GRAPH" "$WAVE")
fi
if [[ "${#REPOS[@]}" -eq 0 ]]; then
  echo "ERROR: Specify at least one --repo <name> (bounded waves recommended under 20-job cap)" >&2
  exit 2
fi
if [[ "${#REPOS[@]}" -gt "$BATCH_SIZE" ]]; then
  echo "ERROR: ${#REPOS[@]} repos exceed --batch-size ${BATCH_SIZE}; split into smaller waves" >&2
  exit 2
fi

ELIGIBLE=()
for repo in "${REPOS[@]}"; do
  slug="$repo"
  if [[ "$slug" != */* ]]; then
    slug="${OWNER}/${repo}"
  fi
  meta="$(gh repo view "$slug" --json isFork,isArchived --jq '[.isFork, .isArchived] | @tsv')"
  read -r is_fork is_archived <<< "$meta"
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
python3 "${MIGRATE_SCRIPT}" --repo . --apply --add-workflow --add-pre-commit --owner "${OWNER}" --standards-ref "${STANDARDS_REF}" --verify
EOF
chmod +x "$WORK_SCRIPT"

MG_ARGS=(run --branch "chore/astral-python-stack" --commit-message "chore(python): standardize on Astral stack (uv, ruff, ty)" --pr-title "chore(python): standardize on Astral stack (uv, ruff, ty)" --pr-body "Migrates Python tooling to the Astral stack (\`uv\`, \`ruff\`, \`ty\`) via \`${OWNER}/repository-standards/.github/workflows/reusable-python-astral-ci.yml@${STANDARDS_REF}\`.")
for slug in "${ELIGIBLE[@]}"; do
  MG_ARGS+=(--repo "$slug")
done
MG_ARGS+=("$WORK_SCRIPT")

exec multi-gitter "${MG_ARGS[@]}"
