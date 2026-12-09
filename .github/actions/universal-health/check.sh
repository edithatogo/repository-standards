#!/usr/bin/env bash
# The same one-command entry point for local and hosted validation.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT
inventory="$scratch/inventory"
checkout="$(pwd -P)"
git ls-files --stage -z > "$inventory"
mapfile -d '' -t entries < "$inventory"
reviewed="${HEALTH_REVIEWED_GITLINK:-}"
reviewed_seen=0
workflows=() markdown=() shell=() yaml=() links=() spelling=()
for entry in "${entries[@]}"; do
    [[ "$entry" == *$'\t'* ]] || { echo "invalid index inventory"; exit 2; }
    metadata="${entry%%$'\t'*}"
    file="${entry#*$'\t'}"
    read -r mode oid stage extra <<< "$metadata"
    [[ "$stage" == 0 && -z "$extra" ]] || { echo "unmerged or invalid index entry"; exit 2; }
    if [[ "$mode" == 160000 ]]; then
        # Exclude only one explicitly reviewed external Git object, never its contents.
        [[ "$reviewed_seen" == 0 && "$reviewed" == "$file@$oid" &&
           "$file" =~ ^[A-Za-z0-9._/-]+$ && "$oid" =~ ^[0-9a-f]{40}$ &&
           ! -L "$file" && ( ! -e "$file" || -d "$file" ) ]] || {
            echo "tracked gitlink: review exact path and object applicability"; exit 2;
        }
        printf 'reviewed gitlink excluded: %s@%s (not scanned)\n' "$file" "$oid"
        reviewed_seen=1
        continue
    fi
    # A tracked symlink, directory, or missing regular file is a hold.
    [[ "$mode" == 100644 || "$mode" == 100755 ]] || { echo "non-regular index entry"; exit 2; }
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
[[ -z "$reviewed" || "$reviewed_seen" == 1 ]] || { echo "reviewed gitlink absent"; exit 2; }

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
