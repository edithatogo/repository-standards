#!/usr/bin/env bash
# The same one-command entry point for local and hosted validation.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT
inventory="$scratch/inventory"
checkout="$(pwd -P)"
git ls-files -z > "$inventory"
mapfile -d '' -t files < "$inventory"
workflows=() markdown=() shell=() yaml=() links=() spelling=()
for file in "${files[@]}"; do
    # Do not follow symlinks or recurse into submodules. A tracked, missing
    # regular file is a hold, not a success.
    [[ ! -L "$file" ]] || { echo "tracked symlink: review applicability"; exit 2; }
    [[ ! -d "$file" ]] || { echo "tracked directory: review submodule applicability"; exit 2; }
    [[ -f "$file" ]] || { echo "tracked file unavailable"; exit 2; }
    resolved="$(realpath -- "$file")"
    [[ "$resolved" == "$checkout/"* ]] || { echo "tracked path outside checkout"; exit 2; }
    path="./$file"
    spelling+=("$path")
    case "$file" in
        .github/workflows/*.yml|.github/workflows/*.yaml) workflows+=("$path") ;;
    esac
    case "$file" in
        *.md|*.markdown) markdown+=("$path"); links+=("$path") ;;
        *.html|*.rst) links+=("$path") ;;
        *.sh|*.bash) shell+=("$path") ;;
    esac
    case "$file" in
        *.yml|*.yaml) yaml+=("$path") ;;
    esac
done

if (( ${#workflows[@]} )); then actionlint "${workflows[@]}"; else echo 'actionlint: N/A (no workflows)'; fi
if (( ${#markdown[@]} )); then
    # Markdown lint can automatically execute JavaScript configuration.
    # Provide only the tracked Markdown bytes in an isolated directory.
    mkdir "$scratch/markdown"
    for path in "${markdown[@]}"; do
        mkdir -p -- "$scratch/markdown/$(dirname -- "$path")"
        cp -- "$path" "$scratch/markdown/$path"
    done
    (cd "$scratch/markdown" && markdownlint-cli2 --no-globs "${markdown[@]}")
else
    echo 'markdownlint: N/A (no Markdown)'
fi
if (( ${#shell[@]} )); then shellcheck "${shell[@]}"; else echo 'shellcheck: N/A (no .sh or .bash files)'; fi
if (( ${#spelling[@]} )); then typos "${spelling[@]}"; else echo 'typos: N/A (no tracked files)'; fi
# Never transmit private repository URLs to an external link service.
if (( ${#links[@]} )); then lychee --offline --no-progress "${links[@]}"; else echo 'lychee: N/A (no documentation links)'; fi
if (( ${#yaml[@]} )); then
    yamllint --strict -d '{extends: default, rules: {truthy: {check-keys: false}, document-start: disable, line-length: disable}}' "${yaml[@]}"
else
    echo 'yamllint: N/A (no YAML)'
fi
