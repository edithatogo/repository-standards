#!/usr/bin/env bash
set -euo pipefail

SKILL_NAME="github-estate-maintenance"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_SRC="$(cd "$SCRIPT_DIR/.." && pwd)"
AGENTS_SKILLS_DIR="${AGENTS_SKILLS_DIR:-$HOME/.agents/skills}"
HERMES_SKILLS_DIR="${HERMES_SKILLS_DIR:-$HOME/.hermes/skills}"
EXPLICIT_HERMES=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --agents-dir)
      AGENTS_SKILLS_DIR="$2"
      shift 2
      ;;
    --hermes-dir)
      HERMES_SKILLS_DIR="$2"
      EXPLICIT_HERMES=1
      shift 2
      ;;
    *)
      echo "Usage: $0 [--agents-dir DIR] [--hermes-dir DIR]" >&2
      exit 2
      ;;
  esac
done

mkdir -p "$AGENTS_SKILLS_DIR/$SKILL_NAME/scripts"
cp "$SKILL_SRC/SKILL.md" "$AGENTS_SKILLS_DIR/$SKILL_NAME/SKILL.md"
cp "$SKILL_SRC/scripts/"*.py "$SKILL_SRC/scripts/"*.sh "$AGENTS_SKILLS_DIR/$SKILL_NAME/scripts/"
chmod +x "$AGENTS_SKILLS_DIR/$SKILL_NAME/scripts/"*.py "$AGENTS_SKILLS_DIR/$SKILL_NAME/scripts/"*.sh
echo "Installed skill to $AGENTS_SKILLS_DIR/$SKILL_NAME"

if [ "$EXPLICIT_HERMES" -eq 1 ] || [ -d "$HERMES_SKILLS_DIR" ]; then
  mkdir -p "$HERMES_SKILLS_DIR"
  ABS_AGENTS_DIR="$(cd "$AGENTS_SKILLS_DIR" && pwd)"
  ln -sfn "$ABS_AGENTS_DIR/$SKILL_NAME" "$HERMES_SKILLS_DIR/$SKILL_NAME"
  echo "Linked Hermes skill at $HERMES_SKILLS_DIR/$SKILL_NAME -> $ABS_AGENTS_DIR/$SKILL_NAME"
fi

python3 --version
if command -v gh >/dev/null 2>&1; then
  gh auth status >/dev/null 2>&1 && echo "gh auth: OK" || echo "WARNING: gh is not authenticated yet (run 'gh auth login' or set GH_TOKEN)"
else
  echo "WARNING: gh CLI not found on PATH"
fi
