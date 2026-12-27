#!/usr/bin/env bash
# The same one-command entry point for local and hosted validation.
set -euo pipefail
checker_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
cd "$(git rev-parse --show-toplevel)"
scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT
inventory="$scratch/inventory"
checkout="$(pwd -P)"
git ls-files --stage -z > "$inventory"
mapfile -d '' -t entries < "$inventory"
reviewed="${HEALTH_REVIEWED_GITLINK:-}"
declare -A reviewed_oids=()
declare -A reviewed_seen=()
if [[ -n "$reviewed" ]]; then
    raw="$reviewed"
    if [[ "$raw" == *$'\n' ]]; then
        raw="${raw%$'\n'}"
    fi
    [[ -n "$raw" && "$raw" != *$'\n' ]] || { echo "invalid reviewed gitlink declaration"; exit 2; }
    while IFS= read -r item; do
        [[ "$item" =~ ^([A-Za-z0-9._/-]+)@([0-9a-f]{40})$ ]] || {
            echo "invalid reviewed gitlink declaration"; exit 2;
        }
        rpath="${BASH_REMATCH[1]}"
        roid="${BASH_REMATCH[2]}"
        [[ -z "${reviewed_oids[$rpath]+x}" ]] || { echo "duplicate reviewed gitlink declaration"; exit 2; }
        reviewed_oids["$rpath"]="$roid"
        reviewed_seen["$rpath"]=0
    done <<< "$raw"
fi
alias_path="${HEALTH_REVIEWED_GITLINK_ALIAS:-}"
alias_seen=0
immutable_markdown=()
if [[ -n "${HEALTH_REVIEWED_IMMUTABLE_MARKDOWN:-}" ]]; then
    python -I "$checker_dir/../../../scripts/health_immutable_markdown.py" \
        --root "$checkout" --inventory "$inventory" \
        --declaration "$HEALTH_REVIEWED_IMMUTABLE_MARKDOWN" > "$scratch/immutable-markdown"
    mapfile -d '' -t immutable_markdown < "$scratch/immutable-markdown"
fi
workflows=() markdown=() shell=() yaml=() links=() spelling=()
for entry in "${entries[@]}"; do
    [[ "$entry" == *$'\t'* ]] || { echo "invalid index inventory"; exit 2; }
    metadata="${entry%%$'\t'*}"
    file="${entry#*$'\t'}"
    read -r mode oid stage extra <<< "$metadata"
    [[ "$stage" == 0 && -z "$extra" ]] || { echo "unmerged or invalid index entry"; exit 2; }
    if [[ "$mode" == 160000 ]]; then
        # Exclude only explicitly reviewed external Git objects, never their contents.
        [[ -n "${reviewed_oids[$file]+x}" && "${reviewed_seen[$file]}" == 0 &&
           "${reviewed_oids[$file]}" == "$oid" &&
           "$file" =~ ^[A-Za-z0-9._/-]+$ && "$oid" =~ ^[0-9a-f]{40}$ &&
           ! -L "$file" && ( ! -e "$file" || -d "$file" ) ]] || {
            echo "tracked gitlink: review exact path and object applicability"; exit 2;
        }
        printf 'reviewed gitlink excluded: %s@%s (not scanned)\n' "$file" "$oid"
        reviewed_seen["$file"]=1
        continue
    fi
    if [[ "$mode" == 120000 && -n "$alias_path" && "$alias_path" == "$file" ]]; then
        # Admit only an exact tracked alias to the separately checked external pin.
        (( ${#reviewed_oids[@]} == 1 )) || { echo "unverified external gitlink alias"; exit 2; }
        alias_target=""
        for rpath in "${!reviewed_oids[@]}"; do
            alias_target="$rpath"
        done
        [[ "$alias_seen" == 0 && -L "$file" &&
           "$file" =~ ^[A-Za-z0-9._/-]+$ &&
           "$(realpath -e -- "$(dirname -- "$file")")" == "$checkout/$(dirname -- "$file")" &&
           "$(readlink -n -- "$file" | git hash-object --stdin)" == "$oid" &&
           "$(readlink -- "$file")" == "$(realpath -ms --relative-to="$(dirname -- "$file")" -- "$alias_target")" &&
           "$(realpath -m -- "$file")" == "$checkout/$alias_target" ]] || {
            echo "unverified external gitlink alias"; exit 2;
        }
        alias_seen=1
        printf 'reviewed gitlink alias excluded: %s (not scanned)\n' "$file"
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
    printf '%s\0' "$entry" >> "$scratch/regular-index"
    spelling+=("$path")
    case "$file" in
        .github/workflows/*.yml|.github/workflows/*.yaml) workflows+=("$path") ;;
    esac
    case "$file" in
        *.md|*.markdown)
            links+=("$path")
            immutable=0
            for retained in "${immutable_markdown[@]}"; do
                if [[ "$file" == "$retained" ]]; then immutable=1; break; fi
            done
            if [[ "$immutable" == 0 ]]; then markdown+=("$path"); fi
            ;;
        *.html|*.rst) links+=("$path") ;;
        *.sh|*.bash) shell+=("$path") ;;
    esac
    case "$file" in
        *.yml|*.yaml) yaml+=("$path") ;;
    esac
done
if (( ${#reviewed_oids[@]} )); then
    for rpath in "${!reviewed_oids[@]}"; do
        [[ "${reviewed_seen[$rpath]}" == 1 ]] || { echo "reviewed gitlink absent"; exit 2; }
    done
fi

[[ -z "$alias_path" || "$alias_seen" == 1 ]] || { echo "reviewed gitlink alias absent"; exit 2; }
if (( ${#workflows[@]} )); then actionlint "${workflows[@]}"; else echo 'actionlint: N/A (no workflows)'; fi
printf 'markdownlint coverage: %s scanned, %s reviewed immutable (not linted)\n' \
    "${#markdown[@]}" "${#immutable_markdown[@]}"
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
    echo 'markdownlint: N/A (no applicable Markdown)'
fi
if (( ${#shell[@]} )); then shellcheck "${shell[@]}"; else echo 'shellcheck: N/A (no .sh or .bash files)'; fi
if (( ${#spelling[@]} )); then
    # Native binary handling must not make tracked paths disappear through ignores.
    typos --force-exclude --no-ignore --hidden --files --format json \
        "${spelling[@]}" > "$scratch/spelling-census.jsonl"
    python -I "$checker_dir/../../../scripts/health_spelling_inventory.py" \
        --inventory "$scratch/regular-index" --census "$scratch/spelling-census.jsonl"
    typos --force-exclude --no-ignore --hidden "${spelling[@]}"
else
    echo 'typos: N/A (no tracked files)'
fi
# Never transmit private repository URLs to an external link service.
if (( ${#links[@]} )); then lychee --offline --no-progress "${links[@]}"; else echo 'lychee: N/A (no documentation links)'; fi
if (( ${#yaml[@]} )); then
    yamllint --strict -d '{extends: default, rules: {truthy: {check-keys: false}, document-start: disable, line-length: disable}}' "${yaml[@]}"
else
    echo 'yamllint: N/A (no YAML)'
fi
